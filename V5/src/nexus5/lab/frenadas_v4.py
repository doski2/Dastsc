"""Resumen de las frenadas reales que guardó V4 (`backend/data/brake_events.json`; R-05, R-07).

    python -m nexus5.lab.frenadas_v4                       # tabla por tren, muesca y banda
    python -m nexus5.lab.frenadas_v4 --json > frenadas.json

Solo lee. Descarta las frenadas de prueba (loco vacío, `DETECTING...`, `test*`, perfil
`unknown`) y agrupa por tren, muesca, banda de velocidad inicial (< 15, 15–30, ≥ 30 m/s) y masa.
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, cast

from nexus5.adaptadores.juego import rutas

FICHERO_V4 = rutas.V5.parent / "backend" / "data" / "brake_events.json"


def es_prueba(evento: Mapping[str, Any]) -> bool:
    loco = str(evento.get("loco") or "")
    return (
        loco in ("", "DETECTING...") or "test" in loco.lower() or evento.get("profile") == "unknown"
    )


def banda(velocidad_ms: float) -> str:
    if velocidad_ms < 15:
        return "baja"
    if velocidad_ms < 30:
        return "media"
    return "alta"


@dataclass(frozen=True)
class Grupo:
    tren: str
    muesca: str
    banda: str
    masa_t: float
    n: int
    decel_media: float
    decel_min: float
    decel_max: float
    pico_medio: float
    duracion_media_s: float


def agrupar(eventos: Iterable[Mapping[str, Any]]) -> list[Grupo]:
    grupos: dict[tuple[str, str, str, float], list[Mapping[str, Any]]] = defaultdict(list)
    for e in eventos:
        if es_prueba(e):
            continue
        clave = (
            str(e.get("profile")),
            str(e.get("notch")),
            banda(float(e.get("start_speed_ms", 0))),
            float(e.get("train_mass") or 0),
        )
        grupos[clave].append(e)
    salida: list[Grupo] = []
    for (tren, muesca, b, masa), lista in sorted(grupos.items()):
        medias = [float(e["avg_decel_ms2"]) for e in lista]
        salida.append(
            Grupo(
                tren=tren,
                muesca=muesca,
                banda=b,
                masa_t=masa,
                n=len(lista),
                decel_media=round(statistics.mean(medias), 3),
                decel_min=round(min(medias), 3),
                decel_max=round(max(medias), 3),
                pico_medio=round(statistics.mean(float(e["max_decel_ms2"]) for e in lista), 3),
                duracion_media_s=round(statistics.mean(float(e["duration_s"]) for e in lista), 1),
            )
        )
    return salida


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--fichero", type=Path, default=FICHERO_V4)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    eventos = cast(list[dict[str, Any]], json.loads(args.fichero.read_text(encoding="utf-8")))
    grupos = agrupar(eventos)
    if args.json:
        print(json.dumps([asdict(g) for g in grupos], ensure_ascii=False, indent=2))
        return
    validas = sum(g.n for g in grupos)
    print(f"{len(eventos)} frenadas · {validas} válidas · {len(eventos) - validas} de prueba")
    cabecera = f"{'tren':24s} {'muesca':6s} {'banda':5s} {'masa':>5s} {'n':>3s}"
    print(cabecera + "  media  [mín–máx]  pico  dur")
    for g in grupos:
        print(
            f"{g.tren:24s} {g.muesca:6s} {g.banda:5s} {g.masa_t:5.0f} {g.n:3d}  "
            f"{g.decel_media:.2f}  [{g.decel_min:.2f}–{g.decel_max:.2f}]  {g.pico_medio:.2f}  "
            f"{g.duracion_media_s:.0f}"
        )


if __name__ == "__main__":
    main()
