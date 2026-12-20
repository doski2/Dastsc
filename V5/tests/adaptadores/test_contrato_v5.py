from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

import pytest

from nexus5.adaptadores.juego import enlace as modulo
from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.contrato import (
    Config,
    OrdenTexto,
    Rango,
    TextoInvalido,
    VersionDistinta,
    leer_ciclo,
    leer_saludo,
    texto_config,
    texto_orden,
)
from nexus5.adaptadores.juego.enlace import CICLO, ORDEN, SALUDO, Enlace, primer_seq
from nexus5.nucleo.lectura import Eco, Lectura

FIXTURES = rutas.V5 / "tests" / "fixtures" / "contrato"
SESION = "1797099520-15067-323219_64019;Dest=6"
CONFIG = Config(
    sesion=SESION,
    gen=1,
    cada=5,
    leer=("ThrottleAndBrake", "TrainBrakeControl", "Driver Blind "),
    escribir=(Rango("ThrottleAndBrake", -0.75, 0.0),),
    servicio="2G10",
    paradas=("Chester Road Platform 2", "Erdington Platform 2"),
)
ORDEN_323 = OrdenTexto(SESION, 1, 1, 101.0, {"ThrottleAndBrake": -0.5})


def ejemplo(nombre: str) -> str:
    return (FIXTURES / nombre).read_text(encoding="utf-8")


def test_escribe_los_ficheros_de_ejemplo() -> None:
    assert texto_config(CONFIG) == ejemplo("config.txt")
    assert texto_orden(ORDEN_323) == ejemplo("orden.txt")


def test_lee_el_ciclo_de_ejemplo() -> None:
    c = leer_ciclo(ejemplo("ciclo.txt"))
    assert (c.sesion, c.gen, c.seq, c.simt) == (SESION, 1, 2, 100.0)
    assert c.datos["masa"] == 264.0 and c.datos["lim_senal"] is None
    assert len(c.carteles) == 3 and c.senales[1].pro == -1
    assert c.mandos["Driver Blind "] == 6.0
    assert c.eco == Eco(seq=1, t=100.0, antes=(-0.75,))
    assert leer_saludo(ejemplo("saludo.txt")).config == 1


def test_descarta_un_ciclo_cortado_por_cualquier_sitio() -> None:
    entero = ejemplo("ciclo.txt").strip()
    for corte in range(entero.rindex("|simt:") + 1):
        with pytest.raises(TextoInvalido):
            leer_ciclo(entero[:corte])


def test_otra_version_mayor_no_se_confunde_con_un_texto_roto() -> None:
    with pytest.raises(VersionDistinta, match=r"6\.0"):
        leer_ciclo(ejemplo("ciclo.txt").replace("contrato:5.1", "contrato:6.0"))
    assert leer_ciclo(ejemplo("ciclo.txt").replace("contrato:5.1", "contrato:5.3|nuevo:1")).gen == 1


@pytest.mark.parametrize(
    "cambios",
    [
        {"gen": 0},
        {"gen": 2**24},
        {"cada": 61},
        {"leer": ("ThrottleAndBrake",) * 61},
        {"leer": ("TrainBrakeControl",)},  # no podría confirmar sus órdenes
        {"escribir": (Rango("ThrottleAndBrake", 0.0, -0.75),)},
        {"paradas": ("con|barra",)},
        {"servicio": ""},
    ],
)
def test_no_escribe_una_configuracion_que_el_plugin_rechazaria(cambios: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        replace(CONFIG, **cambios)  # type: ignore[arg-type]


def test_no_escribe_una_orden_imposible() -> None:
    with pytest.raises(ValueError):
        replace(ORDEN_323, mandos={})
    with pytest.raises(ValueError):
        texto_orden(replace(ORDEN_323, mandos={"ThrottleAndBrake": float("nan")}))


def test_el_enlace_solo_da_ciclos_nuevos(tmp_path: Path) -> None:
    texto = ejemplo("ciclo.txt")
    (tmp_path / CICLO).write_text(texto, encoding="utf-8")
    enlace = Enlace(tmp_path)
    assert enlace.ciclo() is None  # ya estaba ahí: puede ser de ayer
    (tmp_path / CICLO).write_text(texto.replace("|seq:2|", "|seq:3|"), encoding="utf-8")
    c = enlace.ciclo()
    assert c is not None and c.seq == 3
    assert enlace.ciclo() is None
    (tmp_path / SALUDO).write_text(ejemplo("saludo.txt")[:40], encoding="utf-8")
    assert enlace.saludo() is None


def test_reintenta_si_el_plugin_tiene_abierto_el_fichero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fallos = [PermissionError(), PermissionError()]
    bueno = os.replace

    def replace_ocupado(origen: Path, destino: Path) -> None:
        if fallos:
            raise fallos.pop()
        bueno(origen, destino)

    monkeypatch.setattr(modulo.os, "replace", replace_ocupado)
    Enlace(tmp_path).ordenar(ORDEN_323)
    assert (tmp_path / ORDEN).read_text(encoding="utf-8") == ejemplo("orden.txt")


def test_primer_seq_sigue_la_cuenta_de_la_sesion() -> None:
    def con(eco: Eco) -> int:
        return primer_seq(Lectura("s", 1, 1, 0.0, eco=eco))

    assert con(Eco()) == 1
    assert con(Eco(seq=4, rechazada=6, motivo="caducada")) == 7
    assert con(Eco(seq=4, rechazada=9000, motivo="sesion")) == 5
