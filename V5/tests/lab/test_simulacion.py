"""Las frenadas de una captura, repetidas con el simulador."""

from __future__ import annotations

from typing import Any

import pytest

from nexus5.config.carga import cargar
from nexus5.lab.simulacion import comparar, frenadas, informe, muestras, via_de
from nexus5.simulador.tren import Fisica, Tren, avanzar

FISICA = Fisica.de_config(cargar("class323", sesion={"longitud_m": 144.2}).config)
PAQUETE = cargar("class323").tren


def captura(palancas: list[float], interno_extra: float = 0.0) -> list[tuple[str, dict[str, Any]]]:
    """Lo que escribiría el plugin con un tren que cumple `fisica.json`, bajando un 1 %."""
    tren = Tren(0, 20, 0)
    eventos: list[tuple[str, dict[str, Any]]] = []
    for i, palanca in enumerate(palancas):
        linea = (
            f"lab:NexusLab|contrato:lab-1|build:x|sesion:s1|seq:{i}|llave:1"
            f"|v:{tren.v_ms:.5f}|ny:{100 - tren.x_m / 100:.5f}|long:144.2"
            f"|c_ThrottleAndBrake:{palanca}|c_TrainBrakeControl:{max(0, -palanca) + interno_extra}"
            f"|simt:{i / 10:.3f}"
        )
        eventos.append(("ciclo", {"linea": linea}))
        tren = avanzar(FISICA, tren, palanca, 0.1, [-1.0] * 6)
    return eventos


def test_un_tren_que_cumple_la_fisica_da_error_cero() -> None:
    (serie,) = muestras(captura([0.0] * 100 + [-0.5] * 400), PAQUETE)
    ((desde, hasta),) = frenadas(serie, PAQUETE)
    c = comparar(serie, desde, hasta, FISICA, via_de(serie, 24.0))
    assert c.v0_ms > 20  # bajando, el tren se acelera hasta que frena
    assert c.v1_ms == pytest.approx(0, abs=0.02)
    assert c.error_m == pytest.approx(0, abs=0.5)
    assert "1 frenadas" in informe([c])


def test_se_saltan_la_emergencia_y_cuando_frena_el_tren() -> None:
    (emergencia,) = muestras(captura([0.0] * 100 + [-0.5] * 30 + [-1.0] * 200), PAQUETE)
    assert frenadas(emergencia, PAQUETE) == []
    (seguridad,) = muestras(captura([0.0] * 100 + [-0.5] * 400, interno_extra=0.5), PAQUETE)
    assert frenadas(seguridad, PAQUETE) == []


def test_no_vale_si_ya_venia_frenando() -> None:
    (serie,) = muestras(captura([0.0] * 50 + [-0.25] * 100 + [0.0] * 5 + [-0.5] * 300), PAQUETE)
    assert len(frenadas(serie, PAQUETE)) == 1  # la segunda empieza con el freno a medio soltar
