"""Familias de freno según los nombres de sus muescas (R-07)."""

from __future__ import annotations

import pytest

from nexus5.herramientas.frenos import clasificar

ACELA = [
    ("Release", 0.0),
    ("MinimalReduction", 0.2),
    ("Suppression", 0.4),
    ("FullService", 0.6),
    ("NeutralHandleOff", 0.8),
    ("Emergency", 0.99),
]


def test_acela_avisa_de_las_dos_trampas() -> None:
    f = clasificar(reversed(ACELA))
    assert f.familia == "suppression"
    assert len(f.avisos) == 2
    assert any("NeutralHandleOff" in a for a in f.avisos)
    assert any("FullService" in a and "0.6" in a for a in f.avisos)


@pytest.mark.parametrize(
    ("muescas", "familia"),
    [
        ([("Release", 0), ("GraduatedSelfLap", 0.1), ("FullService", 0.9)], "proporcional"),
        ([("Release", 0), ("Direct", 0.1), ("Emergency", 1)], "proporcional"),
        ([("Release", 0), ("Hold", 0.1), ("Apply", 0.2)], "por_tiempo"),
        ([("Release", 0), ("Emergency", 1)], "otra"),
        ([("", 0), ("", 0.5)], "sin_nombres"),
        ([], "sin_nombres"),
    ],
)
def test_familias_sin_aviso(muescas: list[tuple[str, float]], familia: str) -> None:
    f = clasificar(muescas)
    assert f.familia == familia and f.avisos == ()


def test_suppression_al_final_solo_avisa_del_handle_off() -> None:
    """Como la MP36PH: no hay servicio más allá de «Suppression»."""
    f = clasificar([("Apply", 0.237), ("Suppression", 0.615), ("NeutralHandleOff", 0.874)])
    assert f.familia == "suppression" and len(f.avisos) == 1
