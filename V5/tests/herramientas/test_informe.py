"""El informe de sesión, con un viaje inventado en el que se sabe todo lo que pasó."""

from __future__ import annotations

import io
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from nexus5.config.carga import cargar
from nexus5.herramientas import informe
from nexus5.herramientas.informe import Analisis, Uso, analizar, escribir, informe_de, usar_freno
from nexus5.montaje import montar, situador_via
from nexus5.nucleo.lectura import CartelLeido, Lectura
from nexus5.simulador.tren import Fisica, Tren, avanzar
from nexus5.via.geometria import Anden, Segmento, Tramo, TrozoDeAnden
from nexus5.via.itinerario import Etapa
from nexus5.via.red import Red
from nexus5.via.servicio import Parada

type Ciclo = dict[str, object]
U = (0.8, 0.6)
PUNTA = 12.0
FIN = 2170.0
ALTO, BAJO = 26.8, 15.0
CARGADO = cargar("class323", sesion={"longitud_m": 144.2})
FISICA = Fisica.de_config(CARGADO.config)


def viaje(
    frena_en: float, palanca: float = -0.5, cartel: float | None = None, factor: float = 1.0
) -> list[Lectura]:
    """A 20 m/s hasta que la punta llega a `frena_en`; después, freno fijo hasta parar. El origen de
    NX/NZ salta y la aceleración llega al revés, como en la segunda cabina."""
    tren, salida = Tren(700.0, 20.0, 0.25), list[Lectura]()
    t, quieto = 0.0, 0
    while quieto < 30 and t < 400:
        punta = tren.x_m
        quieto += tren.v_ms == 0
        mando = palanca if punta >= frena_en else 0.25
        x, z = (punta - PUNTA) * U[0], (punta - PUNTA) * U[1]
        pasado = cartel is not None and punta >= cartel
        carteles = ()
        if cartel is not None and not pasado:
            carteles = (CartelLeido(2, BAJO, cartel - punta),)
        datos = {
            **{"v": tren.v_ms, "acel": -tren.acel_ms2, "nx": x % 1024, "nz": z % 1024},
            **{"grad": 0.0, "long": 144.2, "lim_via": BAJO if pasado else ALTO, "lim_senal": None},
        }
        mandos = {"ThrottleAndBrake": mando, "DoorInterlock": 1.0, "TrainBrakeControl": 0.0}
        mandos["TrainBrakeControl"] = max(0.0, -mando)
        salida.append(Lectura("s", 1, len(salida), t, "rv", datos, mandos, carteles))
        rueda = FISICA.resistencia(tren.v_ms, ()) if mando > 0 else 0.0
        tren = avanzar(FISICA, tren, min(mando, 0.0), 0.1, (), rueda, factor)
        t = round(t + 0.1, 6)
    return salida


def analisis(
    lecturas: list[Lectura], largo: float = 170.0, aparte: tuple[str, float] | None = None
) -> Analisis:
    red = Red({"A": Tramo([Segmento("cCurveStraight", 4000, (0.0, 0.0), U)])}, [])
    anden = Anden("Uno", [TrozoDeAnden("A", FIN - largo, FIN)], "Marker - platform")
    etapas = [Etapa(Parada("Uno", "Uno", 0, 0, False, "cPickUpPassengers"), anden)]
    piezas = montar(CARGADO, situador_via(CARGADO, red, etapas))
    envio = replace(piezas.perfil_envio, traccion=aparte)
    return analizar(lecturas, replace(piezas, perfil_envio=envio), FISICA)


def test_tu_parada_y_la_de_v5() -> None:
    a = analisis(viaje(frena_en=1830))
    (x,) = a.llegadas
    assert x.parada.nombre == "Uno"
    assert x.tuya is not None
    assert x.v5 is not None
    assert x.parada.fin_m - x.tuya.puntos[0].x_m == pytest.approx(FIN - 1830, abs=3)
    tu_m = x.parada.fin_m - x.tuya.final.x_m
    assert 10 < tu_m < 100
    # V5 llega a su sitio, 5 m antes del final, salga como salga la tuya.
    assert x.v5.parado
    assert x.parada.fin_m - x.v5.final.x_m == pytest.approx(5.0, abs=2)
    assert 0.3 < x.v5.decel_max_ms2 < 1.0
    # Este viaje lo hizo el propio simulador: con la misma palanca, el mismo sitio.
    assert x.error_simulador_m == pytest.approx(0.0, abs=0.5)
    texto = escribir(a, "Prueba")
    assert f"{tu_m:.1f} m".replace(".", ",") in texto
    assert "Nunca se pasó del límite" in texto
    assert "| Uno | Tú |" in texto
    assert "| Uno | En el juego |" in escribir(a, "Prueba", Uso(3, (), 0, (), 0))


def test_con_la_traccion_en_otra_palanca_la_frenada_empieza_despues_de_tirar() -> None:
    """En la Class 143 contaba desde el freno de la parada anterior, 12 km antes (sesión 55)."""
    lecturas: list[Lectura] = []
    for k, z in enumerate(viaje(frena_en=1830)):
        freno = min(z.mandos["ThrottleAndBrake"] or 0.0, 0.0)
        tira = float(freno == 0 and k >= 20)
        mandos = {**z.mandos, "ThrottleAndBrake": -0.25 if k < 20 else freno, "Tira": tira}
        lecturas.append(replace(z, mandos=mandos))
    (x,) = analisis(lecturas, aparte=("Tira", 0.0)).llegadas
    assert x.tuya is not None
    assert x.parada.fin_m - x.tuya.puntos[0].x_m == pytest.approx(FIN - 1830, abs=3)


def test_el_punto_de_un_anden_justo() -> None:
    """En un andén casi tan corto como el tren el punto no está a 5 m: contar desde ahí daba por
    pasadas paradas que estaban bien (sesión 44)."""
    (x,) = analisis(viaje(frena_en=1830)).llegadas
    assert x.parada.punto_m == 5.0
    a = analisis(viaje(frena_en=1830), largo=146.2)
    (x,) = a.llegadas
    assert x.parada.punto_m == pytest.approx(1.0)
    assert x.v5 is not None
    assert x.parada.fin_m - x.v5.final.x_m == pytest.approx(1.0, abs=2)
    texto = escribir(a, "Prueba")
    assert "(punto a 1,0: " in texto
    assert "A ±2 m de su punto: 0 de 1" in texto  # la del jugador se quedó corta
    # Si el tren no cabe, no hay punto con el que comparar.
    a = analisis(viaje(frena_en=1830), largo=100.0)
    assert a.llegadas[0].parada.punto_m is None
    assert "de su punto" not in escribir(a, "Prueba")


def test_cuanto_frena_cada_posicion() -> None:
    (m,) = analisis(viaje(frena_en=1830, factor=0.9)).posiciones
    assert m.palanca == -0.5
    assert m.segundos > 5
    assert m.real_ms2 == pytest.approx(0.9 * m.fisica_ms2, abs=0.02)
    texto = escribir(analisis(viaje(frena_en=1830)), "Prueba")
    assert "| -0,50 |" in texto


def test_como_uso_v5_el_freno() -> None:
    def ciclo(modo: str, motivo: str, falta: float, v: float = 20.0, **mas: object) -> Ciclo:
        v5 = {"modo": modo, "motivo": motivo, "parada": "Uno", "a_fin_anden_m": falta, "v_mph": v}
        return {"v5": v5, "manda": True, "envio": "nada", **mas}

    def orden(x: float) -> list[object]:
        return [1, ["ThrottleAndBrake", x]]

    uso = usar_freno(
        [
            {"linea": "antes de saber el tren"},
            ciclo("frenar", "Uno a 400 m", 400, orden=orden(-0.5)),
            ciclo("ceder", "lleva la palanca el jugador (Uno)", 300),
            ciclo("ceder", "lleva la palanca el jugador (Uno)", 299),
            ciclo("ceder", "frena freno del tren", 200),
            ciclo("libre", "Uno", 400, orden=orden(0.0)),
            ciclo("libre", "Uno", 140, orden=orden(0.0)),  # soltar al llegar cerca no cuenta
            ciclo("frenar", "Uno", 90, orden=orden(-0.25)),
            ciclo("libre", "Uno", 30, orden=orden(0.0)),  # este sí: el freno lo puso ahí
            ciclo("ceder", "frena freno del tren", 5, v=0.0),  # puertas abiertas
        ],
        suelto=0.0,
    )
    assert uso == Uso(5, ("a 20 mph, a 300 m de Uno",), 1, ("Uno",), 0)
    texto = escribir(analisis(viaje(frena_en=1830)), "Prueba", uso)
    assert "Movió la palanca 5 veces" in texto
    assert "Se la tomaste 1 vez: a 20 mph, a 300 m de Uno" in texto
    assert "**Soltó y volvió a frenar a menos de 150 m del andén:** Uno" in texto


def test_si_el_tren_frena_distinto_se_ve_en_el_error() -> None:
    (x,) = analisis(viaje(frena_en=1830, factor=1.1)).llegadas
    assert x.error_simulador_m is not None
    assert x.error_simulador_m > 15


def test_no_se_mete_si_frenas_antes() -> None:
    a = analisis(viaje(frena_en=1600, palanca=-0.5))
    assert a.llegadas == ()  # a más de 200 m del andén no es una parada
    a = analisis(viaje(frena_en=1700))
    assert a.llegadas[0].v5 is None
    assert "no habría hecho falta" in escribir(a, "")


def test_el_cartel_que_te_saltas() -> None:
    a = analisis(viaje(frena_en=1830, cartel=1500.0))
    (p,) = a.pasos
    assert p.limite_ms == BAJO
    assert p.v_ms == pytest.approx(20.0, abs=0.1)
    assert p.v5_ms is not None
    assert p.v5_ms <= BAJO + 0.45
    assert a.exceso_max_ms == pytest.approx(5.0, abs=0.1)
    assert a.exceso_s > 10
    assert "por encima del límite durante" in escribir(a, "")


def test_pasar_de_largo() -> None:
    a = analisis(viaje(frena_en=2150))
    assert a.llegadas == ()


def test_sesion_sin_escenario(tmp_path: Path) -> None:
    (tmp_path / "sesion.json").write_text(json.dumps({"tren": "class323"}), encoding="utf-8")
    with pytest.raises(ValueError, match="no se supo"):
        informe_de(tmp_path)


def test_imprime_en_una_consola_cp1252(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """En Windows, con la salida a una tubería, `print` del «−» rompía el informe (sesión 43)."""
    crudo = io.BytesIO()
    consola = io.TextIOWrapper(crudo, encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", consola)

    def falso(_carpeta: Path) -> str:
        return "| −0,25 | 0,38 m/s² |"

    monkeypatch.setattr(informe, "informe_de", falso)
    assert informe.main([str(tmp_path)]) == 0
    consola.flush()
    assert "| −0,25 | 0,38 m/s² |" in crudo.getvalue().decode("utf-8")
    assert (tmp_path / informe.INFORME).read_text("utf-8") == "| −0,25 | 0,38 m/s² |"
