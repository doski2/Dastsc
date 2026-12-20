"""El horario: cuánto se va tarde y cuánto freno se usa por eso (ADR 0008)."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from nexus5.config.carga import cargar
from nexus5.montaje import montar
from nexus5.nucleo.horario import (
    Horario,
    MemoriaHorario,
    Nivel,
    PerfilHorario,
    falta_s,
    mirar,
    retraso_s,
)
from nexus5.nucleo.lectura import CartelLeido
from nexus5.nucleo.medidas import Medidas
from nexus5.nucleo.mundo import Calidad, EstadoMundo, Parada, Situacion
from nexus5.situador import SinSituar

PERFIL = PerfilHorario(30.0, 120.0, 15.0, 0.45, 0.60, 0.85)
SIETE = 7 * 3600.0


def mundo(
    hora: float | None = SIETE,
    v: float = 20.0,
    limite: float = 20.0,
    distancia: float = 1000.0,
    a_las: float | None = SIETE + 100,
    carteles: tuple[CartelLeido, ...] = (),
    llenos: bool = False,
) -> EstadoMundo:
    valores = {} if hora is None else {"hora_s": hora}
    parada = Parada("Aston", distancia, 150.0, Calidad.BUENA, hora_s=a_las)
    return EstadoMundo(
        t_s=0.0,
        dt_s=0.1,
        v_ms=v,
        decel_ms2=0.0,
        resistencia_ms2=0.0,
        palanca=0.0,
        limite_ms=limite,
        rojo_m=None,
        situacion=Situacion(parada),
        frena_el_tren=(),
        longitud_m=144.0,
        medidas=Medidas(0.0, v, 0.0, limite, carteles, (), valores, llenos),
    )


def horario(m: EstadoMundo, antes: Nivel = Nivel.A_TIEMPO, frenando: bool = False) -> Horario:
    return mirar(m, PERFIL, MemoriaHorario(antes), frenando)[0]


def test_lo_que_falta_es_ir_al_limite_y_frenar_con_la_frenada_de_siempre() -> None:
    # A 20 m/s y 0,5 m/s²: frena en 400 m y 40 s; los 600 m de antes, en 30 s.
    assert falta_s(20, 1000, 20, 0.5) == pytest.approx(70)
    # Más despacio que el límite, se cuenta con llegar a él.
    assert falta_s(10, 1000, 20, 0.5) == pytest.approx(70)
    # Ya frenando: con la deceleración constante, el doble de lo que tardaría sin frenar.
    assert falta_s(10, 50, 20, 0.5) == pytest.approx(10)


def test_lo_que_falta_cuenta_los_carteles_hasta_la_parada() -> None:
    # 200 m a 10, y desde ahí a 20: 20 s; 400 m a 20 (20 s) y frenar desde 20 (40 s).
    assert falta_s(10, 1000, 10, 0.5, [(200, 20)]) == pytest.approx(80)
    # Los carteles de detrás de la parada no cuentan.
    assert falta_s(10, 1000, 10, 0.5, [(1200, 5)]) == pytest.approx(falta_s(10, 1000, 10, 0.5))
    # Un cartel de 5 a 900 m: a 20 hasta 600 m (30 s), frenando hasta 10 en el cartel (20 s); allí
    # baja a 5 al momento, 75 m a 5 (15 s) y frena desde 5 (10 s).
    assert falta_s(20, 1000, 20, 0.5, [(900, 5)]) == pytest.approx(30 + 20 + 15 + 10)


def test_arrancando_con_un_limite_alto_y_la_parada_cerca_no_sale_una_hora() -> None:
    # Bournville (sesión 41): a 1,2 m/s, 1713 m, 90 mph. Antes, 2·1713/1,2 = 2855 s.
    assert falta_s(1.2, 1713, 40.2, 0.45) == pytest.approx(math.sqrt(2 * 0.45 * 1713) / 0.45)


def test_pasado_un_cartel_cuenta_su_limite_aunque_la_via_aun_de_el_viejo() -> None:
    # Alvechurch (sesión 41): a 13,4 m/s, un cartel de 31,3 m/s a 14 m, y la parada a 4000 m.
    antes = mundo(v=13.4, limite=13.4, distancia=4000, carteles=(CartelLeido(1, 31.3, 14.0),))
    h, memoria = mirar(antes, PERFIL, MemoriaHorario(), False)
    # La punta lo pasa: el plugin lo quita, pero la vía sigue a 13,4 hasta que pasa la cola.
    despues = mundo(v=13.4, limite=13.4, distancia=3990)
    h2, memoria2 = mirar(despues, PERFIL, memoria, False)
    assert memoria2.limite_punta_ms == 31.3
    assert h.retraso_s is not None and h2.retraso_s is not None
    assert h2.retraso_s == pytest.approx(h.retraso_s, abs=2)
    # Sin recordarlo, 4 km a 13,4 m/s: más de 100 s más tarde.
    sin_recordar = retraso_s(despues, 0.45)
    assert sin_recordar is not None and sin_recordar > h.retraso_s + 100


def test_el_retraso_es_la_llegada_menos_el_horario() -> None:
    # 1000 m a 20 m/s con 0,45: frena en 444 m y 44,4 s; los 556 m de antes, en 27,8 s.
    assert retraso_s(mundo(), 0.45) == pytest.approx(72.2 - 100, abs=0.1)
    assert retraso_s(mundo(a_las=SIETE), 0.45) == pytest.approx(72.2, abs=0.1)


def test_el_servicio_puede_pasar_por_medianoche() -> None:
    m = mundo(hora=86400.0 - 30, a_las=10.0)
    assert retraso_s(m, 0.45) == pytest.approx(72.2 - 40, abs=0.1)


def test_sin_horario_sin_reloj_o_casi_parado_no_se_sabe() -> None:
    assert retraso_s(mundo(a_las=None), 0.45) is None
    assert retraso_s(mundo(hora=None), 0.45) is None
    assert retraso_s(mundo(v=0.5), 0.45) is None
    h = horario(mundo(a_las=None))
    assert (h.nivel, h.a_inicio_ms2, h.fuerte) == (Nivel.A_TIEMPO, 0.45, False)


def test_cada_nivel_cambia_cuando_empieza_a_frenar_y_si_vale_b3() -> None:
    a_tiempo = horario(mundo())
    assert (a_tiempo.nivel, a_tiempo.a_inicio_ms2, a_tiempo.fuerte) == (Nivel.A_TIEMPO, 0.45, False)
    tarde = horario(mundo(a_las=SIETE + 20))  # 52 s tarde
    assert (tarde.nivel, tarde.a_inicio_ms2, tarde.fuerte) == (Nivel.TARDE, 0.60, False)
    muy = horario(mundo(a_las=SIETE - 60))  # 132 s tarde
    assert (muy.nivel, muy.a_inicio_ms2, muy.fuerte) == (Nivel.MUY_TARDE, 0.85, True)


def test_para_bajar_de_nivel_hay_que_recuperar_algo_mas() -> None:
    veinte_tarde = mundo(a_las=SIETE + 52)  # 20 s tarde
    assert horario(veinte_tarde).nivel is Nivel.A_TIEMPO
    assert horario(veinte_tarde, Nivel.TARDE).nivel is Nivel.TARDE
    assert horario(mundo(a_las=SIETE + 62), Nivel.TARDE).nivel is Nivel.A_TIEMPO  # 10 s


def test_de_fabrica_se_busca_llegar_a_la_hora() -> None:
    # Sesión 42: con 30 s de margen, los retrasos se acumulaban de parada en parada.
    perfil = montar(cargar("class323"), SinSituar()).perfil_horario
    assert perfil is not None

    def nivel(tarde_s: float) -> Nivel:
        m = mundo(a_las=SIETE + 72.2 - tarde_s)
        return mirar(m, perfil, MemoriaHorario(), False)[0].nivel

    assert nivel(-2) is Nivel.A_TIEMPO
    assert nivel(2) is Nivel.TARDE
    assert nivel(12) is Nivel.MUY_TARDE


def test_mientras_frena_no_cambia_de_nivel() -> None:
    h = horario(mundo(a_las=SIETE - 60), Nivel.A_TIEMPO, frenando=True)
    assert h.nivel is Nivel.A_TIEMPO
    assert h.retraso_s == pytest.approx(132.2, abs=0.1)


def test_pasado_el_sitio_de_frenar_suave_no_baja_de_nivel() -> None:
    # Selly Oak (sesión 52): a 60 mph y 458 m hacen falta 0,79 m/s², más de lo que da B2, y esperar
    # para frenar con B3 había bajado el retraso de 18 a 5 s.
    cerca = mundo(v=26.9, limite=26.8, distancia=458, a_las=SIETE + 34)
    assert horario(cerca).nivel is Nivel.A_TIEMPO
    h = horario(cerca, Nivel.MUY_TARDE)
    assert (h.nivel, h.a_inicio_ms2, h.fuerte) == (Nivel.MUY_TARDE, 0.85, True)
    # Con sitio de sobra para frenar más suave, sí baja.
    lejos = mundo(v=26.9, limite=26.8, distancia=1500, a_las=SIETE + 100)
    assert horario(lejos, Nivel.MUY_TARDE).nivel is Nivel.A_TIEMPO


def test_un_rojo_o_un_cartel_cerca_tampoco_dejan_bajar_de_nivel() -> None:
    a_tiempo = mundo(v=20, distancia=5000, a_las=SIETE + 1000)
    assert horario(a_tiempo, Nivel.MUY_TARDE).nivel is Nivel.A_TIEMPO
    rojo = replace(a_tiempo, rojo_m=250.0)  # 0,8 m/s²
    assert horario(rojo, Nivel.MUY_TARDE).nivel is Nivel.MUY_TARDE
    cartel = mundo(
        v=20, distancia=5000, a_las=SIETE + 1000, carteles=(CartelLeido(1, 10.0, 190.0),)
    )  # 0,79 m/s²
    assert horario(cartel, Nivel.MUY_TARDE).nivel is Nivel.MUY_TARDE


def test_el_ultimo_cartel_que_se_ve_no_vale_para_los_kilometros_que_faltan() -> None:
    # Antes de Bromsgrove (sesión 52): entra en la lista un cartel de 20 mph, con 10 km más detrás.
    vistos = (CartelLeido(1, 31.3, 583.0), CartelLeido(1, 20.1, 4400.0))
    con_el_de_20 = (*vistos, CartelLeido(1, 8.9, 4600.0))

    def tarde(carteles: tuple[CartelLeido, ...], llenos: bool) -> float:
        m = mundo(v=19.0, limite=20.1, distancia=15000, carteles=carteles, llenos=llenos)
        r = retraso_s(m, 0.45)
        assert r is not None
        return r

    assert tarde(con_el_de_20, True) == pytest.approx(tarde(vistos, True), abs=10)
    # Si no hay más carteles, el último sí manda hasta la parada.
    assert tarde(con_el_de_20, False) > tarde(con_el_de_20, True) + 500
