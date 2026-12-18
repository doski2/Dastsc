"""El panel: lo que enseña, y que no pueda estorbar a quien conduce."""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from nexus5.nucleo.envio import EstadoEnvio
from nexus5.nucleo.horario import Horario, Nivel
from nexus5.nucleo.lectura import CartelLeido, SenalLeida
from nexus5.nucleo.medidas import Medidas
from nexus5.nucleo.mundo import Calidad, EstadoMundo, Parada, Situacion
from nexus5.nucleo.paso import Traza
from nexus5.nucleo.tipos import Capacidad, Decision, Evaluado, Modo, Objetivo
from nexus5.panel import ventana
from nexus5.panel.estado import EstadoPanel, Palanca, falta_para_frenar
from nexus5.panel.servidor import Servidor

MPH = 0.44704
CAPACIDAD = Capacidad(0.4, 0.8, 1.2, 0.0, 0.0)


def anden(falta: float, margen: float = 5.0) -> Objetivo:
    return Objetivo("anden", "Uno", f"Uno a {falta:.0f} m", 0.0, falta, margen)


def traza(
    falta: float = 400.0,
    v: float = 20.0,
    modo: Modo = Modo.FRENAR,
    t: float = 100.0,
    o: Objetivo | None = None,
) -> Traza:
    carteles = (
        CartelLeido(1, 60 * MPH, 50.0),  # el que ya vale
        CartelLeido(1, 45 * MPH, 300.0),
        CartelLeido(2, 45 * MPH, 300.5),  # el mismo, repetido
        CartelLeido(2, 30 * MPH, 900.0),
    )
    senales = (SenalLeida(1, 2, 3, 700.0), SenalLeida(1, 0, 0, 350.0))
    medidas = Medidas(t, v, -0.25, 60 * MPH, carteles, senales)
    parada = Parada("Uno", falta, 170.0, Calidad.BUENA)
    mundo = EstadoMundo(
        t,
        0.1,
        v,
        0.4,
        0.0,
        -0.25,
        60 * MPH,
        None,
        Situacion(parada, (0.5, 1.5)),
        (),
        144.0,
        medidas,
    )
    evaluado = Evaluado(o or anden(falta), 0.45, float("inf"))
    decision = Decision(modo, 0.45, "Uno", (evaluado,))
    return Traza(
        1, t, mundo, (), CAPACIDAD, decision, -0.25, None, EstadoEnvio.NADA, ("AWS: púlsalo",)
    )


def panel() -> EstadoPanel:
    p = EstadoPanel(reloj=lambda: 50.0)
    p.quien("manda")
    p.sesion({"tren": "323", "servicio": "2G10"}, Palanca(0.0, -0.75), nueva=True)
    return p


def test_la_foto_va_en_las_unidades_del_hud_y_es_json() -> None:
    p = panel()
    p.ciclo(traza(v=26.8224), 0.45)
    foto = json.loads(json.dumps(p.foto(), allow_nan=False))
    a = foto["ahora"]
    assert foto["quien"] == "manda"
    assert (a["v_mph"], a["limite_mph"], a["pendiente"]) == (60.0, 60.0, 1.0)
    assert a["palanca_parte"] == pytest.approx(0.333)
    assert a["carteles"] == [{"mph": 45.0, "m": 300.0}, {"mph": 30.0, "m": 900.0}]
    assert a["senal"] == {"m": 350.0, "estado": 0, "rojo": False}
    assert a["avisos"] == ["AWS: púlsalo"]


def test_el_horario_dice_el_nivel_y_cuanto_se_va_tarde() -> None:
    p = panel()
    p.ciclo(traza(), 0.45)
    assert p.foto()["ahora"]["horario"] is None
    h = Horario(Nivel.MUY_TARDE, 131.6, 0.85, True)
    p.ciclo(replace(traza(), horario=h), 0.85)
    assert p.foto()["ahora"]["horario"] == {"nivel": "muy tarde", "retraso_s": 132, "b3": True}


def test_la_palanca_dice_si_hay_emergencia_o_traccion() -> None:
    p = Palanca(0.0, -0.75)
    assert [p.parte(x) for x in (0.0, -0.75, 0.75, None)] == [0.0, 1.0, -1.0, None]
    assert (p.parte(-1.0) or 0) > 1


def test_cuanto_falta_para_empezar_a_frenar() -> None:
    e = Evaluado(anden(600.0), 0.3, 0.3)
    assert falta_para_frenar(20.0, e, 0.5) == pytest.approx(600 - 400 - 5)
    assert falta_para_frenar(20.0, replace(e, objetivo=anden(100.0)), 0.5) == 0.0
    assert falta_para_frenar(0.0, e, 0.5) is None
    limite = Objetivo("limite", "x", "límite", 10.0, a_ms2=0.2)
    assert falta_para_frenar(20.0, replace(e, objetivo=limite), 0.5) is None


def test_la_frenada_se_dibuja_y_se_queda_al_acabar() -> None:
    p = panel()
    for i in range(40):
        p.ciclo(traza(falta=400.0 - 2 * i, t=100.0 + i / 10), 0.45)
    f = p.foto()["frenada"]
    assert f["activa"]
    assert f["titulo"] == "Uno"
    assert len(f["puntos"]) == 8  # dos por segundo
    assert f["puntos"][0][0] == 400.0
    # Lo previsto: de la velocidad de entonces a parar en el margen.
    assert f["plan"][0][0] == pytest.approx(5 + 400 / 0.9, abs=0.1)
    assert f["plan"][-1] == [5.0, 0.0]
    p.ciclo(traza(modo=Modo.PARADO, t=110.0), 0.45)
    f = p.foto()["frenada"]
    assert not f["activa"]
    assert len(f["puntos"]) == 8


@pytest.mark.parametrize(
    ("quedo", "margen", "bien"), [(5.9, 5.0, True), (9.0, 5.0, False), (2.5, 2.4, True)]
)
def test_la_parada_se_juzga_con_su_propio_objetivo(quedo: float, margen: float, bien: bool) -> None:
    p = panel()
    p.ciclo(traza(falta=quedo, v=0.0, modo=Modo.PARADO, o=anden(quedo, margen)), 0.45)
    p.evento(130.0, "parado", "parado en Uno", {"a_fin_anden_m": quedo})
    (parada,) = p.foto()["paradas"]
    assert (parada["nombre"], parada["quedo_m"], parada["bien"]) == ("Uno", quedo, bien)


def test_una_sesion_nueva_olvida_la_de_antes() -> None:
    p = panel()
    p.ciclo(traza(), 0.45)
    p.evento(1.0, "aviso", "algo", {})
    p.sesion({}, None, nueva=True)
    foto = p.foto()
    assert (foto["ahora"], foto["frenada"], foto["eventos"], foto["edad_s"]) == (
        None,
        None,
        [],
        None,
    )


def test_el_servidor_solo_deja_mirar() -> None:
    p = panel()
    s = Servidor(p, 0)
    try:
        assert s.direccion.startswith("http://127.0.0.1:")
        with urlopen(s.direccion, timeout=5) as r:
            assert "Nexus V5" in r.read().decode()
        with urlopen(s.direccion + "estado", timeout=5) as r:
            foto: dict[str, Any] = json.load(r)
        assert foto["sesion"] == {"tren": "323", "servicio": "2G10"}
        for peticion in (s.direccion + "otra", Request(s.direccion, data=b"x")):
            with pytest.raises(HTTPError) as e:
                urlopen(peticion, timeout=5)
            e.value.close()
        with pytest.raises(OSError):
            Servidor(p, int(s.direccion.rsplit(":", 1)[1].strip("/")))
    finally:
        s.parar()


def test_sin_ventana_propia_el_panel_sale_en_el_navegador() -> None:
    abiertas: list[str] = []

    def falla(_direccion: str) -> None:
        raise RuntimeError("falta WebView2")

    assert ventana.main(["http://x/"], mostrar=falla, navegador=abiertas.append) == 0
    assert abiertas == ["http://x/"]


def test_con_ventana_propia_no_se_abre_el_navegador() -> None:
    vistas: list[str] = []
    abiertas: list[str] = []
    assert ventana.main(["http://x/"], mostrar=vistas.append, navegador=abiertas.append) == 0
    assert (vistas, abiertas) == (["http://x/"], [])


@dataclass
class Sitio:
    x: int
    y: int


def test_la_segunda_pantalla_es_la_que_no_es_la_principal() -> None:
    principal, derecha = Sitio(x=0, y=0), Sitio(x=2560, y=235)
    izquierda = Sitio(x=-1920, y=0)
    assert ventana.segunda([derecha, principal]) is derecha  # Windows no las da en orden
    assert ventana.segunda([principal, izquierda]) is izquierda
    assert ventana.segunda([principal]) is None
