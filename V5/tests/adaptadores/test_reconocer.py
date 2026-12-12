"""Qué escenario está cargado, por la hora y el número de vehículo (R-09)."""

from __future__ import annotations

from pathlib import Path

import pytest

from nexus5.adaptadores.juego import reconocer
from nexus5.adaptadores.juego.reconocer import Huella, SinEscenario, buscar, numero
from nexus5.via.posicion import Punto
from nexus5.via.servicio import Parada, Servicio


class Juego:
    """Una carpeta de rutas, y lo que se leería de cada `Scenario.bin`."""

    def __init__(self, raiz: Path) -> None:
        self.raiz = raiz
        self.servicios: dict[str, Servicio] = {}

    def escenario(
        self,
        nombre: str,
        hora: float,
        rv: str,
        paradas: tuple[str, ...] = ("Uno",),
        punto: Punto | None = None,
        empaquetado: bool = False,
    ) -> None:
        carpeta = self.raiz / "ruta" / "Scenarios" / nombre
        carpeta.mkdir(parents=True)
        xml = f'<cScenarioProperties><StartTime d:type="sFloat32">{hora}</StartTime>'
        (carpeta / "ScenarioProperties.xml").write_text(xml, encoding="utf-8")
        if not empaquetado:
            (carpeta / "Scenario.bin").write_bytes(b"")
        lista = [Parada(p, p, 0, 0, False, "cPickUpPassengers") for p in paradas]
        self.servicios[nombre] = Servicio(nombre, hora, [rv, "999"], "", "", punto, None, lista)


@pytest.fixture
def juego(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Juego:
    j = Juego(tmp_path)

    def servicio_de(carpeta: Path) -> Servicio | None:
        return j.servicios.get(carpeta.name)

    monkeypatch.setattr(reconocer, "servicio_de", servicio_de)
    return j


def nombre(juego: Juego, huella: Huella) -> str:
    return buscar(huella, juego.raiz).carpeta.name


def test_por_hora_y_vehiculo(juego: Juego) -> None:
    juego.escenario("a", 25_800, "323221_64021")
    juego.escenario("b", 25_800, "323219_64019")
    juego.escenario("c", 29_580, "323221_64021")
    huella = Huella.de(25_861.4, 60.0, "323221_64021;Dest=24", None, None)
    hallado = buscar(huella, juego.raiz)
    assert hallado.carpeta.name == "a"
    assert hallado.ruta.name == "ruta"


def test_pasada_la_medianoche(juego: Juego) -> None:
    juego.escenario("noche", 86_100, "1")
    assert nombre(juego, Huella.de(300.0, 600.0, "1", None, None)) == "noche"


def test_las_copias_valen_igual(juego: Juego) -> None:
    juego.escenario("a", 100, "1")
    juego.escenario("a2", 100, "1")
    assert nombre(juego, Huella(100.0, "1")) in ("a", "a2")


def test_desempata_por_donde_esta_el_tren(juego: Juego) -> None:
    juego.escenario("a", 100, "1", ("Uno",), Punto(5000.0, 2000.0))
    juego.escenario("b", 100, "1", ("Dos",), Punto(5300.0, 2000.0))
    with pytest.raises(SinEscenario, match="pueden ser varios: a, b"):
        buscar(Huella(100.0, "1"), juego.raiz)
    # 5300 = 5 · 1024 + 180; el juego puede contarlo desde otro origen.
    assert nombre(juego, Huella(100.0, "1", 180.0 - 1024, 2000.0 - 1024)) == "b"
    with pytest.raises(SinEscenario, match="varios"):
        buscar(Huella(100.0, "1", 600.0, 600.0), juego.raiz)


def test_si_no_hay_ninguno_dice_que_ha_buscado(juego: Juego) -> None:
    juego.escenario("a", 29_580, "1")
    juego.escenario("b", 29_580, "2", empaquetado=True)
    with pytest.raises(SinEscenario, match=r"a las 08:13 con el vehículo 2; 1 de esa hora están"):
        buscar(Huella(29_580.0, "2"), juego.raiz)


def test_numero_sin_destino() -> None:
    assert numero(" 323219_64019;Dest=6") == "323219_64019"


def test_un_escenario_ilegible_no_es_el_que_se_busca(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("NEXUS5_DATOS", str(tmp_path / "datos"))
    carpeta = tmp_path / "ruta" / "Scenarios" / "x"
    destino = tmp_path / "datos" / "serz" / "ruta" / "x"
    for c in (carpeta, destino):
        c.mkdir(parents=True)
    (carpeta / "Scenario.bin").write_bytes(b"")
    (destino / "Scenario.xml").write_text("<nada/>", encoding="utf-8")
    assert reconocer.servicio_de(carpeta) is None
