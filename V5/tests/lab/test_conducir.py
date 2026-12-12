"""V5 conduce por una red con desvío, curva y un tramo dibujado al revés, con lo que da el juego."""

from __future__ import annotations

import pytest

from nexus5.config.carga import cargar
from nexus5.lab.conducir import conducir, informe, recorrer
from nexus5.via.geometria import Anden, Segmento, Tramo, TrozoDeAnden
from nexus5.via.itinerario import Etapa
from nexus5.via.red import Conexion, Red
from nexus5.via.servicio import Parada

U = (0.8, 0.6)


def red() -> Red:
    a = Segmento("cCurveStraight", 1500, (0.0, 0.0), U)
    b = Segmento("cCurveStraight", 2000, (3500 * U[0], 3500 * U[1]), (-U[0], -U[1]))
    c = Segmento("cCurveArc", 900, a.punto(1500), U, 0.0005)
    tramos = {"A": Tramo([a]), "B": Tramo([b]), "C": Tramo([c])}
    return Red(tramos, [[Conexion("A", 1), Conexion("B", 1), Conexion("C", 0)]])


def etapa(nombre: str, tramo: str, desde: float, hasta: float, paso: bool = False) -> Etapa:
    anden = Anden(nombre, [TrozoDeAnden(tramo, desde, hasta)], "Marker - platform")
    return Etapa(Parada(nombre, nombre, 0, 0, paso, "cPickUpPassengers"), anden)


LISTA = [
    etapa("Salida", "A", 50, 220),
    etapa("Uno", "A", 900, 1070),
    etapa("Paso", "B", 1800, 1820, paso=True),
    etapa("Dos", "B", 700, 870),
    etapa("Vuelta", "A", 600, 770),
]


def test_para_en_todos_los_andenes() -> None:
    la_red = red()
    cargado = cargar("class323", sesion={"longitud_m": 144.2})
    c = conducir(cargado, la_red, LISTA, (100 * U[0], 100 * U[1]), 50.0, False)
    assert [n for n, _ in c.resultado.paradas] == ["Uno", "Dos"]
    for _, error in c.resultado.paradas:
        assert error is not None
        assert abs(error) <= 2.0
    assert set(c.calidades) == {"buena"}
    assert c.error_max_m < 0.5
    assert c.recorrido.cambia_de_sentido == "Vuelta"
    assert "Dos: " in informe(c)


def test_recorrido_por_tramos() -> None:
    r = recorrer(red(), (100 * U[0], 100 * U[1]), LISTA, 12.0)
    # De la punta en el final de «Salida» (220) al final de «Dos» (a 700 del final de B).
    assert r.paradas[-1][1] == pytest.approx(1500 + 1300 - 220)
    assert r.en(0.0).d == pytest.approx(208)
    assert (r.en(1500.0).tramo, r.en(1500.0).sentido) == ("B", -1)
