from __future__ import annotations

import math

import pytest

from nexus5.lab.contrato import (
    CicloInvalido,
    Config,
    leer_ciclo,
    leer_pares,
    leer_saludo,
    linea_config,
    linea_orden,
)

LINEA = (
    "lab:NexusLab|contrato:lab-1|build:x|sesion:123-4|seq:7|llave:1|v:12.5000|est_n:A: B"
    "|far:0.0000/0.0000|c_TrainBrakeControl:0.2500|c_Reverser:1.0000|grad:nan|simt:61.250"
)


def test_leer_pares_valor_con_dos_puntos() -> None:
    assert leer_pares("a:1|b:x:y|sinvalor|:vacio") == {"a": "1", "b": "x:y"}


def test_leer_ciclo() -> None:
    c = leer_ciclo(LINEA)
    assert (c.sesion, c.seq, c.simt, c.llave) == ("123-4", 7, 61.25, True)
    assert c.numero("v") == 12.5
    assert c.numero("grad") is None  # nan
    assert c.numero("est_n") is None  # texto
    assert c.valores["est_n"] == "A: B"
    assert c.mandos() == {"TrainBrakeControl": 0.25, "Reverser": 1.0}


@pytest.mark.parametrize(
    "linea",
    [
        LINEA[:-12],  # cortada a medias (V4 F6)
        LINEA.replace("contrato:lab-1", "contrato:lab-2"),
        LINEA.replace("lab:NexusLab", "lab:Otro"),
        "",
    ],
)
def test_leer_ciclo_rechaza(linea: str) -> None:
    with pytest.raises(CicloInvalido):
        leer_ciclo(linea)


def test_leer_saludo() -> None:
    cabecera, mandos = leer_saludo(
        "lab:NexusLab|rv:323|m_ThrottleAndBrake:-1.0000/1.0000|m_AWS:nil/nil"
    )
    assert cabecera["rv"] == "323"
    assert mandos["ThrottleAndBrake"].minimo == -1.0
    assert mandos["AWS"].maximo is None


def test_config() -> None:
    assert linea_config(Config(cada=2, escritura="rename", mandos=False)) == (
        "cada:2|escritura:rename|carteles:5|senales:4|mandos:0"
    )
    with pytest.raises(ValueError):
        Config(cada=0)
    with pytest.raises(ValueError):
        Config(escritura="atomico")


def test_linea_orden() -> None:
    assert linea_orden(5, "s1", 10.0, {"TrainBrakeControl": 0.25}) == (
        "seq:5|sesion:s1|caduca:10.000|TrainBrakeControl:0.2500"
    )
    with pytest.raises(ValueError):
        linea_orden(5, "", 10.0, {"A": 1.0})
    with pytest.raises(ValueError):
        linea_orden(5, "s1", 10.0, {})
    with pytest.raises(ValueError):
        linea_orden(5, "s1", 10.0, {"A|B": 1.0})
    with pytest.raises(ValueError):  # no cabe exacto en el float32 del Lua del juego
        linea_orden(1031966337, "s1", 10.0, {"A": 1.0})


def test_numero_nan_explicito() -> None:
    assert math.isnan(float("nan"))  # sanity: el contrato trata "nan" como ausente
