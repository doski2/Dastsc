"""Ensayo en seco de un servicio y búsqueda de la tesela (R-01)."""

from __future__ import annotations

from pathlib import Path

import pytest

from nexus5.adaptadores.juego.escenario import leer_servicio
from nexus5.lab.ensayo import escribir_captura, locales, metros_hasta_la_tesela, simular
from nexus5.lab.itinerario import recorrer
from nexus5.via.geometria import Anden, Segmento, Tramo, TrozoDeAnden
from nexus5.via.itinerario import Etapa
from nexus5.via.red import Conexion, Red
from nexus5.via.servicio import Parada
from nexus5.via.tesela import Candidata, buscar_tesela

U = (0.8, 0.6)
"""Dirección de la vía: en diagonal, para que no se repita a sí misma cada 1024 m."""


def en(s: float) -> tuple[float, float]:
    return s * U[0], s * U[1]


def recta(x: float, z: float, largo: float, u: tuple[float, float] = U) -> Tramo:
    return Tramo([Segmento("cCurveStraight", largo, (x, z), u)])


def red() -> Red:
    """Una vía de 3 km; otra igual, 1024 m al norte, de solo 200 m; y una que cruza la vía
    (también desplazada 1024 m al norte) en el metro 2100."""
    x, z = en(2100)
    tramos = {
        "A": recta(0, 0, 1500),
        "B": recta(*en(1500), 1500),
        "falsa": recta(0, 1024, 200),
        "cruce": recta(x + 60, z + 1024 - 80, 200, (-0.6, 0.8)),
    }
    return Red(tramos, [[Conexion("A", 1), Conexion("B", 0)]])


def etapa(nombre: str, tramo: str, desde: float, hasta: float, paso: bool = False) -> Etapa:
    anden = Anden(nombre, [TrozoDeAnden(tramo, desde, hasta)], "Marker - platform")
    return Etapa(Parada(nombre, nombre, 0, 0, paso, "cPickUpPassengers"), anden)


def test_la_tesela_falsa_cae_al_salirse_de_la_via() -> None:
    la_red = red()
    candidatas: tuple[Candidata, ...] = ()
    for s in range(100, 200, 5):
        candidatas = buscar_tesela(la_red, candidatas, *en(s))
        assert len(candidatas) == 2
    for s in range(200, 215, 5):
        candidatas = buscar_tesela(la_red, candidatas, *en(s))
    assert [c.partida for c in candidatas] == [(0, 0)]


def test_la_tesela_falsa_cae_al_cruzar_la_via() -> None:
    la_red = red()
    antes = buscar_tesela(la_red, (), *en(2098.4))
    assert len(antes) == 2  # también sobre la vía que cruza
    despues = buscar_tesela(la_red, antes, *en(2101.6))
    assert [c.partida for c in despues] == [(0, 0)]
    # El mismo estado y el mismo ciclo dan siempre lo mismo: no se guarda nada por dentro.
    assert buscar_tesela(la_red, antes, *en(2101.6)) == despues


def test_sin_teselas_posibles_se_empieza_de_nuevo() -> None:
    la_red = red()
    antes = buscar_tesela(la_red, (), *en(100))
    fuera = buscar_tesela(la_red, antes, 500.0, 20.0)  # un salto: ninguna está en la vía
    assert fuera == ()
    assert len(buscar_tesela(la_red, fuera, *en(300))) == 1


def test_ensayo_de_punta_a_punta(tmp_path: Path) -> None:
    lista = [
        etapa("Uno", "A", 300, 450),
        etapa("Dos", "A", 1200, 1350),
        etapa("Paso", "B", 400, 420, paso=True),
        etapa("Tres", "B", 900, 1050),
        etapa("Vuelta", "A", 600, 750),
    ]
    la_red = red()
    puntos, trayectos = simular(la_red, en(100), lista)
    # La punta queda a 5 m del final y el punto del tren, 12 m más atrás.
    assert trayectos[0].metros == pytest.approx(450 - 17 - 100)
    assert trayectos[1].metros == pytest.approx(900)
    assert [t.cambio_de_sentido for t in trayectos] == [False, False, False, False, True]
    assert max(abs(c) for p in locales(puntos) for c in p) <= 800
    n, metros = metros_hasta_la_tesela(la_red, locales(puntos), 0)
    assert n == 2
    assert metros is not None
    assert 90 <= metros <= 110

    captura = tmp_path / "e.jsonl"
    escribir_captura(puntos, captura)
    texto = "\n".join(recorrer(captura, lista, la_red))
    assert texto.count("parada hecha: +58.0 m") == 4 - 1  # la última no llega a arrancar
    assert "5. Vuelta" in texto


def test_sin_camino() -> None:
    puntos, trayectos = simular(red(), en(100), [etapa("Lejos", "falsa", 50, 150)])
    assert puntos == []
    assert trayectos[0].metros is None


def test_velocidad_minima_es_paso(tmp_path: Path) -> None:
    """«CP Avenue» del Acela: `Waypoint` 0 pero `MinSpeed` 1."""

    def objetivo(nombre: str, minima: int) -> str:
        return (
            f"<cStopAtDestinations><T><cDriverInstructionTarget><DisplayName>{nombre}</DisplayName>"
            f"<Waypoint>0</Waypoint><MinSpeed>{minima}</MinSpeed>"
            "</cDriverInstructionTarget></T></cStopAtDestinations>"
        )

    xml = tmp_path / "Scenario.xml"
    xml.write_text(
        "<r><cConsist><cDriver><PlayerDriver>1</PlayerDriver><cDriverInstructionContainer>"
        f"<DriverInstruction>{objetivo('CP Avenue', 1)}{objetivo('Loop', 0)}</DriverInstruction>"
        "</cDriverInstructionContainer></cDriver></cConsist></r>",
        encoding="utf-8",
    )
    assert [p.paso for p in leer_servicio(xml).paradas] == [True, False]
