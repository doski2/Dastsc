"""De deceleración a muesca (arquitectura.md § 7.1)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from nexus5.mando.curva.mando import MandoCurva, MemoriaCurva, PerfilCurva
from nexus5.montaje import afinar
from nexus5.nucleo.medidas import Medidas
from nexus5.nucleo.mundo import EstadoMundo, Situacion
from nexus5.nucleo.tipos import Decision, Modo

P = PerfilCurva(
    suelto=0.0,
    sentido=-1,
    bandas_ms=(0.0,),
    muescas=((-0.25, (0.4,)), (-0.5, (0.8,)), (-0.75, (1.2,))),
    apretar_ms3=0.8,
    soltar_ms3=0.4,
    a_confort_max_ms2=1.0,
)
MANDO = MandoCurva(P)


def mundo(
    palanca: float | None = 0.0,
    v: float = 20.0,
    t: float = 100.0,
    decel: float = 0.0,
    resistencia: float = 0.0,
    frena: tuple[str, ...] = (),
    dt: float | None = 0.1,
) -> EstadoMundo:
    medidas = Medidas(t, v, palanca, 30.0, (), ())
    return EstadoMundo(
        t, dt, v, decel, resistencia, palanca, 30.0, None, Situacion(), frena, 144.0, medidas
    )


def pide(a: float, modo: Modo = Modo.FRENAR) -> Decision:
    return Decision(modo, a, "")


@pytest.mark.parametrize(
    ("a", "resistencia", "posicion"),
    [(0.3, 0.0, -0.25), (0.45, 0.0, -0.5), (0.45, 0.1, -0.25), (0.3, -0.2, -0.5), (1.1, 0, -0.5)],
)
def test_la_muesca_mas_suave_que_llega_contando_la_cuesta(
    a: float, resistencia: float, posicion: float
) -> None:
    assert MANDO.mandar(pide(a), mundo(resistencia=resistencia), MemoriaCurva())[0] == posicion


def test_el_servicio_maximo_solo_para_apurar() -> None:
    assert MANDO.mandar(pide(1.1, Modo.APURAR), mundo(), MemoriaCurva())[0] == -0.75
    cap = MANDO.capacidad(mundo(), MemoriaCurva())
    assert (cap.a_minima_ms2, cap.a_confort_ms2, cap.a_max_ms2) == (0.4, 0.8, 1.2)


def test_no_cambia_de_muesca_por_poco_ni_muy_seguido() -> None:
    m = MemoriaCurva(muesca=0, cambio_s=90.0)
    assert MANDO.mandar(pide(0.44), mundo(-0.25), m)[0] == -0.25
    assert MANDO.mandar(pide(0.5), mundo(-0.25), m)[0] == -0.5
    reciente = replace(m, cambio_s=99.0)
    assert MANDO.mandar(pide(0.5), mundo(-0.25), reciente)[0] == -0.25
    assert MANDO.mandar(pide(1.1, Modo.APURAR), mundo(-0.25), reciente)[0] == -0.75


def test_suelta_lo_suyo_y_deja_la_palanca() -> None:
    posicion, m = MANDO.mandar(pide(0, Modo.LIBRE), mundo(-0.5), MemoriaCurva(1, 90.0))
    assert posicion == 0
    assert MANDO.mandar(pide(0, Modo.LIBRE), mundo(-0.5), m)[0] == 0  # aún no ha llegado
    posicion, m = MANDO.mandar(pide(0, Modo.LIBRE), mundo(0.0), m)
    assert (posicion, m.muesca) == (None, None)


def test_lo_que_no_es_suyo_no_lo_toca() -> None:
    assert MANDO.mandar(pide(0, Modo.LIBRE), mundo(-0.5), MemoriaCurva())[0] is None
    # Parado, el freno lo suelta el jugador (A2).
    parado = mundo(-0.5, v=0.0)
    assert MANDO.mandar(pide(0, Modo.LIBRE), parado, MemoriaCurva(1, 90.0))[0] is None
    # No está donde la dejó V5: la ha movido el jugador.
    assert MANDO.mandar(pide(0, Modo.LIBRE), mundo(-0.25), MemoriaCurva(1, 90.0))[0] is None


def test_tras_frenar_el_tren_quita_el_freno_que_dejo_v5() -> None:
    m = MemoriaCurva(1, 90.0)
    cede = Decision(Modo.CEDER, None, "")
    posicion, guardada = MANDO.mandar(cede, mundo(-0.5, frena=("AWS",)), m)
    assert (posicion, guardada.muesca) == (None, 1)
    assert MANDO.mandar(pide(0, Modo.LIBRE), mundo(-0.5), guardada)[0] == 0
    # Si cede ante el jugador, la palanca deja de ser suya.
    assert MANDO.mandar(cede, mundo(-0.5), m)[1].muesca is None


def test_sin_datos_o_parado_la_palanca_se_queda() -> None:
    m = MemoriaCurva(1, 90.0)
    assert MANDO.mandar(Decision(Modo.SIN_DATOS, None, ""), mundo(None), m)[0] == -0.5
    assert MANDO.mandar(pide(0, Modo.PARADO), mundo(-0.5, v=0.0), m)[0] == -0.5


def test_aprende_cuanto_frena_de_verdad() -> None:
    m = MemoriaCurva(1, 0.0, freno_ms2=0.8)
    for _ in range(100):
        _, m = MANDO.mandar(pide(0.7), mundo(-0.5, decel=0.64), m)
    assert m.factor == pytest.approx(0.8, abs=0.01)
    assert MANDO.capacidad(mundo(), m).a_confort_ms2 == pytest.approx(0.64, abs=0.01)


def test_el_retardo_depende_de_por_donde_va_el_freno() -> None:
    suelto = MANDO.capacidad(mundo(), MemoriaCurva())
    assert suelto.retardo_s == pytest.approx(0.65)  # media rampa (0,5) y lo que tarda la orden
    puesto = MANDO.capacidad(mundo(-0.5, decel=0.8), MemoriaCurva(1, 0.0, 0.8))
    assert (puesto.retardo_s, puesto.a_ahora_ms2) == (0, pytest.approx(0.8))
    assert MANDO.capacidad(mundo(-0.5, decel=0.8), MemoriaCurva()).frena_otro


def test_la_curva_puede_cambiar_con_la_velocidad() -> None:
    p = replace(P, bandas_ms=(5.0, 15.0), muescas=((-0.25, (0.6, 0.4)),))
    assert [p.frena(0, v) for v in (0, 10, 30)] == [0.6, pytest.approx(0.5), 0.4]


# ---------------------------------------------------------------- entre muescas

FINO = replace(
    P, muescas=tuple(afinar(P.muescas, 0.05)), enteras=frozenset(x for x, _ in P.muescas)
)
MANDO_FINO = MandoCurva(FINO)


def test_afinar_pone_posiciones_en_proporcion() -> None:
    assert [x for x, _ in FINO.muescas][:3] == [-0.25, -0.3, -0.35]
    assert FINO.muescas[-1] == (-0.75, (1.2,))
    assert dict(FINO.muescas)[-0.35][0] == pytest.approx(0.56)
    # Con un paso más grande que las muescas no hay nada que añadir.
    assert afinar(P.muescas, 0.5) == list(P.muescas)


def test_entre_muescas_pide_lo_justo_y_algo_mas() -> None:
    posicion, m = MANDO_FINO.mandar(pide(0.45), mundo(), MemoriaCurva())
    assert posicion == -0.35  # 0,56: con reserva para un freno más flojo de lo medido
    # Solo afloja cuando la de abajo basta.
    tarde = mundo(-0.35, t=200.0)
    assert MANDO_FINO.mandar(pide(0.5), tarde, m)[0] == -0.35
    assert MANDO_FINO.mandar(pide(0.40), tarde, m)[0] == -0.25


def test_la_frenada_final_empieza_sin_reserva() -> None:
    """Sesión 38: con reserva, la frenada final frenaba de más y volvía a soltar."""
    justo = Decision(Modo.FRENAR, 0.42, "", justo=True)
    assert MANDO_FINO.mandar(justo, mundo(), MemoriaCurva())[0] == -0.25
    assert MANDO_FINO.mandar(pide(0.42), mundo(), MemoriaCurva())[0] == -0.35


def test_se_planifica_con_las_muescas_de_verdad() -> None:
    cap = MANDO_FINO.capacidad(mundo(), MemoriaCurva())
    assert (cap.a_confort_ms2, cap.a_max_ms2) == (0.8, 1.2)  # 0007, A5
    assert cap.a_minima_ms2 == pytest.approx(0.4)
    assert MANDO_FINO.mandar(pide(0.95), mundo(), MemoriaCurva())[0] == -0.5


# ---------------------------------------------------------------- el freno del jugador


@pytest.mark.parametrize(
    ("palanca", "modo", "a"),
    [
        (-1.0, Modo.NO_LLEGA, 1.2),
        (-1.0, Modo.APURAR, 1.0),
        (-0.75, Modo.FRENAR, 0.45),
        (-0.5, Modo.FRENAR, 0.3),
    ],
)
def test_no_afloja_el_freno_del_jugador(palanca: float, modo: Modo, a: float) -> None:
    posicion, m = MANDO_FINO.mandar(pide(a, modo), mundo(palanca), MemoriaCurva())
    assert (posicion, m.muesca) == (None, None)


def test_si_el_jugador_frena_poco_v5_pone_lo_que_falta() -> None:
    assert MANDO_FINO.mandar(pide(0.5), mundo(-0.25), MemoriaCurva())[0] == -0.3


def test_una_emergencia_del_jugador_mientras_frena_el_tren_es_suya() -> None:
    suya = MemoriaCurva(muesca=0, cambio_s=90.0)
    cede = Decision(Modo.CEDER, None, "")
    _, m = MANDO_FINO.mandar(cede, mundo(-0.25, frena=("tren",)), suya)
    assert m.muesca == 0
    _, m = MANDO_FINO.mandar(cede, mundo(-1.0, frena=("tren",)), m)
    assert m.muesca is None
