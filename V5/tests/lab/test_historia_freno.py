from __future__ import annotations

from typing import Any

import pytest

from nexus5.lab.historia_freno import muestras, tramos


def _dll(t: float, palanca: float, v_mph: float, tubo: float = 110.0) -> tuple[str, dict[str, Any]]:
    valores = {
        "TrainBrakeControl": palanca,
        "SpeedometerMPH": v_mph,
        "AirBrakePipePressurePSI": tubo,
        "TrainBrakeCylinderPressurePSI": 3.57 * (110 - tubo),
    }
    return "dll", {"t": t, "valores": valores}


def test_tramos_de_una_frenada_por_la_dll() -> None:
    eventos = [_dll(i / 10, 0.0, 40.0) for i in range(30)]
    eventos += [_dll(3 + i / 10, 0.1 * i, 40.0) for i in range(1, 5)]  # la palanca se mueve
    eventos += [_dll(3.5 + i / 10, 0.52, 40 - 0.2 * i, 91.3) for i in range(50)]
    series = muestras(eventos)
    assert len(series) == 1
    suelto, frenado = tramos(series[0])
    assert suelto.palanca == 0 and suelto.decel == pytest.approx(0)
    assert frenado.palanca == 0.52 and frenado.fin.tuberia == 91.3
    assert frenado.decel == pytest.approx(0.2 * 0.44704 / 0.1)  # 0,2 mph cada 0,1 s


def test_plugin_y_dll_no_se_mezclan() -> None:
    # Cada fuente lleva su reloj: unirlas daría deceleraciones inventadas.
    linea = "lab:NexusLab|contrato:lab-1|sesion:s|seq:1|llave:1|v:-5|c_TrainBrakeControl:0.2|simt:7"
    series = muestras(
        [("ciclo", {"linea": linea}), _dll(1000.0, 0.2, 10.0), _dll(1010.0, 0.2, 9.0)]
    )
    assert [len(s) for s in series] == [1, 1, 1]  # y un hueco de 10 s corta la serie
    assert series[0][0].v == 5


def test_parado_no_da_deceleracion() -> None:
    (serie,) = muestras([_dll(i / 10, 0.5, 0.0) for i in range(30)])
    assert tramos(serie)[0].decel is None
