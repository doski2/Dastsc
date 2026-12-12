"""Geometría de la vía y andenes de una ruta de TSC, desde `Networks/` (R-01).

    python -m nexus5.lab.vias <carpeta de la ruta>                 # resumen
    python -m nexus5.lab.vias <carpeta de la ruta> --anden "Erdington Platform 2"
    python -m nexus5.lab.vias <carpeta de la ruta> --guardar       # datos/rutas/<id>/andenes.json
    python -m nexus5.lab.vias <carpeta de la ruta> --captura datos/lab/<captura>.jsonl

Convierte con `serz.exe` (en `V5/datos/serz/<ruta>/Networks/`, nunca dentro de `RailWorks`):

- `Tracks.bin`: los tramos de vía (`Network-cTrackRibbon`) y los marcadores de andén colocados
  sobre ellos (`Network-cTrackMarkerProperty`: `_start` y `_end` a lo largo del tramo). Un andén
  puede ocupar varios tramos: las continuaciones apuntan a la entidad del primero.
- `Track Tiles/*.bin`: la curva de cada tramo, como segmentos (`cCurveStraight`, `cCurveArc` y
  `cCurveEasement`) con punto inicial, dirección y longitud.
- `Tracks.bin` también trae los nodos (`Network-cTrackNode`): qué extremos de tramo se tocan (2
  conexiones = continuación, 3 = desvío, 4 = cruce o escape). Con ellos, `Red` mide la distancia
  **por la vía** desde el tren hasta un andén.

Lo medido en el juego (2026-12-12, Cross City, 5 andenes): la zona de
`ScenarioManager:IsAtDestination` es exactamente el andén de `Tracks.bin` (longitudes iguales al
metro), el marcador de `scenarios.db` está en su centro, y la posición del plugin
(`getNearPosition`) es el centro del primer coche (≈ 12 m por detrás de la punta en la 323).

Este módulo convierte y carga la ruta. La geometría y los andenes están en `nexus5.lab.geometria`,
la red en `nexus5.lab.red` y el tren de una captura en `nexus5.lab.tren_en_via`.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import asdict
from pathlib import Path

from nexus5.lab import rutas
from nexus5.lab.escenario import serz
from nexus5.lab.geometria import Anden, leer_andenes, leer_teselas, situar
from nexus5.lab.red import Red, leer_nodos
from nexus5.lab.tren_en_via import paradas_de_captura


def _convertir(binario: Path, xml: Path) -> Path:
    if xml.is_file():
        return xml
    xml.parent.mkdir(parents=True, exist_ok=True)
    copia = xml.with_suffix(".bin")
    shutil.copyfile(binario, copia)
    subprocess.run(
        [str(serz()), str(copia), f"/xml:{xml}"], capture_output=True, timeout=120, check=False
    )
    if not xml.is_file():
        raise RuntimeError(f"serz no pudo convertir {binario}")
    return xml


def cargar_ruta(carpeta: Path) -> tuple[dict[str, Anden], Red]:
    """Convierte (o reutiliza) `Tracks.bin` y las teselas, y devuelve los andenes situados y la
    red."""
    red = carpeta / "Networks"
    destino = rutas.datos() / "serz" / carpeta.name / "Networks"
    tracks = _convertir(red / "Tracks.bin", destino / "Tracks.xml")
    teselas = [
        _convertir(b, destino / "tiles" / (b.stem + ".xml"))
        for b in sorted((red / "Track Tiles").glob("*.bin"))
    ]
    raiz = ET.parse(tracks).getroot()
    tramos = leer_teselas(teselas)
    andenes = leer_andenes(raiz)
    situar(andenes, tramos)
    return andenes, Red(tramos, leer_nodos(raiz))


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
