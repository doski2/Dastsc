"""Una captura `lab-1` por el núcleo."""

from __future__ import annotations

from nexus5.config.carga import cargar
from nexus5.lab.contrato import leer_ciclo
from nexus5.lab.repeticion import a_lectura, informe, repetir
from nexus5.montaje import montar
from nexus5.situador import SinSituar


def ciclo(i: int, x: float) -> str:
    return (
        f"lab:NexusLab|contrato:lab-1|sesion:s|seq:{i}|llave:1|v:20.0|acel:0.0|long:144.2"
        f"|lim_via:20.2|lim_senal:nil|l1_t:2|l1_v:9.0|l1_d:{x:.1f}|s1_r:1|s1_e:2|s1_p:3"
        f"|s1_d:{x + 2000:.1f}|c_ThrottleAndBrake:0.0|c_TrainBrakeControl:0.0|simt:{i / 10}"
    )


def test_dice_cuando_habria_frenado() -> None:
    lecturas = [a_lectura(leer_ciclo(ciclo(i, 600 - 2.0 * i))) for i in range(200)]
    assert lecturas[0].carteles[0].limite == 9.0
    assert lecturas[0].senales[0].basico == 2
    piezas = montar(cargar("class323", sesion={"longitud_m": 144.2}), SinSituar())
    r = repetir(lecturas, piezas)
    assert len(r.intervenciones) == 1
    assert "cartel de 20 mph" in r.intervenciones[0].motivo
    assert "frenar en" in informe("captura", r)
