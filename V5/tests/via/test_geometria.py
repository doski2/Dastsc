"""Las clotoides: con la curvatura que crece, y cerradas con el segmento siguiente."""

from __future__ import annotations

import math

import pytest

from nexus5.via.geometria import Segmento, Tramo

# La última clotoide de un tramo real de Cross City mide 89 m; antes se dibujaba recta.
CLOTOIDE = Segmento("cCurveEasement", 90.0, (0.0, 0.0), (1.0, 0.0), 0.0, 1e-5)


def test_la_clotoide_final_se_curva() -> None:
    x, z = Tramo([CLOTOIDE]).punto(90.0)
    # Para ángulos pequeños, z = cambio · L³ / 6.
    assert z == pytest.approx(1e-5 * 90**3 / 6, rel=1e-3)
    assert x == pytest.approx(90.0, abs=0.02)


def test_sale_con_la_curvatura_del_arco_siguiente() -> None:
    giro = CLOTOIDE.giro + CLOTOIDE.cambio * CLOTOIDE.longitud
    (x1, z1), (x2, z2) = CLOTOIDE.punto(89.9), CLOTOIDE.punto(90.1)
    angulo = giro * 90.0 / 2
    arco = Segmento(
        "cCurveArc", 50.0, CLOTOIDE.punto(90.0), (math.cos(angulo), math.sin(angulo)), giro
    )
    assert math.atan2(z2 - z1, x2 - x1) == pytest.approx(angulo, abs=1e-5)
    tramo = Tramo([CLOTOIDE, arco])
    assert math.dist(tramo.punto(90.0), tramo.punto(90.001)) < 0.002


def test_lo_que_no_cuadra_se_reparte() -> None:
    recta = Segmento("cCurveStraight", 10.0, (89.0, 1.0), (1.0, 0.0))
    tramo = Tramo([CLOTOIDE, recta])
    assert tramo.punto(90.0) == pytest.approx((89.0, 1.0))
    assert tramo.punto(0.0) == pytest.approx((0.0, 0.0))
