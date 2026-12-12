"""Tracción y freno de servicio desde el mapa de teclas y el blueprint (R-03, punto 3)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from nexus5.herramientas.funciones import reconocer
from nexus5.herramientas.mapa_teclas import Asignacion, Mapa, elegir, leer_mapa

BP = "assets\\DTG\\Prueba\\Engine\\Loco.bin"


def _entrada(tecla: str, accion: str, mando: str, shift: str = "NoShift") -> str:
    return (
        "<iInputMapper-cInputMapEntry><Device>Keyboard</Device>"
        f"<ButtonState>ButtonDown</ButtonState><Button>{tecla}</Button>"
        f"<ShiftButton>{shift}</ShiftButton><Name>{accion}</Name><Parameter>{mando}</Parameter>"
        "</iInputMapper-cInputMapEntry>"
    )


def _mapa(*asignaciones: tuple[str, str, int], nombre: str = "M", origen: str = "") -> Mapa:
    return Mapa(
        nombre,
        origen or "DTG\\Prueba\\InputMappers\\M.bin",
        tuple(Asignacion(*a) for a in asignaciones),
    )


def _mando(
    nombre: str,
    minimo: float = 0,
    maximo: float = 1,
    *,
    pieza: str = "palanca",
    dificultad: str = "StopGo",
    clase: str = "cInteriorLever",
    extra: str = "",
) -> str:
    return (
        f"<cControlContainerBlueprint-cControlValue><ControlName>{nombre}</ControlName>"
        f"<MinimumValue>{minimo}</MinimumValue><MaximumValue>{maximo}</MaximumValue>"
        f"<InterfaceElements><cControlContainerBlueprint-{clase}>"
        f"<DifficultyType>{dificultad}</DifficultyType>"
        f"<PickTransformName>{pieza}</PickTransformName>{extra}"
        f"</cControlContainerBlueprint-{clase}></InterfaceElements>"
        "</cControlContainerBlueprint-cControlValue>"
    )


def _motor(*mandos: str, mapa: str = "M", cabina: str = "cab") -> ET.Element:
    return ET.fromstring(
        f"<r><ExpertRemapper>{mapa}</ExpertRemapper>"
        f"<InteriorGeometryID>{cabina}</InteriorGeometryID>{''.join(mandos)}</r>"
    )


def _tramo(mando: str, desde: float, hasta: float) -> str:
    return (
        f"<cRef><ReferenceName>{mando}</ReferenceName>"
        f"<MinimumValue>{desde}</MinimumValue><MaximumValue>{hasta}</MaximumValue></cRef>"
    )


def test_leer_mapa(tmp_path: Path) -> None:
    xml = tmp_path / "m.xml"
    xml.write_text(
        "<cBlueprintLoader><Blueprint><cInputMapperBlueprint><RemapperName>M</RemapperName><Map>"
        + _entrada("Key_A", "IncreaseControlStart", "ThrottleAndBrake")
        + _entrada("Key_D", "DecreaseControlStart", "ThrottleAndBrake")
        + _entrada("Key_D", "IncreaseControlStart", "CombinedThrottleBrake")
        + _entrada("Key_D", "ToggleControl", "DSD", "Control")
        + _entrada("Key_Backspace", "ToggleControl", "EmergencyBrake")
        + _entrada("Key_Space", "IncreaseControlStart", "Horn")
        + "</Map></cInputMapperBlueprint></Blueprint></cBlueprintLoader>",
        encoding="utf-8",
    )
    mapa = leer_mapa(xml, "x.bin")
    assert mapa is not None
    assert mapa.asignaciones == (
        Asignacion("traccion", "ThrottleAndBrake", 1),
        Asignacion("traccion", "CombinedThrottleBrake", -1),
        Asignacion("emergencia", "EmergencyBrake", 1),
    )


def test_elegir_mapa_repetido() -> None:
    """Primero el del producto del motor; si no hay, el que conoce más mandos suyos."""
    ajeno = _mapa(("traccion", "A", 1), origen="RSC\\Otro\\InputMappers\\M.bin")
    propio = _mapa(("traccion", "B", 1))
    assert elegir([ajeno, propio], "m", BP, {"A", "B"}) == (propio, [])
    otro = _mapa(("traccion", "C", 1), origen="Kuju\\X\\InputMappers\\M.bin")
    elegido, avisos = elegir([otro, ajeno], "M", BP, {"A"})
    assert elegido is ajeno
    assert len(avisos) == 1


def test_mapa_que_falta_usa_el_por_defecto() -> None:
    defecto = _mapa(("traccion", "A", 1), nombre="Default_Expert")
    assert elegir([defecto], "", BP, {"A"}) == (defecto, [])
    elegido, avisos = elegir([defecto], "NoEsta", BP, {"A"})
    assert elegido is defecto
    assert len(avisos) == 1


def test_combinada_con_freno_interno() -> None:
    """Como la 375: el freno de tren existe, pero sin palanca; frena la combinada."""
    mapa = _mapa(
        ("traccion", "Regulator", 1),
        ("freno_tren", "TrainBrakeControl", 1),
        ("traccion", "ThrottleAndBrake", 1),
    )
    motor = _motor(
        _mando("Regulator", pieza=""),
        _mando("TrainBrakeControl", pieza=""),
        _mando("ThrottleAndBrake", -1, 1),
    )
    f = reconocer(motor, [mapa], BP)
    assert (f.traccion, f.freno, f.sentido_freno) == ("ThrottleAndBrake", "ThrottleAndBrake", -1)
    assert f.combinada
    assert f.neutro == 0
    assert f.dudas == []


def test_separada_sin_el_mando_del_modo_simple() -> None:
    """Como el ICE T: `SimpleThrottle` es solo del modo simple."""
    mapa = _mapa(
        ("traccion", "SimpleThrottle", 1),
        ("traccion", "VirtualThrottle", 1),
        ("freno_tren", "VirtualBrake", 1),
    )
    motor = _motor(
        _mando("SimpleThrottle", dificultad="StopGoOnly"),
        _mando("VirtualThrottle"),
        _mando("VirtualBrake"),
    )
    f = reconocer(motor, [mapa], BP)
    assert (f.traccion, f.freno, f.sentido_freno) == ("VirtualThrottle", "VirtualBrake", 1)
    assert not f.combinada
    assert f.dudas == []


def test_palanca_multiple_da_el_neutro() -> None:
    """Como la 170: 0..0,5 frena con `TrainBrakeControl` y 0,5..1 tira con `Regulator`."""
    mapa = _mapa(("traccion", "ThrottleAndBrake", 1), ("freno_tren", "TrainBrakeControl", 1))
    tramos = _tramo("Regulator", 0.5, 1) + _tramo("TrainBrakeControl", 0, 0.5)
    motor = _motor(
        _mando("ThrottleAndBrake", clase="cInteriorMultiRefLever", extra=tramos),
        _mando("TrainBrakeControl", pieza=""),
    )
    f = reconocer(motor, [mapa], BP)
    assert f.freno == "ThrottleAndBrake"
    assert f.freno_de_la_combinada == ["TrainBrakeControl"]
    assert f.neutro == 0.5
    assert f.dudas == []


def test_combinada_mas_freno_de_tren() -> None:
    """Como la ACS-64: la combinada solo lleva el dinámico; el de servicio es el de tren."""
    mapa = _mapa(("traccion", "ThrottleAndBrake", 1), ("freno_tren", "VirtualBrake", 1))
    tramos = _tramo("Regulator", 0.5, 1) + _tramo("DynamicBrake", 0, 0.5)
    motor = _motor(
        _mando("ThrottleAndBrake", clase="cInteriorMultiRefLever", extra=tramos),
        _mando("VirtualBrake"),
    )
    f = reconocer(motor, [mapa], BP)
    assert f.combinada
    assert (f.freno, f.sentido_freno) == ("VirtualBrake", 1)


def test_unica_palanca_sin_neutro_es_duda() -> None:
    """Como la 377: una sola palanca 0..1 sin nombres; tiene que frenar, pero ¿desde dónde?"""
    mapa = _mapa(("traccion", "ThrottleAndBrake", 1), ("freno_tren", "TrainBrakeControl", 1))
    motor = _motor(_mando("ThrottleAndBrake"), _mando("TrainBrakeControl", pieza=""))
    f = reconocer(motor, [mapa], BP)
    assert f.combinada
    assert f.freno == "ThrottleAndBrake"
    assert f.dudas == ["combinada sin neutro conocido"]


def test_coche_sin_cabina() -> None:
    mapa = _mapa(("traccion", "Regulator", 1), ("freno_tren", "TrainBrakeControl", 1))
    motor = _motor(_mando("Regulator", pieza=""), _mando("TrainBrakeControl", pieza=""), cabina="")
    f = reconocer(motor, [mapa], BP)
    assert not f.con_cabina
    assert len(f.dudas) == 2
