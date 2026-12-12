"""¿Frena el tren simulado como el de verdad? Repite las frenadas de una captura (R-07).

    python -m nexus5.lab.simulacion class323 datos/lab/<captura>.jsonl [otra.jsonl …]

De cada frenada coge la velocidad al empezar, la pendiente de la vía y lo que hizo la palanca
ciclo a ciclo; el simulador pone el resto. Compara dónde y a qué velocidad acaba cada uno. Se saltan
las frenadas con emergencia o en las que frenaba el propio tren: V5 no las hace.
"""

from __future__ import annotations

import argparse
import math
import statistics
from bisect import bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from nexus5.config.carga import cargar
from nexus5.config.tren import PaqueteTren
from nexus5.lab.contrato import CicloInvalido, leer_ciclo
from nexus5.lab.resumen import leer_captura
from nexus5.simulador.tren import Fisica, Tren, avanzar, interpolar

TOLERANCIA = 0.01
MINIMO_S = 5.0
MINIMO_MS = 2.0
PARADO_MS = 0.02
HUECO_S = 0.5
MEDIDA_M = 3.0
"""La pendiente sale de la altura a 3 m a cada lado."""


@dataclass(frozen=True, slots=True)
class Muestra:
    t_s: float
    v_ms: float
    altura_m: float
    palanca: float
    interno: float
    traccion: bool
    longitud_m: float


@dataclass(frozen=True, slots=True)
class Via:
    """La altura de la vía por la que pasó el centro del primer coche."""

    d_m: tuple[float, ...]
    altura_m: tuple[float, ...]
    coches: int
    coche_m: float

    def por_coche_pct(self, d_m: float) -> list[float]:
        """La pendiente en el centro de cada coche, con el del primero en `d_m`."""
        centros = (max(d_m - i * self.coche_m, self.d_m[0] + MEDIDA_M) for i in range(self.coches))
        return [
            (self._altura(c + MEDIDA_M) - self._altura(c - MEDIDA_M)) / (2 * MEDIDA_M) * 100
            for c in centros
        ]

    def _altura(self, d_m: float) -> float:
        i = min(max(bisect_right(self.d_m, d_m), 1), len(self.d_m) - 1)
        return interpolar(self.d_m[i - 1 : i + 1], self.altura_m[i - 1 : i + 1], d_m)


@dataclass(frozen=True, slots=True)
class Comparacion:
    t_s: float
    v0_ms: float
    v1_ms: float
    """Velocidad real al acabar."""
    real_m: float
    simulado_m: float
    v1_simulada_ms: float
    segundos: float

    @property
    def error_m(self) -> float:
        return self.simulado_m - self.real_m


def muestras(eventos: Iterable[tuple[str, dict[str, Any]]], p: PaqueteTren) -> list[list[Muestra]]:
    """Series seguidas de ciclos. Se cortan al cambiar de sesión o si falta más de medio segundo."""
    freno = p.freno
    if freno is None:
        return []
    palanca = str(freno["control"])
    seguridad = [str(s["interno_mayor_que_palanca"]) for s in p.tren.get("seguridad", [])]
    interno = seguridad[0] if seguridad else palanca
    traccion = p.tren["mandos"].get("traccion")
    separada = str(traccion["control"]) if traccion and not freno["combinada"] else None
    series: list[list[Muestra]] = []
    sesion = ""
    for tipo, evento in eventos:
        if tipo != "ciclo":
            continue
        try:
            c = leer_ciclo(str(evento["linea"]))
        except CicloInvalido:
            continue
        v, altura, largo, mandos = c.numero("v"), c.numero("ny"), c.numero("long"), c.mandos()
        if not c.llave or v is None or altura is None or largo is None or palanca not in mandos:
            continue
        recorrido = (mandos[palanca] - freno["suelto"]) * freno["sentido"]
        tira = recorrido < -TOLERANCIA if separada is None else mandos.get(separada, 0) > TOLERANCIA
        m = Muestra(
            t_s=c.simt,
            v_ms=abs(v),
            altura_m=altura,
            palanca=mandos[palanca],
            interno=mandos.get(interno, 0.0),
            traccion=tira,
            longitud_m=largo,
        )
        if not series or c.sesion != sesion or not 0 <= m.t_s - series[-1][-1].t_s <= HUECO_S:
            series.append([])
            sesion = c.sesion
        if not series[-1] or m.t_s > series[-1][-1].t_s:
            series[-1].append(m)
    return series


def frenadas(serie: Sequence[Muestra], p: PaqueteTren) -> list[tuple[int, int]]:
    """Índices de cada frenada: desde que la palanca pide freno hasta que se quita, se da tracción o
    el tren se para."""
    freno = p.freno
    assert freno is not None
    sentido, suelto = freno["sentido"], freno["suelto"]
    maximo = (freno["servicio_maximo"] - suelto) * sentido
    salida: list[tuple[int, int]] = []
    desde: int | None = None
    limpia = False
    for i, m in enumerate(serie):
        pide = (m.palanca - suelto) * sentido
        frena = pide > TOLERANCIA and not m.traccion
        if frena and desde is None and i > 0:
            # Lo de antes tiene que ser sin freno: si no, no se sabe cuánto frenaba ya.
            antes = [x for x in serie[:i] if m.t_s - x.t_s <= 4.0] if m.v_ms > MINIMO_MS else []
            desde = i
            limpia = bool(antes) and all((x.palanca - suelto) * sentido < 0.02 for x in antes)
        if desde is None:
            continue
        if pide > maximo + TOLERANCIA or m.interno > pide + 0.05:
            limpia = False
        if not frena or m.v_ms < PARADO_MS or i == len(serie) - 1:
            if limpia and m.t_s - serie[desde].t_s >= MINIMO_S:
                salida.append((desde, i))
            desde = None
    return salida


def comparar(serie: Sequence[Muestra], desde: int, hasta: int, f: Fisica, v: Via) -> Comparacion:
    """La frenada real y la simulada, durante el mismo tiempo."""
    inicio = v.d_m[desde]
    tren = Tren(inicio, serie[desde].v_ms, serie[desde].palanca)
    for a, b in pairwise(serie[desde : hasta + 1]):
        tren = avanzar(f, tren, b.palanca, b.t_s - a.t_s, v.por_coche_pct(tren.x_m))
    return Comparacion(
        t_s=serie[desde].t_s,
        v0_ms=serie[desde].v_ms,
        v1_ms=serie[hasta].v_ms,
        real_m=v.d_m[hasta] - inicio,
        simulado_m=tren.x_m - inicio,
        v1_simulada_ms=tren.v_ms,
        segundos=serie[hasta].t_s - serie[desde].t_s,
    )


def via_de(serie: Sequence[Muestra], coche_m: float) -> Via:
    d = [0.0]
    for a, b in pairwise(serie):
        d.append(d[-1] + (a.v_ms + b.v_ms) / 2 * (b.t_s - a.t_s))
    coches = max(1, round(serie[0].longitud_m / coche_m))
    return Via(tuple(d), tuple(m.altura_m for m in serie), coches, coche_m)


def comparar_captura(captura: Path, id_tren: str) -> list[Comparacion]:
    salida: list[Comparacion] = []
    with captura.open(encoding="utf-8") as lineas:
        paquete = cargar(id_tren).tren
        for serie in muestras(leer_captura(lineas), paquete):
            if len(serie) < 2:
                continue
            sesion = {"longitud_m": serie[0].longitud_m}
            cargado = cargar(id_tren, sesion=sesion)
            fisica = Fisica.de_config(cargado.config)
            via = via_de(serie, fisica.coche_m)
            for desde, hasta in frenadas(serie, paquete):
                salida.append(comparar(serie, desde, hasta, fisica, via))
    return salida


def informe(lista: Sequence[Comparacion]) -> str:
    lineas = ["| t (s) | De → a (m/s) | Dura | Real | Simulado | Error | Velocidad final |"]
    lineas.append("|---|---|---|---|---|---|---|")
    for c in lista:
        lineas.append(
            f"| {c.t_s:.0f} | {c.v0_ms:.1f} → {c.v1_ms:.1f} | {c.segundos:.0f} s "
            f"| {c.real_m:.1f} m | {c.simulado_m:.1f} m | {c.error_m:+.1f} m "
            f"| {c.v1_simulada_ms - c.v1_ms:+.2f} m/s |"
        )
    if lista:
        errores = [abs(c.error_m) for c in lista]
        relativos = [abs(c.error_m) / c.real_m for c in lista]
        cuadratico = math.sqrt(statistics.fmean(e * e for e in errores))
        lineas.append(
            f"\n{len(lista)} frenadas · error mediano {statistics.median(errores):.1f} m "
            f"({statistics.median(relativos):.1%}) · máximo {max(errores):.1f} m "
            f"· cuadrático {cuadratico:.1f} m"
        )
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("tren", help="carpeta de trenes/ (p. ej. class323)")
    p.add_argument("capturas", nargs="+", type=Path)
    args = p.parse_args(argv)
    print(informe([c for f in args.capturas for c in comparar_captura(f, args.tren)]))


if __name__ == "__main__":
    main()
