"""El árbitro: gana lo que más freno pide (arquitectura.md § 5)."""

from __future__ import annotations

import math

import pytest

from nexus5.nucleo.arbitro import (
    MemoriaArbitro,
    PerfilArbitro,
    decidir,
    necesaria,
    para_con_el_minimo,
)
from nexus5.nucleo.tipos import Capacidad, Decision, Modo, Objetivo, Propuesta

CAP = Capacidad(0.38, 0.76, 1.13, retardo_s=0.0, a_ahora_ms2=0.0)
PERFIL = PerfilArbitro(0.45)
FRENANDO = MemoriaArbitro(frenando=True, activos=frozenset({("prueba", "A")}))


def objetivo(distancia: float, v: float = 0.0, clave: str = "A", **mas: object) -> Objetivo:
    return Objetivo("prueba", clave, clave, v, distancia, **mas)  # pyright: ignore[reportArgumentType]


def decision(
    v: float | None,
    *objetivos: Objetivo,
    cap: Capacidad = CAP,
    memoria: MemoriaArbitro | None = None,
    frena: tuple[str, ...] = (),
) -> Decision:
    propuesta = Propuesta("prueba", objetivos)
    return decidir(v, [propuesta], cap, PERFIL, memoria or MemoriaArbitro(), frena)[0]


def test_la_cuenta_descuenta_margen_y_retardo() -> None:
    assert necesaria(20, 0, 400, 0, CAP) == pytest.approx(0.5)
    assert necesaria(20, 0, 405, 5, CAP) == pytest.approx(0.5)
    lento = Capacidad(0.38, 0.76, 1.13, retardo_s=1.0, a_ahora_ms2=0.0)
    assert necesaria(20, 0, 420, 0, lento) == pytest.approx(0.5)
    assert necesaria(10, 12, 50, 0, CAP) == 0
    assert math.isinf(necesaria(10, 0, 0, 0, CAP))


def test_si_lo_que_ya_frena_basta_no_cuenta_el_retardo() -> None:
    frenando = Capacidad(0.38, 0.76, 1.13, retardo_s=2.0, a_ahora_ms2=0.7)
    assert necesaria(1, 0, 2, 0, frenando) == pytest.approx(0.25)


def test_gana_el_que_mas_pide_y_no_el_mas_cercano() -> None:
    d = decision(30, objetivo(300, 28, "cerca"), objetivo(700, 0, "lejos"))
    assert d.modo is Modo.FRENAR
    assert d.motivo == "lejos"


def test_empezar_y_soltar_tienen_umbrales_distintos() -> None:
    o = objetivo(571)  # pide 0,35
    assert decision(20, o).modo is Modo.LIBRE
    assert decision(20, o, memoria=FRENANDO).modo is Modo.FRENAR
    assert decision(20, objetivo(1250), memoria=FRENANDO).modo is Modo.LIBRE


def test_una_frenada_no_se_alarga_por_algo_que_aun_esta_lejos() -> None:
    """Sesión 33: frenaba por el límite y siguió, muy suave, para un andén a 870 m."""
    limite = objetivo(0, 20, "A", a_ms2=0.15)
    lejos, relevo = objetivo(870, 0, "B"), objetivo(560, 0, "B")  # piden 0,23 y 0,36
    d = decision(20.3, limite, lejos, memoria=FRENANDO)
    assert (d.motivo, d.a_ms2) == ("A", 0.15)
    assert d.ganador is not None
    assert d.ganador.objetivo is limite  # si el jugador toma la palanca, cede esta y no el andén
    assert decision(20, lejos, memoria=FRENANDO).modo is Modo.LIBRE
    assert decision(20, relevo, memoria=FRENANDO).modo is Modo.FRENAR


def test_con_poco_freno_se_empieza_antes_del_umbral() -> None:
    cuesta_abajo = Capacidad(0.05, 0.40, 0.8, retardo_s=0.0, a_ahora_ms2=0.0)
    assert decision(20, objetivo(520), cap=cuesta_abajo).modo is Modo.FRENAR


def test_apurar_y_no_llegar() -> None:
    assert decision(20, objetivo(250)).modo is Modo.APURAR
    d = decision(20, objetivo(150))
    assert (d.modo, d.a_ms2) == (Modo.NO_LLEGA, CAP.a_max_ms2)


def test_muy_tarde_se_planifica_con_el_servicio_maximo() -> None:
    """ADR 0008: lo que con B2 sería apurar, con B3 es la frenada normal."""
    fuerte = PerfilArbitro(0.85, fuerte=True)
    o = objetivo(230)  # pide 0,87
    d = decidir(20, [Propuesta("prueba", (o,))], CAP, fuerte, MemoriaArbitro())[0]
    assert (d.modo, d.fuerte) == (Modo.FRENAR, True)
    assert decision(20, o).modo is Modo.APURAR


def test_comerse_el_margen_no_es_apurar() -> None:
    d = decision(20, objetivo(275, margen_m=40.0))
    assert (d.modo, d.a_ms2) == (Modo.FRENAR, CAP.a_confort_ms2)


def test_de_apurar_se_vuelve_con_holgura() -> None:
    o = objetivo(275)  # el límite pide 0,73
    assert decision(20, o, memoria=MemoriaArbitro(True, True)).modo is Modo.APURAR
    assert decision(20, o, memoria=FRENANDO).modo is Modo.FRENAR


def test_cerca_del_punto_no_se_suelta() -> None:
    # A 1 m/s y 3 m pide 0,17, por debajo de soltar; pero el freno más suave ya para en 1,3 m.
    assert decision(1, objetivo(3), memoria=FRENANDO).modo is Modo.FRENAR
    assert decision(1, objetivo(8), memoria=FRENANDO).modo is Modo.LIBRE
    assert decision(1, objetivo(3)).modo is Modo.LIBRE
    assert decision(1, objetivo(1.5)).modo is Modo.FRENAR


def test_la_parada_con_el_freno_mas_suave_suelta_antes_de_llegar() -> None:
    """Sesión 38: el freno más suave paraba antes, así que soltaba y volvía a frenar al final."""
    # A 8 m/s el freno más suave para en 84 m: a 120 m, sobran 31.
    o = objetivo(120, margen_m=5.0)
    d, m = decidir(8, [Propuesta("prueba", (o,))], CAP, PERFIL, FRENANDO)
    assert d.modo is Modo.LIBRE
    assert m.final == ("prueba", "A")


def test_suelto_hasta_el_final_frena_justo_y_ya_no_suelta() -> None:
    final = MemoriaArbitro(final=("prueba", "A"))
    assert decision(8, objetivo(95, margen_m=5.0), memoria=final).modo is Modo.LIBRE
    d = decision(8, objetivo(89.5, margen_m=5.0), memoria=final)
    assert (d.modo, d.justo) == (Modo.FRENAR, True)
    assert d.motivo == "A: hasta parar"
    assert d.a_ms2 == CAP.a_minima_ms2  # el más suave: con más, soltaba enseguida (sesión 40)
    puesto = MemoriaArbitro(True, activos=frozenset({("prueba", "A")}), final=("prueba", "A"))
    # A 5 m/s para en 33 m: con 2 m de menos sigue frenando; con 12, suelta.
    assert decision(5, objetivo(39, margen_m=5.0), memoria=puesto).modo is Modo.FRENAR
    assert decision(5, objetivo(50, margen_m=5.0), memoria=puesto).modo is Modo.LIBRE
    # Mientras el freno entra o a paso de hombre, no suelta.
    entrando = Capacidad(0.38, 0.76, 1.13, retardo_s=0.3, a_ahora_ms2=0.2)
    assert decision(5, objetivo(50, margen_m=5.0), cap=entrando, memoria=puesto).modo is Modo.FRENAR
    assert decision(1, objetivo(10, margen_m=5.0), memoria=puesto).modo is Modo.FRENAR


def test_donde_para_con_el_freno_mas_suave_cuenta_la_cuesta_que_viene() -> None:
    """Sesión 40: con 0,04 m/s² más de cuesta, la parada se movía 9 m y soltaba."""
    assert para_con_el_minimo(8, CAP) == pytest.approx(64 / 0.76)
    subiendo = Capacidad(0.38, 0.76, 1.13, 0.0, 0.0, cuesta_adelante_ms2=(0.04,) * 16)
    # Los primeros 10 m, con la cuesta de ahora; después, con 0,04 más.
    assert para_con_el_minimo(8, subiendo) == pytest.approx(10 + (32 - 3.8) / 0.42)


def test_la_frenada_final_cuenta_el_retardo_hasta_el_freno_mas_suave() -> None:
    """Sesión 40: con el retardo hasta B2 empezaba antes de tiempo y soltaba al entrar B1."""
    hasta_b2 = Capacidad(0.38, 0.76, 1.13, retardo_s=0.75, a_ahora_ms2=0.0)
    hasta_b1 = Capacidad(0.38, 0.76, 1.13, 0.75, 0.0, retardo_minima_s=0.25)
    assert para_con_el_minimo(8, hasta_b2) - para_con_el_minimo(8, hasta_b1) == pytest.approx(4)


def test_cerca_de_la_parada_no_empieza_un_freno_que_luego_soltaria() -> None:
    """Sesión 40: la regla de siempre frenaba a menos de 150 m y la frenada final lo soltaba."""
    fuerte = Capacidad(0.5, 0.76, 1.13, retardo_s=0.0, a_ahora_ms2=0.0)
    # Pide 0,46, más que el umbral; pero con el freno más suave pararía 6 m antes.
    d, m = decidir(
        8, [Propuesta("prueba", (objetivo(75, margen_m=5.0),))], fuerte, PERFIL, MemoriaArbitro()
    )
    assert d.modo is Modo.LIBRE
    assert m.final == ("prueba", "A")


def test_la_parada_que_se_hacia_asi_no_la_cambia_un_rojo_detras() -> None:
    puesto = MemoriaArbitro(True, activos=frozenset({("prueba", "A")}), final=("prueba", "A"))
    rojo = objetivo(9000, clave="rojo")
    d = decision(5, objetivo(39, margen_m=5.0), rojo, memoria=puesto)
    assert (d.modo, d.motivo) == (Modo.FRENAR, "A: hasta parar")


def test_un_objetivo_de_mantener_no_empieza_la_frenada() -> None:
    o = objetivo(0, a_ms2=0.2, mantener=True)
    assert decision(20, o).modo is Modo.LIBRE
    assert decision(20, o, memoria=FRENANDO).modo is Modo.FRENAR


def test_pasarse_del_limite_frena_aunque_otro_pida_mas_sin_llegar_al_umbral() -> None:
    d = decision(20, objetivo(1000), objetivo(0, clave="límite", a_ms2=0.15))
    assert (d.modo, d.a_ms2, d.motivo) == (Modo.FRENAR, 0.15, "límite")


def test_parado_en_el_objetivo_y_parado_sin_mas() -> None:
    assert decision(0, objetivo(5), memoria=FRENANDO).modo is Modo.PARADO
    assert decision(0, objetivo(5)).modo is Modo.LIBRE


def test_si_el_jugador_ya_frena_bastante_no_se_mete() -> None:
    otro = Capacidad(0.38, 0.76, 1.13, retardo_s=0.0, a_ahora_ms2=0.55, frena_otro=True)
    assert decision(20, objetivo(400), cap=otro).modo is Modo.LIBRE
    assert decision(20, objetivo(300), cap=otro).modo is Modo.FRENAR


def test_sin_velocidad_y_con_el_tren_frenando_solo() -> None:
    assert decision(None, objetivo(100)).modo is Modo.SIN_DATOS
    sin_palanca = decidir(20, [], CAP, PERFIL, MemoriaArbitro(), palanca_leida=False)[0]
    assert sin_palanca.modo is Modo.SIN_DATOS
    d = decision(20, objetivo(100), frena=("AWS",))
    assert (d.modo, d.a_ms2) == (Modo.CEDER, None)
