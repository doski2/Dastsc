"""De la lectura al mundo: unidades, huecos, rojos, cuestas y el freno del propio tren (§ 3)."""

from __future__ import annotations

import pytest

from nexus5.nucleo.lectura import CartelLeido, Lectura, SenalLeida
from nexus5.nucleo.medidas import Campo, normalizar
from nexus5.nucleo.mundo import (
    EstadoMundo,
    FrenoInterno,
    MemoriaMundo,
    PerfilMundo,
    Situacion,
    actualizar,
    es_rojo,
)

CAMPOS = {
    "velocidad_ms": Campo("v", False),
    "mando_freno": Campo("Palanca", True),
    "cilindro_pa": Campo("BAR", True, 100000.0),
}
P = PerfilMundo(0.01, 0.0, 0.1, 0.75, 0.0, -1, (FrenoInterno("AWS", "Interno"),))


def lectura(t: float = 0.0, **mas: object) -> Lectura:
    datos = {"v": 20.0, "acel": -0.5, "lim_via": 25.0}
    mandos = {"Palanca": -0.5, "BAR": 2.0, "Interno": 0.5}
    base = {"sesion": "s", "gen": 1, "seq": 1, "simt": t, "datos": datos, "mandos": mandos}
    return Lectura(**{**base, **mas})  # pyright: ignore[reportArgumentType]


def mirar(*lecturas: Lectura, situacion: Situacion | None = None) -> EstadoMundo:
    m, mundo = MemoriaMundo(), None
    for x in lecturas:
        mundo, m = actualizar(normalizar(x, CAMPOS), x, situacion or Situacion(), m, P)
    assert mundo is not None
    return mundo


def test_normalizar_pasa_a_si_y_lo_que_falta_es_none() -> None:
    m = normalizar(lectura(), CAMPOS)
    assert m.valores["cilindro_pa"] == 200000
    assert normalizar(lectura(datos={"v": None}), CAMPOS).v_ms is None


@pytest.mark.parametrize("signo_v", [1, -1])
@pytest.mark.parametrize("signo_acel", [1, -1])
def test_la_frenada_sale_de_la_velocidad_y_no_de_la_aceleracion(
    signo_v: int, signo_acel: int
) -> None:
    """J46: la aceleración del juego cambia de signo con la cabina."""

    def con(t: float, v: float) -> Lectura:
        datos = {"v": v * signo_v, "acel": 0.5 * signo_acel, "lim_via": 25.0}
        return lectura(t, datos=datos)

    mundo = mirar(con(0.0, 10.0), con(0.1, 9.95), con(0.2, 9.9))
    assert mundo.v_ms == pytest.approx(9.9)
    assert mundo.decel_ms2 == pytest.approx(0.5)


def test_el_limite_es_el_menor_y_los_imposibles_no_cuentan() -> None:
    datos = {"v": 1.0, "lim_via": 40.0, "lim_senal": 20.0}
    assert normalizar(lectura(datos=datos), CAMPOS).limite_ms == 20
    assert normalizar(lectura(datos={"v": 1.0, "lim_via": 3.4e38}), CAMPOS).limite_ms is None
    carteles = (CartelLeido(1, 9.0, 300.0), CartelLeido(1, 13.0, 80.0), CartelLeido(1, -5.0, 10.0))
    m = normalizar(lectura(carteles=carteles), CAMPOS)
    assert [c.distancia for c in m.carteles] == [80, 300]


def test_un_hueco_empieza_los_filtros_de_nuevo() -> None:
    def con(t: float, v: float) -> Lectura:
        return lectura(t, datos={"v": v, "lim_via": 25.0})

    frena = con(0.0, 20.0), con(0.1, 19.95)
    assert mirar(*frena).decel_ms2 == pytest.approx(0.5)
    assert mirar(*frena, con(0.2, 19.85)).decel_ms2 == pytest.approx(0.625)
    tras_pausa = mirar(*frena, con(9.0, 12.0))
    assert (tras_pausa.decel_ms2, tras_pausa.dt_s) == (None, None)


def test_un_rojo_hay_que_verlo_tres_veces() -> None:
    def con(t: float, d: float, basico: int = 2) -> Lectura:
        return lectura(t, senales=(SenalLeida(1, basico, 3, d),))

    assert mirar(con(0, 300), con(0.1, 298)).rojo_m is None
    assert mirar(con(0, 300), con(0.1, 298), con(0.2, 296)).rojo_m == 296
    assert mirar(con(0, 300), con(0.1, 298, basico=0), con(0.2, 296)).rojo_m is None
    assert mirar(con(0, 300), con(0.1, 298), con(0.2, 900)).rojo_m is None


def test_el_estado_pro_solo_cuenta_sin_el_basico() -> None:
    assert es_rojo(SenalLeida(1, None, 3, 10.0))
    assert not es_rojo(SenalLeida(1, 1, 3, 10.0))


def test_la_cuesta_cuenta_coche_a_coche_y_solo_si_es_fuerte() -> None:
    s = Situacion(por_coche_pct=(1.0, 1.0, 0.5, 0.0))
    assert mirar(lectura(), situacion=s).resistencia_ms2 == pytest.approx(0.01 + 0.05)


def test_la_cuesta_que_viene_es_lo_que_cambia_respecto_a_la_de_ahora() -> None:
    s = Situacion(por_coche_pct=(0.0,) * 4, adelante_pct=((1.0, 1.0, 0.5, 0.0), (0.0,) * 4))
    assert mirar(lectura(), situacion=s).cuesta_adelante_ms2 == pytest.approx((0.05, 0.0))


def test_frena_el_tren_si_el_interno_pide_mas_tres_veces() -> None:
    solo = {"Palanca": -0.5, "Interno": 1.0}
    veces = [lectura(i / 10, mandos=solo) for i in range(3)]
    assert mirar(*veces[:2]).frena_el_tren == ()
    assert mirar(*veces).frena_el_tren == ("AWS",)
    assert mirar(*[lectura(i / 10) for i in range(5)]).frena_el_tren == ()
    assert mirar(lectura(mandos={})).faltan == ("palanca de freno",)


def test_un_interno_que_marca_mas_que_la_palanca_en_cada_muesca() -> None:
    """La 377/2: marca 0,4 · 0,6 · 0,9 con la palanca a 0,25 · 0,5 · 0,75."""
    s = FrenoInterno("freno", "Interno", ((0.25, 0.4), (0.5, 0.6), (0.75, 0.9), (1.0, 1.0)))
    for pide, marca in s.normal:
        assert not s.de_mas(marca, pide)
    assert not s.de_mas(0.6, 0.31)  # aflojando de 0,5 a 0,25: no cambia hasta llegar
    assert not s.de_mas(0.0, -0.5)  # con tracción
    assert s.de_mas(1.0, 0.75)
    assert s.de_mas(0.4, 0.0)
    assert s.de_mas(0.6, 0.25)
