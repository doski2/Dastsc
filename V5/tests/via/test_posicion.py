from __future__ import annotations

from nexus5.via.posicion import EnTesela, Punto, mundo, tile_de


def test_mundo_y_tile() -> None:
    # Posición inicial de la 323 en «2. [323] Morning Rush Hour» (Scenario.bin vía serz).
    x = mundo(-128, 972.256)
    assert x == -128 * 1024 + 972.256
    assert tile_de(x) == -128
    assert tile_de(mundo(135, 0.0)) == 135


def test_cruza_tiles_en_los_dos_sentidos() -> None:
    e = EnTesela((-128, 10), 972.0, 1000.0)
    assert e.punto == Punto(mundo(-128, 972.0), mundo(10, 1000.0))
    teselas: list[int] = []
    for nz in (1020.0, 4.0, 1018.0, 700.0, 300.0, 8.0, 1010.0):
        e = e.mover(972.0, nz)
        teselas.append(e.tesela[1])
    # Cruza hacia delante, vuelve, y sigue hacia atrás hasta cruzar otra vez.
    assert teselas == [10, 11, 10, 10, 10, 10, 9]
    assert e.punto == Punto(mundo(-128, 972.0), mundo(9, 1010.0))


def test_distancia() -> None:
    assert round(Punto(0, 0).distancia(Punto(3, 4)), 6) == 5.0
