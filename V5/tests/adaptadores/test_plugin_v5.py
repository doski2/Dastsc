"""El plugin `NexusV5.lua` ejecutado de verdad (con lupa) frente a un juego falso.

Los ficheros de `tests/fixtures/contrato/` son los mismos que lee y escribe Python
(`test_contrato_v5.py`): si un lado cambia de formato, falla el otro.

Lupa trae un Lua más moderno que el 5.0.2 del juego: se añaden las funciones de 5.0 que usa el
plugin. La sintaxis de 5.0 la comprueba aparte `luac.exe -p` del juego, si está instalado.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.contrato import Config, OrdenTexto, Rango, Saludo, texto_config
from nexus5.adaptadores.juego.enlace import CICLO, CONFIG, ERROR, ORDEN, SALUDO, Enlace
from nexus5.adaptadores.juego.reconocer import Huella, SinEscenario
from nexus5.agente.bucle import Agente, Entorno
from nexus5.agente.preparar import Viaje, en_el_momento
from nexus5.config.tren import cargar_tren
from nexus5.herramientas.humo import Fallo, Humo, tren_de_prueba
from nexus5.herramientas.medir_tren import Medidor, conductor_de
from nexus5.nucleo.lectura import Lectura

lupa = pytest.importorskip("lupa")

PLUGIN = rutas.V5 / "plugin" / "NexusV5.lua"
FIXTURES = rutas.V5 / "tests" / "fixtures" / "contrato"
SIN_LIMITE = 3.4028234663852886e38


class JuegoFalso:
    """Responde a `Call(...)` como lo haría TSC con una 323 en cabina."""

    def __init__(self) -> None:
        self.simt = 100.0
        self.llave: Any = 1
        self.fallan: set[str] = set()
        self.mandos = {
            "ThrottleAndBrake": -0.75,
            "TrainBrakeControl": 0.75,
            "Driver Blind ": 6.0,
            "VirtualThrottle": 0.5,
            "VirtualBrake": 0.0,
        }
        self.escritos: list[tuple[str, float]] = []
        self.respuestas: dict[str, Any] = {
            "GetRVNumber": "323219_64019;Dest=6",
            "GetSpeed": 12.5,
            "GetAcceleration": -0.1,
            "GetGradient": 0.4,
            "GetConsistTotalMass": 264.0,
            "GetConsistLength": 144.2,
            "getNearPosition": (-530.144, 100.196, -348.565),
            "GetCurrentSpeedLimit": (22.352, SIN_LIMITE),
        }
        self.carteles = [(1, 17.8816, 1019.1), (2, 17.8816, 1020.3), (3, 8.9408, 1443.3)]
        self.senales = [(1, 2, 1020.0, 3), (1, 1, 1694.2, -1)]

    def call(self, nombre: str, *args: Any) -> Any:
        if nombre in self.fallan:
            raise RuntimeError(f"{nombre} no disponible")
        if nombre in self.respuestas:
            return self.respuestas[nombre]
        otras: dict[str, Callable[[], Any]] = {
            "GetSimulationTime": lambda: self.simt,
            "GetIsEngineWithKey": lambda: self.llave,
            "ControlExists": lambda: 1 if args[0] in self.mandos else 0,
            "GetControlValue": lambda: self.mandos[args[0]],
            "SetControlValue": lambda: self._mover(args[0], float(args[2])),
            "GetNextSpeedLimit": lambda: next(
                (c for c in self.carteles if c[2] >= args[1]), (-1, 0, 0)
            ),
            "GetNextRestrictiveSignal": lambda: next(
                (s for s in self.senales if s[2] >= args[1]), (0, 0, 0, -1)
            ),
        }
        return otras[nombre]()

    def _mover(self, mando: str, valor: float) -> None:
        self.mandos[mando] = valor
        self.escritos.append((mando, valor))

    def syscall(self, nombre: str, *args: Any) -> Any:
        if nombre in self.fallan:
            raise RuntimeError(f"{nombre} no disponible")
        return {
            "ScenarioManager:GetTimeOfDay": lambda: 30585.94,
            "ScenarioManager:GetScenarioTime": lambda: 55.0,
            "ScenarioManager:IsAtDestination": lambda: args == ("2G10", "Erdington Platform 2"),
        }[nombre]()


class Partida:
    """Un vehículo con el plugin, y Python al otro lado."""

    def __init__(self, carpeta: Path, antes: str = "", reloj_s: float = 15.067) -> None:
        self.carpeta = carpeta / "plugins"
        self.carpeta.mkdir(exist_ok=True)
        self.juego = JuegoFalso()
        self.enlace = Enlace(self.carpeta)
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(
            "string.gfind = string.gmatch\n"
            "table.getn = function(t) return #t end\n"
            "math.mod = math.fmod\n"
            "os.time = function() return 1797099520 end\n"
            f"os.clock = function() return {reloj_s} end\n"
        )
        self.lua.globals().Call = self.juego.call
        self.lua.globals().SysCall = self.juego.syscall
        self.lua.execute(antes)  # lo que el envoltorio de la app define antes de cargar el plugin
        self.lua.execute(PLUGIN.read_text(encoding="utf-8"))

    def ciclos(self, n: int = 1, segundos: float = 0.1) -> None:
        """`n` ciclos del plugin; el juego avanza `segundos` entre uno y otro."""
        for i in range(n):
            if i:
                self.juego.simt += segundos
            antes = self.lua.globals().gN5.seq
            for _ in range(60):
                self.lua.globals().getdata()
                if self.lua.globals().gN5.seq != antes:
                    break

    def lee(self) -> Lectura:
        lectura = self.enlace.ciclo()
        assert lectura is not None
        return lectura

    def saluda(self) -> Saludo:
        saludo = self.enlace.saludo()
        assert saludo is not None
        return saludo

    def pon(self, nombre: str, texto: str) -> None:
        (self.carpeta / nombre).write_text(texto, encoding="utf-8", newline="\n")

    def config(self, **cambios: Any) -> Config:
        base = Config(
            sesion=self.saluda().sesion,
            gen=1,
            leer=("ThrottleAndBrake", "TrainBrakeControl"),
            escribir=(Rango("ThrottleAndBrake", -0.75, 0.0),),
        )
        return replace(base, **cambios)

    def configurada(self) -> Partida:
        self.ciclos()
        self.enlace.configurar(self.config())
        self.juego.simt += 2
        self.ciclos()
        assert self.saluda().config == 1
        return self

    def ordena(self, seq: int = 1, **cambios: Any) -> Lectura:
        """Manda una orden, deja pasar un ciclo y devuelve lo que se lee."""
        datos: dict[str, Any] = {
            "sesion": self.saluda().sesion,
            "gen": 1,
            "seq": seq,
            "caduca": self.juego.simt + 1,
            "mandos": {"ThrottleAndBrake": -0.5},
        }
        self.enlace.ordenar(OrdenTexto(**(datos | cambios)))
        self.ciclos()
        return self.lee()


@pytest.fixture
def partida(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Partida:
    monkeypatch.chdir(tmp_path)  # el plugin abre «plugins/...» relativo, como en el juego
    return Partida(tmp_path)


def test_luac_del_juego_acepta_el_plugin() -> None:
    luac = rutas.railworks() / "luac.exe"
    if not luac.is_file():
        pytest.skip("RailWorks no instalado")
    r = subprocess.run([str(luac), "-p", str(PLUGIN)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


# ---------------------------------------------------------------- los dos lados, mismos ficheros


def test_acepta_los_ficheros_de_ejemplo_y_escribe_los_suyos(partida: Partida) -> None:
    partida.pon(CONFIG, (FIXTURES / "config.txt").read_text(encoding="utf-8"))
    partida.ciclos()
    partida.pon(ORDEN, (FIXTURES / "orden.txt").read_text(encoding="utf-8"))
    partida.ciclos()
    for nombre in (SALUDO, CICLO):
        ejemplo = (FIXTURES / nombre.removeprefix("NexusV5_")).read_text(encoding="utf-8")
        build = partida.lua.globals().N5_BUILD
        ejemplo = ejemplo.rstrip("\n").replace("build:ejemplo|", f"build:{build}|")
        assert (partida.carpeta / nombre).read_text(encoding="utf-8") == ejemplo


# ---------------------------------------------------------------- saludo y ciclo


def test_sin_configuracion_da_los_datos_comunes_y_no_acepta_ordenes(partida: Partida) -> None:
    partida.ciclos()
    s, c = partida.saluda(), partida.lee()
    assert (s.config, s.rechazo, s.rv) == (0, "", "323219_64019;Dest=6")
    assert (c.sesion, c.gen, c.seq, c.simt) == (s.sesion, 0, 1, 100.0)
    assert c.datos["v"] == 12.5 and c.datos["nx"] == -530.144 and c.datos["esc_t"] == 55.0
    assert c.datos["lim_via"] == 22.352 and c.datos["lim_senal"] is None  # «sin límite»
    assert c.carteles == () and c.mandos == {}
    partida.ordena()
    assert partida.juego.escritos == []


def test_un_vehiculo_sin_llave_calla(partida: Partida) -> None:
    partida.juego.llave = 0
    partida.ciclos(5)
    assert list(partida.carpeta.iterdir()) == []


def test_al_recuperar_la_llave_tras_un_rato_empieza_otra_sesion(partida: Partida) -> None:
    partida.configurada()
    partida.juego.llave = 0
    partida.ciclos(3)  # un parpadeo no es un cambio de cabina
    partida.juego.llave = 1
    partida.ciclos()
    assert partida.lee().gen == 1
    partida.juego.llave = 0
    partida.ciclos(30)
    partida.juego.llave = 1
    partida.lua.execute("os.clock = function() return 20 end")
    antes = partida.saluda().sesion
    partida.ciclos()
    c = partida.lee()
    assert c.sesion != antes and (c.gen, c.seq) == (0, 1)
    # La configuración de antes sigue en el disco y no vale para esta sesión.
    assert partida.saluda().rechazo == "sesion"


def test_un_tiron_del_juego_no_cambia_la_sesion(partida: Partida) -> None:
    partida.configurada()
    partida.juego.simt += 30
    partida.ciclos()
    c = partida.lee()
    assert (c.gen, c.seq) == (1, 3)


def test_un_dato_que_falla_no_calla_los_demas(partida: Partida) -> None:
    partida.juego.fallan = {"GetGradient", "getNearPosition", "ScenarioManager:GetTimeOfDay"}
    partida.juego.respuestas["GetConsistLength"] = None
    partida.ciclos()
    c = partida.lee()
    assert [c.datos[k] for k in ("grad", "nx", "hora", "long")] == [None] * 4
    texto = partida.enlace.crudo
    assert "|grad:x|" in texto and "|long:nil|" in texto  # «falló» y «no hay» se distinguen
    assert c.datos["v"] == 12.5


def test_un_error_general_sale_en_su_fichero_y_en_el_ciclo(partida: Partida) -> None:
    partida.lua.execute("N5_bueno = N5_comunes; N5_comunes = function() error('a|b') end")
    partida.ciclos()
    assert "|donde:ciclo|error:" in partida.enlace.error() and "a/b|fin:1" in partida.enlace.error()
    partida.lua.execute("N5_comunes = N5_bueno")
    partida.ciclos()
    assert partida.lee().errores == 1
    assert ERROR in [f.name for f in partida.carpeta.iterdir()]


def test_un_fallo_del_script_de_la_loco_no_calla_el_plugin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # P42DC (J37): su Update falla y el envoltorio de la app llama a getdata() justo después.
    monkeypatch.chdir(tmp_path)
    partida = Partida(tmp_path, antes="previous_update = function(i) math.mod(nil, 10) end")
    partida.lua.execute("function Update(i) previous_update(i) getdata() end")
    for _ in range(5):
        partida.lua.globals().Update(1)
    assert "number expected" in partida.lee().script_err


# ---------------------------------------------------------------- configuración


def test_con_configuracion_lee_lo_pedido(partida: Partida) -> None:
    partida.ciclos()
    partida.enlace.configurar(
        partida.config(
            carteles=2,
            senales=1,
            servicio="2G10",
            paradas=("Chester Road Platform 2", "Erdington Platform 2"),
        )
    )
    partida.ciclos(2, segundos=1)
    assert partida.saluda().config == 0  # se mira cada 2 s de juego
    partida.ciclos(2, segundos=1)
    c = partida.lee()
    assert partida.saluda().config == c.gen == 1
    assert [(x.tipo, x.distancia) for x in c.carteles] == [(1, 1019.1), (2, 1020.3)]
    assert [(s.basico, s.pro, s.distancia) for s in c.senales] == [(2, 3, 1020.0)]
    assert c.mandos == {"ThrottleAndBrake": -0.75, "TrainBrakeControl": 0.75}
    assert c.en_paradas == (2,)


@pytest.mark.parametrize(
    ("cambia", "por", "motivo"),
    [
        ("contrato:5.2", "contrato:6.0", "version"),
        ("sesion:1797099520", "sesion:1", "sesion"),
        ("fin:1\n", "", "incompleta"),
        ("cada:5\n", "", "incompleta"),
        ("servicio:2G10\n", "", "incompleta"),
        ("cada:5", "cada:0", "rango"),
        ("gen:1", "gen:1.5", "rango"),
        ("escribir:-0.75/0/", "escribir:0/-0.75/", "rango"),
        ("escribir:-0.75/0/", "escribir:nan/0/", "rango"),
        ("leer:TrainBrakeControl", "leer:NoExiste", "no_existe:NoExiste"),
        ("leer:Driver Blind ", "leer:Driver Blind", "no_existe:Driver Blind"),
        ("parada:Erdington", "parada:Otra\n" * 30 + "parada:Erdington", "demasiados"),
    ],
)
def test_rechaza_entera_una_configuracion_mala(
    partida: Partida, cambia: str, por: str, motivo: str
) -> None:
    texto = (FIXTURES / "config.txt").read_text(encoding="utf-8")
    assert cambia in texto
    partida.pon(CONFIG, texto.replace(cambia, por))
    partida.ciclos()
    s = partida.saluda()
    assert (s.config, s.rechazo) == (0, motivo)
    assert partida.lee().mandos == {}


def test_una_configuracion_mala_no_quita_la_buena(partida: Partida) -> None:
    partida.configurada()
    partida.enlace.configurar(partida.config(gen=2, leer=("ThrottleAndBrake", "NoExiste")))
    partida.juego.simt += 2
    partida.ciclos()
    s = partida.saluda()
    assert s.config == 1 and s.rechaza(2) == "no_existe:NoExiste" and s.rechaza(1) == ""
    partida.enlace.configurar(partida.config(gen=3, cada=1))
    partida.juego.simt += 2
    partida.ciclos()
    assert partida.saluda().config == 3 and partida.lee().gen == 3


# ---------------------------------------------------------------- órdenes


def test_aplica_una_orden_una_sola_vez_y_da_el_eco(partida: Partida) -> None:
    c = partida.configurada().ordena()
    assert (c.eco.seq, c.eco.antes, c.eco.rechazada) == (1, (-0.75,), -1)
    assert c.mandos["ThrottleAndBrake"] == -0.5  # leído después de aplicarla
    partida.juego.mandos["ThrottleAndBrake"] = 0.0  # el jugador la suelta
    partida.ciclos(5)
    assert partida.juego.escritos == [("ThrottleAndBrake", -0.5)]
    assert partida.lee().mandos["ThrottleAndBrake"] == 0.0


def test_mueve_los_mandos_en_el_orden_escrito(partida: Partida) -> None:
    partida.ciclos()
    partida.enlace.configurar(
        partida.config(
            leer=("VirtualBrake", "VirtualThrottle"),
            escribir=(Rango("VirtualBrake", 0.0, 0.4), Rango("VirtualThrottle", 0.0, 0.0)),
        )
    )
    partida.juego.simt += 2
    c = partida.ordena(mandos={"VirtualThrottle": 0.0, "VirtualBrake": 0.4})
    assert partida.juego.escritos == [("VirtualThrottle", 0.0), ("VirtualBrake", 0.4)]
    assert c.eco.antes == (0.5, 0.0)


@pytest.mark.parametrize(
    ("cambios", "motivo"),
    [
        ({"sesion": "otra"}, "sesion"),
        ({"gen": 2}, "gen"),
        ({"caduca": 100.0}, "caducada"),
        ({"mandos": {"VirtualThrottle": 0.0}}, "mando"),
        ({"mandos": {"ThrottleAndBrake": -1.0}}, "rango"),  # emergencia
        ({"mandos": {"ThrottleAndBrake": 0.25}}, "rango"),  # tracción
        ({"mandos": {"ThrottleAndBrake": -0.5, "Reverser": 0.0}}, "mando"),
    ],
)
def test_rechaza_entera_una_orden_mala(
    partida: Partida, cambios: dict[str, Any], motivo: str
) -> None:
    c = partida.configurada().ordena(seq=7, **cambios)
    assert (c.eco.seq, c.eco.rechazada, c.eco.motivo) == (-1, 7, motivo)
    assert partida.juego.escritos == []


def test_rechaza_una_orden_vieja_o_con_un_valor_que_no_es_numero(partida: Partida) -> None:
    partida.configurada().ordena(seq=5)
    assert partida.ordena(seq=4).eco.motivo == "vieja"
    texto = (partida.carpeta / ORDEN).read_text(encoding="utf-8")
    partida.pon(ORDEN, texto.replace("seq:4", "seq:6").replace("Brake:-0.5", "Brake:nan"))
    partida.ciclos()
    assert partida.lee().eco.motivo == "rango"
    assert len(partida.juego.escritos) == 1


def test_espera_a_una_orden_a_medias(partida: Partida) -> None:
    partida.configurada().ordena(seq=1)
    texto = (partida.carpeta / ORDEN).read_text(encoding="utf-8").replace("seq:1", "seq:2")
    partida.pon(ORDEN, texto[:-5])
    partida.ciclos()
    assert partida.lee().eco.rechazada == -1
    partida.pon(ORDEN, texto)
    partida.ciclos()
    assert partida.lee().eco.seq == 2


def test_dice_si_el_juego_no_deja_mover_el_mando(partida: Partida) -> None:
    partida.configurada()
    partida.juego.fallan = {"SetControlValue"}
    assert partida.ordena().eco.motivo == "fallo"


def test_la_configuracion_escrita_dice_hasta_donde_puede_mover(partida: Partida) -> None:
    partida.ciclos()
    assert "\nescribir:-0.75/0/ThrottleAndBrake\n" in texto_config(partida.config())


# ---------------------------------------------------------------- la prueba corta en el juego


class Reloj:
    """El tiempo del PC: al dormir, el plugin escribe otro ciclo."""

    def __init__(self, partida: Partida) -> None:
        self.partida = partida
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def dormir(self, _: float) -> None:
        self.t += 0.1
        self.partida.juego.simt += 0.1
        self.partida.ciclos()


def _humo(partida: Partida) -> tuple[Humo, list[str]]:
    reloj, dicho = Reloj(partida), list[str]()
    tren = tren_de_prueba(cargar_tren("class323"))
    for mando in tren.leer:
        partida.juego.mandos.setdefault(mando, 0.0)
    partida.juego.respuestas["GetSpeed"] = 0.001
    return Humo(partida.enlace, tren, dicho.append, reloj, reloj.dormir), dicho


def test_humo_mueve_el_freno_y_acaba_frenado(partida: Partida) -> None:
    humo, dicho = _humo(partida)
    humo.configurar()
    humo.medir(5.0)
    partida.juego.mandos["ThrottleAndBrake"] = -1.0  # como queda la 323 al abrir las puertas
    humo.mover()
    assert partida.juego.escritos == [("ThrottleAndBrake", -0.25), ("ThrottleAndBrake", -0.75)]
    assert any("10.0 ciclos por segundo" in d for d in dicho), dicho


def test_humo_entre_muescas_dice_donde_se_queda(partida: Partida) -> None:
    humo, dicho = _humo(partida)
    humo.configurar()
    humo.entre()
    pedidos = [valor for _, valor in partida.juego.escritos]
    assert pedidos == [-0.75, -0.625, -0.5, -0.375, -0.25, -0.2, -0.15, -0.1, -0.75]
    assert any("Pedido -0.15: la palanca se queda en -0.15; cilindro" in d for d in dicho), dicho


def test_humo_vuelve_a_frenar_si_el_tren_se_mueve(partida: Partida) -> None:
    humo, _ = _humo(partida)
    humo.configurar()

    def decir(texto: str) -> None:
        if "Pedido -0.2:" in texto:
            # Con el siguiente, más flojo, el tren echa a rodar en cuanto se ha movido la palanca.
            dormir = humo.dormir

            def rueda(s: float) -> None:
                if partida.juego.mandos["ThrottleAndBrake"] == -0.15:
                    partida.juego.respuestas["GetSpeed"] = 0.3
                dormir(s)

            humo.dormir = rueda

    humo.decir = decir
    with pytest.raises(Fallo, match=r"con -0\.15 el tren se mueve"):
        humo.entre()
    assert partida.juego.mandos["ThrottleAndBrake"] == -0.75


def test_humo_no_manda_nada_en_marcha(partida: Partida) -> None:
    humo, _ = _humo(partida)
    humo.configurar()
    partida.juego.respuestas["GetSpeed"] = 5.0
    with pytest.raises(Fallo, match="parado"):
        humo.mover()
    assert partida.juego.escritos == []


def test_humo_dice_si_la_palanca_no_se_mueve(partida: Partida) -> None:
    humo, _ = _humo(partida)
    humo.configurar()
    partida.juego.respuestas["SetControlValue"] = None  # el juego la acepta y no hace nada
    with pytest.raises(Fallo, match=r"no llega a -0\.25"):
        humo.mover()


def test_humo_dice_por_que_se_rechaza_la_configuracion(partida: Partida) -> None:
    humo, _ = _humo(partida)
    del partida.juego.mandos["ThrottleAndBrake"]  # otro tren en cabina
    with pytest.raises(Fallo, match="no_existe:ThrottleAndBrake"):
        humo.configurar()


def test_humo_dice_si_no_hay_plugin(partida: Partida) -> None:
    humo, _ = _humo(partida)
    partida.juego.llave = 0
    with pytest.raises(Fallo, match="no llegan ciclos"):
        humo.configurar(espera_s=3)


# ---------------------------------------------------------------- el agente mirando


def test_el_agente_mandando_mueve_la_palanca(partida: Partida, tmp_path: Path) -> None:
    def sin_escenario(_: Huella) -> Viaje:
        raise SinEscenario("de mentira")

    partida.juego.mandos |= {"ThrottleAndBrake": 0.0, "TrainBrakeControl": 0.0}
    agente = Agente(
        Entorno(
            fuente=partida.enlace,
            loco=lambda: ("DTG", "CrossCity", "[CC] Class 323 DMS(A)"),
            viaje=sin_escenario,
            lanzar=en_el_momento,
            sesiones=tmp_path / "sesiones",
            decir=lambda _: None,
            manda=True,
        )
    )
    partida.juego.carteles = [(2, 4.5, 60.0)]
    for _ in range(300):
        partida.juego.simt += 0.1
        partida.ciclos()
        assert agente.vuelta()
    # No llega al cartel: servicio máximo, una sola vez, y nunca la emergencia.
    assert partida.juego.escritos == [("ThrottleAndBrake", -0.75)]
    agente.cerrar()


def test_el_agente_mirando_no_puede_mover_la_palanca(partida: Partida, tmp_path: Path) -> None:
    """De punta a punta con el Lua: se configura sola, decide, y una orden suya se rechazaría."""
    dicho: list[str] = []

    def sin_escenario(_: Huella) -> Viaje:
        raise SinEscenario("de mentira")

    partida.juego.mandos |= {"ThrottleAndBrake": 0.0, "TrainBrakeControl": 0.0}
    agente = Agente(
        Entorno(
            fuente=partida.enlace,
            loco=lambda: ("DTG", "CrossCity", "[CC] Class 323 DMS(A)"),
            viaje=sin_escenario,
            lanzar=en_el_momento,
            sesiones=tmp_path / "sesiones",
            decir=dicho.append,
        )
    )
    partida.juego.carteles = [(2, 4.5, 60.0)]
    for _ in range(300):
        partida.juego.simt += 0.1
        partida.ciclos()
        assert agente.vuelta()
    texto = "\n".join(dicho)
    assert "este vehículo no tiene" in texto  # el juego falso solo tiene cinco mandos
    assert "V5 frenaría: no llega a cartel de 10 mph" in texto
    assert partida.juego.escritos == []

    c = partida.ordena(gen=partida.saluda().config)
    assert c.eco.motivo == "mando"
    assert partida.juego.escritos == []
    agente.cerrar()


# ---------------------------------------------------------------- el vigilante (5.1)


def _vigilada(partida: Partida) -> Partida:
    partida.ciclos()
    partida.enlace.configurar(
        partida.config(
            leer=("VirtualThrottle", "VirtualBrake"),
            escribir=(Rango("VirtualBrake", 0.0, 0.75), Rango("VirtualThrottle", 0.0, 1.0)),
            vigila_s=4,
            reposo=(("VirtualThrottle", 0.0), ("VirtualBrake", 0.75)),
        )
    )
    partida.juego.simt += 2
    partida.ciclos()
    assert partida.saluda().config == 1
    partida.juego.escritos.clear()
    return partida


def test_el_vigilante_frena_si_dejan_de_llegar_ordenes(partida: Partida) -> None:
    _vigilada(partida).ciclos(100)
    assert partida.juego.escritos == [], "sin ninguna orden todavía, no toca nada"
    tira = {"VirtualBrake": 0.0, "VirtualThrottle": 0.5}
    assert partida.ordena(1, mandos=tira).datos["vigila"] == 1
    partida.ciclos(38)
    partida.ordena(2, mandos=tira)  # la misma orden, para decir que sigue vivo
    partida.ciclos(38)
    assert partida.juego.mandos["VirtualThrottle"] == 0.5
    partida.juego.escritos.clear()
    partida.ciclos(40)
    assert partida.juego.escritos == [("VirtualThrottle", 0.0), ("VirtualBrake", 0.75)], "una vez"
    assert partida.lee().datos["vigila"] == 2


def test_el_vigilante_no_toca_nada_sin_permiso(partida: Partida) -> None:
    _vigilada(partida).ordena(1, mandos={"VirtualThrottle": 0.5})
    partida.enlace.configurar(partida.config(gen=2, escribir=()))
    partida.juego.simt += 2
    partida.ciclos()
    partida.juego.escritos.clear()
    partida.ciclos(100)
    assert partida.juego.escritos == []
    assert partida.lee().datos["vigila"] is None


@pytest.mark.parametrize("espera", [0.1, 2.0])
def test_al_dejar_la_cabina_tambien_vigila(partida: Partida, espera: float) -> None:
    _vigilada(partida).ordena(1, mandos={"VirtualThrottle": 0.5})
    partida.juego.llave = 0
    for _ in range(3 if espera > 1 else 45):
        partida.juego.simt += espera
        for _ in range(5):
            partida.lua.globals().getdata()
    partida.juego.llave = 1
    partida.ciclos()
    assert partida.juego.mandos["VirtualThrottle"] == 0.0


@pytest.mark.parametrize(
    "lineas",
    [
        "vigila:4",
        "reposo:0/ThrottleAndBrake",
        "vigila:1\nreposo:0/ThrottleAndBrake",
        "vigila:4\nreposo:0.5/ThrottleAndBrake",
        "vigila:4\nreposo:0/TrainBrakeControl",
        "vigila:4\nreposo:nada",
    ],
)
def test_un_vigilante_mal_pedido_se_rechaza(partida: Partida, lineas: str) -> None:
    partida.ciclos()
    partida.pon(CONFIG, texto_config(partida.config()).replace("fin:1", f"{lineas}\nfin:1"))
    partida.juego.simt += 2
    partida.ciclos()
    assert partida.saluda().rechazo == "rango"


# ---------------------------------------------------------------- avisar al script (5.2)

SCRIPT = """function OnControlValueChange(m, i, v)
    avisos = (avisos or '') .. m .. i .. '=' .. v .. ';'
end"""


def _con_aviso(partida: Partida) -> None:
    partida.ciclos()
    partida.enlace.configurar(
        partida.config(
            leer=("VirtualThrottle", "VirtualBrake"),
            escribir=(Rango("VirtualBrake", 0.0, 0.75), Rango("VirtualThrottle", 0.0, 1.0)),
            vigila_s=4,
            reposo=(("VirtualThrottle", 0.0), ("VirtualBrake", 0.75)),
            avisa=("VirtualBrake",),
        )
    )
    partida.juego.simt += 2
    partida.ciclos()


def test_avisa_al_script_solo_del_mando_pedido(partida: Partida) -> None:
    partida.lua.execute(SCRIPT)
    _con_aviso(partida)
    assert partida.lee().datos["avisa"] == 1
    partida.ordena(1, mandos={"VirtualThrottle": 0.5, "VirtualBrake": 0.5})
    assert partida.lua.globals().avisos == "VirtualBrake0=0.5;"
    partida.ciclos(45)  # y el vigilante también avisa
    assert partida.lua.globals().avisos == "VirtualBrake0=0.5;VirtualBrake0=0.75;"


def test_si_no_se_puede_avisar_lo_dice(partida: Partida) -> None:
    _con_aviso(partida)
    assert partida.saluda().rechazo == "sin_aviso:VirtualBrake"
    assert partida.saluda().config == 0


def test_si_el_script_falla_al_avisar_rechaza_la_orden(partida: Partida) -> None:
    partida.lua.execute("function OnControlValueChange() error('roto') end")
    _con_aviso(partida)
    z = partida.ordena(1, mandos={"VirtualBrake": 0.5})
    assert z.eco.motivo == "fallo" and z.eco.rechazada == 1


def test_medir_un_tren_con_el_plugin_de_verdad(partida: Partida) -> None:
    """Las órdenes de `medir_tren` llegan a la palanca, el tren anda y acaba frenado."""
    tren = cargar_tren("class323")
    conductor = conductor_de(tren, (), 9.0, 1e6)
    conductor.pruebas, conductor.decir = conductor.pruebas[:1], lambda _: None
    juego = partida.juego
    juego.mandos |= {"UserVirtualReverser": 0.66, "ThrottleAndBrake": -0.75}
    juego.respuestas |= {"GetSpeed": 0.0, "GetGradient": 0.0}
    juego.carteles, juego.senales = [], []
    visto: list[float] = []

    class Vivo(Enlace):
        """Cada vez que Python mira, han pasado 0,1 s de juego."""

        def ciclo(self) -> Lectura | None:
            juego.simt += 0.1
            v, palanca = juego.respuestas["GetSpeed"], juego.mandos["ThrottleAndBrake"]
            a = 0.6 * palanca if palanca > 0 else 1.5 * palanca
            juego.respuestas["GetSpeed"] = max(0.0, v + a * 0.1)
            visto.append(juego.respuestas["GetSpeed"])
            partida.ciclos()
            return super().ciclo()

    medidor = Medidor(
        Vivo(partida.carpeta),
        tren,
        conductor,
        decir=lambda _: None,
        reloj=lambda: juego.simt,
        dormir=lambda _: None,
    )
    medidor.preparar()
    assert medidor.correr() == "no quedan pruebas"
    assert conductor.hechas == 1 and max(visto) > 8.5 and visto[-1] == 0
    assert {x for _, x in juego.escritos} >= {0.0, -0.75, 0.75}
    assert min(x for _, x in juego.escritos) == -0.75
