"""Qué trenes tienen un freno como el del Acela, que puede soltarse al mover la palanca (R-07, J35).

    python -m nexus5.herramientas.frenos Acela       # por nombre (o parte) de la locomotora
    python -m nexus5.herramientas.frenos --todas     # recuento por familia y los avisos

Las muescas de `TrainBrakeControl` repiten los mismos nombres en todos los trenes (26 en los 861
vehículos: «Release», «Suppression», «NeutralHandleOff»…). INFERENCE: el simulador los usa para
decidir qué hace la tubería de aire. La familia sale de esos nombres:

- `proporcional`: la posición dice cuánto frena («GraduatedSelfLap…», «Direct»), sin «Suppression»;
- `suppression`: tiene esa muesca. En el Acela, pasar de ella a «FullService» suelta el freno;
- `por_tiempo`: aplica mientras se mantiene («Apply» con «Hold…» o «Running»);
- `otra`: con nombres, pero ninguna de las anteriores;
- `sin_nombres`: el mando no tiene muescas con nombre.

Solo están medidos el Acela (`suppression`) y la 323 (`proporcional`, que afloja bien). La familia
dice qué hay que medir, no cómo frena.
"""

from __future__ import annotations

import argparse
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from nexus5.herramientas.blueprint import mandos
from nexus5.herramientas.fichas_app import FICHAS, blueprint_xml, leer_ficha
from nexus5.herramientas.funciones import tiene_cabina

MANDO = "TrainBrakeControl"
PROPORCIONAL = "proporcional"
SUPPRESSION = "suppression"
POR_TIEMPO = "por_tiempo"
OTRA = "otra"
SIN_NOMBRES = "sin_nombres"

Muescas = list[tuple[str, float]]


@dataclass(frozen=True)
class Freno:
    familia: str
    muescas: tuple[tuple[str, float], ...]
    avisos: tuple[str, ...]


def clasificar(muescas: Iterable[tuple[str, float]]) -> Freno:
    """La familia del freno según los nombres de sus muescas, ordenadas por valor."""
    orden = sorted({(n.strip(), v) for n, v in muescas if n.strip()}, key=lambda m: m[1])
    nombres = [n.lower() for n, _ in orden]
    avisos: list[str] = []
    for n, v in orden:
        if n.lower().endswith("handleoff"):
            avisos.append(f"«{n}» ({v:g}) no es freno: en el Acela ni frena ni recarga")
    if "suppression" in nombres:
        i = nombres.index("suppression")
        for n, v in orden[i + 1 :]:
            if n.lower() in ("fullservice", "continuousservice", "service"):
                avisos.append(
                    f"«{n}» ({v:g}) va después de «Suppression» ({orden[i][1]:g}): "
                    "puede soltar el freno"
                )
        familia = SUPPRESSION
    elif any(n == "direct" or n.startswith("graduatedselflap") for n in nombres):
        familia = PROPORCIONAL
    elif "apply" in nombres:
        familia = POR_TIEMPO
    else:
        familia = OTRA if nombres else SIN_NOMBRES
    return Freno(familia, tuple(orden), tuple(avisos))


def texto(nombre: str, f: Freno) -> str:
    muescas = " · ".join(f"{n} {v:g}" for n, v in f.muescas) or "sin muescas con nombre"
    return "\n".join([f"{nombre}: {f.familia}", f"   {muescas}", *(f"   ! {a}" for a in f.avisos)])


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("nombre", nargs="?", help="nombre (o parte) de la locomotora")
    p.add_argument("--todas", action="store_true")
    args = p.parse_args(argv)
    if not args.todas and not args.nombre:
        p.error("falta el nombre o --todas")
    familias: Counter[str] = Counter()
    con_aviso: list[str] = []
    for fichero in sorted(FICHAS.rglob("*.txt")):
        ficha = leer_ficha(fichero)
        if not args.todas and args.nombre.lower() not in ficha.nombre.lower():
            continue
        xml = blueprint_xml(ficha)
        if not tiene_cabina(ET.parse(xml).getroot()):
            continue
        f = clasificar(m for mando in mandos(xml) if mando.nombre == MANDO for m in mando.muescas)
        familias[f.familia] += 1
        if f.avisos or not args.todas:
            con_aviso.append(texto(ficha.nombre, f))
    print("\n".join(con_aviso))
    if args.todas:
        print(f"\n{familias.total()} vehículos con cabina · {len(con_aviso)} con aviso")
        for familia, n in familias.most_common():
            print(f"{n:5}  {familia}")


if __name__ == "__main__":
    main()
