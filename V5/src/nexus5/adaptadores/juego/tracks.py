"""Lee las vías de una ruta: `Tracks.bin` y `Track Tiles`, ya convertidos a XML (R-01, ADR 0004).

- `Tracks.bin`: los tramos (`Network-cTrackRibbon`), los marcadores de andén colocados sobre ellos
  (`Network-cTrackMarkerProperty`: `_start` y `_end` a lo largo del tramo) y los nodos
  (`Network-cTrackNode`): qué extremos se tocan (2 conexiones = continuación, 3 = desvío, 4 = cruce
  o escape). Un andén puede ocupar varios tramos: las continuaciones apuntan a la entidad del
  primero.
- `Track Tiles/*.bin`: la curva de cada tramo, como segmentos (`cCurveStraight`, `cCurveArc` y
  `cCurveEasement`) con punto inicial, dirección y longitud.

`cargar_ruta` lo junta todo. Las conversiones quedan en `V5/datos/serz/<ruta>/Networks/`, nunca
dentro de `RailWorks`.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.serz import convertir_una_vez
from nexus5.via.geometria import TRAMO_NULO, Anden, Punto2, Segmento, Tramo, TrozoDeAnden, situar
from nexus5.via.red import Conexion, Red

DELTA = "{http://www.kuju.com/TnT/2003/Delta}"


def _far(nodo: ET.Element) -> Punto2:
    def eje(e: str) -> float:
        tile = float(
            nodo.findtext(f"{e}/cFarCoordinate/RouteCoordinate/cRouteCoordinate/Distance") or 0
        )
        local = float(
            nodo.findtext(f"{e}/cFarCoordinate/TileCoordinate/cTileCoordinate/Distance") or 0
        )
        return tile * 1024 + local

    return eje("X"), eje("Z")


def _segmento(s: ET.Element) -> Segmento:
    inicio = s.find("StartPos/cFarVector2")
    tx, tz = (float(v) for v in (s.findtext("StartTangent") or "1 0").split()[:2])
    giro = cambio = 0.0
    signo = float(s.findtext("CurveSign") or 1)
    if s.tag == "cCurveArc":
        giro = -float(s.findtext("Curvature") or 0) * signo
    elif s.tag == "cCurveEasement":
        # La curvatura vale Sharpness por la distancia al punto recto: L0 al empezar, y crece o
        # mengua según TraversalSign, que también invierte el lado.
        cambio = -float(s.findtext("Sharpness") or 0) * signo
        marcha = float(s.findtext("TraversalSign") or 1)
        giro = cambio * marcha * float(s.findtext("L0") or 0)
    return Segmento(
        s.tag,
        float(s.findtext("Length") or 0),
        _far(inicio) if inicio is not None else (0.0, 0.0),
        (tx, tz),
        giro,
        cambio,
    )


def leer_teselas(xmls: list[Path]) -> dict[str, Tramo]:
    """Curvas de las `Track Tiles` convertidas, por `RibbonID`."""
    tramos: dict[str, Tramo] = {}
    for xml in xmls:
        for cc in (
            ET.parse(xml)
            .getroot()
            .iter("Network-cNetworkRibbonUnstreamed-cCurveContainerUnstreamed")
        ):
            rid = cc.findtext(".//RibbonID/cGUID/DevString") or ""
            curva = cc.find("Curve")
            if not rid or rid == TRAMO_NULO or curva is None or len(curva) == 0:
                continue
            tramos.setdefault(rid, Tramo()).segmentos.extend(_segmento(s) for s in curva)
    return tramos


def raiz_de(xml: Path | ET.Element) -> ET.Element:
    return ET.parse(xml).getroot() if isinstance(xml, Path) else xml


def leer_andenes(tracks_xml: Path | ET.Element) -> dict[str, Anden]:
    """Marcadores de andén de `Tracks.bin` (XML), con sus trozos sobre cada tramo."""
    nombres: dict[str, str] = {}
    tipos: dict[str, str] = {}
    trozos: dict[str, list[TrozoDeAnden]] = defaultdict(list)
    for rib in raiz_de(tracks_xml).iter("Network-cTrackRibbon"):
        rid = rib.findtext("RibbonID/cGUID/DevString") or ""
        for marca in rib.iter("Network-cTrackMarkerProperty"):
            entidad = marca.find("Entity/cOwnedEntity")
            if entidad is None:
                continue
            nombre = marca.findtext(".//Network-cTrackMarkerComponent/DisplayName")
            # El primer trozo trae la entidad (d:id); las continuaciones, una referencia a ella.
            clave = entidad.get(DELTA + "id") if nombre else (entidad.text or "").strip()
            if not clave:
                continue
            if nombre:
                nombres[clave] = nombre
                tipos[clave] = entidad.findtext("Name") or ""
            trozos[clave].append(
                TrozoDeAnden(
                    rid, float(marca.findtext("_start") or 0), float(marca.findtext("_end") or 0)
                )
            )
    return {
        nombres[k]: Anden(nombres[k], v, tipos.get(k, ""))
        for k, v in trozos.items()
        if k in nombres
    }


def leer_nodos(tracks_xml: Path | ET.Element) -> list[list[Conexion]]:
    """Los nodos de `Tracks.bin`: cada uno, los extremos de tramo que se tocan en él."""
    nodos: list[list[Conexion]] = []
    for nodo in raiz_de(tracks_xml).iter("Network-cTrackNode"):
        conexiones = [
            Conexion(
                c.findtext("_id/cGUID/DevString") or "",
                round(float(c.findtext("_end/cNormFloat/Position") or 0)),
            )
            for c in nodo.iter("Network-cNetworkNode-sRConnection")
        ]
        nodos.append([c for c in conexiones if c.tramo and c.tramo != TRAMO_NULO])
    return nodos


def cargar_ruta(carpeta: Path) -> tuple[dict[str, Anden], Red]:
    """Convierte (o reutiliza) `Tracks.bin` y las teselas, y devuelve los andenes situados y la
    red."""
    red = carpeta / "Networks"
    destino = rutas.datos() / "serz" / carpeta.name / "Networks"
    tracks = convertir_una_vez(red / "Tracks.bin", destino / "Tracks.xml")
    teselas = [
        convertir_una_vez(b, destino / "tiles" / (b.stem + ".xml"))
        for b in sorted((red / "Track Tiles").glob("*.bin"))
    ]
    raiz = ET.parse(tracks).getroot()
    tramos = leer_teselas(teselas)
    andenes = leer_andenes(raiz)
    situar(andenes, tramos)
    return andenes, Red(tramos, leer_nodos(raiz))
