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
        "margen_cartel_m": 10.0,  # llegar ya a su límite
        "exceso_limite_ms": 0.2235,  # 0,5 mph (arquitectura.md § 4)
        "decel_inicio_ms2": 0.45,  # arquitectura.md § 5.2
        "decel_max_ms2": 1.0,  # A.3: se planifica con lo más fuerte que no pase de aquí
        "horario": {  # 0008: cuánto freno, según cómo se va de horario
            "activo": True,
            "tarde_s": 0.0,  # siempre se busca llegar a la hora
            "muy_tarde_s": 10.0,  # más de lo que recupera B2 en una frenada
            "histeresis_s": 5.0,
            "decel_inicio_tarde_ms2": 0.60,
            "decel_inicio_muy_tarde_ms2": 0.85,
        },
    },
    "panel": {"puerto": 8767},
}
