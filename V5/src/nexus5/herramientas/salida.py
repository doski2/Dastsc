"""Cuántas sesiones del juego cumplen la A.3: las 10 que cierran la Fase 4 (paso 7).

    python -m nexus5.herramientas.salida class323      # todas las grabadas de ese tren

Solo cuentan las sesiones en las que V5 mandaba y hubo alguna parada con punto (0004). De cada una
se mira lo que pasó, repitiéndola por el núcleo sin mandar:

- las paradas a ±2 m de su punto, el 95 % o más;
- nunca más de 1 mph por encima del límite;
- la deceleración, 1,0 m/s² como mucho (yendo muy tarde, la 0008 acepta más: se dice y cuenta);
- que la palanca respondió siempre a V5.

Las paradas que acabó el jugador con la palanca tomada se apuntan, pero no cuentan: no miden a V5.
No se mira si alguien pulsó la emergencia.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from nexus5.adaptadores.ficheros.sesion import SESION, leer_tecnico
from nexus5.adaptadores.juego import rutas
from nexus5.herramientas.informe import MPH, PRECISION_M, preparar, salida_utf8, usar_freno
from nexus5.herramientas.repaso import HUECO_S, Frenada, Punto, Viajado, repasar
from nexus5.nucleo.tipos import Modo

OBJETIVO = 10
PARADAS_BIEN = 0.95
DECEL_MAX_MS2, DECEL_MUY_TARDE_MS2 = 1.0, 1.15
"""La de siempre (A.3) y la de B3, 1,03–1,13 en la 323 (0008)."""
PROCESOS = 4


@dataclass(frozen=True, slots=True)
class Nota:
    sesion: str
    servicio: str
    km: float
    errores_m: tuple[float, ...]
    """Cada parada con punto: + se quedó corto, − se pasó."""
    exceso_ms: float
    decel_ms2: float
    perdidas: int
    del_jugador: int = 0
    """Paradas que acabó él: no cuentan."""

    @property
    def bien(self) -> int:
        return sum(abs(e) <= PRECISION_M for e in self.errores_m)

    def fallos(self) -> list[str]:
        salida: list[str] = []
        if self.bien < PARADAS_BIEN * len(self.errores_m):
            salida.append(f"paradas {self.bien} de {len(self.errores_m)}")
        if self.exceso_ms > MPH:
            salida.append(f"{self.exceso_ms / MPH:.1f} mph de más")
        if self.decel_ms2 > DECEL_MUY_TARDE_MS2:
            salida.append(f"frenó a {self.decel_ms2:.2f} m/s²")
        if self.perdidas:
            salida.append(f"la palanca no respondió {self.perdidas} veces")
        return salida


def decel_max(puntos: Sequence[Punto]) -> float:
    """La mayor de la sesión, partida donde hay un hueco (una pausa)."""
    maxima, desde = 0.0, 0
    for i, (a, b) in enumerate(pairwise(puntos), 1):
        if not 0 <= b.t_s - a.t_s <= HUECO_S:
            maxima = max(maxima, Frenada(tuple(puntos[desde:i])).decel_max_ms2)
            desde = i
    resto = tuple(puntos[desde:])
    return max(maxima, Frenada(resto).decel_max_ms2) if resto else maxima


def del_jugador(apuntes: Iterable[Mapping[str, Any]]) -> frozenset[str]:
    """Los andenes a los que llegó el tren con la palanca en manos del jugador."""
    ultimo: dict[str, bool] = {}
    for x in apuntes:
        v5: Mapping[str, Any] | None = x.get("v5")
        if v5 is None or (parada := v5.get("parada")) is None or not v5.get("v_mph"):
            continue
        suya = v5.get("modo") == Modo.CEDER.value
        suya = suya and str(v5.get("motivo", "")).startswith("lleva la palanca")
        ultimo[str(parada)] = suya or not x.get("manda")
    return frozenset(p for p, suya in ultimo.items() if suya)


def puntuar(
    sesion: str, servicio: str, r: Viajado, perdidas: int, jugador: frozenset[str] = frozenset()
) -> Nota | None:
    """`None` si V5 no hizo ninguna parada con punto."""
    con_punto = [
        (p.nombre, p.fin_m - r.puntos[p.i].x_m - p.punto_m)
        for p in r.paradas
        if p.punto_m is not None
    ]
    errores = tuple(e for n, e in con_punto if n not in jugador)
    if not errores:
        return None
    suyas = len(con_punto) - len(errores)
    exceso = max((p.v_ms - p.limite_ms for p in r.puntos if p.limite_ms is not None), default=0.0)
    km = r.puntos[-1].x_m / 1000
    return Nota(sesion, servicio, km, errores, exceso, decel_max(r.puntos), perdidas, suyas)


def nota_de(carpeta: Path) -> Nota | None:
    datos: dict[str, Any] = json.loads((carpeta / SESION).read_text("utf-8"))
    if datos.get("modo") != "mandar":
        return None
    try:
        lecturas, piezas, fisica = preparar(carpeta, datos)
    except ValueError:  # ni tren, ni escenario, ni ciclos que sirvan
        return None
    perdidas = usar_freno(leer_tecnico(carpeta), fisica.suelto).perdidas
    jugador = del_jugador(leer_tecnico(carpeta))
    viajado = repasar(lecturas, piezas)
    return puntuar(carpeta.name, str(datos["servicio"]), viajado, perdidas, jugador)


def texto(notas: Iterable[Nota]) -> str:
    notas = list(notas)
    buenas = sum(not n.fallos() for n in notas)
    paradas, bien = sum(len(n.errores_m) for n in notas), sum(n.bien for n in notas)
    lineas = [
        f"Sesiones que cumplen la A.3: {buenas} de {len(notas)} (hacen falta {OBJETIVO}).",
        f"Paradas a ±{PRECISION_M:g} m de su punto: {bien} de {paradas}.",
        "",
        "| Sesión | Servicio | km | Paradas | La peor | Sobre el límite | Decel. máx. | |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for n in notas:
        peor = max(n.errores_m, key=abs)
        veredicto = "; ".join(n.fallos()) or "cumple"
        if not n.fallos() and n.decel_ms2 > DECEL_MAX_MS2:
            veredicto += " (más de 1,0 m/s²: solo vale yendo muy tarde)"
        if n.del_jugador:
            veredicto += f" · {n.del_jugador} del jugador, sin contar"
        lineas.append(
            f"| {n.sesion} | {n.servicio} | {n.km:.1f} | {n.bien} de {len(n.errores_m)} "
            f"| {peor:+.1f} m | {max(n.exceso_ms, 0) / MPH:.1f} mph | {n.decel_ms2:.2f} m/s² "
            f"| {veredicto} |"
        )
    return "\n".join(lineas)


def main(argv: Sequence[str] | None = None) -> int:
    salida_utf8()
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("tren", help="id del tren, como class323")
    args = p.parse_args(argv)
    carpetas = [
        f.parent
        for f in sorted((rutas.datos() / "sesiones").glob(f"*/{SESION}"))
        if json.loads(f.read_text("utf-8")).get("tren") == args.tren
    ]
    with ProcessPoolExecutor(PROCESOS) as procesos:
        print(texto(n for n in procesos.map(nota_de, carpetas) if n is not None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
