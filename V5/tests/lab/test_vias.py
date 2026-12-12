"""Geometría de la vía y andenes de `Tracks.bin` y `Track Tiles` (XML de serz de muestra)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from nexus5.adaptadores.juego.tracks import leer_andenes, leer_nodos, leer_teselas
from nexus5.lab.tren_en_via import paradas_de_captura
from nexus5.via.geometria import (
    Anden,
    Segmento,
    Tramo,
    TrozoDeAnden,
    situar,
)
from nexus5.via.red import Conexion, PosicionEnVia, Red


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


NODOS = """<?xml version="1.0" encoding="utf-8"?>
<cRecordSet><Record><Node>
 <Network-cTrackNode><Connection>
  <Network-cNetworkNode-sRConnection><_id><cGUID><DevString>A</DevString></cGUID></_id>
   <_end><cNormFloat><Position>1</Position></cNormFloat></_end></Network-cNetworkNode-sRConnection>
  <Network-cNetworkNode-sRConnection><_id><cGUID><DevString>B</DevString></cGUID></_id>
   <_end><cNormFloat><Position>0</Position></cNormFloat></_end></Network-cNetworkNode-sRConnection>
 </Connection></Network-cTrackNode>
</Node></Record></cRecordSet>
"""


def red_con_desvio() -> Red:
    """A (0→100, hacia +X) llega a un desvío: B sigue recto (100→200) y C se abre en curva.
    D está 1 km más allá, en otra tesela, para `teselas_posibles`."""
    tramos = {
        "A": Tramo([Segmento("cCurveStraight", 100, (0.0, 0.0), (1.0, 0.0))]),
        "B": Tramo([Segmento("cCurveStraight", 100, (100.0, 0.0), (1.0, 0.0))]),
        "C": Tramo([Segmento("cCurveArc", 50, (100.0, 0.0), (1.0, 0.0), giro=0.005)]),
    }
    nodos = [
        [Conexion("A", 0)],
        [Conexion("A", 1), Conexion("B", 0), Conexion("C", 0)],
        [Conexion("B", 1)],
        [Conexion("C", 1)],
    ]
    return Red(tramos, nodos)


def test_leer_nodos(tmp_path: Path) -> None:
    xml = tmp_path / "Tracks.xml"
    xml.write_text(NODOS, encoding="utf-8")
    assert leer_nodos(xml) == [[Conexion("A", 1), Conexion("B", 0)]]


def test_desvio_sin_pasar_de_rama_a_rama() -> None:
    red = red_con_desvio()
    assert sorted(red.siguientes("A", 1)) == [("B", 1), ("C", 1)]
    # Volviendo por B se llega a A, nunca a C (sería pasar de una rama del desvío a la otra).
    assert red.siguientes("B", -1) == [("A", -1)]
    assert red.siguientes("A", -1) == []


def test_situar_con_sentido() -> None:
    red = red_con_desvio()
    pos = red.situar((30.4, 1.0), rumbo=(-1.0, 0.0))
    assert pos is not None
    assert (pos.tramo, pos.sentido) == ("A", -1)
    assert pos.d == pytest.approx(30.4)
    assert pos.error == pytest.approx(1.0)
    assert red.situar((30.0, 20.0)) is None


def test_teselas_posibles() -> None:
    red = red_con_desvio()
    assert red.teselas_posibles(50.0, 0.0) == [(0, 0)]
    assert red.teselas_posibles(50.0 - 1024.0, 0.0) == [(1, 0)]
    assert red.teselas_posibles(50.0, 500.0) == []


def test_hasta_anden_delante_dentro_y_pasado() -> None:
    red = red_con_desvio()
    anden = Anden("Prueba", [TrozoDeAnden("B", 20, 80)])

    def medir(tramo: str, d: float, sentido: int = 1) -> tuple[float, float]:
        h = red.hasta_anden(PosicionEnVia(tramo, d, sentido, 0.0), anden)
        assert h is not None
        return round(h.entrada, 6), round(h.fin, 6)

    assert medir("A", 30) == (90, 150)
    assert medir("B", 50) == (-30, 30)
    assert medir("B", 90) == (-70, -10)
    # Por la rama desviada no se llega.
    assert red.hasta_anden(PosicionEnVia("C", 10, 1, 0.0), anden) is None
    # En sentido contrario desde A, el andén queda detrás (90 m), si se mira tan atrás.
    assert medir("A", 30, -1) == (-150, -90)
    assert red.hasta_anden(PosicionEnVia("A", 30, -1, 0.0), anden, atras=50) is None


def test_paradas_de_captura(tmp_path: Path) -> None:
    """El tren va por A y B hacia +X, se para con el centro del primer coche a 60 m del principio
    de B (andén 20…80: 10 m pasado del centro), se arrima hasta 95 m (15 m pasado del andén) y
    arranca. Vale la última posición."""
    red = red_con_desvio()
    andenes = {"Prueba": Anden("Prueba", [TrozoDeAnden("B", 20, 80)], "Marker - platform")}
    ciclos: list[tuple[float, float]] = [(float(x), 15.0) for x in range(10, 160, 2)]
    ciclos += [(160.0, 0.0)] * 5 + [(x, 0.5) for x in (170.0, 180.0, 190.0)]
    ciclos += [(195.0, 0.0)] * 5 + [(197.0, 5.0)]
    lineas = [json.dumps({"tipo": "config", "t": 0.0, "linea": "cada:5"})]
    lineas += [
        json.dumps({"tipo": "ciclo", "t": 1.0 + i / 10, "linea": f"llave:1|nx:{x}|nz:0|v:{v}"})
        for i, (x, v) in enumerate(ciclos)
    ]
    captura = tmp_path / "c.jsonl"
    captura.write_text("\n".join(lineas), encoding="utf-8")
    [parada] = paradas_de_captura(captura, andenes, red)
    assert parada.anden == "Prueba"
    assert parada.respecto_al_centro == pytest.approx(45.0)
