"""Pasa una captura real por el núcleo: qué habría hecho V5 (arquitectura.md § 10).

    python -m nexus5.lab.repeticion class323 datos/lab/<captura>.jsonl [otra.jsonl …]
    python -m nexus5.lab.repeticion class323 <captura> --escenario <carpeta del escenario>

No dice si V5 conduce bien, porque el tren hizo lo que mandó el jugador: dice cuándo habría empezado
a frenar, por qué, y si falla con datos de verdad. Las paradas salen del escenario que se jugó; sin
él no se sabe cuál tocaba.
El eco de las órdenes no se imita; por eso cada intervención se mira por separado.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from nexus5.config.carga import Cargado, cargar
from nexus5.lab.contrato import Ciclo, CicloInvalido, leer_ciclo
from nexus5.lab.itinerario import cargar as cargar_escenario
from nexus5.lab.resumen import leer_captura
from nexus5.montaje import montar, situador_via
from nexus5.nucleo.cesion import MemoriaCesion
from nexus5.nucleo.envio import MemoriaEnvio
from nexus5.nucleo.lectura import CartelLeido, Lectura, SenalLeida
from nexus5.nucleo.medidas import Medidas
from nexus5.nucleo.mundo import Situacion
from nexus5.nucleo.paso import Memoria, Piezas, Situador, paso
from nexus5.nucleo.tipos import Modo

COMUNES = ("v", "acel", "nx", "ny", "nz", "grad", "masa", "long", "hora", "lim_via", "lim_senal")


class SinSituar:
    """La captura no dice qué parada tocaba ni la pendiente de cada coche."""

    def al_empezar(self) -> None:
        return None

    def situar(self, medidas: Medidas, lectura: Lectura, memoria: Any) -> tuple[Situacion, None]:
        return Situacion(), None


def a_lectura(c: Ciclo) -> Lectura:
    """Un ciclo de `lab-1` como si lo hubiera escrito el plugin de V5."""

    def entero(clave: str) -> int | None:
        x = c.numero(clave)
        return None if x is None else int(x)

    carteles: list[CartelLeido] = []
    while (d := c.numero(f"l{len(carteles) + 1}_d")) is not None:
        i = len(carteles) + 1
        carteles.append(CartelLeido(entero(f"l{i}_t") or 0, c.numero(f"l{i}_v"), d))
    senales: list[SenalLeida] = []
    while (d := c.numero(f"s{len(senales) + 1}_d")) is not None:
        i = len(senales) + 1
        s = SenalLeida(entero(f"s{i}_r") or 0, entero(f"s{i}_e"), entero(f"s{i}_p"), d)
        senales.append(s)
    return Lectura(
        sesion=c.sesion,
        gen=1,
        seq=c.seq,
        simt=c.simt,
        datos={k: c.numero(k) for k in COMUNES},
        mandos=c.mandos(),
        carteles=tuple(carteles),
        senales=tuple(senales),
    )


@dataclass(frozen=True, slots=True)
class Intervencion:
    """Una vez que V5 habría tomado la palanca."""

    t_s: float
    v_ms: float
    modo: Modo
    motivo: str
    posicion: float


@dataclass(frozen=True, slots=True)
class Repeticion:
    ciclos: int
    modos: Counter[str]
    intervenciones: tuple[Intervencion, ...]
    avisos: Counter[str]


def repetir(lecturas: Iterable[Lectura], piezas: Piezas) -> Repeticion:
    """Cada ciclo se decide con lo que había de verdad, como si V5 no hubiera tocado nada."""
    memoria, sesion = Memoria.al_empezar(piezas), ""
    modos: Counter[str] = Counter()
    avisos: Counter[str] = Counter()
    salida: list[Intervencion] = []
    frenaba = False
    for lectura in lecturas:
        if lectura.sesion != sesion:
            memoria, sesion, frenaba = Memoria.al_empezar(piezas), lectura.sesion, False
        memoria, _, traza = paso(memoria, lectura, piezas)
        d, v = traza.decision, traza.mundo.v_ms
        modos[d.modo.value] += 1
        avisos.update(traza.avisos)
        if traza.posicion is not None and not frenaba and v is not None:
            salida.append(Intervencion(traza.t_s, v, d.modo, d.motivo, traza.posicion))
        frenaba = traza.posicion is not None
        # La palanca la llevó el jugador: la orden no llega a existir.
        memoria = replace(memoria, envio=MemoriaEnvio(), cesion=MemoriaCesion())
    return Repeticion(sum(modos.values()), modos, tuple(salida), avisos)


def lecturas(captura: Path) -> Iterator[Lectura]:
    with captura.open(encoding="utf-8") as f:
        for tipo, evento in leer_captura(f):
            if tipo != "ciclo":
                continue
            try:
                c = leer_ciclo(str(evento["linea"]))
            except CicloInvalido:
                continue
            if c.llave:
                yield a_lectura(c)


def informe(nombre: str, r: Repeticion) -> str:
    modos = " · ".join(f"{k} {n}" for k, n in r.modos.most_common())
    lineas = [f"## {nombre}", f"{r.ciclos} ciclos · {modos}"]
    for i in r.intervenciones:
        lineas.append(
            f"- t={i.t_s:.0f} s a {i.v_ms:.1f} m/s: {i.modo.value} en {i.posicion:g}, {i.motivo}"
        )
    lineas += [f"- aviso ×{n}: {a}" for a, n in r.avisos.most_common(8)]
    return "\n".join(lineas)


def main(argv: Sequence[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("tren", help="carpeta de trenes/ (p. ej. class323)")
    p.add_argument("capturas", nargs="+", type=Path)
    p.add_argument("--escenario", type=Path, help="el que se jugaba: pone los andenes")
    args = p.parse_args(argv)
    cargado: Cargado = cargar(args.tren, sesion={"longitud_m": 144.2})
    situador: Situador = SinSituar()
    if args.escenario is not None:
        etapas, red = cargar_escenario(args.escenario)
        situador = situador_via(cargado, red, etapas)
    piezas = montar(cargado, situador)
    for f in args.capturas:
        print(informe(f.name, repetir(lecturas(f), piezas)))


if __name__ == "__main__":
    main()
