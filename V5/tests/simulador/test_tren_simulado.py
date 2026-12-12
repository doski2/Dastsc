"""El tren simulado con la física de la 323 (R-07)."""

from __future__ import annotations

import pytest

from nexus5.config.carga import cargar
from nexus5.simulador.tren import Fisica, Tren, avanzar, interpolar

F = Fisica(
    suelto=0.0,
    sentido=-1,
    bandas_ms=(0.0,),
    curva=((0.0, (0.0,)), (0.25, (0.4,)), (0.5, (0.8,))),
    apretar_ms3=0.8,
    soltar_ms3=0.4,
    c0_ms2=0.0,
    c2_s2_m=0.0,
    pendiente_ms2_por_pct=0.1,
    umbral_pendiente_pct=0.75,
    coche_m=24.0,
)


def conducir(
    tren: Tren, palanca: float, segundos: float, dt: float = 0.1, factor: float = 1.0
) -> Tren:
    for _ in range(round(segundos / dt)):
        tren = avanzar(F, tren, palanca, dt, factor_real=factor)
    return tren


def test_interpolar_no_sale_de_los_extremos() -> None:
    assert [interpolar((0, 1, 3), (0, 10, 30), x) for x in (-1, 0.5, 2, 9)] == [0, 5, 20, 30]


def test_el_freno_segun_la_palanca() -> None:
    assert F.freno(0.25, 10) == 0  # tracción
    assert F.freno(-0.25, 10) == pytest.approx(0.4)
    assert F.freno(-0.375, 10) == pytest.approx(0.6)
    assert F.freno(-1.0, 10) == pytest.approx(0.8)  # más allá de lo medido


def test_el_freno_aprieta_y_suelta_en_linea_recta() -> None:
    t = conducir(Tren(0, 20, 0), -0.5, 0.5)
    assert t.freno_ms2 == pytest.approx(0.4)
    t = conducir(t, -0.5, 2)
    assert t.freno_ms2 == pytest.approx(0.8)
    t = conducir(t, 0.0, 1)
    assert t.freno_ms2 == pytest.approx(0.4)  # suelta más despacio de lo que aprieta
    assert conducir(t, 0.0, 2).freno_ms2 == 0


def test_para_donde_dice_la_fisica_y_se_queda() -> None:
    """Con el freno ya puesto: v²/2a, aunque el paso no acabe justo al pararse."""
    frenando = Tren(0, 20, -0.5, freno_ms2=0.8)
    for dt in (0.1, 0.07):
        t = conducir(frenando, -0.5, 40, dt)
        assert t.v_ms == 0
        assert t.x_m == pytest.approx(250, abs=0.01)


def test_solo_cuentan_los_coches_en_pendiente_fuerte() -> None:
    assert F.pendiente([0.5, -0.5, 0.7]) == 0
    assert F.pendiente([1.0, 1.0, 0.5, 0.5]) == pytest.approx(0.05)
    assert F.pendiente([-1.0] * 6) == pytest.approx(-0.1)
    assert F.pendiente([]) == 0


def test_un_tren_que_frena_menos_llega_mas_lejos() -> None:
    normal = conducir(Tren(0, 20, 0), -0.5, 60)
    flojo = conducir(Tren(0, 20, 0), -0.5, 60, factor=0.8)
    assert flojo.x_m > normal.x_m + 50


def test_la_323_frena_lo_medido() -> None:
    f = Fisica.de_config(cargar("class323", sesion={"longitud_m": 144.2}).config)
    assert [round(f.freno(p, 15), 3) for p in (0, -0.25, -0.5, -0.75)] == [0, 0.375, 0.75, 1.126]
    assert f.pendiente([-0.5] * 6) == 0
    # De 60 mph a 0 con B2 en llano, desde el freno suelto.
    t = Tren(0, 26.8, 0)
    while t.v_ms > 0:
        t = avanzar(f, t, -0.5, 0.1)
    assert t.x_m == pytest.approx(488, abs=5)
