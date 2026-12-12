"""Geometría de la vía y andenes de una ruta de TSC, desde `Networks/` (R-01).

    python -m nexus5.lab.vias <carpeta de la ruta>                 # resumen
    python -m nexus5.lab.vias <carpeta de la ruta> --anden "Erdington Platform 2"
    python -m nexus5.lab.vias <carpeta de la ruta> --guardar       # datos/rutas/<id>/andenes.json
    python -m nexus5.lab.vias <carpeta de la ruta> --captura datos/lab/<captura>.jsonl

Lo medido en el juego (2026-12-12, Cross City, 5 andenes): la zona de
`ScenarioManager:IsAtDestination` es exactamente el andén de `Tracks.bin` (longitudes iguales al
metro), el marcador de `scenarios.db` está en su centro, y la posición del plugin
(`getNearPosition`) es el centro del primer coche (≈ 12 m por detrás de la punta en la 323).

La lectura está en `nexus5.adaptadores.juego.tracks` y las cuentas en `nexus5.via`.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.tracks import cargar_ruta
from nexus5.lab.tren_en_via import paradas_de_captura
from nexus5.via.geometria import Anden


def _plano(anden: Anden) -> dict[str, object]:
    d = asdict(anden)
    d["longitud"] = round(anden.longitud, 2)
    return d


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("ruta", type=Path, help="carpeta de la ruta (Content/Routes/<id>)")
    p.add_argument("--anden", help="solo los andenes cuyo nombre contenga este texto")
    p.add_argument("--guardar", action="store_true", help="datos/rutas/<id>/andenes.json")
    p.add_argument("--captura", type=Path, help="paradas de una captura respecto a su andén")
    args = p.parse_args(argv)

    andenes, red = cargar_ruta(args.ruta)
    if args.captura:
        for parada in paradas_de_captura(args.captura, andenes, red):
            print(
                f"{parada.anden:32s} {parada.respecto_al_centro:+7.1f} m respecto al centro"
                f" (andén {parada.longitud:.0f} m)"
            )
        return
    if args.guardar:
        salida = rutas.datos() / "rutas" / args.ruta.name / "andenes.json"
        salida.parent.mkdir(parents=True, exist_ok=True)
        planos = {n: _plano(a) for n, a in sorted(andenes.items())}
        salida.write_text(json.dumps(planos, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(andenes)} andenes en {salida}")
    filtro = (args.anden or "").lower()
    for nombre, a in sorted(andenes.items()):
        if filtro and filtro not in nombre.lower():
            continue
        c = a.centro
        sitio = f"centro ({c[0]:.1f}, {c[1]:.1f})" if c else "sin geometría"
        print(f"{nombre:40s} {a.longitud:6.1f} m · {len(a.trozos)} trozo(s) · {sitio}")


if __name__ == "__main__":
    main()
