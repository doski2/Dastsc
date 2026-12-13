"""Qué objetivos propone cada política (arquitectura.md § 4)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from nexus5.nucleo.lectura import CartelLeido
from nexus5.nucleo.medidas import Medidas
from nexus5.nucleo.mundo import Calidad, EstadoMundo, Parada, Situacion
from nexus5.politicas.anden import Anden
from nexus5.politicas.avisos import Avisos
from nexus5.politicas.cartel import Cartel
from nexus5.politicas.limite import Limite
from nexus5.politicas.senal import Senal


def mundo(
    v: float | None = 20.0,
    limite: float | None = 25.0,
    carteles: tuple[CartelLeido, ...] = (),
    rojo: float | None = None,
    parada: Parada | None = None,
    resistencia: float = 0.0,
    longitud: float | None = 144.0,
    aws: float = 0.0,
    frena: tuple[str, ...] = (),
) -> EstadoMundo:
    medidas = Medidas(0.0, v, 0.0, limite, carteles, (), {"aws_aviso": aws})
    return EstadoMundo(
        t_s=0.0,
        dt_s=0.1,
        v_ms=v,
        decel_ms2=0.0,
        resistencia_ms2=resistencia,
        palanca=0.0,
        limite_ms=limite,
        rojo_m=rojo,
        situacion=Situacion(parada),
        frena_el_tren=frena,
        longitud_m=longitud,
        medidas=medidas,
    )


def anden(fin: float = 500.0, largo: float = 160.0, calidad: Calidad = Calidad.BUENA) -> Parada:
    return Parada("Aston", fin, largo, calidad)


def test_un_objetivo_por_cartel_mas_lento() -> None:
    carteles = tuple(CartelLeido(2, v, d) for v, d in ((30.0, 100.0), (15.0, 400.0), (9.0, 700.0)))
    objetivos = Cartel(10.0, 0.22).proponer(mundo(carteles=carteles)).objetivos
    assert [(o.v_ms, o.distancia_m, o.margen_m) for o in objetivos] == [(15, 400, 10), (9, 700, 10)]
    assert not any(o.mantener for o in objetivos)


def test_casi_al_limite_de_un_cartel_solo_alarga() -> None:
    m = mundo(v=15.1, carteles=(CartelLeido(2, 15.0, 100.0),))
    assert Cartel(10.0, 0.22).proponer(m).objetivos[0].mantener


def test_limite_vigente() -> None:
    p = Limite(0.22)
    assert p.proponer(mundo(v=25.0)).objetivos == ()
    assert p.proponer(mundo(v=25.1)).objetivos[0].mantener
    o = p.proponer(mundo(v=25.3)).objetivos[0]
    assert (o.mantener, o.a_ms2) == (False, pytest.approx(0.15))
    assert p.proponer(mundo(v=30.0)).objetivos[0].a_ms2 == pytest.approx(1.0)


def test_cuesta_abajo_baja_un_poco_mas() -> None:
    assert Limite(0.22).proponer(mundo(v=24.0)).objetivos == ()
    assert Limite(0.22).proponer(mundo(v=24.0, resistencia=-0.1)).objetivos[0].mantener


def test_rojo() -> None:
    assert Senal(20.0).proponer(mundo()).objetivos == ()
    o = Senal(20.0).proponer(mundo(rojo=300.0)).objetivos[0]
    assert (o.distancia_m, o.margen_m, o.es_parada) == (300, 20, True)


@pytest.mark.parametrize(("rojo", "margen"), [(600.0, 20.0), (512.0, 12.0), (502.0, 5.0)])
def test_un_rojo_al_final_del_anden_no_impide_parar_en_el(rojo: float, margen: float) -> None:
    o = Senal(20.0).proponer(mundo(rojo=rojo, parada=anden())).objetivos[0]
    assert o.margen_m == margen


def test_anden() -> None:
    o = Anden(5.0).proponer(mundo(parada=anden())).objetivos[0]
    assert (o.distancia_m, o.margen_m, o.clave) == (500, 5, "Aston")
    justo = Anden(5.0).proponer(mundo(parada=anden(largo=150.0))).objetivos[0]
    assert justo.margen_m == 3


@pytest.mark.parametrize(
    ("caso", "aviso"),
    [
        (mundo(parada=anden(largo=51.0)), "no cabe"),
        (mundo(parada=anden(calidad=Calidad.DUDOSA)), "dudosa"),
        (mundo(parada=anden(), longitud=None), "longitud"),
    ],
)
def test_si_no_se_fia_la_parada_es_del_jugador(caso: EstadoMundo, aviso: str) -> None:
    p = Anden(5.0).proponer(caso)
    assert p.objetivos == ()
    assert aviso in p.avisos[0]


def test_las_de_paso_no_son_paradas() -> None:
    de_paso = Parada("Vía 2", 500.0, 160.0, Calidad.BUENA, de_paso=True)
    assert Anden(5.0).proponer(mundo(parada=de_paso)).objetivos == ()
    assert Anden(5.0).proponer(mundo()).objetivos == ()


def test_sin_velocidad_o_sin_limite_no_proponen_nada() -> None:
    cartel = (CartelLeido(2, 15.0, 100.0),)
    assert Cartel(10.0, 0.2).proponer(mundo(v=None, carteles=cartel)).objetivos == ()
    assert Limite(0.2).proponer(mundo(limite=None)).objetivos == ()


def test_avisos() -> None:
    avisos = Avisos().proponer(mundo(aws=1.0, frena=("hombre muerto",))).avisos
    assert avisos == ("AWS: púlsalo", "está frenando el tren: hombre muerto")
    m = mundo()
    m = replace(m, medidas=replace(m.medidas, valores={"hombre_muerto": 1.0}))
    assert Avisos().proponer(m).avisos == ("hombre muerto: contesta",)
