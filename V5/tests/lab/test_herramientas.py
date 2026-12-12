"""Captura, resumen, órdenes, escenario y frenadas de V4, sin juego."""

from __future__ import annotations

import io
import json
import sqlite3
import threading
import time
from pathlib import Path

import pytest

from nexus5.lab import rutas
from nexus5.lab.captura import capturar
from nexus5.lab.contrato import leer_pares
from nexus5.lab.escenario import con_posiciones, leer_servicio
from nexus5.lab.frenadas_v4 import agrupar, es_prueba
from nexus5.lab.orden import mandar, parsear_mandos
from nexus5.lab.posicion import Punto
from nexus5.lab.resumen import leer_captura, resumir


def ciclo(seq: int, simt: float, sesion: str = "s1", **campos: object) -> str:
    extra = "".join(f"|{k}:{v}" for k, v in campos.items())
    return (
        f"lab:NexusLab|contrato:lab-1|build:t|sesion:{sesion}|seq:{seq}|escritura:directo"
        f"|rename_ok:-1|ms_prev:1.5|llave:1{extra}|simt:{simt:.3f}"
    )


# ------------------------------------------------------------------ captura


def test_captura_guarda_ciclos_e_ilegibles(tmp_path: Path) -> None:
    fichero = tmp_path / rutas.CICLO
    fichero.write_text(ciclo(1, 10.0, v=5), encoding="utf-8")
    salida = io.StringIO()

    def escribir_mas() -> None:
        time.sleep(0.05)
        fichero.write_text("lab:NexusLab|contrato:lab-1|seq:2|v:5", encoding="utf-8")  # a medias
        time.sleep(0.05)
        fichero.write_text(ciclo(3, 10.2, v=6), encoding="utf-8")

    hilo = threading.Thread(target=escribir_mas)
    hilo.start()
    cuentas = capturar(tmp_path, salida, segundos=0.3, consola=False)
    hilo.join()
    assert cuentas["ciclo"] == 2 and cuentas["ilegible"] == 1
    tipos = [json.loads(linea)["tipo"] for linea in salida.getvalue().splitlines()]
    assert tipos == ["ciclo", "ilegible", "ciclo"]


# ------------------------------------------------------------------ resumen


def _evento(linea: str) -> str:
    return json.dumps({"tipo": "ciclo", "t": 0, "linea": linea})


def test_resumen_tiles_ordenes_y_gradiente() -> None:
    lineas: list[str] = []
    v = 20.0
    for i in range(30):
        v -= 0.05
        nx = (1000.0 + i * 3) % 1024
        lineas.append(
            _evento(
                ciclo(
                    i + 1,
                    10 + i * 0.2,
                    v=v,
                    grad=0.8,
                    ny=100 + i * 0.03,
                    nx=nx,
                    nz=500,
                    far="0.0000/0.0000",
                    l1_d=400,
                    l1_v=20,
                    s1_d=300,
                    s1_r=1,
                    c_ThrottleAndBrake=0.0,
                    orden_seq=7 if i > 10 else -1,
                    ms_mandos=0.4,
                )
            )
        )
    lineas.append(json.dumps({"tipo": "ilegible", "t": 0, "linea": "x", "motivo": "m"}))
    r = resumir(leer_captura(lineas))
    assert r.ciclos == 30 and r.ilegibles == 1 and r.huecos_seq == 0
    assert r.ciclos_por_s_juego == 5.0
    assert r.saltos_tile_x == 1 and r.saltos_tile_z == 0
    assert r.ordenes_aplicadas == 1
    assert r.carteles_por_ciclo == {"1": 30} and r.senales_por_ciclo == {"1": 30}
    assert r.far_distinto_de_cero == 0
    assert r.mandos_vistos == ["ThrottleAndBrake"]


def test_resumen_signo_del_gradiente_cambia_en_el_viaje() -> None:
    """Una subida seguida del 1 %, con `grad` positivo en la primera mitad y negativo después."""
    lineas = [
        _evento(ciclo(i + 1, i * 0.1, v=20, grad=1.0 if i < 100 else -1.0, ny=50 + i * 0.02))
        for i in range(201)
    ]
    r = resumir(leer_captura(lineas))
    assert r.grad_es_subida > 5 and r.grad_es_bajada > 5 and r.grad_no_cuadra == 0


# ------------------------------------------------------------------ órdenes


def test_parsear_mandos() -> None:
    assert parsear_mandos(["A=0.25", " B = -1"]) == {"A": 0.25, "B": -1.0}
    with pytest.raises(ValueError):
        parsear_mandos(["A:1"])


def test_mandar_espera_el_eco(tmp_path: Path) -> None:
    (tmp_path / rutas.CICLO).write_text(ciclo(1, 50.0, c_TrainBrakeControl=0), encoding="utf-8")

    def plugin_falso() -> None:
        orden = tmp_path / rutas.ORDEN
        for _ in range(200):
            if orden.exists():
                pares = leer_pares(orden.read_text(encoding="utf-8"))
                eco = ciclo(
                    2,
                    50.1,
                    c_TrainBrakeControl=pares["TrainBrakeControl"],
                    orden_seq=pares["seq"],
                    orden_t=50.1,
                )
                (tmp_path / rutas.CICLO).write_text(eco, encoding="utf-8")
                return
            time.sleep(0.005)

    hilo = threading.Thread(target=plugin_falso)
    hilo.start()
    eco = mandar(tmp_path, {"TrainBrakeControl": 0.25}, espera_max_s=2)
    hilo.join()
    assert eco.rechazo == "" and eco.simt_orden == 50.1
    assert eco.mandos == {"TrainBrakeControl": 0.25}
    pares = leer_pares((tmp_path / rutas.ORDEN).read_text(encoding="utf-8"))
    assert pares["sesion"] == "s1" and float(pares["caduca"]) == 53.0
    assert pares["seq"] == "1"  # el primero de la sesión: entero pequeño, exacto en float32


def test_mandar_sin_cabina(tmp_path: Path) -> None:
    (tmp_path / rutas.CICLO).write_text(ciclo(1, 5.0).replace("llave:1", "llave:0"), "utf-8")
    with pytest.raises(RuntimeError):
        mandar(tmp_path, {"A": 1.0})


# ------------------------------------------------------------------ escenario

ESCENARIO = """<?xml version="1.0" encoding="utf-8"?>
<cRecordSet xmlns:d="http://www.kuju.com/TnT/2003/Delta" d:version="1.0">
 <Record>
  <cConsist>
   <RailVehicles>
    <cOwnedEntity>
     <Component><cEngine><x/></cEngine></Component>
     <cPosOri><RFarMatrix><cFarMatrix><RFarPosition><cFarVector2>
      <X><cFarCoordinate>
       <RouteCoordinate><cRouteCoordinate><Distance d:type="sInt32">-128</Distance></cRouteCoordinate></RouteCoordinate>
       <TileCoordinate><cTileCoordinate><Distance d:type="sFloat32">972.256</Distance></cTileCoordinate></TileCoordinate>
      </cFarCoordinate></X>
      <Z><cFarCoordinate>
       <RouteCoordinate><cRouteCoordinate><Distance d:type="sInt32">135</Distance></cRouteCoordinate></RouteCoordinate>
       <TileCoordinate><cTileCoordinate><Distance d:type="sFloat32">978.411</Distance></cTileCoordinate></TileCoordinate>
      </cFarCoordinate></Z>
     </cFarVector2></RFarPosition></cFarMatrix></RFarMatrix></cPosOri>
     <BlueprintID><iBlueprintLibrary-cAbsoluteBlueprintID><BlueprintID>RailVehicles\\Class323.xml</BlueprintID></iBlueprintLibrary-cAbsoluteBlueprintID></BlueprintID>
     <Name>[CC] Class 323 DMS(A) nd</Name>
    </cOwnedEntity>
   </RailVehicles>
   <Driver>
    <cDriver>
     <FinalDestination><cDriverInstructionTarget><DisplayName>Four Oaks Platform 3</DisplayName></cDriverInstructionTarget></FinalDestination>
     <PlayerDriver d:type="bool">1</PlayerDriver>
     <ServiceName><Localisation-cUserLocalisedString><English>2G10 / 5U26</English></Localisation-cUserLocalisedString></ServiceName>
     <InitialRV><e>323210_64010</e></InitialRV>
     <StartTime>29580</StartTime>
     <DriverInstructionContainer><cDriverInstructionContainer><DriverInstruction>
      <cPickUpPassengers><DeltaTarget><cDriverInstructionTarget>
       <DisplayName>Four Oaks Platform 3</DisplayName><EntityName>Four Oaks Platform 3</EntityName>
       <Duration>10</Duration><Waypoint>0</Waypoint><DueTime>125</DueTime>
      </cDriverInstructionTarget><cDriverInstructionTarget>
       <DisplayName>Sutton Coldfield Platform 2</DisplayName><EntityName>Sutton Coldfield Platform 2</EntityName>
       <Duration>30</Duration><Waypoint>0</Waypoint><DueTime>360</DueTime>
      </cDriverInstructionTarget></DeltaTarget></cPickUpPassengers>
      <cStopAtDestinations><DeltaTarget><cDriverInstructionTarget>
       <DisplayName>Proof House Jn</DisplayName><EntityName>Proof House Jn</EntityName>
       <Waypoint>1</Waypoint><DueTime>0</DueTime>
      </cDriverInstructionTarget></DeltaTarget></cStopAtDestinations>
     </DriverInstruction></cDriverInstructionContainer></DriverInstructionContainer>
    </cDriver>
   </Driver>
  </cConsist>
 </Record>
</cRecordSet>
"""


def test_leer_servicio_y_posiciones(tmp_path: Path) -> None:
    xml = tmp_path / "Scenario.xml"
    xml.write_text(ESCENARIO, encoding="utf-8")
    s = leer_servicio(xml)
    assert s.nombre == "2G10 / 5U26" and s.inicio_s == 29580 and s.rv_inicial == ["323210_64010"]
    assert s.tile_inicial == (-128, 135)
    assert s.posicion_inicial == Punto(-128 * 1024 + 972.256, 135 * 1024 + 978.411)
    assert [(p.nombre, p.hora_s, p.paso) for p in s.paradas] == [
        ("Four Oaks Platform 3", 125, False),
        ("Sutton Coldfield Platform 2", 360, False),
        ("Proof House Jn", 0, True),
    ]
    assert s.destino_final == "Four Oaks Platform 3"

    db = tmp_path / "scenarios.db"
    conexion = sqlite3.connect(db)
    conexion.execute("CREATE TABLE route_entities (route_id, name, world_x, world_z)")
    conexion.execute(
        "INSERT INTO route_entities VALUES ('r1', 'Four Oaks Platform 3', -130080.8, 139161.3)"
    )
    conexion.commit()
    conexion.close()
    s2 = con_posiciones(s, db, "r1")
    assert s2.paradas[0].posicion == Punto(-130080.8, 139161.3)
    assert s2.paradas[1].posicion is None
    anden = s2.paradas[0].posicion
    assert anden is not None and s.posicion_inicial is not None
    assert round(anden.distancia(s.posicion_inicial)) == 60


# ------------------------------------------------------------------ frenadas de V4


def test_frenadas_v4() -> None:
    base = {
        "profile": "class323",
        "notch": "B2",
        "start_speed_ms": 18.0,
        "train_mass": 132,
        "avg_decel_ms2": 0.7,
        "max_decel_ms2": 1.4,
        "duration_s": 20.0,
        "loco": "DTG / CrossCity / [CC] Class 323 DMS(B)",
    }
    eventos = [
        base,
        {**base, "avg_decel_ms2": 0.8},
        {**base, "loco": "test_post_fix"},
        {**base, "loco": "DETECTING..."},
        {**base, "start_speed_ms": 35.0},
    ]
    assert es_prueba(eventos[2]) and es_prueba(eventos[3]) and not es_prueba(base)
    grupos = agrupar(eventos)
    assert [(g.banda, g.n, g.decel_media) for g in grupos] == [("alta", 1, 0.7), ("media", 2, 0.75)]


# ------------------------------------------------------------------ panel


def test_panel_sirve_estado_y_pagina(tmp_path: Path) -> None:
    import urllib.request

    from nexus5.lab.panel import estado, servidor

    assert "plugin instalado" in estado(tmp_path)["aviso"]
    (tmp_path / rutas.CICLO).write_text(ciclo(4, 12.5, v=3.5, c_Reverser=1), encoding="utf-8")
    (tmp_path / rutas.SALUDO).write_text("lab:NexusLab|rv:x|m_Reverser:-1/1", encoding="utf-8")
    srv = servidor(tmp_path, 0)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    try:
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        with urllib.request.urlopen(f"{base}/estado") as r:
            datos = json.loads(r.read())
        assert datos["ciclo"]["seq"] == 4 and datos["ciclo"]["v"] == 3.5
        assert datos["saludo"]["mandos"] == {"Reverser": [-1.0, 1.0]}
        with urllib.request.urlopen(base) as r:
            assert b"NexusLab" in r.read()
    finally:
        srv.shutdown()
        srv.server_close()


# ------------------------------------------------------------------ blueprint

MOTOR_XML = """<?xml version="1.0" encoding="utf-8"?>
<cBlueprintLoader xmlns:d="http://www.kuju.com/TnT/2003/Delta" d:version="1.0">
 <Blueprint><cEngineBlueprint>
  <RailVehicleComponent><cEngineComponentBlueprint>
   <Mass d:type="sFloat32">46</Mass>
  </cEngineComponentBlueprint></RailVehicleComponent>
  <EngineSimulationContainer><cEngineSimContainerBlueprint><EngineSimFile>
   <iBlueprintLibrary-cAbsoluteBlueprintID>
    <BlueprintSetID><iBlueprintLibrary-cBlueprintSetID>
     <Provider d:type="cDeltaString">DTG</Provider>
     <Product d:type="cDeltaString">Ruta</Product>
    </iBlueprintLibrary-cBlueprintSetID></BlueprintSetID>
    <BlueprintID d:type="cDeltaString">Tren\\Simulation\\Motor Simulation.xml</BlueprintID>
   </iBlueprintLibrary-cAbsoluteBlueprintID>
  </EngineSimFile></cEngineSimContainerBlueprint></EngineSimulationContainer>
 </cEngineBlueprint></Blueprint>
</cBlueprintLoader>
"""

SIM_XML = """<?xml version="1.0" encoding="utf-8"?>
<cBlueprintLoader xmlns:d="http://www.kuju.com/TnT/2003/Delta" d:version="1.0">
 <Blueprint><cEngineSimBlueprint>
  <A><MaxForce d:type="sFloat32">40</MaxForce></A>
  <B><MaxForce d:type="sFloat32">1100</MaxForce></B>
 </cEngineSimBlueprint></Blueprint>
</cBlueprintLoader>
"""


def test_blueprint_aplana_y_sigue_la_simulacion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from nexus5.lab.blueprint import leer

    sim = tmp_path / "Assets" / "DTG" / "Ruta" / "Tren" / "Simulation"
    sim.mkdir(parents=True)
    (sim / "Motor Simulation.xml").write_text(SIM_XML, encoding="utf-8")
    motor = tmp_path / "motor.xml"
    motor.write_text(MOTOR_XML, encoding="utf-8")
    monkeypatch.setenv("NEXUS_RAILWORKS_DIR", str(tmp_path))

    solo = leer(motor)
    assert (solo[str(motor)][0].ruta, solo[str(motor)][0].valor) == (
        "cEngineBlueprint/RailVehicleComponent/cEngineComponentBlueprint/Mass",
        "46",
    )
    todo = leer(motor, seguir=True)
    assert len(todo) == 2
    valores = next(vs for k, vs in todo.items() if k.endswith("Motor Simulation.xml"))
    assert [(v.ruta, v.valor) for v in valores] == [
        ("cEngineSimBlueprint/A/MaxForce", "40"),
        ("cEngineSimBlueprint/B/MaxForce", "1100"),
    ]


def test_blueprint_mandos_con_muescas(tmp_path: Path) -> None:
    from nexus5.lab.blueprint import mandos

    xml = tmp_path / "cabina.xml"
    xml.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<cBlueprintLoader xmlns:d="http://www.kuju.com/TnT/2003/Delta" d:version="1.0">
 <Blueprint><cEngineBlueprint><ControlValues>
  <cControlContainerBlueprint-cControlValue>
   <ControlName d:type="cDeltaString">ThrottleAndBrake</ControlName>
   <MinimumValue d:type="sFloat32">-1</MinimumValue>
   <MaximumValue d:type="sFloat32">1</MaximumValue>
   <InterfaceElements><cControlContainerBlueprint-cInteriorIrregularNotchedLever><Notch>
    <cControlContainerBlueprint-cInteriorIrregularNotchedLever-cExtendedNotchData>
     <Identifier d:type="cDeltaString">Brake 2</Identifier>
     <Value d:type="sFloat32">-0.5</Value>
    </cControlContainerBlueprint-cInteriorIrregularNotchedLever-cExtendedNotchData>
    <cControlContainerBlueprint-cInteriorIrregularNotchedLever-cExtendedNotchData>
     <Identifier d:type="cDeltaString">Off</Identifier>
     <Value d:type="sFloat32">0</Value>
    </cControlContainerBlueprint-cInteriorIrregularNotchedLever-cExtendedNotchData>
   </Notch></cControlContainerBlueprint-cInteriorIrregularNotchedLever></InterfaceElements>
  </cControlContainerBlueprint-cControlValue>
  <cControlContainerBlueprint-cControlValue>
   <ControlName d:type="cDeltaString">Regulator</ControlName>
   <MinimumValue d:type="sFloat32">0</MinimumValue>
   <MaximumValue d:type="sFloat32">1</MaximumValue>
  </cControlContainerBlueprint-cControlValue>
 </ControlValues></cEngineBlueprint></Blueprint>
</cBlueprintLoader>
""",
        encoding="utf-8",
    )
    lista = mandos(xml)
    assert [(m.nombre, m.minimo, m.maximo, m.muescas) for m in lista] == [
        ("ThrottleAndBrake", -1.0, 1.0, [("Brake 2", -0.5), ("Off", 0.0)]),
        ("Regulator", 0.0, 1.0, []),
    ]
