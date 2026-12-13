"""Prueba corta del plugin de producción en el juego (contrato-plugin.md § 10).

    python -m nexus5.herramientas.humo class323            # saludo, configuración y 30 s de ciclos
    python -m nexus5.herramientas.humo class323 --mover    # además, mueve el freno (tren PARADO)
    python -m nexus5.herramientas.humo class323 --entre    # además, pide valores entre dos muescas
    python -m nexus5.herramientas.humo class323 --cabina   # además, espera a que cambies de cabina

Con `--mover` pone una muesca de freno distinta de la que haya y pide la emergencia (el plugin tiene
que negarse). Con `--entre` pide valores entre dos muescas y dice dónde se queda la palanca (R-02).
Los dos **acaban con el freno de servicio puesto**: nunca sueltan el freno ni dan tracción, y con el
tren en marcha no mandan nada, salvo volver a ese freno si el tren se mueve durante la prueba.

Los ciclos quedan en `datos/humo/<fecha>.jsonl`.
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from itertools import pairwise
from typing import TextIO

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.contrato import Config, OrdenTexto, Rango, Saludo
from nexus5.adaptadores.juego.enlace import Enlace, primer_seq
from nexus5.config.errores import ErrorDeConfig
from nexus5.config.tren import PaqueteTren, cargar_tren
from nexus5.nucleo.lectura import Lectura

PARADO_MS = 0.05
TOLERANCIA = 0.005
HUECO_S = 0.5
CADUCA_S = 1.0
REPOSO_S = 4.0
"""De mover la palanca a mirar dónde se ha quedado y cuánto aire hay."""
FLOJO = (0.8, 0.6, 0.4)
"""Partes de la primera muesca que se prueban: con menos apenas frena."""


class Fallo(Exception):
    """Una comprobación que no sale: la prueba para ahí."""


@dataclass(frozen=True)
class TrenDePrueba:
    leer: tuple[str, ...]
    freno: str
    suelto: float
    servicio: float
    emergencia: float | None
    muescas: tuple[float, ...]
    """Muescas que frenan sin ser emergencia, de menos a más freno."""
    cilindro: str | None = None


def tren_de_prueba(p: PaqueteTren) -> TrenDePrueba:
    freno = p.freno
    if freno is None or freno["suelto"] is None or freno["servicio_maximo"] is None:
        raise Fallo(f"{p.id}: falta el freno suelto o el servicio máximo en tren.json")
    suelto, servicio = freno["suelto"], freno["servicio_maximo"]
    bajo, alto = sorted((suelto, servicio))
    muescas = [m["valor"] for m in p.muescas[freno["control"]]["muescas"]]
    return TrenDePrueba(
        leer=p.mandos_que_leer(),
        freno=freno["control"],
        suelto=suelto,
        servicio=servicio,
        emergencia=freno["emergencia"],
        muescas=tuple(
            sorted(
                (m for m in muescas if bajo <= m <= alto and m != suelto),
                key=lambda m: abs(m - suelto),
            )
        ),
        cilindro=p.campos.get("cilindro_pa", {}).get("mando"),
    )


@dataclass
class Humo:
    enlace: Enlace
    tren: TrenDePrueba
    decir: Callable[[str], None] = print
    reloj: Callable[[], float] = time.monotonic
    dormir: Callable[[float], None] = time.sleep
    salida: TextIO | None = None
    _seq: int = field(default=0, init=False)
    gen: int = field(default=0, init=False)

    def esperar(
        self, que: str, vale: Callable[[Lectura], bool], segundos: float, fallo: str = ""
    ) -> Lectura:
        """El primer ciclo que vale, o `Fallo` si no llega."""
        fin = self.reloj() + segundos
        ultimo: Lectura | None = None
        while self.reloj() < fin:
            c = self.enlace.ciclo()
            if c is None:
                self.dormir(0.005)
                continue
            ultimo = c
            if self.salida is not None:
                json.dump({"tipo": "ciclo", "linea": self.enlace.crudo}, self.salida)
                self.salida.write("\n")
            if vale(c):
                return c
        if ultimo is None:
            raise Fallo(
                f"{que}: no llegan ciclos. ¿Está el plugin de V5 puesto, el escenario cargado "
                "después de ponerlo y el juego sin pausa?"
            )
        raise Fallo(f"{que}: {fallo or 'no ha pasado a tiempo'}")

    def saludo(self, sesion: str) -> Saludo:
        saludo = self.enlace.saludo()
        if saludo is None or saludo.sesion != sesion:
            raise Fallo("el saludo no es de la sesión que da los ciclos")
        return saludo

    def configurar(self, espera_s: float = 60.0) -> Lectura:
        c = self.esperar("Plugin", lambda c: True, espera_s)
        saludo = self.saludo(c.sesion)
        self.decir(f"✔ Plugin {saludo.build}, sesión {c.sesion}")
        self.gen = saludo.config + 1
        rango = sorted((self.tren.suelto, self.tren.servicio))
        self.enlace.configurar(
            Config(
                sesion=c.sesion,
                gen=self.gen,
                leer=self.tren.leer,
                escribir=(Rango(self.tren.freno, *rango),),
            )
        )

        def aceptada(c: Lectura) -> bool:
            s = self.enlace.saludo()
            if s is not None and s.sesion == c.sesion and s.rechaza(self.gen):
                raise Fallo(f"el plugin rechaza la configuración: {s.rechaza(self.gen)}")
            return c.gen == self.gen

        c = self.esperar("Configuración", aceptada, 10.0)
        mandos = ", ".join(f"{m}={v}" for m, v in c.mandos.items())
        self.decir(f"✔ Configuración {self.gen} aceptada: {len(c.mandos)} mandos ({mandos})")
        self._seq = primer_seq(c) - 1
        return c

    def medir(self, segundos: float = 30.0) -> None:
        previo = self.esperar("Ciclos", lambda c: True, 5.0)
        primero, saltos, hueco, peor_ms = previo, 0, 0.0, 0.0
        while previo.simt - primero.simt < segundos:
            c = self.esperar("Ciclos", lambda c: True, 5.0)
            if c.sesion != previo.sesion:
                raise Fallo("la sesión ha cambiado a mitad de la medida")
            saltos += c.seq - previo.seq - 1
            hueco = max(hueco, c.simt - previo.simt)
            peor_ms = max(peor_ms, c.datos.get("ms") or 0.0)
            previo = c
        ritmo = (previo.seq - primero.seq) / (previo.simt - primero.simt)
        self.decir(
            f"{'✔' if hueco < HUECO_S else '✘'} {ritmo:.1f} ciclos por segundo; sin leer {saltos}; "
            f"mayor hueco {hueco:.2f} s; peor ciclo {peor_ms:.1f} ms; errores {previo.errores}"
        )
        if previo.errores:
            raise Fallo(f"el plugin ha tenido errores: {self.enlace.error()}")
        if hueco >= HUECO_S:
            raise Fallo("hay huecos entre ciclos")

    def _parado(self) -> Lectura:
        c = self.esperar("Tren", lambda c: True, 5.0)
        v = c.datos.get("v")
        if v is None or abs(v) > PARADO_MS:
            raise Fallo(f"el tren tiene que estar parado (va a {v} m/s): no se manda nada")
        return c

    def _ordenar(self, valor: float, en_marcha: bool = False) -> tuple[Lectura, float]:
        c = self.esperar("Tren", lambda c: True, 5.0) if en_marcha else self._parado()
        self._seq += 1
        orden = OrdenTexto(
            c.sesion, self.gen, self._seq, c.simt + CADUCA_S, {self.tren.freno: valor}
        )
        desde = self.reloj()
        self.enlace.ordenar(orden)

        def contestada(c: Lectura) -> bool:
            eco = c.eco
            return eco.seq == self._seq or (eco.rechazada == self._seq and eco.motivo != "sesion")

        c = self.esperar("Orden", contestada, 5.0, "el plugin no contesta")
        return c, self.reloj() - desde

    def poner(self, valor: float) -> None:
        antes = self._parado().mandos.get(self.tren.freno)
        c, tardo = self._ordenar(valor)
        if c.eco.seq != self._seq:
            raise Fallo(f"orden de poner {valor}: rechazada por «{c.eco.motivo}»")

        def llego(c: Lectura) -> bool:
            leido = c.mandos.get(self.tren.freno)
            return leido is not None and abs(leido - valor) <= TOLERANCIA

        if not llego(c):
            quieto = f"aplicada, pero {self.tren.freno} no llega a {valor}"
            self.esperar("Palanca", llego, 3.0, quieto)
        self.decir(f"✔ {self.tren.freno}: de {antes} a {valor} (eco en {tardo * 1000:.0f} ms)")

    def mover(self) -> None:
        if not self.tren.muescas:
            raise Fallo("el tren no tiene muescas de freno conocidas")
        actual = self._parado().mandos.get(self.tren.freno)
        distintas = [m for m in self.tren.muescas if actual is None or abs(m - actual) > TOLERANCIA]
        otra = next((m for m in distintas if m != self.tren.servicio), None)
        if otra is not None:
            self.poner(otra)
        if self.tren.emergencia is not None:
            c, _ = self._ordenar(self.tren.emergencia)
            if c.eco.rechazada != self._seq or c.eco.motivo != "rango":
                raise Fallo("¡el plugin no ha rechazado la emergencia!")
            self.decir(f"✔ Emergencia ({self.tren.emergencia}) rechazada por el plugin")
        self.poner(self.tren.servicio)
        self.decir("  El tren queda con el freno de servicio puesto: suéltalo tú.")

    def entre(self) -> None:
        """Dónde se queda la palanca si se le pide un valor entre dos muescas, y cuánto aire hay en
        el cilindro (R-02). Si con poco freno el tren se mueve, se vuelve al de servicio."""
        t = self.tren
        if not t.muescas:
            raise Fallo("el tren no tiene muescas de freno conocidas")
        puntos = [x for a, b in pairwise(t.muescas) for x in (a, (a + b) / 2)] + [t.muescas[-1]]
        flojos = [round(t.suelto + (t.muescas[0] - t.suelto) * parte, 4) for parte in FLOJO]
        for valor in (*reversed(puntos), *flojos):
            c, _ = self._ordenar(valor)
            if c.eco.seq != self._seq:
                raise Fallo(f"orden de poner {valor}: rechazada por «{c.eco.motivo}»")
            fin = c.simt + REPOSO_S

            def reposado(c: Lectura, fin: float = fin) -> bool:
                return c.simt >= fin or abs(c.datos.get("v") or 0.0) > PARADO_MS

            c = self.esperar("Palanca", reposado, 15.0)
            if c.simt < fin:
                self._ordenar(t.servicio, en_marcha=True)
                raise Fallo(f"con {valor} el tren se mueve: puesto el freno de servicio")
            aire = c.mandos.get(t.cilindro) if t.cilindro else None
            self.decir(
                f"✔ Pedido {valor}: la palanca se queda en {c.mandos.get(t.freno)}"
                + (f"; cilindro, {aire:.2f}" if aire is not None else "")
            )
        self.poner(self.tren.servicio)
        self.decir("  El tren queda con el freno de servicio puesto: suéltalo tú.")

    def cabina(self, sesion: str, segundos: float = 180.0) -> None:
        self.decir("  Cambia de cabina ahora (tienes 3 minutos)…")
        c = self.esperar(
            "Cambio de cabina", lambda c: c.sesion != sesion, segundos, "la sesión no ha cambiado"
        )
        self.decir(f"✔ Sesión nueva al cambiar de cabina: {c.sesion} (gen {c.gen}, seq {c.seq})")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("tren", help="carpeta de trenes/ (p. ej. class323)")
    p.add_argument("--mover", action="store_true", help="mover el freno, con el tren parado")
    p.add_argument("--entre", action="store_true", help="valores entre muescas, tren parado")
    p.add_argument("--cabina", action="store_true", help="esperar a un cambio de cabina")
    args = p.parse_args(argv)
    destino = rutas.datos() / "humo" / f"{datetime.now():%Y%m%dT%H%M%S}.jsonl"
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", encoding="utf-8") as salida:
        try:
            tren = tren_de_prueba(cargar_tren(args.tren))
            humo = Humo(Enlace(rutas.plugins()), tren, salida=salida)
            sesion = humo.configurar().sesion
            humo.medir()
            if args.mover:
                humo.mover()
            if args.entre:
                humo.entre()
            if args.cabina:
                humo.cabina(sesion)
        except (Fallo, ErrorDeConfig) as fallo:
            print(f"✘ {fallo}")
            return 1
    print(f"Todo bien. Ciclos en {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
