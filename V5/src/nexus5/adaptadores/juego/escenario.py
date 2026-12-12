"""Lee el servicio del jugador de un `Scenario.bin` ya convertido a XML (R-01).

Del conductor con `PlayerDriver = 1` saca:

- nombre del servicio, hora de inicio y RV inicial;
- sus paradas en orden (`cDriverInstructionTarget`): nombre, entidad, hora (desde el inicio),
  duración, si es paso (`Waypoint`);
- la posición inicial del primer vehículo (`cFarMatrix`: tile × 1024 + desplazamiento) y su tile.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from nexus5.via.posicion import Punto, mundo
from nexus5.via.servicio import Parada, Servicio


def _texto(nodo: ET.Element | None, ruta: str, defecto: str = "") -> str:
    if nodo is None:
        return defecto
    hallado = nodo.find(ruta)
    if hallado is None or hallado.text is None:
        return defecto
    return hallado.text.strip()


def _numero(nodo: ET.Element | None, ruta: str) -> float:
    try:
        return float(_texto(nodo, ruta, "0"))
    except ValueError:
        return 0.0


def _coordenada(eje: ET.Element | None) -> tuple[int, float] | None:
    if eje is None:
        return None
    tile = _texto(eje, ".//cRouteCoordinate/Distance")
    desplazamiento = _texto(eje, ".//cTileCoordinate/Distance")
    if not tile or not desplazamiento:
        return None
    return int(float(tile)), float(desplazamiento)


def posicion_far(entidad: ET.Element) -> tuple[Punto, tuple[int, int]] | None:
    """Primera `RFarPosition` de una entidad: punto del mundo y tile."""
    far = entidad.find(".//RFarPosition")
    if far is None:
        return None
    x = _coordenada(far.find(".//X"))
    z = _coordenada(far.find(".//Z"))
    if x is None or z is None:
        return None
    return Punto(mundo(*x), mundo(*z)), (x[0], z[0])


def _parada(instruccion: ET.Element, objetivo: ET.Element) -> Parada:
    return Parada(
        nombre=_texto(objetivo, "DisplayName"),
        entidad=_texto(objetivo, "EntityName"),
        hora_s=_numero(objetivo, "DueTime"),
        duracion_s=_numero(objetivo, "Duration"),
        paso=_texto(objetivo, "Waypoint") == "1" or _numero(objetivo, "MinSpeed") > 0,
        tipo=instruccion.tag,
    )


def leer_servicio(xml: Path) -> Servicio:
    raiz = ET.parse(xml).getroot()
    for consist in raiz.iter("cConsist"):
        conductor = next(
            (d for d in consist.iter("cDriver") if _texto(d, "PlayerDriver") == "1"), None
        )
        if conductor is None:
            continue
        vehiculo = consist.find(".//cOwnedEntity")
        pos = posicion_far(vehiculo) if vehiculo is not None else None
        paradas: list[Parada] = []
        contenedor = conductor.find(".//cDriverInstructionContainer/DriverInstruction")
        for instruccion in list(contenedor) if contenedor is not None else []:
            for objetivo in instruccion.iter("cDriverInstructionTarget"):
                paradas.append(_parada(instruccion, objetivo))
        return Servicio(
            nombre=_texto(conductor, "ServiceName//English"),
            inicio_s=_numero(conductor, "StartTime"),
            rv_inicial=[e.text or "" for e in conductor.findall("InitialRV/e")],
            vehiculo=_texto(vehiculo, "Name"),
            blueprint=_texto(
                vehiculo, ".//BlueprintID/iBlueprintLibrary-cAbsoluteBlueprintID/BlueprintID"
            ),
            posicion_inicial=pos[0] if pos else None,
            tile_inicial=pos[1] if pos else None,
            paradas=paradas,
            destino_final=_texto(conductor, "FinalDestination//DisplayName"),
        )
    raise ValueError(f"{xml}: no hay conductor del jugador (PlayerDriver = 1)")
