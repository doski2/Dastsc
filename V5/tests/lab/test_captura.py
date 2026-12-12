"""La grabadora no se queda sin datos si el plugin se calla."""

from __future__ import annotations

import io
import json
from collections.abc import Callable
from itertools import count
from pathlib import Path

import pytest

from nexus5.adaptadores.juego import rutas
from nexus5.lab import captura

CICLO = "lab:NexusLab|contrato:lab-1|sesion:s-1|seq:1|llave:1|simt:0.509"


def _capturar(carpeta: Path, leer_dll: Callable[[], dict[str, float]]) -> list[str]:
    salida = io.StringIO()
    captura.capturar(carpeta, salida, 0.5, consola=False, leer_dll=leer_dll)
    return [json.loads(linea)["tipo"] for linea in salida.getvalue().splitlines()]


def test_si_el_plugin_calla_graba_por_la_dll(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(captura, "SILENCIO_S", 0.1)
    monkeypatch.setattr(captura, "CADA_DLL_S", 0.02)
    (tmp_path / rutas.CICLO).write_text(CICLO, encoding="utf-8")
    n = count()
    tipos = _capturar(tmp_path, lambda: {"TrainBrakeControl": float(next(n))})
    assert tipos[0] == "ciclo" and tipos.count("ciclo") == 1
    assert tipos.count("dll") >= 3


def test_en_pausa_no_repite_muestras(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(captura, "SILENCIO_S", 0.05)
    monkeypatch.setattr(captura, "CADA_DLL_S", 0.02)
    assert _capturar(tmp_path, lambda: {"TrainBrakeControl": 0.5}) == ["dll"]


def test_con_ciclos_no_usa_la_dll(tmp_path: Path) -> None:
    (tmp_path / rutas.CICLO).write_text(CICLO, encoding="utf-8")
    assert _capturar(tmp_path, lambda: {"TrainBrakeControl": 0.5}) == ["ciclo"]
