"""La capa «por defecto»: lo que nadie más define (estructura.md § 8).

Solo preferencias y valores neutros. La física de un tren nunca tiene un valor por defecto: si
falta, V5 mira pero no manda.
"""

from __future__ import annotations

from collections.abc import Mapping

DEFECTO: Mapping[str, object] = {
    "fisica": {"factor_freno": 1.0},
    "frenado": {
        "margen_parada_m": 5.0,  # E5 y 0004
        "margen_senal_m": 20.0,  # 0007, A3
        "exceso_limite_ms": 0.2235,  # 0,5 mph (arquitectura.md § 4)
        "decel_inicio_ms2": 0.45,  # arquitectura.md § 5.2
    },
    "panel": {"puerto": 8767},
}
