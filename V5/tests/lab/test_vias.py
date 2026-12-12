"""Geometría de la vía y andenes de `Tracks.bin` y `Track Tiles` (XML de serz de muestra)."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from nexus5.lab.vias import Segmento, Tramo, leer_andenes, leer_teselas, situar


def far(x: float, z: float) -> str:
    def eje(nombre: str, v: float) -> str:
        tile = math.floor(v / 1024)
        return (
            f"<{nombre}><cFarCoordinate><RouteCoordinate><cRouteCoordinate>"
            f"<Distance>{tile}</Distance></cRouteCoordinate></RouteCoordinate>"
            f"<TileCoordinate><cTileCoordinate><Distance>{v - tile * 1024}</Distance>"
            f"</cTileCoordinate></TileCoordinate></cFarCoordinate></{nombre}>"
        )

    return f"<StartPos><cFarVector2>{eje('X', x)}{eje('Z', z)}</cFarVector2></StartPos>"


# Tramo «R1»: 100 m de recta hacia +Z desde (-131000, 139000) y un cuarto de círculo de radio
# 100 m. Con el convenio de TSC (giro = -Curvature·CurveSign), CurveSign 1 gira hacia +X.
TESELA = f"""<?xml version="1.0" encoding="utf-8"?>
<cRecordSet xmlns:d="http://www.kuju.com/TnT/2003/Delta"><Record>
 <Network-cNetworkRibbonUnstreamed-cCurveContainerUnstreamed>
  <RibbonID><Network-cNetworkRibbon-cCurveContainer-cID><RibbonID><cGUID>
   <DevString>R1</DevString></cGUID></RibbonID></Network-cNetworkRibbon-cCurveContainer-cID></RibbonID>
  <Curve>
   <cCurveStraight><Length>100</Length>{far(-131000, 139000)}
    <StartTangent>0 1</StartTangent></cCurveStraight>
   <cCurveArc><Curvature>0.01</Curvature><Length>{math.pi * 50}</Length>{far(-131000, 139100)}
    <StartTangent>0 1</StartTangent><CurveSign>1</CurveSign></cCurveArc>
  </Curve>
 </Network-cNetworkRibbonUnstreamed-cCurveContainerUnstreamed>
</Record></cRecordSet>
"""

TRACKS = """<?xml version="1.0" encoding="utf-8"?>
<cRecordSet xmlns:d="http://www.kuju.com/TnT/2003/Delta"><Record>
 <Network-cTrackRibbon>
  <RibbonID><cGUID><DevString>R1</DevString></cGUID></RibbonID>
  <Properties>
   <Network-cTrackMarkerProperty>
    <Entity><cOwnedEntity d:id="77">
     <Component><Network-cTrackMarkerComponent><DisplayName>Prueba Platform 1</DisplayName>
     </Network-cTrackMarkerComponent></Component>
     <Name>Marker - platform</Name>
    </cOwnedEntity></Entity>
    <_start>20</_start><_end>80</_end><First>1</First>
   </Network-cTrackMarkerProperty>
  </Properties>
 </Network-cTrackRibbon>
 <Network-cTrackRibbon>
  <RibbonID><cGUID><DevString>R2</DevString></cGUID></RibbonID>
  <Properties>
   <Network-cTrackMarkerProperty>
    <Entity><cOwnedEntity>77</cOwnedEntity></Entity>
    <_start>0</_start><_end>40</_end><First>0</First>
   </Network-cTrackMarkerProperty>
  </Properties>
 </Network-cTrackRibbon>
</Record></cRecordSet>
"""


def test_recta_y_arco() -> None:
    tramo = Tramo(
        [
            Segmento("cCurveStraight", 100, (0.0, 0.0), (0.0, 1.0)),
            Segmento("cCurveArc", math.pi * 50, (0.0, 100.0), (0.0, 1.0), giro=-0.01),
        ]
    )
    assert tramo.longitud == pytest.approx(100 + math.pi * 50)
    assert tramo.punto(50) == pytest.approx((0.0, 50.0))
    # Al final del cuarto de círculo (radio 100) el tren ha girado 90° hacia +X.
    assert tramo.punto(tramo.longitud) == pytest.approx((100.0, 200.0), abs=1e-6)


def test_clotoide_por_la_cuerda() -> None:
    tramo = Tramo(
        [
            Segmento("cCurveEasement", 10, (0.0, 0.0), (0.0, 1.0)),
            Segmento("cCurveStraight", 10, (1.0, 10.0), (0.0, 1.0)),
        ]
    )
    assert tramo.punto(5) == pytest.approx((0.5, 5.0))
    assert tramo.punto(10) == pytest.approx((1.0, 10.0))


def test_andenes_con_continuacion_y_situados(tmp_path: Path) -> None:
    tracks = tmp_path / "Tracks.xml"
    tracks.write_text(TRACKS, encoding="utf-8")
    tesela = tmp_path / "t.xml"
    tesela.write_text(TESELA, encoding="utf-8")

    andenes = leer_andenes(tracks)
    anden = andenes["Prueba Platform 1"]
    assert anden.tipo == "Marker - platform"
    assert [(t.tramo, t.desde, t.hasta) for t in anden.trozos] == [("R1", 20, 80), ("R2", 0, 40)]
    assert anden.longitud == 100

    tramos = leer_teselas([tesela])
    assert tramos["R1"].punto(0) == pytest.approx((-131000.0, 139000.0))
    situar(andenes, tramos)
    # R2 no tiene geometría: los extremos y el centro salen del trozo de R1.
    assert anden.extremos is not None
    assert {tuple(round(v, 6) for v in p) for p in anden.extremos} == {
        (-131000.0, 139020.0),
        (-131000.0, 139080.0),
    }
    assert anden.centro == pytest.approx((-131000.0, 139070.0))
