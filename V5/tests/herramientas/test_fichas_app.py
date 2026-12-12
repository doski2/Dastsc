"""Fichas de mandos de la app del RailDriver frente al blueprint (R-03, J28)."""

from __future__ import annotations

from pathlib import Path

from nexus5.herramientas.blueprint import Mando, mandos
from nexus5.herramientas.fichas_app import diferencias, leer_ficha, repetidos

FICHA = """Engine Bin File = assets\\DTG\\Prueba\\RailVehicles\\Engine\\Loco.bin\r
Engine Name = Loco de prueba\r
Engine Script to edit = Assets\\DTG\\Prueba\\Scripts\\Loco.out\r
\r
CONTROL NAME "(ThrottleAndBrake)",   MIN VALUE "(-1)",  MAX VALUE "(1)",  DEFAULT VALUE "(-0.75)"\r
  Notch Name "(Emergency)",          Notch Value "(-1)"\r
  Notch Name "(Off)",                Notch Value "(0)"\r
  Use Notches,                       "(Yes)"\r
\r
CONTROL NAME "(SpeedometerMPH)",     MIN VALUE "(0)",   MAX VALUE "(100)", DEFAULT VALUE "(0)"\r
  Notch Name "(Number of Notches)",  Notch Value "(2)"\r
  Use Notches,                       "(Yes)"\r
\r
CONTROL NAME "(Headlights)",         MIN VALUE "(0)",   MAX VALUE "(2)",  DEFAULT VALUE "(0)"\r
  Notch Name "()",                   Notch Value "(0)"\r
  Notch Name "()",                   Notch Value "(1)"\r
  Use Notches,                       "(No)"\r
"""

BLUEPRINT = """<?xml version="1.0" encoding="utf-8"?>
<cBlueprintLoader><Blueprint><cEngineBlueprint><ControlValues>
 <cControlContainerBlueprint-cControlValue>
  <ControlName>ThrottleAndBrake</ControlName><DefaultValue>-0.75</DefaultValue>
  <MinimumValue>-1</MinimumValue><MaximumValue>1</MaximumValue>
  <InterfaceElements><cLever>
   <RestInNotchedPosition>eTrue</RestInNotchedPosition>
   <Notch>
    <cExtendedNotchData><Identifier>Emergency</Identifier><Value>-1</Value></cExtendedNotchData>
    <cExtendedNotchData><Identifier>Off</Identifier><Value>0</Value></cExtendedNotchData>
   </Notch></cLever></InterfaceElements>
 </cControlContainerBlueprint-cControlValue>
 <cControlContainerBlueprint-cControlValue>
  <ControlName>SpeedometerMPH</ControlName><DefaultValue>0</DefaultValue>
  <MinimumValue>0</MinimumValue><MaximumValue>100</MaximumValue>
  <InterfaceElements><cGauge>
   <RestInNotchedPosition>eTrue</RestInNotchedPosition><NumberOfNotches>2</NumberOfNotches>
  </cGauge></InterfaceElements>
 </cControlContainerBlueprint-cControlValue>
 <cControlContainerBlueprint-cControlValue>
  <ControlName>Headlights</ControlName><DefaultValue>0</DefaultValue>
  <MinimumValue>0</MinimumValue><MaximumValue>2</MaximumValue>
  <InterfaceElements><cSwitch>
   <RestInNotchedPosition>eFalse</RestInNotchedPosition>
   <Notch>
    <cNotchData><Identifier></Identifier><Value>0</Value></cNotchData>
    <cNotchData><Identifier></Identifier><Value>1</Value></cNotchData>
   </Notch></cSwitch></InterfaceElements>
 </cControlContainerBlueprint-cControlValue>
</ControlValues></cEngineBlueprint></Blueprint></cBlueprintLoader>
"""


def test_leer_ficha(tmp_path: Path) -> None:
    fichero = tmp_path / "Loco.txt"
    fichero.write_bytes(FICHA.encode("ascii"))
    ficha = leer_ficha(fichero)
    assert ficha.blueprint == "assets\\DTG\\Prueba\\RailVehicles\\Engine\\Loco.bin"
    assert ficha.nombre == "Loco de prueba"
    assert ficha.mandos == [
        Mando("ThrottleAndBrake", -1, 1, [("Emergency", -1), ("Off", 0)], -0.75, None, True),
        Mando("SpeedometerMPH", 0, 100, [], 0, 2, True),
        Mando("Headlights", 0, 2, [("", 0), ("", 1)], 0, None, False),
    ]


def test_ficha_y_blueprint_coinciden(tmp_path: Path) -> None:
    fichero = tmp_path / "Loco.txt"
    fichero.write_bytes(FICHA.encode("ascii"))
    xml = tmp_path / "Loco.xml"
    xml.write_text(BLUEPRINT, encoding="utf-8")
    assert diferencias(leer_ficha(fichero).mandos, mandos(xml)) == []


def test_diferencias() -> None:
    app = [
        Mando("A", 0, 1, [("Off", 0)], 0, None, True),
        Mando("B", 0, 1, [], 0, None, None),
    ]
    blueprint = [
        Mando("A", 0, 2, [("Off", 0), ("On", 1)], 0.5, None, False),
        Mando("C", 0, 1, [], 0, None, None),
    ]
    tipos = sorted(t for t, _ in diferencias(app, blueprint))
    assert tipos == [
        "defecto",
        "en muesca",
        "maximo",
        "muescas",
        "solo en el blueprint",
        "solo en la app",
    ]


def test_orden_de_muescas_y_repetidos() -> None:
    """La app ordena las muescas por valor y, con un mando repetido, se queda con el último."""
    app = [Mando("AWS", 0, 2, [("", 0), ("", 1)], 0, None, True)]
    blueprint = [
        Mando("AWS", 0, 1, [("", 0)], 0, None, True),
        Mando("AWS", 0, 2, [("", 1), ("", 0)], 0, None, True),
        Mando("Horn", 0, 1, [], 0, None, None),
        Mando("Horn", 0, 1, [], 0, None, None),
    ]
    assert diferencias(app, blueprint) == [("solo en el blueprint", "Horn")]
    assert repetidos(blueprint) == ["AWS"]
