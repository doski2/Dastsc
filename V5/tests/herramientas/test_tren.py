"""Borrador del paquete de un tren (R-03)."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from nexus5.herramientas.blueprint import Mando
from nexus5.herramientas.funciones import Funciones
from nexus5.herramientas.tren import (
    Json,
    Muesca,
    Vehiculo,
    agrupar,
    completar,
    escribir,
    familia_de,
    identificador,
    muescas_de,
    nombre_de,
    paquete,
)

COMBINADA = Mando(
    "ThrottleAndBrake",
    -1,
    1,
    [("Emergency", -1), ("Brake 3", -0.75), ("Brake 1", -0.25), ("Off", 0), ("Power 1", 0.25)],
    -0.75,
    None,
    True,
)
F_COMBINADA = Funciones(
    traccion="ThrottleAndBrake",
    freno="ThrottleAndBrake",
    sentido_freno=-1,
    combinada=True,
    neutro=0.0,
)
F_SEPARADA = Funciones(traccion="VirtualThrottle", freno="VirtualBrake")
TRACCION = Mando("VirtualThrottle", 0, 1, [], 0, 7, True)


def _freno(lista: list[Mando], f: Funciones) -> tuple[Json, list[str]]:
    tren = paquete(lista, f)["tren"]
    return tren["mandos"]["freno"], tren["por_medir"]


def test_combinada_como_la_323() -> None:
    interno = Mando("TrainBrakeControl", 0, 1, [("Release", 0), ("GraduatedSelfLap", 0.1)])
    cilindro = Mando("TrainBrakeCylinderPressureBAR", 0, 7, [])
    freno, medir = _freno([COMBINADA, cilindro, interno], F_COMBINADA)
    assert (freno["suelto"], freno["servicio_maximo"], freno["emergencia"]) == (0, -0.75, -1)
    assert len(medir) == 2  # solo lo que nunca dicen los ficheros


def test_familia_manda_la_palanca_y_luego_el_mando_interno() -> None:
    def interno(*nombres: str) -> Mando:
        return Mando("TrainBrakeControl", 0, 1, [(n, i / 10) for i, n in enumerate(nombres)])

    proporcional = interno("Release", "GraduatedSelfLap")
    assert familia_de({}, proporcional) == "curva"
    assert familia_de({}, interno("Release", "Suppression", "Emergency")) == "tuberia"
    assert familia_de({"por_tiempo": True}, proporcional) == "por_tiempo"
    # La palanca va por posición y el mando interno por tiempo: no cuadran.
    assert familia_de({}, interno("Release", "Hold", "Apply")) is None
    assert familia_de({}, None) is None
    assert familia_de(None, proporcional) is None


def test_servicio_maximo_no_es_handle_off() -> None:
    """Sin nombres, los pone el mando interno, y «Handle Off» no es freno de servicio."""
    valores = [0, 0.2, 0.4, 0.6, 0.8, 0.99]
    nombres = ["Release", "MinimalReduction", "InitialReduction", "FullService", "NeutralHandleOff"]
    nombres.append("Emergency")
    virtual = Mando("VirtualBrake", 0, 1, [("", v) for v in valores], 0.8, None, True)
    interno = Mando("TrainBrakeControl", 0, 1, list(zip(nombres, valores, strict=True)), 0.8)
    freno, _ = _freno([TRACCION, virtual, interno], F_SEPARADA)
    assert (freno["servicio_maximo"], freno["emergencia"]) == (0.6, 0.99)
    sin_full = [(n.replace("FullService", "Service"), v) for n, v in interno.muescas]
    freno, _ = _freno(
        [TRACCION, virtual, Mando("TrainBrakeControl", 0, 1, sin_full, 0.8)], F_SEPARADA
    )
    assert freno["servicio_maximo"] == 0.6


def test_servicio_maximo_mas_alla_de_suppression_se_mide() -> None:
    """Como el Acela: de «Suppression» a «FullService» el freno se suelta (R-07)."""
    nombres = ["Release", "MinimalReduction", "Suppression", "FullService", "Emergency"]
    mando = Mando(
        "VirtualBrake", 0, 1, list(zip(nombres, [0, 0.2, 0.4, 0.6, 1], strict=True)), 0, None, True
    )
    freno, medir = _freno([TRACCION, mando], F_SEPARADA)
    assert freno["servicio_maximo"] is None
    assert "servicio máximo de VirtualBrake" in medir
    sin_full = [m for m in mando.muescas if m[0] != "FullService"]
    ultima = Mando("VirtualBrake", 0, 1, sin_full, 0, None, True)
    freno, _ = _freno([TRACCION, ultima], F_SEPARADA)
    assert freno["servicio_maximo"] == 0.4


def test_sin_emergencia_conocida_no_hay_servicio_maximo() -> None:
    """Como el ICE T («Dummy1»…): la última muesca podría ser la emergencia."""
    virtual = Mando("VirtualBrake", 0, 1, [("Dummy1", 0), ("Dummy8", 1)], 0, None, True)
    freno, medir = _freno([TRACCION, virtual], F_SEPARADA)
    assert freno["servicio_maximo"] is None
    assert freno["emergencia"] is None
    assert "servicio máximo de VirtualBrake" in medir
    assert "qué posición de VirtualBrake es la emergencia" in medir


def test_freno_por_tiempo() -> None:
    """Como la BR 442: aplica mientras se mantiene; la posición no dice cuánto frena."""
    virtual = Mando(
        "VirtualBrake", -1, 1, [("Release", -1.5), ("Neutral", 0), ("Apply", 1.8)], 0, None, True
    )
    freno, medir = _freno([TRACCION, virtual], F_SEPARADA)
    assert freno["por_tiempo"] is True
    assert freno["servicio_maximo"] is None
    assert any("por tiempo" in m for m in medir)


def test_muescas_iguales_repetidas_y_fuera_de_rango() -> None:
    assert [m.valor for m in muescas_de(TRACCION)[0]] == [0, 0.1667, 0.3333, 0.5, 0.6667, 0.8333, 1]
    muescas, avisos = muescas_de(Mando("X", -1.5, 1, [("Off", 0), ("EMG", -3), ("Off", 0)]))
    assert muescas == [Muesca(-1.5, "EMG"), Muesca(0, "Off")]
    assert len(avisos) == 1


def test_campos_con_unidades() -> None:
    lista = [
        COMBINADA,
        Mando("TrainBrakeCylinderPressurePSI", 0, 100, []),
        Mando("Effort", 0, 1, []),
    ]
    ficheros = paquete(lista, F_COMBINADA)
    campos = ficheros["campos"]["campos"]
    assert campos["velocidad_ms"] == {"plugin": "v"}
    assert campos["cilindro_pa"] == {"mando": "TrainBrakeCylinderPressurePSI", "factor": 6894.757}
    assert "factor" not in campos["esfuerzo"]
    assert "unidad de Effort (esfuerzo)" in ficheros["tren"]["por_medir"]


def test_el_nombre_sale_del_blueprint_con_su_barra() -> None:
    xml = "<L><Blueprint><cEngine><Name>Class 377/2 DMOC</Name></cEngine></Blueprint></L>"
    assert nombre_de(ET.fromstring(xml), "Class 377 2 DMOC") == "Class 377/2 DMOC"
    assert nombre_de(ET.fromstring("<L/>"), "Class 377 2 DMOC") == "Class 377 2 DMOC"


def test_agrupar_id_y_escribir(tmp_path: Path) -> None:
    def vehiculo(nombre: str, mando: Mando) -> Vehiculo:
        return Vehiculo(nombre, "x.bin", F_COMBINADA, paquete([mando], F_COMBINADA))

    otra = Mando("ThrottleAndBrake", -1, 1, [("Emergency", -1), ("B1", -0.5)], 0, None, True)
    grupos = agrupar(
        [
            vehiculo("[CC] Class 323 DMS(A) nd", COMBINADA),
            vehiculo("[CC] Class 323 DMS(A)", COMBINADA),
            vehiculo("Otra", otra),
        ]
    )
    assert [len(g) for g in grupos] == [2, 1]
    assert identificador(grupos[0][0].nombre) == "class_323_dms_a"
    ficheros = completar(grupos[0], "class323")
    escribir(ficheros, tmp_path / "class323")
    tren = json.loads((tmp_path / "class323" / "tren.json").read_text(encoding="utf-8"))
    assert tren["id"] == "class323"
    assert len(tren["vehiculos"]) == 2
    with pytest.raises(FileExistsError):
        escribir(ficheros, tmp_path / "class323")
    escribir(ficheros, tmp_path / "class323", forzar=True)
