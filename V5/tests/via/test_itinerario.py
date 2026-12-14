"""Parada siguiente del servicio sobre una red de prueba (dos tramos rectos seguidos)."""

from __future__ import annotations

import pytest

from nexus5.via.geometria import Anden, Segmento, Tramo, TrozoDeAnden
from nexus5.via.itinerario import Estado, Etapa, etapas, seguir
from nexus5.via.red import Conexion, PosicionEnVia, Red
from nexus5.via.servicio import Parada, Servicio


def red_recta() -> Red:
    """A (0→300 m hacia +X) y B (300→600 m) seguidos."""
    tramos = {
        "A": Tramo([Segmento("cCurveStraight", 300, (0.0, 0.0), (1.0, 0.0))]),
        "B": Tramo([Segmento("cCurveStraight", 300, (300.0, 0.0), (1.0, 0.0))]),
    }
    nodos = [[Conexion("A", 0)], [Conexion("A", 1), Conexion("B", 0)], [Conexion("B", 1)]]
    return Red(tramos, nodos)


def parada(nombre: str, paso: bool = False) -> Parada:
    return Parada(nombre, nombre, 0.0, 0.0, paso, "cPickUpPassengers")


ANDENES = {
    "S": Anden("S", [TrozoDeAnden("A", 50, 150)], "Marker - platform"),
    "W": Anden(
        "W", [TrozoDeAnden("A", 280, 300), TrozoDeAnden("B", 0, 20)], "Marker - destination"
    ),
    "T": Anden("T", [TrozoDeAnden("B", 100, 200)], "Marker - platform"),
}


def lista() -> list[Etapa]:
    servicio = Servicio("prueba", 0, [], "", "", None, None)
    servicio.paradas.extend([parada("S"), parada("X"), parada("W", paso=True), parada("T")])
    return etapas(servicio, ANDENES)


def test_etapas_sin_marcador() -> None:
    assert [e.anden is None for e in lista()] == [False, True, False, False]


def test_la_hora_del_horario_es_la_del_juego() -> None:
    """`DueTime` cuenta desde el inicio del escenario; el plugin da la hora del juego (ADR 0008)."""
    servicio = Servicio("prueba", 86000.0, [], "", "", None, None)
    servicio.paradas.extend(
        [
            Parada("S", "S", 300.0, 30.0, False, "cPickUpPassengers"),
            Parada("T", "T", 0.0, 10.0, True, "cStopAtDestinations"),
            Parada("U", "U", 600.0, 30.0, False, "cPickUpPassengers"),
        ]
    )
    assert [e.hora_s for e in etapas(servicio, ANDENES)] == [86300.0, None, 200.0]


def test_parada_corta_no_cuenta_y_larga_si() -> None:
    la_red, t = red_recta(), 0.0
    estado: Estado | None = None

    def ir(tramo: str, d: float, v: float, segundos: float = 1.0) -> int:
        nonlocal t, estado
        t += segundos
        estado = seguir(lista(), la_red, estado, PosicionEnVia(tramo, d, 1, 0.0), v, t)
        return estado.indice

    estado = seguir(lista(), la_red, None, PosicionEnVia("A", 10, 1, 0.0), 10.0, t)
    assert estado.indice == 0
    assert estado.hasta is not None
    assert estado.hasta.entrada == pytest.approx(40)
    # Arrimarse 5 s no es parar.
    assert ir("A", 120, 0.0) == 0
    assert ir("A", 120, 0.0, 5) == 0
    assert ir("A", 130, 2.0) == 0
    # 30 s parado con el centro del primer coche en el andén, sí; «X» no tiene marcador y se salta.
    assert ir("A", 140, 0.0) == 0
    assert ir("A", 140, 0.0, 30) == 0
    assert ir("A", 145, 2.0) == 2
    # El punto de paso queda hecho al dejarlo atrás.
    assert ir("B", 10, 15.0) == 2
    assert ir("B", 25, 15.0) == 3
    # Pasado del final de T menos de 100 m, todavía cuenta como parada siguiente.
    assert ir("B", 230, 15.0) == 3
    assert ir("B", 299, 15.0) == 3


def test_empieza_a_mitad_de_servicio() -> None:
    estado = seguir(lista(), red_recta(), None, PosicionEnVia("B", 30, 1, 0.0), 15.0, 0.0)
    assert estado.indice == 3
    assert estado.hasta is not None
    assert estado.hasta.entrada == pytest.approx(70)
