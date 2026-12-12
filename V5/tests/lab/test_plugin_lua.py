"""El plugin NexusLab ejecutado de verdad (con lupa) frente a un juego falso.

Lupa trae un Lua más moderno que el 5.0.2 del juego: se añaden las funciones de 5.0 que usa el
plugin (`string.gfind`, `table.getn`, `math.mod`). La sintaxis de 5.0 la comprueba aparte
`luac.exe -p` del juego, si está instalado.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from nexus5.adaptadores.juego import rutas
from nexus5.lab.contrato import Ciclo, Config, leer_ciclo, leer_saludo, linea_config, linea_orden

lupa = pytest.importorskip("lupa")

PLUGIN = rutas.V5 / "plugin" / "lab" / "NexusLab.lua"


class JuegoFalso:
    """Responde a `Call(...)` como lo haría TSC con una 323 en cabina."""

    def __init__(self) -> None:
        self.simt = 100.0
        self.llave = 1
        self.jugador = 1
        self.mandos: dict[str, float] = {
            "ThrottleAndBrake": 0.0,
            "TrainBrakeCylinderPressureBAR": 0.0,
            "Reverser": 1.0,
        }
        self.escritos: list[tuple[str, float]] = []

    def call(self, nombre: str, *args: Any) -> Any:
        respuestas: dict[str, Callable[[], Any]] = {
            "GetSimulationTime": lambda: self.simt,
            "GetIsEngineWithKey": lambda: self.llave,
            "GetIsPlayer": lambda: self.jugador,
            "GetRVNumber": lambda: "323210_64010",
            "GetSpeed": lambda: 12.5,
            "GetAcceleration": lambda: -0.1,
            "GetGradient": lambda: 0.4,
            "GetCurvature": lambda: 0.0,
            "GetConsistTotalMass": lambda: 132.0,
            "GetConsistLength": lambda: 72.0,
            "GetConsistType": lambda: 3,
            "GetTractiveEffort": lambda: 42.0,
            "GetIsInTunnel": lambda: 0,
            "IsExpertMode": lambda: True,  # booleano: el plugin lo escribe como 1
        }
        if nombre in respuestas:
            return respuestas[nombre]()
        if nombre == "GetCurvatureAhead":
            return 1500.0 if float(args[0]) > 0 else -800.0
        if nombre == "getNearPosition":
            return (972.25, 12.0, 978.5)
        if nombre == "getFarPosition":
            return (0, 0, 0, 0, 0, 0)
        if nombre == "GetNextStation":
            raise RuntimeError("no disponible en el plugin global")
        if nombre == "GetCurrentSpeedLimit":
            return (17.88, 17.88)
        if nombre == "GetNextSpeedLimit":
            direccion, desde = args[0], float(args[1])
            if direccion == 1:
                return (1, 17.88, 120.0)
            carteles = [(1, 22.35, 400.0), (1, 13.4, 900.0)]
            for c in carteles:
                if c[2] >= desde:
                    return c
            return (-1, 0, 0)
        if nombre == "GetNextRestrictiveSignal":
            desde = float(args[1])
            return (1, 0, 650.0, 3) if desde <= 650 else (0, 0, 0, -1)
        if nombre == "ControlExists":
            return 1 if args[0] in self.mandos else 0
        if nombre == "GetControlValue":
            return self.mandos[args[0]]
        if nombre == "GetControlMinimum":
            return -1.0
        if nombre == "GetControlMaximum":
            return 1.0
        if nombre == "SetControlValue":
            self.mandos[args[0]] = float(args[2])
            self.escritos.append((args[0], float(args[2])))
            return None
        raise AssertionError(f"llamada inesperada: {nombre}{args}")

    def syscall(self, nombre: str, *args: Any) -> Any:
        if nombre == "ScenarioManager:GetTimeOfDay":
            return 30000.0
        if nombre == "ScenarioManager:GetScenarioTime":
            return 55.0
        if nombre == "ScenarioManager:IsAtDestination":
            return 1 if args == ("2G10", "Erdington Platform 2") else 0
        raise AssertionError(f"SysCall inesperada: {nombre}{args}")


class Plugin:
    def __init__(self, carpeta: Path, juego: JuegoFalso, antes: str = "") -> None:
        self.carpeta = carpeta
        self.juego = juego
        lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(
            "string.gfind = string.gmatch\n"
            "table.getn = function(t) return #t end\n"
            "math.mod = math.fmod\n"
        )
        g = lua.globals()
        g.Call = juego.call
        g.SysCall = juego.syscall
        lua.execute(antes)  # lo que el envoltorio define antes de cargar el plugin
        lua.execute(PLUGIN.read_text(encoding="utf-8"))
        self.lua = lua

    def frames(self, n: int) -> None:
        for _ in range(n):
            self.lua.globals().getdata()
        error = self.carpeta / "plugins" / rutas.ERROR
        assert not error.exists(), error.read_text(encoding="utf-8")

    def ciclo(self) -> Ciclo:
        return leer_ciclo((self.carpeta / "plugins" / rutas.CICLO).read_text(encoding="utf-8"))


@pytest.fixture
def plugin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Plugin:
    (tmp_path / "plugins").mkdir()
    monkeypatch.chdir(tmp_path)  # el plugin abre «plugins/...» relativo, como en el juego
    return Plugin(tmp_path, JuegoFalso())


def test_luac_del_juego_acepta_el_plugin() -> None:
    luac = rutas.railworks() / "luac.exe"
    if not luac.is_file():
        pytest.skip("RailWorks no instalado")
    resultado = subprocess.run([str(luac), "-p", str(PLUGIN)], capture_output=True, text=True)
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr


def test_escribe_un_ciclo_cada_5_frames(plugin: Plugin) -> None:
    plugin.frames(4)
    assert not (plugin.carpeta / "plugins" / rutas.CICLO).exists()
    plugin.frames(1)
    c = plugin.ciclo()
    assert c.seq == 1 and c.llave and c.simt == 100.0
    assert c.numero("nx") == 972.25 and c.numero("nz") == 978.5
    assert c.valores["far"] == "0.0000/0.0000/0.0000/0.0000/0.0000/0.0000"
    assert c.valores["est_ok"] == 0.0  # GetNextStation falla: se anota, no rompe
    assert c.numero("l1_v") == 22.35 and c.numero("l2_d") == 900.0 and "l3_d" not in c.valores
    assert c.numero("latras_d") == 120.0
    assert c.numero("s1_d") == 650.0 and c.numero("s2_r") == 0.0
    assert c.mandos()["Reverser"] == 1.0
    cabecera, mandos = leer_saludo(
        (plugin.carpeta / "plugins" / rutas.SALUDO).read_text(encoding="utf-8")
    )
    assert cabecera["rv"] == "323210_64010"
    assert set(mandos) == set(plugin.juego.mandos)


def test_vehiculo_sin_llave_no_escribe(plugin: Plugin) -> None:
    # El juego corre el plugin una vez por vehículo; solo el del jugador (llave) escribe.
    plugin.juego.llave = 0
    plugin.frames(20)
    assert not (plugin.carpeta / "plugins" / rutas.CICLO).exists()
    assert not (plugin.carpeta / "plugins" / rutas.SALUDO).exists()
    plugin.juego.llave = 1
    plugin.frames(5)
    c = plugin.ciclo()
    assert c.llave and c.seq == 1 and "v" in c.valores


def test_sigue_escribiendo_si_pierde_la_llave(plugin: Plugin) -> None:
    # P42DC, 2026-12-12: cuatro ciclos y silencio, con el tren del jugador en marcha.
    plugin.frames(5)
    plugin.juego.llave = 0
    plugin.frames(5)
    c = plugin.ciclo()
    assert c.seq == 2 and not c.llave and c.numero("v") == 12.5
    # Sin la llave no se manda nada al tren.
    orden = plugin.carpeta / "plugins" / rutas.ORDEN
    orden.write_text(linea_orden(7, c.sesion, 999.0, {"Reverser": 0.0}), encoding="utf-8")
    plugin.frames(5)
    assert plugin.ciclo().seq == 3 and plugin.juego.escritos == []
    # Si deja de ser el tren del jugador, se calla.
    plugin.juego.jugador = 0
    plugin.frames(20)
    assert plugin.ciclo().seq == 3


def test_un_fallo_del_script_de_la_loco_no_calla_el_plugin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # P42DC, 2026-12-12: su Update calcula math.mod(nil, 10) si la señal no manda un límite, y el
    # envoltorio de la app llama a getdata() justo después.
    (tmp_path / "plugins").mkdir()
    monkeypatch.chdir(tmp_path)
    envoltorio = """
        llamadas = 0
        previous_update = function(intervalo)
            llamadas = llamadas + intervalo
            if llamadas > 5 then math.mod(limite, 10) end
        end
    """
    plugin = Plugin(tmp_path, JuegoFalso(), antes=envoltorio)
    plugin.lua.execute("function Update(i) previous_update(i) getdata() end")
    for _ in range(10):
        plugin.lua.globals().Update(1)
    c = plugin.ciclo()
    assert plugin.lua.globals().llamadas == 10  # el original se sigue llamando
    assert c.seq == 2 and c.numero("script_n") == 5
    assert "number expected" in str(c.valores["script_err"])


def test_diagnostico_de_un_vehiculo_sin_llave(plugin: Plugin) -> None:
    diag = plugin.carpeta / "plugins" / rutas.DIAG
    plugin.juego.llave = 0
    for _ in range(30):
        plugin.frames(5)
        plugin.juego.simt += 2.5
    lineas = diag.read_text(encoding="utf-8").splitlines()
    assert len(lineas) == 12  # cada 5 s y con tope
    assert "|llave_ok:1|llave_tipo:number|llave:0|tuvo_llave:0|jugador:1.0000|" in lineas[0]


def test_diagnostico_de_un_tren_ajeno_es_una_linea(plugin: Plugin) -> None:
    plugin.juego.llave = plugin.juego.jugador = 0
    for _ in range(10):
        plugin.frames(5)
        plugin.juego.simt += 5
    diag = plugin.carpeta / "plugins" / rutas.DIAG
    assert len(diag.read_text(encoding="utf-8").splitlines()) == 1


def test_cede_si_otro_vehiculo_tiene_la_llave(plugin: Plugin) -> None:
    plugin.frames(5)
    plugin.juego.llave = 0
    ruta = plugin.carpeta / "plugins" / rutas.CICLO
    otro = ruta.read_text(encoding="utf-8").replace(plugin.ciclo().sesion, "otra-1")
    ruta.write_text(otro, encoding="utf-8")
    plugin.frames(20)
    assert ruta.read_text(encoding="utf-8") == otro


def test_config_y_rename(plugin: Plugin) -> None:
    config = linea_config(Config(cada=1, escritura="rename", carteles=1, senales=0))
    (plugin.carpeta / "plugins" / rutas.CONFIG).write_text(config, encoding="utf-8")
    plugin.frames(5)  # primer ciclo: lee la config
    plugin.frames(1)
    c = plugin.ciclo()
    assert c.seq == 2 and c.valores["escritura"] == "rename"
    assert "l2_d" not in c.valores and "s1_d" not in c.valores
    plugin.frames(1)
    assert plugin.ciclo().numero("rename_ok") == 1


def _orden(plugin: Plugin, seq: int, sesion: str, caduca: float, **mandos: float) -> None:
    linea = linea_orden(seq, sesion, caduca, mandos)
    (plugin.carpeta / "plugins" / rutas.ORDEN).write_text(linea, encoding="utf-8")


def test_orden_con_eco_y_sin_repetir(plugin: Plugin) -> None:
    plugin.frames(5)
    sesion = plugin.ciclo().sesion
    _orden(plugin, 10, sesion, 103.0, ThrottleAndBrake=-0.5)
    plugin.frames(5)
    c = plugin.ciclo()
    assert c.numero("orden_seq") == 10 and c.numero("orden_t") == 100.0
    assert c.mandos()["ThrottleAndBrake"] == -0.5
    plugin.frames(20)  # el fichero sigue ahí: no se vuelve a aplicar
    assert plugin.juego.escritos == [("ThrottleAndBrake", -0.5)]


def test_orden_de_otra_sesion_o_caducada_no_hace_nada(plugin: Plugin) -> None:
    plugin.frames(5)
    sesion = plugin.ciclo().sesion
    _orden(plugin, 11, "sesion-vieja", 999.0, ThrottleAndBrake=-1.0)
    plugin.frames(5)
    c = plugin.ciclo()
    assert c.valores["orden_rechazo"] == "sesion" and c.numero("orden_rech_seq") == 11
    _orden(plugin, 12, sesion, 99.0, ThrottleAndBrake=-1.0)
    plugin.frames(5)
    c = plugin.ciclo()
    assert c.valores["orden_rechazo"] == "caducada" and c.numero("orden_rech_seq") == 12
    assert plugin.juego.escritos == []


def test_mando_que_no_existe_no_se_escribe(plugin: Plugin) -> None:
    plugin.frames(5)
    _orden(plugin, 13, plugin.ciclo().sesion, 103.0, NoExiste=1.0)
    plugin.frames(5)
    assert plugin.ciclo().numero("orden_n") == 0
    assert plugin.juego.escritos == []


def test_funciones_nuevas_y_paradas(plugin: Plugin) -> None:
    (plugin.carpeta / "plugins" / rutas.PARADAS).write_text(
        "servicio:2G10\nparada:Chester Road Platform 2\nparada:Erdington Platform 2\n",
        encoding="utf-8",
    )
    plugin.frames(5)
    c = plugin.ciclo()
    # Lo que el juego no tiene sale «x» (GetIsNearCamera no está en el juego falso).
    assert c.valores["te"] == 42.0 and c.valores["tunel"] == 0.0
    assert c.valores["cerca_cam"] == "x"
    assert c.valores["curv200"] == 1500.0 and c.valores["curv_atras"] == -800.0
    assert c.valores["esc_t"] == 55.0
    assert c.valores["dest1"] == 0.0 and c.valores["dest2"] == 1.0
    saludo = (plugin.carpeta / "plugins" / rutas.SALUDO).read_text(encoding="utf-8")
    assert "|f_IsExpertMode:1|" in saludo and "|f_servicio:2G10|f_paradas:2" in saludo


def test_vigila_un_servicio_de_29_paradas(plugin: Plugin) -> None:
    """El más largo de los escenarios instalados. New Street 08A es la 14.ª en «Snow Joke»."""
    nombres = [f"Parada {i}" for i in range(1, 29)] + ["Erdington Platform 2"]
    (plugin.carpeta / "plugins" / rutas.PARADAS).write_text(
        "servicio:2G10\n" + "".join(f"parada:{n}\n" for n in nombres), encoding="utf-8"
    )
    plugin.frames(5)
    c = plugin.ciclo()
    assert c.valores["dest28"] == 0.0 and c.valores["dest29"] == 1.0


def test_mandos_de_la_dll_sustituyen_a_la_lista(plugin: Plugin) -> None:
    plugin.juego.mandos["Driver Blind"] = 0.0
    (plugin.carpeta / "plugins" / rutas.MANDOS).write_text(
        "Driver Blind\nReverser\nNoExiste\n", encoding="utf-8"
    )
    plugin.frames(5)
    saludo = (plugin.carpeta / "plugins" / rutas.SALUDO).read_text(encoding="utf-8")
    assert "|fuente_mandos:dll|" in saludo
    assert "m_Driver Blind:" in saludo and "m_Reverser:" in saludo
    assert "m_NoExiste" not in saludo and "m_ThrottleAndBrake" not in saludo
    assert "c_Driver Blind" in plugin.ciclo().valores
