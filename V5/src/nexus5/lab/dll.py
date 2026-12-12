"""Imprime y guarda el catálogo de la cabina (R-03).

    python -m nexus5.lab.dll                    # imprime y guarda en V5/datos/catalogos/
    python -m nexus5.lab.dll --posicion         # además lat/lon y demás índices virtuales

La conexión con `RailDriver64.dll` está en `nexus5.adaptadores.juego.dll`.
"""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import asdict
from datetime import datetime

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.dll import RailDriver


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--posicion", action="store_true", help="índices virtuales 400–408")
    parser.add_argument(
        "--repetir", type=float, default=0, help="segundos entre lecturas (0 = una)"
    )
    args = parser.parse_args(argv)
    rd = RailDriver()
    destino = rutas.datos() / "catalogos"
    destino.mkdir(parents=True, exist_ok=True)
    while True:
        cat = rd.catalogo(posicion=args.posicion)
        if not cat.mandos:
            print("Sin mandos: ¿el juego está en cabina?")
        nombre = "_".join(cat.loco[-1:]).replace(" ", "_").replace("/", "-") or "sin_loco"
        ruta = destino / f"{datetime.now():%Y%m%dT%H%M%S}_{nombre}.json"
        ruta.write_text(json.dumps(asdict(cat), ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Loco: {' / '.join(cat.loco)} · {len(cat.mandos)} mandos · {ruta.name}")
        for m in cat.mandos:
            print(f"  {m.indice:3d} {m.nombre:40s} {m.valor:9.3f}  [{m.minimo:g} … {m.maximo:g}]")
        for k, v in cat.virtuales.items():
            print(f"  {k:12s} {v:.6f}")
        if args.repetir <= 0:
            break
        time.sleep(args.repetir)


if __name__ == "__main__":
    main()
