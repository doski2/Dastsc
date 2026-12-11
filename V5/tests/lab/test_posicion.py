from __future__ import annotations

from nexus5.lab.posicion import Punto, Seguidor, SeguidorTile, mundo, tile_de


def test_mundo_y_tile() -> None:
    # Posición inicial de la 323 en «2. [323] Morning Rush Hour» (Scenario.bin vía serz).
    x = mundo(-128, 972.256)
    assert x == -128 * 1024 + 972.256
    assert tile_de(x) == -128
    assert tile_de(mundo(135, 0.0)) == 135


def test_seguidor_cruza_tiles_en_los_dos_sentidos() -> None:
    s = SeguidorTile(tile=10)
    assert s.paso(1000.0) == mundo(10, 1000.0)
    assert s.paso(1020.0) == mundo(10, 1020.0)
    assert s.paso(4.0) == mundo(11, 4.0)  # cruzó hacia delante
    assert s.paso(1018.0) == mundo(10, 1018.0)  # y volvió
    assert s.saltos == 2


def test_seguidor_desde_mundo() -> None:
    inicial = Punto(mundo(-128, 972.256), mundo(135, 978.411))
    seg = Seguidor.desde_mundo(inicial)
    assert seg.paso(972.256, 978.411) == inicial
    # Avanza hacia el norte (Z sube) y cruza el borde del tile 135 → 136.
    p = seg.paso(972.0, 1000.0)
    assert p.z == mundo(135, 1000.0)
    p = seg.paso(972.0, 10.0)
    assert p.z == mundo(136, 10.0)
    # Vuelve hacia el sur: 136 → 135 → 134.
    p = seg.paso(972.0, 1015.0)
    assert p.z == mundo(135, 1015.0)
    for z in (700.0, 300.0, 8.0):  # pasos de menos de medio tile
        seg.paso(972.0, z)
    p = seg.paso(972.0, 1010.0)
    assert p.z == mundo(134, 1010.0)
    assert round(Punto(0, 0).distancia(Punto(3, 4)), 6) == 5.0
