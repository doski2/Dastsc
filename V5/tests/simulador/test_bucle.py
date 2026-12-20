"""El cerebro entero conduciendo la 323 simulada: la A.3 y los casos raros."""

from __future__ import annotations

import pytest

from nexus5.config.carga import cargar
from nexus5.montaje import montar
from nexus5.nucleo.paso import Traza
from nexus5.nucleo.tipos import Modo
from nexus5.simulador import bateria
from nexus5.simulador.bateria import (
    MPH,
    Resumen,
    andenes,
    correr,
    decel_media,
    episodios,
    linea,
    suavidad,
)
from nexus5.simulador.bucle import Resultado, simular
from nexus5.simulador.escenario import Anden, Escenario, SenalSim, SituadorSim
from nexus5.simulador.tren import Fisica

CARGADO = cargar("class323", sesion={"longitud_m": 144.2})
PARADA = Escenario("andén", 20.0, ((0.0, 20.0),), 4000.0, (Anden("A", 900.0),))


def conducir(esc: Escenario, trazas: list[Traza] | None = None) -> Resultado:
    al_ciclo = None if trazas is None else trazas.append
    piezas = montar(CARGADO, SituadorSim(esc))
    return simular(esc, piezas, Fisica.de_config(CARGADO.config), 5.0, al_ciclo=al_ciclo)


def test_bateria_de_andenes() -> None:
    r = correr(CARGADO, andenes())
    assert r.fallos() == []
    assert r.cumple()
    # Soltar y volver a frenar en los últimos 60 m: antes de la sesión 38, en 16 de 35.
    assert len(r.refrenadas()) <= 5


def test_bateria_de_carteles_rojos_y_cuestas() -> None:
    r = correr(CARGADO, linea())
    assert r.fallos() == []


def test_episodios_de_v4_mas_suaves_que_v4() -> None:
    """R-05: igualar o mejorar la suavidad de V4. Aquí, uno de cada cuatro."""
    casos = list(episodios("class323"))[::4]
    r = correr(CARGADO, [e for _, e in casos])
    assert r.fallos() == []
    pares = [(v4, decel_media(x)) for (v4, _), x in zip(casos, r.resultados, strict=True)]
    v4 = sorted(a for a, _ in pares)
    v5 = sorted(b for _, b in pares if b is not None)
    assert v5[len(v5) // 2] <= v4[len(v4) // 2]
    assert v5[-1] <= v4[-1]
    assert "mediana" in suavidad(v5)


def test_el_resumen_dice_que_falla() -> None:
    r = Resumen((conducir(PARADA), conducir(PARADA.con(nombre="rojo a destiempo"))))
    assert r.fallos() == ["rojo a destiempo: se pasa el rojo"]
    assert "paradas: 2 de 2" in r.texto()


def test_dos_andenes_seguidos() -> None:
    esc = PARADA.con(andenes=(Anden("A", 900.0), Anden("B", 2500.0)), fin_m=5000.0)
    r = conducir(esc)
    assert [n for n, _ in r.paradas] == ["A", "B"]
    assert all(e is not None and abs(e) < 2 for _, e in r.paradas)


@pytest.mark.parametrize("cambio", [{"latencia": 3}, {"cuesta_conocida": False}])
def test_aguanta_peores_condiciones(cambio: dict[str, object]) -> None:
    r = conducir(PARADA.con(cuestas=((0.0, 1.2),), **cambio))
    error = r.paradas[0][1]
    assert error is not None
    assert abs(error) <= 2


def test_el_jugador_toma_la_palanca_y_v5_no_se_la_quita() -> None:
    trazas: list[Traza] = []
    r = conducir(PARADA.con(jugador=(600.0, -0.75)), trazas)
    tomada = next(i for i, x in enumerate(trazas) if "el jugador toma la palanca" in x.avisos)
    assert trazas[tomada - 1].decision.modo is Modo.FRENAR
    parado = next(i for i, x in enumerate(trazas) if i > tomada and x.mundo.v_ms == 0)
    assert all(x.decision.modo is Modo.CEDER and x.orden is None for x in trazas[tomada:parado])
    # Se quedó corto: al volver a andar, V5 acaba la parada.
    error = r.paradas[0][1]
    assert error is not None
    assert abs(error) <= 2


def test_si_le_quitas_la_frenada_de_un_rojo_vuelve_y_para_antes() -> None:
    trazas: list[Traza] = []
    esc = Escenario("rojo", 20.0, ((0.0, 20.0),), 3000.0, senales=(SenalSim(1500.0),))
    r = conducir(esc.con(jugador=(1100.0, 0.25)), trazas)
    tomada = next(i for i, x in enumerate(trazas) if "el jugador toma la palanca" in x.avisos)
    vuelve = next(
        i for i, x in enumerate(trazas) if any("V5 vuelve a frenar" in a for a in x.avisos)
    )
    assert all(x.decision.modo is Modo.CEDER for x in trazas[tomada:vuelve])
    assert vuelve - tomada > 20  # le ha dejado la palanca mientras había sitio
    (antes_de_la_senal,) = r.rojos
    assert 15 < antes_de_la_senal < 25
    assert r.decel_max_ms2 < 0.85


def test_si_frena_el_tren_v5_no_manda_y_despues_sigue() -> None:
    trazas: list[Traza] = []
    r = conducir(PARADA.con(frena_el_tren=(550.0, 600.0)), trazas)
    solo = [x for x in trazas if x.mundo.frena_el_tren]
    assert solo
    assert all(x.decision.modo is Modo.CEDER and x.orden is None for x in solo)
    error = r.paradas[0][1]
    assert error is not None
    assert abs(error) <= 2


def test_un_rojo_que_se_abre_deja_seguir() -> None:
    esc = Escenario("se abre", 20.0, ((0.0, 20.0),), 3000.0, senales=(SenalSim(1500.0, 65.0),))
    r = conducir(esc)
    assert r.rojos == ()
    assert r.modos["frenar"] > 0
    assert r.muestras[-1].x_m >= 3000


def test_un_objetivo_que_sale_tarde_avisa() -> None:
    """Una señal que aparece en rojo a 150 m a 60 mph: lo máximo y aviso fuerte."""
    v = 60 * MPH
    trazas: list[Traza] = []
    r = conducir(Escenario("tarde", v, ((0.0, v),), 2000.0, senales=(SenalSim(150.0),)), trazas)
    assert "no_llega" in r.modos
    assert any("¡FRENA TÚ!" in a for a in r.avisos)
    assert {x.posicion for x in trazas} >= {-0.75}
    assert all(x.posicion is None or x.posicion >= -0.75 for x in trazas)


def test_montar_dice_lo_que_falta() -> None:
    sin_fisica = cargar("class323")
    piezas = montar(sin_fisica, SituadorSim(PARADA))
    assert piezas.perfil_envio.control == "ThrottleAndBrake"
    assert piezas.perfil_envio.traccion is None  # es la misma palanca


def test_la_bateria_vale_para_un_tren_que_no_paso_por_v4(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def uno(_completa: bool) -> list[Escenario]:
        return [PARADA]

    monkeypatch.setattr(bateria, "andenes", uno)
    monkeypatch.setattr(bateria, "linea", uno)
    bateria.main(["class377_2"])
    salida = capsys.readouterr().out
    assert "class377_2, 80.5 m" in salida
    assert "## Episodios de V4\nno tiene" in salida


def test_la_bateria_usa_el_largo_del_tren() -> None:
    cargado = cargar("class377_2", sesion={"longitud_m": 80.5})
    # Un andén de 100 m: no cabe la 323 doble, y la 377/2 sí.
    corto = PARADA.con(andenes=(Anden("A", 900.0, 100.0),))
    r = correr(cargado, [corto])
    assert r.fallos() == []
