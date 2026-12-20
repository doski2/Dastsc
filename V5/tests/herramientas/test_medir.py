"""Medir un tren nuevo: el tren simulado, con números conocidos, tiene que dar esos números."""

from __future__ import annotations

from pathlib import Path

import pytest

from nexus5.config.carga import cargar
from nexus5.herramientas.medir import Medicion, main, medir, puntos_de, texto
from nexus5.nucleo.lectura import Lectura
from nexus5.simulador.tren import Fisica, Tren, avanzar

CARGADO = cargar("class377_2")
FISICA = Fisica.de_config(CARGADO.config)
LARGO, COCHES, PUNTA = 80.4, 4, 10.0
CUESTAS = ((0.0, 0.0), (6000.0, 1.5), (6400.0, 0.0), (6800.0, -2.0), (7200.0, 0.0))
"""(desde dónde, %) y después se repite: llano casi siempre, con una subida y una bajada."""
VUELTA = 8000.0


def pendiente(x: float) -> float:
    return next(g for desde, g in reversed(CUESTAS) if desde <= x % VUELTA)


def viaje(plan: list[tuple[float, float]], v0: float = 0.0) -> list[Lectura]:
    """`plan`: (segundos, palanca). Con tracción, 0,4 m/s²."""
    tren, t, altura = Tren(0.0, v0, 0.0), 0.0, 0.0
    salida: list[Lectura] = []
    for segundos, palanca in plan:
        for _ in range(round(segundos / 0.1)):
            cuestas = [pendiente(tren.x_m - LARGO * (k + 0.5) / COCHES) for k in range(COCHES)]
            antes = tren.x_m
            freno = min(palanca, 0.0)
            tren = avanzar(FISICA, tren, freno, 0.1, cuestas, 0.4 if palanca > 0 else 0.0)
            # La altura es la del centro del primer coche; la pendiente, la de la punta.
            altura += (tren.x_m - antes) * pendiente(tren.x_m - PUNTA) / 100
            t = round(t + 0.1, 3)
            salida.append(
                Lectura(
                    "s",
                    1,
                    len(salida),
                    t,
                    datos={
                        "v": tren.v_ms,
                        "ny": altura,
                        "grad": abs(pendiente(tren.x_m)),
                        "long": LARGO,
                    },
                    mandos={
                        "ThrottleAndBrake": palanca,
                        "TrainBrakeCylinderPressureBAR": tren.freno_ms2 / 0.33,
                        "TrainBrakeControl": {-0.25: 0.4, -0.5: 0.6, -0.75: 0.9}.get(freno, 0.0),
                    },
                )
            )
    return salida


@pytest.fixture(scope="module")
def medicion() -> Medicion:
    plan = [(70.0, 1.0), (180.0, 0.0), (45.0, 1.0)]
    for palanca in (-0.25, -0.5, -0.75):
        plan += [(70.0, 1.0), (35.0, 0.0), (90.0, palanca)]
    lecturas = viaje([*plan, (60.0, 1.0), (500.0, 0.0)])
    return medir([puntos_de(lecturas, CARGADO.tren)])


def test_el_rodar_y_la_cuesta(medicion: Medicion) -> None:
    assert medicion.c0 == pytest.approx(FISICA.c0_ms2, abs=0.002)
    assert medicion.c2 == pytest.approx(FISICA.c2_s2_m, abs=0.00001)
    assert medicion.cuesta_por_pct == pytest.approx(FISICA.pendiente_ms2_por_pct, abs=0.005)


def test_lo_que_frena_cada_muesca_a_cada_velocidad(medicion: Medicion) -> None:
    assert set(medicion.freno) == {0.25, 0.5, 0.75}
    for x, celdas in medicion.freno.items():
        assert len(celdas) >= 5
        for c in celdas:
            assert c.a_ms2 == pytest.approx(FISICA.freno(-x, c.v_ms), abs=0.05)


def test_la_punta_el_freno_interno_y_la_rampa(medicion: Medicion) -> None:
    assert medicion.centro_a_punta_m == pytest.approx((PUNTA,), abs=1.0)
    assert medicion.interno == pytest.approx({0.25: 0.4, 0.5: 0.6, 0.75: 0.9})
    assert medicion.sube_bar_s is not None and medicion.ms2_por_bar is not None
    assert medicion.sube_bar_s * medicion.ms2_por_bar == pytest.approx(FISICA.apretar_ms3, rel=0.1)


def test_dice_lo_que_falta() -> None:
    m = medir([puntos_de(viaje([(40.0, 1.0), (60.0, -0.25)]), CARGADO.tren)])
    salida = texto(m, CARGADO.tren)
    assert m.c0 is None and m.cuesta_por_pct is None and m.centro_a_punta_m == ()
    assert "**Rodar:** sin medir" in salida
    assert "**Sin medir:** -0,50 · -0,75." in salida


def test_todas_las_sesiones_del_mismo_tren(tmp_path: Path) -> None:
    for nombre, tren in (("a", "class323"), ("b", "class377_2")):
        (tmp_path / nombre).mkdir()
        (tmp_path / nombre / "sesion.json").write_text(f'{{"tren": "{tren}"}}', "utf-8")
    with pytest.raises(SystemExit):
        main([str(tmp_path / "a"), str(tmp_path / "b")])
