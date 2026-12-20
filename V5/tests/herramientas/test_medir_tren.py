"""El programa que conduce solo para medir, contra el juego simulado."""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest

from nexus5.agente.parar import Peticion
from nexus5.config.tren import PaqueteTren, cargar_tren
from nexus5.herramientas.juego_sim import LINEA, JuegoSim
from nexus5.herramientas.medir import Medicion, medir, puntos_de
from nexus5.herramientas.medir_tren import (
    Fallo,
    Medidor,
    conductor_de,
    main,
    medido_en,
    medir_con,
    sesiones_de,
    simular,
)
from nexus5.herramientas.plan_pruebas import (
    LENTA_MS,
    NoSirve,
    Pide,
    mal_el_inversor,
    mandos_de,
)
from nexus5.herramientas.pruebas import Conductor, Fase
from nexus5.simulador.escenario import Escenario, SenalSim

TRENES = ("class323", "class377_2", "class143")


def nada(_: object) -> None:
    pass


def montar(
    tren: str | PaqueteTren = "class143",
    esc: Escenario = LINEA,
    al_ciclo: Callable[[JuegoSim], None] = nada,
    pruebas: int | None = None,
    metros: float = math.inf,
) -> tuple[JuegoSim, Medidor]:
    paquete = cargar_tren(tren) if isinstance(tren, str) else tren
    conductor = conductor_de(paquete, (), math.inf, metros)
    conductor.sabido, conductor.decir = {}, nada
    conductor.pruebas = conductor.pruebas[:pruebas]
    juego = JuegoSim(paquete, esc, al_ciclo=al_ciclo)
    medidor = Medidor(
        juego, paquete, conductor, decir=nada, reloj=lambda: juego.t, dormir=lambda _: None
    )
    return juego, medidor


def seguro(juego: JuegoSim) -> bool:
    valores = juego.mandos.valores(juego.mandos.seguro)
    return all(juego.palancas[m] == x for m, x in valores.items())


# ---------------------------------------------------------------- mide lo que hay


@pytest.mark.parametrize("id_tren", TRENES)
def test_mide_solo_el_freno_y_la_traccion(id_tren: str, tmp_path: Path) -> None:
    carpeta = simular(id_tren, math.inf, 60.0, tmp_path)
    tren = cargar_tren(id_tren)
    m: Medicion = medir(medido_en([carpeta], tren, None))
    juego = JuegoSim(tren)
    mandos = juego.mandos
    assert tuple(m.freno) == mandos.frenos
    for x, celdas in m.freno.items():
        assert celdas[-1].v_ms > 12
        for c in celdas:
            real = juego.fisica.freno(mandos.suelto + mandos.sentido * x, c.v_ms)
            assert c.a_ms2 == pytest.approx(real, abs=0.05)
    assert m.c0 == pytest.approx(juego.fisica.c0_ms2, abs=0.002)
    assert m.c2 == pytest.approx(juego.fisica.c2_s2_m, abs=0.00001)
    # 0,6 m/s² con toda la tracción, hasta 10 m/s.
    assert len(m.traccion) >= len(mandos.tracciones) - 1
    for x, celdas in m.traccion.items():
        for c in celdas:
            if c.v_ms < 8:
                assert c.a_ms2 == pytest.approx(0.6 * x / mandos.tracciones[-1], abs=0.02)
    assert (carpeta / "medidas.md").read_text("utf-8").startswith(f"# Medidas de {id_tren}")


def test_la_segunda_vez_solo_hace_lo_que_falta(tmp_path: Path) -> None:
    tren = replace(cargar_tren("class143"), fisica=None)  # un tren sin medir
    _, medidor = montar(tren, pruebas=4)
    medir_con(medidor, tmp_path, ())
    viajes = medido_en(sesiones_de(tren, tmp_path), tren, None)
    faltan = conductor_de(tren, viajes, math.inf, math.inf).pruebas
    assert [(p.freno, p.v_ms) for p in faltan] == [
        (0.75, math.inf),
        (0.5, math.inf),
        (0.25, math.inf),
    ]
    assert len(conductor_de(tren, viajes, math.inf, math.inf, todo=True).pruebas) == 7
    assert sesiones_de(cargar_tren("class323"), tmp_path) == []


def test_las_sesiones_de_conducir_no_cuentan(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "sesion.json").write_text(
        json.dumps({"modo": "mandar", "tren": "class143"}), "utf-8"
    )
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "sesion.json").write_text(
        json.dumps({"modo": "medir", "tren": "class143"}), "utf-8"
    )
    assert sesiones_de(cargar_tren("class143"), tmp_path) == [], "sin avisar, el freno no entraba"


# ---------------------------------------------------------------- sin peligro


@pytest.mark.parametrize("id_tren", TRENES)
def test_ni_rojos_ni_limites_ni_emergencia(id_tren: str) -> None:
    """Con un tren que frena la mitad de lo medido, cuesta abajo y con rojos por el camino."""
    esc = replace(
        LINEA,
        limites=((0.0, 8.9), (800.0, 22.3), (4000.0, 8.9), (7000.0, 26.8)),
        senales=(SenalSim(1500.0, 400.0), SenalSim(3500.0, 900.0), SenalSim(9000.0)),
        cuestas=((0.0, 0.0), (900.0, -1.8), (2500.0, 1.0), (4200.0, -1.0), (9500.0, 0.0)),
        factor_real=0.5,
    )

    def mirar(j: JuegoSim) -> None:
        x = j.fis.x_m
        assert all(x < s.x_m for s in esc.senales if s.abre_s is None or j.t < s.abre_s)
        assert j.fis.v_ms <= esc.limite(x) + 1.0
        freno, tira = j.pide()
        aparta = (freno - j.mandos.suelto) * j.mandos.sentido
        assert aparta <= j.mandos.frenos[-1] and not (aparta > 0 and tira > 0)
        assert j.t < 4000

    juego, medidor = montar(id_tren, esc, mirar)
    medidor.preparar()
    medidor.correr()
    assert juego.fis.v_ms == 0 and juego.fis.x_m > 3500 and seguro(juego)


def test_sale_de_una_estacion_a_diez_millas_por_hora(tmp_path: Path) -> None:
    """La salida de la sesión 20261220T133631: 10 mph, carteles que suben y un rojo a 1,6 km. No
    arrancaba nunca."""
    esc = replace(
        LINEA,
        limites=((0.0, 4.4704), (206.0, 8.9408), (576.0, 13.4112), (1884.0, 22.352)),
        senales=(SenalSim(1625.0, 600.0),),
        longitud_m=144.2,
        coche_m=24.0,
    )

    def mirar(j: JuegoSim) -> None:
        assert j.fis.v_ms <= esc.limite(j.fis.x_m) + 0.1
        assert j.t > 600 or j.fis.x_m < 1625

    _, medidor = montar("class323", esc, mirar)
    carpeta = medir_con(medidor, tmp_path, ())
    assert medidor.c.hechas == 7
    apuntes = (carpeta / "conduccion.jsonl").read_text("utf-8")
    assert "prueba 1 de 7" in apuntes and "señal en rojo" in apuntes
    assert '"fin":"no quedan pruebas"' in apuntes


def test_no_pasa_de_los_metros_que_da_el_usuario() -> None:
    juego, medidor = montar(metros=3000.0)
    medidor.preparar()
    assert medidor.correr() == "se acaban los 3 km que me diste"
    assert juego.fis.x_m < 3000 and medidor.c.pruebas and seguro(juego)


def test_un_rojo_lejos_no_tiene_la_culpa_de_que_se_acaben_los_km() -> None:
    """Sesión 20261220T141922: decía «señal en rojo a 2224 m» y esperaba sin fin."""
    dicho: list[str] = []
    _, medidor = montar(esc=replace(LINEA, senales=(SenalSim(6000.0),)), metros=3000.0)
    medidor.c.decir = dicho.append
    medidor.preparar()
    assert medidor.correr() == "se acaban los 3 km que me diste"
    assert not any("rojo" in x for x in dicho)


def test_una_senal_que_no_dice_como_esta_es_un_rojo() -> None:
    juego, medidor = montar(esc=replace(LINEA, senales=(SenalSim(450.0),)))
    z = medidor.preparar()
    muda = replace(z, senales=tuple(replace(s, basico=None, pro=None) for s in z.senales))
    for k in range(100):
        medidor.c.decide(replace(muda, simt=z.simt + k * 0.1))
    assert medidor.c.fase is Fase.ESPERA and juego.fis.v_ms == 0


# ---------------------------------------------------------------- el jugador y el tren


def test_si_tocas_el_freno_el_tren_es_tuyo_y_no_se_queda_tirando() -> None:
    def tocar(j: JuegoSim) -> None:
        if j.fis.v_ms > 5 and j.palancas["VirtualBrake"] == 0:
            j.palancas["VirtualBrake"] = 0.25

    juego, medidor = montar(al_ciclo=tocar)
    medidor.preparar()
    assert medidor.correr() == "has movido tú la palanca: el tren es tuyo"
    assert juego.palancas == {"VirtualBrake": 0.25, "VirtualThrottle": 0.0}
    for _ in range(100):
        juego.ciclo()
    assert juego.palancas["VirtualBrake"] == 0.25, "el vigilante ya no tiene permiso"


def test_si_tocas_la_palanca_combinada_no_se_mueve_mas() -> None:
    def tocar(j: JuegoSim) -> None:
        if j.fis.v_ms > 5 and j.palancas["ThrottleAndBrake"] > 0:
            j.palancas["ThrottleAndBrake"] = 0.1

    juego, medidor = montar("class323", al_ciclo=tocar)
    medidor.preparar()
    assert "es tuyo" in medidor.correr()
    for _ in range(100):
        juego.ciclo()
    assert juego.palancas["ThrottleAndBrake"] == 0.1


def test_si_frena_el_tren_por_su_cuenta_para_y_acaba() -> None:
    def penaliza(j: JuegoSim) -> None:
        if j.fis.v_ms > 6:
            j.penaliza_ms2 = 1.0

    juego, medidor = montar(al_ciclo=penaliza)
    medidor.preparar()
    assert "AWS" in medidor.correr()
    assert juego.fis.v_ms == 0 and seguro(juego)


def test_pita_cuando_el_tren_pide_que_contestes() -> None:
    """Sin esto, el hombre muerto frenó el tren a los 65 s (sesión 20261220T134135)."""

    def pide(j: JuegoSim) -> None:
        j.otros["DVDAlarm"] = 1.0 if 30 < j.t < 33 else 0.0

    _, medidor = montar("class323", al_ciclo=pide, pruebas=1)
    pitidos, dicho = list[int](), list[str]()
    medidor.pitar, medidor.c.decir = lambda: pitidos.append(1), dicho.append
    medidor.preparar()
    medidor.correr()
    assert 2 <= len(pitidos) <= 4
    assert [d for d in dicho if "CONTESTA" in d] == ["¡CONTESTA! hombre muerto"]


def test_esperando_a_que_suba_el_limite_no_rueda_un_minuto_entero() -> None:
    """Con la palanca quieta un minuto salta el hombre muerto de la 323."""
    esc = replace(LINEA, limites=((0.0, 4.4704), (2000.0, 22.352)))
    quieta: dict[str, float] = {"desde": 0.0, "palanca": 0.0, "peor": 0.0}

    def mirar(j: JuegoSim) -> None:
        palanca = j.palancas["ThrottleAndBrake"]
        if palanca != quieta["palanca"]:
            quieta["desde"], quieta["palanca"] = j.t, palanca
        quieta["peor"] = max(quieta["peor"], j.t - quieta["desde"])

    _, medidor = montar("class323", esc, mirar, pruebas=1)
    medidor.preparar()
    medidor.correr()
    assert medidor.c.hechas == 1 and quieta["peor"] < 55


def test_mantiene_la_velocidad_cuesta_arriba_sin_tirones() -> None:
    """En la sesión 20261220T134514, a 13,4 m/s: de toda la tracción a nada, 16 veces en 54 s."""
    esc = replace(
        LINEA, limites=((0.0, 13.4112), (3000.0, 22.352)), cuestas=((0.0, 0.0), (300.0, 1.56))
    )
    cambios: list[float] = []

    def mirar(j: JuegoSim) -> None:
        palanca = j.palancas["ThrottleAndBrake"]
        if 1500 < j.fis.x_m < 2900 and (not cambios or cambios[-1] != palanca):
            cambios.append(palanca)
        assert j.fis.v_ms <= esc.limite(j.fis.x_m)

    _, medidor = montar("class323", esc, mirar)
    medidor.c.pruebas = medidor.c.pruebas[3:4]
    medidor.preparar()
    medidor.correr()
    assert medidor.c.hechas == 1
    assert len(cambios) <= 20 and max(cambios) <= 0.75, cambios


def test_si_no_arranca_lo_dice() -> None:
    juego, medidor = montar()
    juego.arranca = False
    medidor.preparar()
    assert "no arranca" in medidor.correr()
    assert seguro(juego)


def test_parar_y_ctrl_c_dejan_el_freno_puesto() -> None:
    for como in ("fichero", "ctrl+c"):
        juego, medidor = montar()

        def parar(juego: JuegoSim = juego, como: str = como) -> Peticion | None:
            if juego.fis.v_ms < 5:
                return None
            if como == "ctrl+c":
                raise KeyboardInterrupt
            return Peticion("fichero PARAR")

        medidor.parar = parar
        medidor.preparar()
        assert medidor.correr().startswith("parado por ti")
        assert seguro(juego)


def test_si_python_se_cae_frena_el_plugin() -> None:
    juego, medidor = montar()
    medidor.preparar()
    while juego.fis.v_ms < 5:
        z = juego.ciclo()
        assert z is not None
        medidor._ciclo(z)  # pyright: ignore[reportPrivateUsage]
    assert juego.palancas["VirtualThrottle"] > 0
    for _ in range(50):
        juego.ciclo()  # nadie contesta
    assert seguro(juego)
    # Y si solo estaba dormido, al volver ve lo que ha pasado y acaba parado.
    assert "ha frenado el plugin" in medidor.correr()
    assert juego.fis.v_ms == 0


def test_se_puede_abrir_otra_vez_en_la_misma_partida() -> None:
    """El vigilante cuenta desde la última orden de la primera vez y salta al volver a pedirlo: no
    es que V5 haya tardado (sesión 20261220T134004)."""
    juego, primero = montar(pruebas=1)
    primero.preparar()
    primero.correr()
    for _ in range(300):
        juego.ciclo()
    juego.palancas["VirtualBrake"] = 0.25  # el jugador, entre medias
    _, otro = montar(pruebas=2)
    segundo = Medidor(
        juego, otro.tren, otro.c, decir=nada, reloj=lambda: juego.t, dormir=lambda _: None
    )
    segundo.preparar()
    assert segundo.correr() == "no quedan pruebas"
    assert segundo.c.hechas == 2


def test_andando_no_toca_ni_la_configuracion() -> None:
    juego, medidor = montar()
    juego.fis = replace(juego.fis, v_ms=10.0)
    with pytest.raises(Fallo, match="parado"):
        medidor.preparar()
    assert medidor.config is None


def test_si_cambia_la_partida_no_manda_mas() -> None:
    def cambiar(j: JuegoSim) -> None:
        if j.fis.v_ms > 5:
            j.sesion = "otra"

    _, medidor = montar(al_ciclo=cambiar)
    medidor.preparar()
    assert "ha cambiado la partida" in medidor.correr()


def test_si_la_palanca_no_obedece_lo_dice() -> None:
    def atascada(j: JuegoSim) -> None:
        j.palancas["VirtualThrottle"] = 0.0

    _, medidor = montar(al_ciclo=atascada)
    medidor.preparar()
    assert "no obedece" in medidor.correr()


def test_si_el_freno_no_entra_no_sale() -> None:
    """La palanca de la 143 se movía y el cilindro seguía a 0 bar (sesión 20261220T140601)."""
    juego, medidor = montar()
    juego.avisa = False
    juego._freno = 0.0  # pyright: ignore[reportPrivateUsage]
    medidor.preparar()
    salida = juego.fis.x_m
    assert "sin aire" in medidor.correr()
    assert juego.fis.x_m == salida


def test_si_deja_de_frenar_en_marcha_pide_ayuda_enseguida() -> None:
    dicho: list[str] = []
    pitidos: list[float] = []
    frena: list[float] = []

    def falla(j: JuegoSim) -> None:
        if j.fis.v_ms > 5:
            j.avisa = False
        if j.palancas["VirtualBrake"] == 0.75 and j.fis.v_ms > 5:
            frena.append(j.t)
        if pitidos and j.t > pitidos[0] + 3:
            j.palancas["VirtualBrake"] = 0.7  # la tecla del jugador sí frena

    juego, medidor = montar(al_ciclo=falla)
    medidor.c.decir, medidor.pitar = dicho.append, lambda: pitidos.append(juego.t)
    medidor.preparar()
    assert "el tren es tuyo" in medidor.correr()
    assert any("FRENA TÚ" in x for x in dicho)
    assert pitidos[0] - frena[0] < 9 and len(pitidos) >= 3


# ---------------------------------------------------------------- cuándo no empieza


def test_no_empieza_si_no_puede_hacerlo_bien() -> None:
    juego, medidor = montar()
    juego.vigila = False
    with pytest.raises(Fallo, match="es viejo"):
        medidor.preparar()
    juego, medidor = montar()
    juego.fis = replace(juego.fis, v_ms=3.0)
    juego.palancas["VirtualBrake"] = 0.0
    with pytest.raises(Fallo, match="parado"):
        medidor.preparar()
    juego, medidor = montar()
    juego.otros["Reverser"] = 0.0
    with pytest.raises(Fallo, match="inversor"):
        medidor.preparar()
    juego, medidor = montar("class323")
    juego.otros["DoorInterlock"] = 0.0
    with pytest.raises(Fallo, match="puertas"):
        medidor.preparar()


def test_un_freno_de_otra_familia_dice_que_no() -> None:
    tren = cargar_tren("class143")
    acela = replace(tren, tren={**tren.tren, "familia": "suppression"})
    with pytest.raises(NoSirve, match="suppression"):
        mandos_de(acela)
    assert main(["--ver", "no_existe"]) == 1


# ---------------------------------------------------------------- cada tren, sus palancas


def test_las_palancas_salen_de_la_ficha() -> None:
    junta, dos = mandos_de(cargar_tren("class323")), mandos_de(cargar_tren("class143"))
    assert junta.combinada and not dos.combinada
    assert junta.valores(Pide(freno=0.5)) == {"ThrottleAndBrake": -0.5}
    assert junta.valores(Pide(traccion=0.25)) == {"ThrottleAndBrake": 0.25}
    assert junta.rangos() == {"ThrottleAndBrake": (-0.75, 1.0)}, "sin la emergencia"
    # Primero se quita una y después se pone la otra.
    assert list(dos.valores(Pide(freno=0.5)).items()) == [
        ("VirtualThrottle", 0.0),
        ("VirtualBrake", 0.5),
    ]
    assert list(dos.valores(Pide(traccion=1.0))) == ["VirtualBrake", "VirtualThrottle"]
    assert dos.rangos() == {"VirtualBrake": (0.0, 0.75), "VirtualThrottle": (0.0, 1.0)}
    assert len(dos.tracciones) == 7


def test_una_palanca_sin_muescas_se_prueba_a_partes() -> None:
    tren = cargar_tren("class143")
    continua = {**tren.muescas["VirtualBrake"], "continuo": True, "muescas": []}
    suave = replace(tren, muescas={**tren.muescas, "VirtualBrake": continua})
    assert mandos_de(suave).frenos == pytest.approx((0.1875, 0.375, 0.5625, 0.75), abs=1e-4)


def test_el_inversor() -> None:
    c323, c143 = cargar_tren("class323"), cargar_tren("class143")
    assert mal_el_inversor(c323, 0.0) and mal_el_inversor(c323, 0.33)
    assert not mal_el_inversor(c323, 0.66) and not mal_el_inversor(c323, 1.0)
    assert mal_el_inversor(c143, -1.0) and not mal_el_inversor(c143, 1.0)
    assert not mal_el_inversor(c143, None)


def test_de_un_tren_sin_medir_se_fia_poco() -> None:
    c = Conductor(mandos_de(cargar_tren("class143")), [])
    assert c.frena(0.75) == pytest.approx(0.3)
    assert c.frena(0.25) < c.frena(0.75)
    c.sabido[0.25] = 0.6
    assert c.frena(0.75) == pytest.approx(0.42), "una más fuerte frena al menos como la floja"
    assert c.frena(0.75, pendiente_pct=2.0) == pytest.approx(0.22)
    assert conductor_de(cargar_tren("class143"), (), math.inf, 1.0).pruebas[0].v_ms == LENTA_MS


def test_sin_viajes_no_hay_puntos() -> None:
    assert puntos_de([], cargar_tren("class143")) == ([], 0.0)
