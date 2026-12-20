"""Conduce solo un tren nuevo para medirlo: acelera, rueda y frena (ADR 0011).

    python -m nexus5.herramientas.medir_tren                      # en el juego (Medir_Tren.bat)
    python -m nexus5.herramientas.medir_tren --ver class143       # qué le falta por medir
    python -m nexus5.herramientas.medir_tren --simular class143   # sin juego, con un tren simulado

Es el único programa de V5 que da tracción. Tú cargas el escenario, dejas el tren listo (puertas
cerradas, inversor adelante) y sigues en la cabina: el AWS y el hombre muerto son tuyos.

Reconoce el tren, mira qué falta por medir en sesiones anteriores como esta y hace solo eso
(`nexus5.herramientas.pruebas`). Al acabar da los números con `nexus5.herramientas.medir`; en
`trenes/` no escribe nada.

Para pararlo: Ctrl+C o el fichero `datos/PARAR`, y deja el tren frenando. Si mueves tú una palanca,
el tren es tuyo. Si el programa se cae, frena el plugin.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import math
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from nexus5.adaptadores.ficheros.sesion import SESION, Registro
from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.contrato import CONTRATO, Config, OrdenTexto, Rango, TextoInvalido
from nexus5.adaptadores.juego.enlace import Enlace, primer_seq
from nexus5.agente.__main__ import decir, pitar
from nexus5.agente.bucle import Fuente
from nexus5.agente.parar import FICHERO, Parar, Peticion
from nexus5.agente.preparar import Locomotora
from nexus5.agente.unico import YaHayOtro, candado, unico
from nexus5.config.errores import ErrorDeConfig
from nexus5.config.tren import PaqueteTren, cargar_tren, reconocer
from nexus5.herramientas.informe import lecturas_de, salida_utf8
from nexus5.herramientas.juego_sim import JuegoSim, fisica_de
from nexus5.herramientas.medir import PA_POR_BAR, Medicion, Punto, medir, puntos_de, texto
from nexus5.herramientas.plan_pruebas import (
    PLANES,
    Mandos,
    NoSirve,
    Prueba,
    YaMedido,
    mal_el_inversor,
    mandos_de,
    que_falta,
)
from nexus5.herramientas.pruebas import Conductor, Fase
from nexus5.nucleo.envio import CADUCA_S
from nexus5.nucleo.lectura import Lectura

MODO = "medir"
VIGILA_S = 4
"""Sin órdenes durante este tiempo, el plugin quita la tracción y frena."""
LATIDO_S = 1.0
"""Cada cuánto se repite la orden aunque no cambie, para que el plugin sepa que esto sigue vivo."""
CONTESTA_S = 1.5
INTENTOS_ORDEN = 4
LLEGA, MOVIDA = 0.01, 0.02
ESPERA_CICLOS_S, ESPERA_CONFIG_S, DESPEDIDA_S = 30.0, 15.0, 3.0
ESPERA_LOCO_S = 20.0
DORMIR_S = 0.01
AVISOS = {"hombre_muerto": "hombre muerto", "aws_aviso": "AWS"}
"""Los campos del tren que suben cuando pide que contestes."""
PITAR_CADA_S = 1.0
KM = 10.0
MS_POR_MPH = 0.44704
VIEJO = (
    "el plugin puesto en el juego es viejo: con el juego cerrado o en el menú, "
    "herramientas\\lab_instalar.ps1 -Modo v5, y vuelve a cargar el escenario"
)


class Fallo(Exception):
    """No se puede empezar. El texto dice por qué."""


@dataclass
class _Orden:
    seq: int
    valores: dict[str, float]
    t: float
    veces: int = 1
    confirmada: bool = False


class Medidor:
    """Lleva las órdenes de un `Conductor` al juego, y vigila que se cumplan."""

    def __init__(
        self,
        fuente: Fuente,
        tren: PaqueteTren,
        conductor: Conductor,
        decir: Callable[[str], None] = decir,
        parar: Callable[[], Peticion | None] = lambda: None,
        reloj: Callable[[], float] = time.monotonic,
        dormir: Callable[[float], None] = time.sleep,
        pitar: Callable[[], None] = lambda: None,
    ) -> None:
        self.f, self.tren, self.c, self.mandos = fuente, tren, conductor, conductor.mandos
        self.decir, self.parar, self.reloj, self.dormir = decir, parar, reloj, dormir
        self.pitar = pitar
        self._callados: dict[str, float] = {}
        """Lo menos que ha marcado cada aviso: en unos trenes, sin pedir nada, no es 0."""
        self._pitado = -math.inf
        self._avisado = ""
        self.registro: Registro | None = None
        self.config: Config | None = None
        self.orden: _Orden | None = None
        self.z: Lectura | None = None
        self.suelto = False
        """La palanca ya no es de este programa: ni siquiera para frenar."""
        self._seq = 0

    # ------------------------------------------------------------ empezar

    def _esperar(self, vale: Callable[[Lectura], bool], s: float) -> Lectura | None:
        fin = self.reloj() + s
        while self.reloj() < fin:
            z = self.f.ciclo()
            if z is None:
                self.dormir(DORMIR_S)
            else:
                self.z = z
                if vale(z):
                    return z
        return None

    def preparar(self) -> Lectura:
        """Configura el plugin y comprueba que se puede salir. No mueve nada."""
        previo = self._esperar(lambda _: True, ESPERA_CICLOS_S)
        if previo is None:
            raise Fallo("no llegan ciclos: ¿estás en la cabina, y el plugin de V5 puesto?")
        # Antes de configurar: el vigilante de una vez anterior podría frenar en marcha.
        self._parado(previo)
        inversor = self.tren.tren["mandos"].get("inversor", {}).get("control")
        necesarios = [self.mandos.freno, self.mandos.traccion]
        leer = [*self.tren.mandos_que_leer(), *necesarios, *([inversor] if inversor else [])]
        z = self._configurar(previo.sesion, list(dict.fromkeys(leer)), necesarios)
        self._comprobar(z, inversor)
        self._seq = primer_seq(z) - 1
        return z

    def _configurar(self, sesion: str, leer: list[str], necesarios: Sequence[str]) -> Lectura:
        """La configuración aceptada. Si a este vehículo le falta un mando, se sigue sin él."""
        rangos = tuple(Rango(m, a, b) for m, (a, b) in self.mandos.rangos().items())
        reposo = tuple(self.mandos.valores(self.mandos.seguro).items())
        while True:
            saludo = self.f.saludo()
            if saludo is None or saludo.sesion != sesion:
                raise Fallo("el saludo del plugin no es de esta partida: vuelve a cargarla")
            gen = max(saludo.config, 0 if self.config is None else self.config.gen) + 1
            self.config = Config(
                *(sesion, gen, tuple(leer), rangos),
                vigila_s=VIGILA_S,
                reposo=reposo,
                avisa=self.tren.avisar,
            )
            self.f.configurar(self.config)

            def resuelta(c: Lectura, gen: int = gen) -> bool:
                dice = self.f.saludo()
                return c.gen == gen or (dice is not None and bool(dice.rechaza(gen)))

            z = self._esperar(resuelta, ESPERA_CONFIG_S)
            if z is None:
                raise Fallo("el plugin no contesta a la configuración")
            if z.gen == gen:
                return z
            saludo = self.f.saludo()
            motivo = "" if saludo is None else saludo.rechaza(gen)
            que, _, mando = motivo.partition(":")
            if que != "no_existe" or mando in necesarios or mando not in leer:
                raise Fallo(f"el plugin rechaza la configuración: {motivo}")
            leer.remove(mando)

    def _parado(self, z: Lectura) -> None:
        v = z.datos.get("v")
        if v is None or abs(v) > 0.05:
            raise Fallo("el tren tiene que estar parado para empezar")

    def _comprobar(self, z: Lectura, inversor: str | None) -> None:
        if z.datos.get("vigila") is None:
            raise Fallo(VIEJO)
        if self.tren.avisar and z.datos.get("avisa") is None:
            raise Fallo(VIEJO)
        self._parado(z)
        if any(z.mandos.get(m) is None for m in (self.mandos.freno, self.mandos.traccion)):
            raise Fallo("no se puede leer la palanca de freno o la de tracción")
        if inversor and (mal := mal_el_inversor(self.tren, z.mandos.get(inversor))):
            raise Fallo(mal)
        puertas = self.tren.campos.get("puertas_cerradas", {}).get("mando")
        if puertas and z.mandos.get(puertas) == 0:
            raise Fallo("hay puertas abiertas")

    # ------------------------------------------------------------ conducir

    def correr(self, registro: Registro | None = None) -> str:
        """Hasta acabar las pruebas o hasta que algo lo pare; siempre deja el tren frenado, salvo si
        lo ha tomado el jugador. Da el motivo."""
        self.registro = registro
        try:
            while not self.suelto and (self.c.fase is not Fase.FIN or not self._cumplida()):
                if (peticion := self.parar()) is not None:
                    self.c.asegurar(f"parado por ti ({peticion.motivo})")
                z = self.f.ciclo()
                if z is None:
                    self.dormir(DORMIR_S)
                else:
                    self._ciclo(z)
        except KeyboardInterrupt:
            self.c.asegurar("parado por ti (Ctrl+C): el tren se queda frenando")
        finally:
            self._despedirse()
        return self.c.motivo

    def _cumplida(self) -> bool:
        return self.orden is None or self.orden.confirmada

    def _ciclo(self, z: Lectura) -> None:
        self.z = z
        fase = self.c.fase
        self._contesta(z)
        pide = self._mandar(z)
        if self.registro is not None:
            datos = {"fase": fase.value, "valores": pide}
            self.registro.tecnico({"linea": self.f.crudo, "medir": datos}, z.simt)

    def _contesta(self, z: Lectura) -> None:
        """Pita mientras el tren pida que contestes: si no, a los pocos segundos frena él (A4)."""
        piden: list[str] = []
        for campo, nombre in AVISOS.items():
            x = z.mandos.get(str(self.tren.campos.get(campo, {}).get("mando")))
            if x is not None:
                base = self._callados[campo] = min(x, self._callados.get(campo, x))
                piden += [nombre] if x > base + 0.5 else []
        que = " y ".join(piden)
        if self.c.no_frena and z.simt - self._pitado >= PITAR_CADA_S:
            self._pitado = z.simt
            self.pitar()
        if que and que != self._avisado:
            self.c.decir(f"¡CONTESTA! {que}")
        self._avisado = que
        if que and z.simt - self._pitado >= PITAR_CADA_S:
            self._pitado = z.simt
            self.pitar()

    def _mandar(self, z: Lectura) -> dict[str, float] | None:
        """Lo que se ha pedido; `None` si el tren ya no es nuestro."""
        assert self.config is not None
        if z.sesion != self.config.sesion or z.gen != self.config.gen:
            self._soltar("ha cambiado la partida, la cabina o la configuración del plugin")
            return None
        # Al abrir esto otra vez en la misma partida, salta por las órdenes de la vez anterior: solo
        # cuenta si ya había aplicado una nuestra.
        if z.datos.get("vigila") == 2 and self.orden is not None and z.eco.seq >= self.orden.seq:
            self.orden = None
            self.c.asegurar("V5 ha tardado demasiado y ha frenado el plugin")
        elif self._del_jugador(z):
            return None
        valores = self.mandos.valores(self.c.decide(z))
        self._enviar(z, valores)
        return valores

    def _lejos(self, z: Lectura, margen: float) -> list[str]:
        """Las palancas que no están donde se pidió."""
        assert self.orden is not None
        return [
            m
            for m, x in self.orden.valores.items()
            if (y := z.mandos.get(m)) is None or abs(y - x) > margen
        ]

    def _del_jugador(self, z: Lectura) -> bool:
        """Una palanca que ya estaba en su sitio y se ha movido: la ha movido el jugador (A1)."""
        o = self.orden
        if o is None:
            return False
        if not o.confirmada:
            o.confirmada = z.eco.seq >= o.seq and not self._lejos(z, LLEGA)
            return False
        movidas = self._lejos(z, MOVIDA)
        if not movidas:
            return False
        tira = o.valores.get(self.mandos.traccion) != self.mandos.sin_tirar
        if not self.mandos.combinada and self.mandos.traccion not in movidas and tira:
            # Ha tocado el freno: la otra palanca no se puede quedar tirando.
            self._ordenar(z, {self.mandos.traccion: self.mandos.sin_tirar})
            self._confirmar()
        self._soltar("has movido tú la palanca: el tren es tuyo")
        return True

    def _enviar(self, z: Lectura, valores: dict[str, float]) -> None:
        o = self.orden
        if o is None or o.valores != valores:
            self._ordenar(z, valores)
        elif o.confirmada:
            if z.simt - o.t >= LATIDO_S:
                self._ordenar(z, valores, confirmada=True)
        elif z.simt - o.t >= CONTESTA_S or z.eco.rechazada >= o.seq:
            if o.veces < INTENTOS_ORDEN:
                self._ordenar(z, valores, veces=o.veces + 1)
                return
            que = z.eco.motivo if z.eco.rechazada >= o.seq else "la palanca no llega a su sitio"
            self.c.asegurar(f"el tren no obedece ({que})")
            if valores == self.mandos.valores(self.mandos.seguro):
                self._soltar(f"¡FRENA TÚ! {self.c.motivo}")

    def _ordenar(
        self, z: Lectura, valores: dict[str, float], veces: int = 1, confirmada: bool = False
    ) -> None:
        assert self.config is not None
        self._seq += 1
        self.orden = _Orden(self._seq, valores, z.simt, veces, confirmada)
        texto = OrdenTexto(z.sesion, self.config.gen, self._seq, z.simt + CADUCA_S, valores)
        # Si el plugin tiene el fichero abierto, Windows no deja: no llega el eco y se repite.
        with contextlib.suppress(OSError):
            self.f.ordenar(texto)

    # ------------------------------------------------------------ acabar

    def _confirmar(self) -> bool:
        def hecha(z: Lectura) -> bool:
            o = self.orden
            return o is not None and z.eco.seq >= o.seq and not self._lejos(z, LLEGA)

        return self._esperar(hecha, DESPEDIDA_S) is not None

    def _soltar(self, motivo: str) -> None:
        """Desde aquí, ni una orden más."""
        self.suelto, self.c.motivo = True, motivo

    def _despedirse(self) -> None:
        """Freno puesto si la palanca era nuestra, y el plugin sin permiso para mover nada."""
        if self.config is None or self.z is None:
            return
        frenado = self.suelto or self.orden is None
        for _ in range(INTENTOS_ORDEN):
            if frenado:
                break
            self._ordenar(self.z, self.mandos.valores(self.mandos.seguro))
            frenado = self._confirmar()
        if not frenado:
            # Con el juego en pausa no contesta. El permiso se queda: al volver, frena el plugin.
            self.decir("¡OJO! No sé si el freno ha entrado. Al volver al juego, míralo.")
            return
        c = self.config
        self.f.configurar(Config(c.sesion, c.gen + 1, c.leer))


# ---------------------------------------------------------------- lo de otras sesiones


def sesiones_de(tren: PaqueteTren, carpeta: Path) -> list[Path]:
    """Las que hizo este programa con ese tren. Si hay que avisar al script y no se hizo, no valen:
    la palanca se movía y el freno no entraba."""
    salida: list[Path] = []
    for f in sorted(carpeta.glob(f"*/{SESION}")):
        try:
            datos: dict[str, Any] = json.loads(f.read_text("utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        suya = datos.get("modo") == MODO and datos.get("tren") == tren.id
        if suya and set(tren.avisar) <= set(datos.get("avisa", ())):
            salida.append(f.parent)
    return salida


Viaje = tuple[Sequence[Punto], float]


def medido_en(carpetas: Sequence[Path], tren: PaqueteTren, largo_m: float | None) -> list[Viaje]:
    """Solo las de la misma formación; sin saber el largo, las de la última."""
    viajes = [v for c in carpetas if (v := puntos_de(lecturas_de(c), tren))[0]]
    if largo_m is None and viajes:
        largo_m = viajes[-1][1]
    return [v for v in viajes if largo_m is not None and abs(v[1] - largo_m) < 1]


def conocido(tren: PaqueteTren, m: Medicion | None) -> dict[float, float]:
    """Lo que frena cada posición según `fisica.json` y, por encima, lo medido."""
    salida: dict[float, float] = {}
    freno = tren.freno
    if tren.fisica is not None and freno is not None:
        muescas: Mapping[str, Sequence[float]] = tren.fisica["curva"]["muescas"]
        for nombre, decels in muescas.items():
            salida[round((float(nombre) - freno["suelto"]) * freno["sentido"], 4)] = min(decels)
    if m is not None:
        salida |= YaMedido.de(m).frena_ms2
    return salida


def lista(pruebas: Sequence[Prueba], mandos: Mandos) -> str:
    def una(p: Prueba) -> str:
        v = "lo que deje el límite" if math.isinf(p.v_ms) else f"{p.v_ms / MS_POR_MPH:.0f} mph"
        return f"  - freno {mandos.suelto + mandos.sentido * p.freno:g} desde {v}"

    return "\n".join(map(una, pruebas)) or "  nada: ya está todo"


def conductor_de(
    tren: PaqueteTren, viajes: Sequence[Viaje], v_max_ms: float, metros: float, todo: bool = False
) -> Conductor:
    """El conductor con las pruebas que faltan."""
    mandos = mandos_de(tren)
    m = medir(viajes) if viajes else None
    pruebas = PLANES[tren.tren["familia"]](mandos)
    if m is not None and not todo:
        pruebas = que_falta(pruebas, YaMedido.de(m), v_max_ms)
    cilindro = tren.campos.get("cilindro_pa", {})
    return Conductor(
        mandos,
        pruebas,
        conocido(tren, m),
        v_max_ms,
        metros,
        (cilindro["mando"], cilindro.get("factor", 1.0) / PA_POR_BAR)
        if "mando" in cilindro
        else None,
    )


def abrir_registro(carpeta: Path, tren: PaqueteTren, sesion: str) -> Registro:
    ahora = datetime.now()
    registro = Registro(carpeta / f"{ahora:%Y%m%dT%H%M%S}_{tren.id}_{MODO}")
    registro.sesion(
        {
            "esquema": "nexus5-sesion/1",
            "modo": MODO,
            "contrato": CONTRATO,
            "sesion": sesion,
            "empezada": ahora.isoformat(timespec="seconds"),
            "tren": tren.id,
            "avisa": list(tren.avisar),
        }
    )
    return registro


# ---------------------------------------------------------------- arrancar


def _que_tren(id_tren: str | None) -> PaqueteTren:
    if id_tren is None:
        loco, fin, nombre = Locomotora(), time.monotonic() + ESPERA_LOCO_S, list[str]()
        while id_tren is None and time.monotonic() < fin:
            nombre = list(loco())
            id_tren = reconocer(nombre)
            if id_tren is None:
                time.sleep(1.0)
        if id_tren is None:
            que = " / ".join(nombre) or "el juego no dice cuál es"
            raise Fallo(f"V5 no conoce este tren ({que}): hace falta su ficha (docs/tren-nuevo.md)")
    return cargar_tren(id_tren)


def _kilometros() -> float:
    decir(
        "\nV5 no ve dónde acaba la vía, y aquí no para en las estaciones.\n"
        "Deja el tren PARADO, con las puertas cerradas y el inversor adelante."
    )
    while True:
        dicho = input(f"¿Cuántos km de vía hay por delante? (Intro = {KM:g}) ").strip()
        try:
            km = float(dicho.replace(",", ".")) if dicho else KM
        except ValueError:
            continue
        if 0 < km < 1000:
            return km


def medir_con(medidor: Medidor, sesiones: Path, previas: Sequence[Path]) -> Path:
    """Las pruebas, los números y dónde han quedado."""
    z = medidor.preparar()
    registro = abrir_registro(sesiones, medidor.tren, z.sesion)
    c = medidor.c
    contar = c.decir

    def apuntar(que: str) -> None:
        t = z.simt if medidor.z is None else medidor.z.simt
        registro.conduccion({"t": round(t, 1), "texto": que})
        contar(que)

    c.decir = apuntar
    try:
        motivo = medidor.correr(registro)
        registro.conduccion({"fin": motivo, "buenas": c.hechas, "de": c.total})
    finally:
        registro.cerrar()
    medidor.decir(f"\nFIN: {motivo}. Pruebas buenas: {c.hechas} de {c.total}.")
    if c.pruebas:
        medidor.decir(f"Faltan (vuelve a abrirlo y sigue):\n{lista(c.pruebas, c.mandos)}")
    viajes = medido_en([*previas, registro.carpeta], medidor.tren, z.datos.get("long"))
    salida = texto(medir(viajes), medidor.tren) if viajes else "No hay nada medido."
    (registro.carpeta / "medidas.md").write_text(salida + "\n", encoding="utf-8", newline="\n")
    medidor.decir(f"\n{salida}")
    return registro.carpeta


def simular(id_tren: str, v_max_ms: float, km: float, sesiones: Path) -> Path:
    """Todo el programa contra un tren simulado, como si de él no se supiera nada."""
    tren = cargar_tren(id_tren)
    conductor = conductor_de(tren, (), v_max_ms, km * 1000)
    conductor.sabido = {}
    juego = JuegoSim(tren)
    if not fisica_de(tren, conductor.mandos)[1]:
        decir("Este tren no está medido: el simulador usa números inventados.")
    conductor.decir = lambda que: decir(f"{juego.t:8.1f}  {que}")
    # El reloj es el del juego: si el plugin no contesta, la espera acaba igual.
    medidor = Medidor(juego, tren, conductor, reloj=lambda: juego.t, dormir=lambda _: None)
    return medir_con(medidor, sesiones, ())


def _en_el_juego(args: argparse.Namespace, v_max_ms: float) -> None:
    sesiones = rutas.datos() / "sesiones"
    tren = _que_tren(args.tren)
    previas = sesiones_de(tren, sesiones)
    viajes = medido_en(previas, tren, None)
    conductor = conductor_de(tren, viajes, v_max_ms, 0.0, args.todo)
    decir(f"Tren: {tren.tren['nombre']}. Por medir:\n{lista(conductor.pruebas, conductor.mandos)}")
    if not conductor.pruebas:
        decir("Para repetirlo todo: --todo")
        return
    conductor.metros = (args.km or _kilometros()) * 1000
    conductor.decir = decir
    parar = Parar(rutas.datos() / FICHERO)
    decir("Cuando pite, contesta en la cabina (AWS u hombre muerto): si no, el tren frena solo.")
    decir(f"Vuelve al juego. Para pararlo: mueve la palanca, Ctrl+C o {parar.fichero}")
    medidor = Medidor(Enlace(rutas.plugins()), tren, conductor, parar=parar, pitar=pitar)
    try:
        decir(f"\nGuardado en {medir_con(medidor, sesiones, previas)}")
    finally:
        pitar()


def main(argv: Sequence[str] | None = None) -> int:
    salida_utf8()
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("--tren", help="carpeta de trenes/; sin ella, lo reconoce")
    p.add_argument("--km", type=float, help="vía libre por delante; sin ella, lo pregunta")
    p.add_argument("--vmax", type=float, help="no pasar de estas mph")
    p.add_argument("--todo", action="store_true", help="repetir también lo ya medido")
    p.add_argument("--ver", metavar="TREN", help="qué le falta por medir, sin juego")
    p.add_argument("--simular", metavar="TREN", help="sin juego, con un tren simulado")
    args = p.parse_args(argv)
    v_max = math.inf if args.vmax is None else args.vmax * MS_POR_MPH
    try:
        if args.ver:
            tren = cargar_tren(args.ver)
            viajes = medido_en(sesiones_de(tren, rutas.datos() / "sesiones"), tren, None)
            c = conductor_de(tren, viajes, v_max, math.inf, args.todo)
            decir(f"{tren.tren['nombre']}. Por medir:\n{lista(c.pruebas, c.mandos)}")
        elif args.simular:
            with tempfile.TemporaryDirectory() as d:
                simular(args.simular, v_max, args.km or 60.0, Path(d))
        else:
            with unico(candado()):
                _en_el_juego(args, v_max)
    except (Fallo, NoSirve, ErrorDeConfig, TextoInvalido, YaHayOtro) as e:
        decir(f"No se puede medir: {e}.")
        return 1
    except (KeyboardInterrupt, EOFError):
        decir("Parado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
