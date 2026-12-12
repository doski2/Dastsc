"""Lectura de lo que guardó V4 y línea base (R-05)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from nexus5.adaptadores.ficheros import v4
from nexus5.config.esquemas import RAIZ, leer_json
from nexus5.herramientas.linea_base import encadenar, linea_base, percentil, resumir_sesion

LOCO = "DTG / CrossCity / [CC] Class 323 DMS(B)"
Json = dict[str, Any]


def evento(fin: float, v0: float, v1: float, dura: float, muesca: str = "B2", **mas: Any) -> Json:
    return {
        "start_speed_ms": v0,
        "end_speed_ms": v1,
        "avg_decel_ms2": 9.9,  # ruido: no se usa
        "max_decel_ms2": 9.9,
        "notch": muesca,
        "duration_s": dura,
        "distance_m": (v0 + v1) / 2 * dura,
        "gradient": -9.0,
        "train_mass": 132,
        "train_length": 72,
        "profile": "class323",
        "loco": LOCO,
        "timestamp": fin,
    } | mas


def test_se_descartan_las_frenadas_de_prueba() -> None:
    eventos = [
        evento(10, 20, 0.4, 10),
        evento(50, 20, 0.4, 10, loco="DETECTING..."),
        evento(90, 20, 0.4, 10, profile="unknown"),
    ]
    (f,) = v4.frenadas(eventos)
    assert f.loco == ("DTG", "CrossCity", "[CC] Class 323 DMS(B)")
    assert f.decel_ms2 == pytest.approx(1.96)  # de la velocidad, no del campo de V4
    assert f.pendiente_permil == 9.0


def test_una_distancia_imposible_no_cuadra() -> None:
    (buena, mala) = v4.frenadas([evento(10, 20, 10, 10), evento(90, 20, 10, 10, distance_m=900)])
    assert buena.cuadra
    assert not mala.cuadra
    resumen, _ = linea_base("class323", [buena, mala])
    assert (resumen["tramos"], resumen["tramos_que_no_cuadran"]) == (2, 1)


def test_los_tramos_seguidos_son_una_sola_frenada() -> None:
    tramos = v4.frenadas(
        [
            evento(10, 20, 15, 10, "B1"),
            evento(22, 15, 0.4, 10),  # 2 s después y a la misma velocidad
            evento(40, 20, 15, 10, "B1"),
            evento(60, 15, 0.4, 10),  # 10 s después: otra frenada
        ]
    )
    juntas, otra, ultima = encadenar(tramos)
    assert [t.muesca for t in juntas.tramos] == ["B1", "B2"]
    assert juntas.parada
    assert juntas.sin_medir_m == pytest.approx(30)  # 2 s a 15 m/s
    assert juntas.distancia_m == pytest.approx(175 + 30 + 77)
    assert juntas.decel_ms2 == pytest.approx(19.6 / 22)
    assert juntas.decel_max_ms2 == pytest.approx(1.46)
    assert not otra.parada
    assert ultima.parada


def test_tras_pararse_empieza_otra_frenada() -> None:
    assert len(encadenar(v4.frenadas([evento(10, 5, 0.4, 5), evento(16, 1, 0.3, 5)]))) == 2


def test_resumen_de_paradas_y_reducciones() -> None:
    eventos = [evento(100 * i, 20, 0.4, 20) for i in range(1, 4)]
    eventos += [evento(900, 20, 10, 5, "EMG")]
    resumen, episodios = linea_base("class323", v4.frenadas(eventos))
    assert resumen["paradas"]["n"] == 3
    assert resumen["paradas"]["con_tramo_sobre_1_ms2"] == 0
    assert resumen["reducciones"]["con_emergencia"] == 1
    assert resumen["reducciones"]["con_tramo_sobre_1_ms2"] == 1
    assert "distancia_al_punto_de_parada" in resumen["no_medible"]
    assert len(episodios["episodios"]) == 4


def test_percentil_sin_interpolar() -> None:
    assert percentil([3, 1, 2], 0.95) == 3
    assert percentil([1], 0.95) == 1


def _tick(s: int, mph: float, limite: float, estacion: str = "Norte") -> Json:
    return {
        "type": "tick",
        "wall": f"2026-12-11T21:00:{s:02d}.000Z",
        "profileId": "f7_expert",
        "speed": {"ms": mph * v4.MPH_A_MS, "display": mph, "unit": "MPH"},
        "station": {"nameOcr": estacion},
        "limits": {"effective": limite, "next": {"speed": 45, "distanceM": 100}},
    }


def _orden(s: int, valor: float) -> Json:
    return {
        "type": "command",
        "wall": f"2026-12-11T21:00:{s:02d}.500000+00:00",
        "command": "TrainBrakeControl",
        "value": valor,
        "reason": "Aplicar",
    }


def test_sesion_de_v4(tmp_path: Path) -> None:
    tren = {"type": "backend_tick", "wall": "2026-12-11T21:00:03Z", "train": {"name": LOCO}}
    eventos = [
        _tick(0, 67, 60, "Ashford"),  # la muestra inventada de la interfaz
        _tick(1, 61.5, 60),
        _tick(1, 61.5, 60),  # repetida
        _tick(3, 60.5, 60),
        tren,
        _tick(5, 40, 60),
        *(_orden(s, v) for s, v in [(1, 0.25), (2, 0.5), (3, 0.5), (8, 0.25)]),
    ]
    f = tmp_path / "session_x.json"
    f.write_text(json.dumps({"events": eventos}), encoding="utf-8")
    s = v4.leer_sesion(f)
    assert (len(s.muestras), s.descartadas, s.perfil) == (3, 2, "f7_expert")
    assert s.loco is not None and s.loco[0] == "DTG"
    assert s.muestras[0].cartel_ms == pytest.approx(45 * v4.MPH_A_MS)
    r = resumir_sesion(s)
    assert (r.ordenes, r.cambios, r.cambios_seguidos) == (4, 3, 1)
    assert r.excesos_s == pytest.approx(2)  # a 61,5; a 60,5 no llega a +1 mph
    assert r.exceso_max_ms == pytest.approx(1.5 * v4.MPH_A_MS)


def test_lo_guardado_en_el_repositorio_vale() -> None:
    for f in RAIZ.glob("trenes/*/linea_base_v4.json"):
        base = leer_json(f, "lineabase")
        lista = leer_json(f.parent / "tests" / "episodios_v4.json", "episodios")["episodios"]
        assert base["tren"] == f.parent.name
        assert len(lista) == base["paradas"]["n"] + base["reducciones"]["n"]
        for e in lista:
            assert e["v0_ms"] > e["v1_ms"]
            assert e["v1_ms"] * e["duracion_s"] * 0.9 - 2 <= e["distancia_m"]
            assert e["distancia_m"] <= e["v0_ms"] * e["duracion_s"] * 1.1 + 2
