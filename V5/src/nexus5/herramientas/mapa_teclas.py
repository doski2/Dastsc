"""Mapas de teclas de TSC (`InputMappers/*.bin`): qué mando mueve cada tecla (R-03).

    python -m nexus5.herramientas.mapa_teclas   # todos los mapas y los mandos de cada función

Cada motor nombra en su blueprint el mapa de teclas que usa en cada dificultad (`StopgoRemapper`,
`IntermediateRemapper`, `ExpertRemapper`). El mapa (`cInputMapperBlueprint`) dice qué mando sube o
baja con cada tecla, y las teclas de conducción son las mismas en todos: `A`/`D` tracción, `'`/`;`
freno de tren, `.`/`,` freno dinámico, `]`/`[` freno de la locomotora, `W`/`S` inversor. Así se sabe
qué hace cada mando, y hacia dónde, sin mirar su nombre.
"""

from __future__ import annotations

import argparse
import hashlib
import xml.etree.ElementTree as ET
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.serz import convertir

POR_DEFECTO = "Default_Expert"
"""El mapa de `Kuju/RailSimulatorCore`. INFERENCE: es el que se usa si el motor no nombra otro."""

TRACCION = "traccion"
FRENO_TREN = "freno_tren"
FRENO_DINAMICO = "freno_dinamico"
FRENO_LOCO = "freno_loco"
INVERSOR = "inversor"
EMERGENCIA = "emergencia"

_SUBE, _BAJA, _CAMBIA = "IncreaseControlStart", "DecreaseControlStart", "ToggleControl"
_TECLAS = {
    "Key_A": (TRACCION, 1),
    "Key_D": (TRACCION, -1),
    "Key_Apostophe": (FRENO_TREN, 1),  # el juego lo escribe así
    "Key_SemiColon": (FRENO_TREN, -1),
    "Key_Period": (FRENO_DINAMICO, 1),
    "Key_Comma": (FRENO_DINAMICO, -1),
    "Key_Right_Bracket": (FRENO_LOCO, 1),
    "Key_Left_Bracket": (FRENO_LOCO, -1),
    "Key_W": (INVERSOR, 1),
    "Key_S": (INVERSOR, -1),
    "Key_Backspace": (EMERGENCIA, 1),
}
"""Tecla → (función, +1 si la tecla pide más de esa función)."""


@dataclass(frozen=True)
class Asignacion:
    funcion: str
    mando: str
    sentido: int
    """+1: subir el valor del mando pide más tracción (o más freno); −1: al revés."""


@dataclass(frozen=True)
class Mapa:
    nombre: str
    """`RemapperName`: el nombre por el que lo cita el motor (no siempre el del fichero)."""
    origen: str
    """Ruta del `.bin` desde `Assets`."""
    asignaciones: tuple[Asignacion, ...]


def leer_mapa(xml: Path, origen: str) -> Mapa | None:
    """El mapa, o `None` si el XML no es un mapa de teclas."""
    raiz = ET.parse(xml).getroot()
    nombre = raiz.findtext(".//cInputMapperBlueprint/RemapperName")
    if nombre is None:
        return None
    asignaciones: list[Asignacion] = []
    for entrada in raiz.iter("iInputMapper-cInputMapEntry"):
        tecla = _TECLAS.get(entrada.findtext("Button") or "")
        accion = entrada.findtext("Name")
        mando = entrada.findtext("Parameter") or ""
        if (
            tecla is None
            or not mando
            or not (accion in (_SUBE, _BAJA) or (accion == _CAMBIA and tecla[0] == EMERGENCIA))
            or entrada.findtext("Device") != "Keyboard"
            or entrada.findtext("ButtonState") != "ButtonDown"
            or entrada.findtext("ShiftButton") != "NoShift"
        ):
            continue
        funcion, pide = tecla
        asignacion = Asignacion(funcion, mando, -pide if accion == _BAJA else pide)
        if asignacion not in asignaciones:
            asignaciones.append(asignacion)
    return Mapa(nombre, origen, tuple(asignaciones))


def _es_mapa(fichero: Path) -> bool:
    return "input" in fichero.parent.name.lower() or "mapper" in fichero.name.lower()


def todos() -> list[Mapa]:
    """Los mapas sueltos de `Assets` (se convierten una vez en `V5/datos/serz/mapas/`)."""
    assets = rutas.railworks() / "Assets"
    mapas: list[Mapa] = []
    for binario in sorted(assets.rglob("*.bin")):
        if not _es_mapa(binario):
            continue
        origen = str(binario.relative_to(assets))
        # Carpeta corta: las rutas completas pasan del límite de Windows con serz.
        destino = rutas.datos() / "serz" / "mapas" / hashlib.sha1(origen.encode()).hexdigest()[:10]
        xml = destino / f"{binario.stem}.xml"
        if not xml.is_file():
            xml = convertir(binario, destino)
        mapa = leer_mapa(xml, origen)
        if mapa is not None:
            mapas.append(mapa)
    return mapas


def _producto(ruta: str) -> tuple[str, ...]:
    partes = [p.lower() for p in ruta.replace("\\", "/").split("/")]
    if partes and partes[0] == "assets":
        partes = partes[1:]
    return tuple(partes[:2])


def elegir(
    mapas: list[Mapa], nombre: str, blueprint: str, mandos: Collection[str]
) -> tuple[Mapa | None, list[str]]:
    """El mapa que cita un motor y los avisos. Hay nombres repetidos en varios productos: se
    prefiere el del producto del motor y, si no, el que más mandos del motor (`mandos`) conoce.
    Cómo lo decide el juego: UNKNOWN."""
    avisos: list[str] = []
    buscado = nombre or POR_DEFECTO
    candidatos = [m for m in mapas if m.nombre.lower() == buscado.lower()]
    if not candidatos and nombre:
        avisos.append(f"no existe el mapa «{nombre}»: se usa {POR_DEFECTO}")
        candidatos = [m for m in mapas if m.nombre.lower() == POR_DEFECTO.lower()]
    if not candidatos:
        return None, [*avisos, "sin mapa de teclas"]
    propios = [m for m in candidatos if _producto(m.origen) == _producto(blueprint)]
    vistos = propios or candidatos

    def utiles(mapa: Mapa) -> frozenset[Asignacion]:
        return frozenset(a for a in mapa.asignaciones if a.mando in mandos)

    elegido = max(vistos, key=lambda m: len(utiles(m)))
    if len({utiles(m) for m in vistos}) > 1:
        avisos.append(f"hay varios mapas «{elegido.nombre}» distintos: se usa {elegido.origen}")
    return elegido, avisos


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0]).parse_args(argv)
    for mapa in todos():
        print(f"== {mapa.nombre}  ({mapa.origen})")
        for a in mapa.asignaciones:
            print(f"  {a.funcion}: {a.mando}" + ("" if a.sentido > 0 else "  (al revés)"))


if __name__ == "__main__":
    main()
