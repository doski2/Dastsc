"""Resumen de una captura del laboratorio: lo que hace falta para cerrar R-01, R-02, R-04 y R-06.

python -m nexus5.lab.resumen V5/datos/lab/20261212T201500.jsonl
python -m nexus5.lab.resumen <captura> --json      # para leerlo con otro script
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass, field
from itertools import pairwise
from pathlib import Path
from typing import Any, cast

from nexus5.lab.contrato import Ciclo, CicloInvalido, leer_ciclo
from nexus5.lab.posicion import MEDIO_TILE_M

G = 9.81


@dataclass
class Resumen:
    ciclos: int = 0
    ilegibles: int = 0
    errores_plugin: int = 0
    sesiones: list[str] = field(default_factory=lambda: list[str]())
    # R-02: frecuencia y coste
    ciclos_por_s_juego: float | None = None
    ms_ciclo_mediana: float | None = None
    ms_ciclo_max: float | None = None
    ms_mandos_mediana: float | None = None
    huecos_seq: int = 0
    escrituras: dict[str, int] = field(default_factory=lambda: dict[str, int]())
    rename_ok: dict[str, int] = field(default_factory=lambda: dict[str, int]())
    ordenes_aplicadas: int = 0
    ordenes_rechazadas: dict[str, int] = field(default_factory=lambda: dict[str, int]())
    # R-01: posición y estación
    far_distinto_de_cero: int = 0
    saltos_tile_x: int = 0
    saltos_tile_z: int = 0
    salto_maximo_sin_tile_m: float = 0.0
    estacion_con_dato: int = 0
    # R-06: carteles y señales vistos por ciclo
    carteles_por_ciclo: dict[str, int] = field(default_factory=lambda: dict[str, int]())
    senales_por_ciclo: dict[str, int] = field(default_factory=lambda: dict[str, int]())
    # R-04: signo del gradiente en deriva
    deriva_muestras: int = 0
    deriva_mismo_signo: int = 0
    deriva_signo_contrario: int = 0
    mandos_vistos: list[str] = field(default_factory=lambda: list[str]())


def leer_captura(lineas: Iterable[str]) -> Iterator[tuple[str, dict[str, Any]]]:
    for linea in lineas:
        linea = linea.strip()
        if linea:
            evento = cast(dict[str, Any], json.loads(linea))
            yield str(evento.get("tipo", "")), evento


def _cuenta(contador: Counter[str]) -> dict[str, int]:
    return dict(sorted(contador.items()))


def _contar_prefijo(ciclo: Ciclo, prefijo: str) -> int:
    n = 0
    while f"{prefijo}{n + 1}_d" in ciclo.valores:
        n += 1
    return n


def _en_deriva(ciclo: Ciclo) -> bool:
    """Sin tracción ni freno según los mandos conocidos (aproximado, R-04)."""
    mandos = ciclo.mandos()
    for nombre in ("ThrottleAndBrake", "Regulator", "SimpleThrottle", "VirtualThrottle"):
        if abs(mandos.get(nombre, 0.0)) > 0.01:
            return False
    for nombre in ("TrainBrakeControl", "VirtualBrake", "DynamicBrake"):
        if mandos.get(nombre, 0.0) > 0.01:
            return False
    for nombre in ("TrainBrakeCylinderPressureBAR", "BrakeCylinderPressureBAR"):
        if mandos.get(nombre, 0.0) > 0.1:
            return False
    return True


def resumir(eventos: Iterable[tuple[str, dict[str, Any]]]) -> Resumen:
    r = Resumen()
    ciclos: list[Ciclo] = []
    for tipo, evento in eventos:
        if tipo == "ciclo":
            try:
                ciclos.append(leer_ciclo(str(evento["linea"])))
            except CicloInvalido:
                r.ilegibles += 1
        elif tipo == "ilegible":
            r.ilegibles += 1
        elif tipo == "error_plugin":
            r.errores_plugin += 1
    r.ciclos = len(ciclos)
    if not ciclos:
        return r

    r.sesiones = list(dict.fromkeys(c.sesion for c in ciclos))
    escrituras: Counter[str] = Counter()
    rename: Counter[str] = Counter()
    rechazos: Counter[str] = Counter()
    carteles: Counter[str] = Counter()
    senales: Counter[str] = Counter()
    mandos: set[str] = set()
    ms: list[float] = []
    ms_mandos: list[float] = []
    ordenes: set[float] = set()
    rechazadas: set[tuple[float, str]] = set()

    for c in ciclos:
        escrituras[str(c.valores.get("escritura", "?"))] += 1
        rename[str(c.valores.get("rename_ok", "?"))] += 1
        if (v := c.numero("ms_prev")) is not None:
            ms.append(v)
        if (v := c.numero("ms_mandos")) is not None:
            ms_mandos.append(v)
        if (seq := c.numero("orden_seq")) is not None and seq >= 0:
            ordenes.add(seq)
        if (seq := c.numero("orden_rech_seq")) is not None and seq >= 0:
            rechazadas.add((seq, str(c.valores.get("orden_rechazo", "?"))))
        far = str(c.valores.get("far", ""))
        if far and far != "error" and any(p not in ("0.0000", "nil") for p in far.split("/")):
            r.far_distinto_de_cero += 1
        if (d := c.numero("est_d")) is not None and d >= 0:
            r.estacion_con_dato += 1
        if c.llave:
            carteles[str(_contar_prefijo(c, "l"))] += 1
            senales[str(_contar_prefijo(c, "s"))] += 1
        mandos.update(c.mandos())
    for _, motivo in rechazadas:
        rechazos[motivo] += 1

    # Frecuencia en tiempo de juego y huecos de seq, por sesión.
    for sesion in r.sesiones:
        propios = [c for c in ciclos if c.sesion == sesion]
        for a, b in pairwise(propios):
            if b.seq != a.seq + 1:
                r.huecos_seq += 1
    duracion = ciclos[-1].simt - ciclos[0].simt
    if len(r.sesiones) == 1 and duracion > 0:
        r.ciclos_por_s_juego = round((len(ciclos) - 1) / duracion, 2)

    # R-01: saltos de NX/NZ (cambio de tile) y el mayor salto que no lo es.
    for a, b in pairwise(ciclos):
        for eje in ("nx", "nz"):
            va, vb = a.numero(eje), b.numero(eje)
            if va is None or vb is None or a.sesion != b.sesion:
                continue
            delta = abs(vb - va)
            if delta > MEDIO_TILE_M:
                if eje == "nx":
                    r.saltos_tile_x += 1
                else:
                    r.saltos_tile_z += 1
            else:
                r.salto_maximo_sin_tile_m = max(r.salto_maximo_sin_tile_m, round(delta, 3))

    # R-04: en deriva, ¿la aceleración medida y el gradiente tienen el mismo signo?
    for a, b in pairwise(ciclos):
        dt = b.simt - a.simt
        va, vb, grad = a.numero("v"), b.numero("v"), b.numero("grad")
        if dt <= 0 or va is None or vb is None or grad is None or abs(grad) < 0.3:
            continue
        if not (_en_deriva(a) and _en_deriva(b)) or abs(vb) < 2:
            continue
        acel = (vb - va) / dt
        r.deriva_muestras += 1
        if acel * grad > 0:
            r.deriva_mismo_signo += 1
        elif acel * grad < 0:
            r.deriva_signo_contrario += 1

    r.escrituras = _cuenta(escrituras)
    r.rename_ok = _cuenta(rename)
    r.ordenes_aplicadas = len(ordenes)
    r.ordenes_rechazadas = _cuenta(rechazos)
    r.carteles_por_ciclo = _cuenta(carteles)
    r.senales_por_ciclo = _cuenta(senales)
    r.mandos_vistos = sorted(mandos)
    if ms:
        r.ms_ciclo_mediana = round(statistics.median(ms), 2)
        r.ms_ciclo_max = round(max(ms), 2)
    if ms_mandos:
        r.ms_mandos_mediana = round(statistics.median(ms_mandos), 2)
    return r


def texto(r: Resumen) -> str:
    lineas = [
        f"Ciclos: {r.ciclos} · ilegibles: {r.ilegibles} · errores del plugin: {r.errores_plugin}",
        f"Sesiones: {', '.join(r.sesiones) or '—'}",
        "",
        "R-02 (contrato):",
        f"  ciclos por segundo de juego: {r.ciclos_por_s_juego}",
        f"  ms por ciclo (mediana / máx.): {r.ms_ciclo_mediana} / {r.ms_ciclo_max}"
        f" · ms leyendo mandos: {r.ms_mandos_mediana}",
        f"  huecos de seq: {r.huecos_seq} · escritura: {r.escrituras} · rename_ok: {r.rename_ok}",
        f"  órdenes aplicadas: {r.ordenes_aplicadas} · rechazadas: {r.ordenes_rechazadas}",
        "R-01 (posición):",
        f"  ciclos con getFarPosition ≠ 0: {r.far_distinto_de_cero}",
        f"  cambios de tile X/Z: {r.saltos_tile_x}/{r.saltos_tile_z}"
        f" · mayor salto sin cambio de tile: {r.salto_maximo_sin_tile_m} m",
        f"  ciclos con GetNextStation ≥ 0: {r.estacion_con_dato}",
        "R-06 (cuántos se ven por ciclo):",
        f"  carteles: {r.carteles_por_ciclo} · señales: {r.senales_por_ciclo}",
        "R-04 (gradiente en deriva, |grad| ≥ 0,3):",
        f"  muestras: {r.deriva_muestras} · aceleración con el mismo signo: "
        f"{r.deriva_mismo_signo} · signo contrario: {r.deriva_signo_contrario}",
        f"Mandos vistos: {', '.join(r.mandos_vistos) or '—'}",
    ]
    if r.deriva_muestras >= 20:
        mismo = r.deriva_mismo_signo / r.deriva_muestras
        if mismo > 0.8:
            lineas.append("  → acelera cuando grad > 0: el signo de GetGradient está invertido")
        elif mismo < 0.2:
            lineas.append("  → frena cuando grad > 0: grad > 0 es subida")
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("captura", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    with args.captura.open(encoding="utf-8") as f:
        r = resumir(leer_captura(f))
    print(json.dumps(asdict(r), ensure_ascii=False, indent=2) if args.json else texto(r))


if __name__ == "__main__":
    main()
