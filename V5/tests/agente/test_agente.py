"""El proceso en vivo, solo mirando: reconoce, decide, apunta y no manda nada."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from concurrent.futures import Future
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import pytest

from nexus5.adaptadores.ficheros.sesion import CONDUCCION, SESION, TECNICO, Registro, leer_tecnico
from nexus5.adaptadores.juego.contrato import Config, OrdenTexto, Rango, Saludo
from nexus5.adaptadores.juego.reconocer import Huella, SinEscenario
from nexus5.agente import bucle
from nexus5.agente.__main__ import correr
from nexus5.agente.bucle import Agente, Entorno
from nexus5.agente.parar import Parar, Peticion, codigo_tecla, flanco
from nexus5.agente.preparar import Viaje, en_el_momento, en_otro_hilo
from nexus5.agente.unico import YaHayOtro, unico
from nexus5.config.carga import cargar
from nexus5.nucleo.lectura import CartelLeido, Eco, Lectura
from nexus5.panel.estado import EstadoPanel
from nexus5.simulador.tren import Fisica, Tren, avanzar
from nexus5.via.geometria import Anden, Segmento, Tramo, TrozoDeAnden
from nexus5.via.itinerario import Etapa
from nexus5.via.red import Red
from nexus5.via.servicio import Parada

LOCO = ("DTG", "CrossCity", "[CC] Class 323 DMS(A)")
U = (0.8, 0.6)


def etapa(nombre: str, desde: float | None, paso: bool = False) -> Etapa:
    anden = None
    if desde is not None:
        anden = Anden(nombre, [TrozoDeAnden("A", desde, desde + 170)], "Marker - platform")
    return Etapa(Parada(nombre, nombre, 0, 0, paso, "cPickUpPassengers"), anden)


def viaje(_: Huella) -> Viaje:
    red = Red({"A": Tramo([Segmento("cCurveStraight", 3000, (0.0, 0.0), U)])}, [])
    etapas = (etapa("Uno", 1000), etapa("Sin|sitio", None), etapa("Paso", None, paso=True))
    return Viaje(Path("Rutas/la-ruta/Scenarios/el-escenario"), "2G10", etapas, red)


@dataclass
class Plugin:
    """Contesta como el de verdad: hasta que no acepta la configuración, solo datos comunes."""

    no_tiene: set[str] = field(default_factory=lambda: set[str]())
    configs: list[Config] = field(default_factory=lambda: list[Config]())
    crudo: str = ""
    sesion: str = "s1"
    seq: int = 0
    t: float = 100.0
    s: float = 100.0
    """Metros por la vía del centro del primer coche."""
    v: float = 0.0
    palanca: float | None = 0.0
    carteles: tuple[CartelLeido, ...] = ()
    callado: bool = False
    ordenes: list[OrdenTexto] = field(default_factory=lambda: list[OrdenTexto]())
    eco: Eco = field(default_factory=Eco)
    fisica: Fisica | None = None
    """Con ella, el tren frena según la palanca; sin ella, va siempre a `v`."""
    freno_ms2: float = 0.0
    castigo: bool = False
    """El tren frena por su cuenta (AWS sin atender) hasta que la palanca esté a 0 (J50)."""

    def ordenar(self, orden: OrdenTexto) -> None:
        self.ordenes.append(orden)

    def _obedecer(self) -> None:
        """Como el Lua: solo lo que deja la configuración, y cada orden una vez."""
        o = self.ordenes[-1] if self.ordenes else None
        if o is None or o.seq <= max(self.eco.seq, self.eco.rechazada):
            return
        config = next(c for c in self.configs if c.gen == self.gen)
        rangos = {r.mando: r for r in config.escribir}
        ((mando, valor),) = o.mandos.items()
        r = rangos.get(mando)
        if o.gen != self.gen or r is None or not r.minimo <= valor <= r.maximo:
            self.eco = replace(self.eco, rechazada=o.seq, motivo="rango")
            return
        self.eco = Eco(o.seq, self.t, (self.palanca,))
        self.palanca = valor

    def _rodar(self) -> None:
        if self.fisica is None or self.palanca is None:
            return
        self.castigo = self.castigo and self.palanca != 0.0
        freno = -0.75 if self.castigo else min(self.palanca, 0.0)
        tren = Tren(0.0, self.v, self.palanca, self.freno_ms2)
        nuevo = avanzar(self.fisica, tren, freno, 0.1)
        self.v, self.freno_ms2 = nuevo.v_ms, nuevo.freno_ms2

    def _falta(self) -> str | None:
        return next((m for m in self.configs[-1].leer if m in self.no_tiene), None)

    @property
    def gen(self) -> int:
        buenas = [c for c in self.configs if not set(c.leer) & self.no_tiene]
        return buenas[-1].gen if buenas else 0

    def saludo(self) -> Saludo | None:
        falta = self._falta() if self.configs else None
        if falta is None:
            return Saludo("b", self.sesion, "", self.gen)
        return Saludo("b", self.sesion, "", self.gen, f"no_existe:{falta}", self.configs[-1].gen)

    def configurar(self, config: Config) -> None:
        self.configs.append(config)

    def ciclo(self) -> Lectura | None:
        if self.callado:
            return None
        self._rodar()
        self._obedecer()
        self.seq, self.t, self.s = self.seq + 1, self.t + 0.1, self.s + self.v * 0.1
        self.crudo = f"ciclo {self.seq}"
        x, z = self.s * U[0], self.s * U[1]
        datos = {
            **{"v": self.v, "acel": 0.0, "nx": x % 1024, "nz": z % 1024, "grad": 0.0},
            **{"long": 144.2, "masa": 264.0, "hora": 30_000.0 + self.t, "esc_t": self.t},
            **{"lim_via": 26.8, "lim_senal": None},
        }
        lectura = Lectura(self.sesion, self.gen, self.seq, self.t, "323219", datos)
        if not self.gen:
            return lectura
        leer = next(c for c in self.configs if c.gen == self.gen).leer
        mandos = dict.fromkeys(leer, 0.0) | {"ThrottleAndBrake": self.palanca}
        if "TrainBrakeControl" in mandos:
            mandos["TrainBrakeControl"] = 1.0 if self.castigo else max(0.0, -(self.palanca or 0.0))
        if "DoorInterlock" in mandos:
            mandos["DoorInterlock"] = 1.0
        return replace(lectura, mandos=mandos, carteles=self.carteles, eco=self.eco)


@dataclass
class Prueba:
    carpeta: Path
    plugin: Plugin = field(default_factory=Plugin)
    dicho: list[str] = field(default_factory=lambda: list[str]())
    cambios: dict[str, Any] = field(default_factory=lambda: dict[str, Any]())
    agente: Agente = field(init=False)

    def __post_init__(self) -> None:
        base = Entorno(
            fuente=self.plugin,
            loco=lambda: LOCO,
            viaje=viaje,
            lanzar=en_el_momento,
            sesiones=self.carpeta,
            decir=self.dicho.append,
        )
        self.agente = Agente(replace(base, **self.cambios))

    def vueltas(self, n: int) -> None:
        for _ in range(n):
            self.agente.vuelta()

    def acabar(self) -> Path:
        self.agente.cerrar()
        return sorted(self.carpeta.iterdir())[-1]

    @property
    def texto(self) -> str:
        return "\n".join(self.dicho)


def lineas(carpeta: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in (carpeta / CONDUCCION).read_text("utf-8").splitlines()]


def test_un_viaje_entero(tmp_path: Path) -> None:
    p = Prueba(tmp_path)
    p.plugin.v = 20.0
    p.vueltas(200)  # 400 m
    assert "tren: [CC] Class 323" in p.texto
    assert "servicio: 2G10, 2 paradas" in p.texto
    assert "Sin|sitio: la ruta no dice dónde está el andén" in p.texto
    assert "siguiente parada: Uno" in p.texto
    p.vueltas(150)
    assert "V5 frenaría: Uno a " in p.texto
    p.plugin.s, p.plugin.v = 1153.0, 2.0
    p.vueltas(5)
    p.plugin.v = 0.0
    p.vueltas(3)
    assert "parado en Uno, a 4 m del final del andén" in p.texto

    carpeta = p.acabar()
    assert carpeta.name.endswith("_class323")
    sesion = json.loads((carpeta / SESION).read_text("utf-8"))
    assert (sesion["modo"], sesion["tren"], sesion["formacion"]) == ("mirar", "class323", "doble")
    assert (sesion["ruta"], sesion["escenario"]) == ("la-ruta", "el-escenario")
    assert sesion["config"]["frenado/margen_parada_m"] == [5.0, "usuario"]
    assert sesion["paradas"][0] == {"nombre": "Uno", "paso": False, "anden_m": 170.0}

    tecnico = list(leer_tecnico(carpeta))
    assert [x["linea"] for x in tecnico] == [f"ciclo {i}" for i in range(1, 359)]
    assert tecnico[-1]["v5"]["parada"] == "Uno"
    apuntes = lineas(carpeta)
    assert [x["evento"] for x in apuntes if "evento" in x][:3] == ["inicio", "tren", "escenario"]
    assert 34 <= sum("modo" in x for x in apuntes) <= 37  # una por segundo


def test_no_puede_mover_nada(tmp_path: Path) -> None:
    p = Prueba(tmp_path)
    p.plugin.v = 20.0
    p.vueltas(400)
    assert "V5 frenaría" in p.texto
    assert [c.escribir for c in p.plugin.configs] == [(), ()]
    assert p.plugin.ordenes == []


def test_configuracion_en_dos_tiempos(tmp_path: Path) -> None:
    """Primero el tren; cuando se sabe el escenario, también sus paradas."""
    futuro: Future[Viaje] = Future()
    lanzados: list[Callable[[], Any]] = []

    def lanzar[T](trabajo: Callable[[], T], /) -> Future[T]:
        lanzados.append(trabajo)
        if len(lanzados) == 1:
            return en_el_momento(trabajo)
        return futuro  # pyright: ignore[reportReturnType]

    p = Prueba(tmp_path, cambios={"lanzar": lanzar})
    p.plugin.v = 20.0
    p.vueltas(50)
    assert [c.paradas for c in p.plugin.configs] == [()]
    assert p.agente.s is not None
    assert p.agente.s.narrador.parada is None
    futuro.set_result(viaje(Huella(0.0, "")))
    p.vueltas(50)
    assert p.plugin.configs[-1].gen == 2
    assert p.plugin.configs[-1].servicio == "2G10"
    assert p.plugin.configs[-1].paradas == ("Uno", "Paso")  # la de la barra no cabe
    assert "siguiente parada: Uno" in p.texto


def test_si_falta_un_mando_sigue_sin_el(tmp_path: Path) -> None:
    p = Prueba(tmp_path, Plugin(no_tiene={"DoorInterlock"}))
    p.vueltas(60)
    assert p.texto.count("no tiene DoorInterlock") == 1
    assert "DoorInterlock" not in p.plugin.configs[-1].leer
    assert p.plugin.configs[-1].paradas == ("Uno", "Paso")
    assert p.plugin.gen == p.plugin.configs[-1].gen


def test_un_tren_que_no_conoce_se_graba(tmp_path: Path) -> None:
    p = Prueba(tmp_path, cambios={"loco": lambda: ("Otro", "Cosa", "Vapor")})
    p.vueltas(60)
    assert p.texto.count("V5 no conoce este tren, solo graba: Otro / Cosa / Vapor") == 1
    assert p.plugin.configs == []
    carpeta = p.acabar()
    assert carpeta.name.endswith("_desconocido")
    assert len(list(leer_tecnico(carpeta))) == 60


def test_la_dll_puede_tardar(tmp_path: Path) -> None:
    respuestas: list[Sequence[str]] = [(), (), LOCO]
    p = Prueba(tmp_path, cambios={"loco": lambda: respuestas.pop(0)})
    p.vueltas(15)
    assert "tren:" not in p.texto
    p.vueltas(60)
    assert "tren:" in p.texto
    assert len(list(leer_tecnico(p.acabar()))) == 75  # lo de antes también se guarda


def test_la_dll_falla(tmp_path: Path) -> None:
    def loco() -> Sequence[str]:
        raise FileNotFoundError("RailDriver64.dll")

    p = Prueba(tmp_path, cambios={"loco": loco})
    p.vueltas(250)
    assert "solo graba: FileNotFoundError" in p.texto


def test_sin_escenario_mira_los_carteles(tmp_path: Path) -> None:
    def ninguno(_: Huella) -> Viaje:
        raise SinEscenario("ninguno empieza a las 08:20")

    p = Prueba(tmp_path, cambios={"viaje": ninguno})
    p.plugin.v, p.plugin.carteles = 26.0, (CartelLeido(2, 9.0, 300.0),)
    p.vueltas(30)
    assert p.texto.count("así que sin andenes: ninguno empieza a las 08:20") == 1
    assert "V5 frenaría: cartel de 20 mph" in p.texto


def test_sesion_nueva_al_cambiar_de_cabina(tmp_path: Path) -> None:
    p = Prueba(tmp_path)
    p.vueltas(60)
    p.plugin.sesion, p.plugin.seq, p.plugin.configs = "s2", 0, []
    p.vueltas(60)
    assert p.texto.count("sesión nueva") == 2
    assert p.plugin.configs[0].sesion == "s2"
    p.acabar()
    assert len(list(tmp_path.iterdir())) == 2


def test_un_instante_en_otro_vehiculo_no_deja_carpeta(tmp_path: Path) -> None:
    p = Prueba(tmp_path)
    for i, ciclos in enumerate((60, 3, 16, 60)):
        p.plugin.sesion, p.plugin.seq, p.plugin.configs = f"s{i}", 0, []
        p.vueltas(ciclos)
    p.acabar()
    assert len(list(tmp_path.iterdir())) == 2


def test_el_tiempo_hacia_atras_es_otra_partida(tmp_path: Path) -> None:
    p = Prueba(tmp_path)
    p.vueltas(10)
    p.plugin.t = 5.0
    p.vueltas(1)
    assert "ha ido hacia atrás" in p.texto
    assert p.texto.count("sesión nueva") == 2


def test_un_fallo_no_para_la_grabacion(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def roto(*_: Any) -> Any:
        raise ZeroDivisionError("ay")

    p = Prueba(tmp_path)
    monkeypatch.setattr(bucle, "paso", roto)
    p.vueltas(60)
    assert p.texto.count("V5 ha fallado y deja de decidir; sigue grabando") == 1
    carpeta = p.acabar()
    assert len(list(leer_tecnico(carpeta))) == 60
    fallo = next(x for x in lineas(carpeta) if x.get("evento") == "fallo")
    assert "ZeroDivisionError" in fallo["detalle"]


def test_avisos_repetidos_una_vez(tmp_path: Path) -> None:
    p = Prueba(tmp_path)
    p.plugin.palanca = None
    p.vueltas(100)
    assert p.texto.count("falta un dato: palanca de freno") == 1


def test_avisa_si_no_llegan_ciclos(tmp_path: Path) -> None:
    p = Prueba(tmp_path)
    p.plugin.callado = True
    t = 0.0

    def dormir(_: float) -> None:
        nonlocal t
        t += 1.0
        if t == 40:
            p.plugin.callado = False
        if t == 41:
            raise KeyboardInterrupt

    def vueltas_de_una() -> bool:
        hubo = Agente.vuelta(p.agente)
        p.plugin.callado = p.plugin.callado or hubo
        return hubo

    p.agente.vuelta = vueltas_de_una
    with pytest.raises(KeyboardInterrupt):
        correr(p.agente, p.dicho.append, lambda: t, dormir)
    assert p.texto.count("No llegan ciclos") == 1
    assert p.texto.count("Llegan ciclos.") == 1


def test_el_tecnico_se_lee_aunque_se_corte(tmp_path: Path) -> None:
    r = Registro(tmp_path / "s")
    for i in range(30):
        r.tecnico({"linea": i}, i / 10)
    entero = (tmp_path / "s" / TECNICO).read_bytes()
    assert 20 <= len(list(leer_tecnico(tmp_path / "s"))) < 30  # como si se hubiera ido la luz
    r.cerrar()
    r.cerrar()
    assert (tmp_path / "s" / TECNICO).read_bytes()[: len(entero)] == entero
    assert [x["linea"] for x in leer_tecnico(tmp_path / "s")] == list(range(30))


def test_en_otro_hilo() -> None:
    assert en_otro_hilo(lambda: 3).result(timeout=5) == 3
    with pytest.raises(ValueError, match="mal"):
        en_otro_hilo(lambda: int("mal")).result(timeout=5)


# ---------------------------------------------------------------- mandando


def mandando(carpeta: Path, **cambios: Any) -> Prueba:
    """A 20 m/s hacia «Uno», que acaba a 1170 m."""
    fisica = Fisica.de_config(cargar("class323", sesion={"longitud_m": 144.2}).config)
    p = Prueba(carpeta, cambios={"manda": True, **cambios})
    p.plugin.v, p.plugin.fisica = 20.0, fisica
    return p


def hasta_que_frene(p: Prueba) -> None:
    for _ in range(600):
        p.agente.vuelta()
        if (p.plugin.palanca or 0.0) < 0:
            return
    raise AssertionError("V5 no ha frenado")


def test_mandando_para_en_el_anden(tmp_path: Path) -> None:
    p = mandando(tmp_path)
    hasta_que_frene(p)
    p.vueltas(900)
    assert p.plugin.v == 0.0
    assert 1170 - (p.plugin.s + 12.0) == pytest.approx(5.0, abs=2)
    assert "V5 frena: Uno a " in p.texto
    assert "frenaría" not in p.texto
    assert p.plugin.configs[-1].escribir == (Rango("ThrottleAndBrake", -0.75, 0.0),)
    # Una orden solo cuando cambia de posición, y nunca tracción ni emergencia.
    puestas = [o.mandos["ThrottleAndBrake"] for o in p.plugin.ordenes]
    assert all(-0.75 <= x <= -0.25 for x in puestas)  # tampoco suelta para volver a frenar
    assert len(puestas) < 12
    assert p.plugin.palanca is not None
    assert p.plugin.palanca < 0  # parado, el freno se queda puesto (A2)

    carpeta = p.acabar()
    assert json.loads((carpeta / SESION).read_text("utf-8"))["modo"] == "mandar"
    ordenes = [x["orden"] for x in leer_tecnico(carpeta) if "orden" in x]
    assert [o[0] for o in ordenes] == [o.seq for o in p.plugin.ordenes]


def test_la_tecla_quita_la_palanca_y_la_devuelve(tmp_path: Path) -> None:
    pedidos: list[Peticion] = []
    pitidos: list[int] = []
    p = mandando(
        tmp_path,
        parar=lambda: pedidos.pop() if pedidos else None,
        pitar=lambda: pitidos.append(1),
    )
    hasta_que_frene(p)
    antes, palanca = len(p.plugin.ordenes), p.plugin.palanca
    pedidos.append(Peticion("tecla F11", alterna=True))
    p.vueltas(20)
    assert len(p.plugin.ordenes) == antes
    assert p.plugin.palanca == palanca  # se queda donde está
    assert "V5 suelta la palanca (tecla F11): es tuya" in p.texto
    assert pitidos == [1]

    p.plugin.palanca = 0.0  # el jugador suelta el freno
    p.vueltas(10)
    assert len(p.plugin.ordenes) == antes
    pedidos.append(Peticion("tecla F11", alterna=True))
    p.vueltas(900)
    assert "V5 vuelve a mandar (tecla F11)" in p.texto
    assert len(p.plugin.ordenes) > antes
    assert p.plugin.v == 0.0
    assert 1170 - (p.plugin.s + 12.0) == pytest.approx(5.0, abs=2)


def test_el_fichero_parar_no_tiene_vuelta(tmp_path: Path) -> None:
    fichero = tmp_path / "PARAR"
    tecla: list[bool] = []
    p = mandando(
        tmp_path / "sesiones",
        parar=Parar(fichero, pulsada=lambda: bool(tecla) and tecla.pop()),
    )
    hasta_que_frene(p)
    antes = len(p.plugin.ordenes)
    fichero.write_text("", encoding="utf-8")
    p.vueltas(5)
    assert not fichero.exists()
    assert p.plugin.configs[-1].escribir == ()  # tampoco el plugin le dejaría
    tecla.append(True)
    p.vueltas(100)
    assert len(p.plugin.ordenes) == antes
    assert "V5 ya no manda (fichero PARAR)" in p.texto
    assert "vuelve a mandar" not in p.texto


def test_si_v5_falla_deja_de_mandar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def roto(*_: Any) -> Any:
        raise ZeroDivisionError("ay")

    pitidos: list[int] = []
    p = mandando(tmp_path, pitar=lambda: pitidos.append(1))
    hasta_que_frene(p)
    antes = len(p.plugin.ordenes)
    monkeypatch.setattr(bucle, "paso", roto)
    p.vueltas(50)
    assert "¡V5 no manda!" in p.texto
    assert pitidos == [1]
    assert len(p.plugin.ordenes) == antes
    assert p.plugin.configs[-1].escribir == ()


def test_si_el_jugador_mueve_el_freno_es_suyo(tmp_path: Path) -> None:
    p = mandando(tmp_path)
    hasta_que_frene(p)
    p.vueltas(30)
    antes = len(p.plugin.ordenes)
    p.plugin.palanca = -0.75
    p.vueltas(50)
    assert "el jugador toma la palanca" in p.texto
    assert p.plugin.palanca == -0.75
    assert len(p.plugin.ordenes) == antes


def test_una_emergencia_del_jugador_no_se_toca(tmp_path: Path) -> None:
    p = mandando(tmp_path)
    hasta_que_frene(p)
    p.vueltas(30)
    antes = len(p.plugin.ordenes)
    p.plugin.palanca = -1.0
    p.vueltas(400)
    assert p.plugin.v == 0.0
    assert p.plugin.palanca == -1.0
    assert len(p.plugin.ordenes) == antes

    # La frenada era suya. Al volver a andar, la siguiente ya es de V5.
    p.plugin.palanca, p.plugin.v = 0.0, 12.0
    p.vueltas(900)
    assert "V5 vuelve a mandar" in p.texto
    assert p.plugin.v == 0.0
    assert 1170 - (p.plugin.s + 12.0) == pytest.approx(5.0, abs=2)


def test_parado_con_las_puertas_abiertas_no_pita(tmp_path: Path) -> None:
    pitidos: list[int] = []
    p = mandando(tmp_path, pitar=lambda: pitidos.append(1))
    p.plugin.v, p.plugin.palanca, p.plugin.castigo = 0.0, -0.25, True
    p.vueltas(50)
    assert "está frenando el tren" in p.texto
    assert pitidos == []


def test_si_frena_el_tren_v5_espera_y_despues_para_en_su_sitio(tmp_path: Path) -> None:
    pitidos: list[int] = []
    p = mandando(tmp_path, pitar=lambda: pitidos.append(1))
    hasta_que_frene(p)
    p.vueltas(30)
    antes = len(p.plugin.ordenes)
    p.plugin.castigo = True
    p.vueltas(40)
    assert len(p.plugin.ordenes) == antes  # ni una orden mientras frena el tren
    assert "está frenando el tren" in p.texto
    assert pitidos == [1]
    p.plugin.palanca = 0.0  # el jugador contesta y suelta
    p.vueltas(900)
    assert len(p.plugin.ordenes) > antes
    assert p.plugin.v == 0.0
    assert 1170 - (p.plugin.s + 12.0) == pytest.approx(5.0, abs=2)


def test_pita_si_la_palanca_no_responde(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pitidos: list[int] = []
    p = mandando(tmp_path, pitar=lambda: pitidos.append(1))

    def nada(_: Plugin) -> None: ...

    monkeypatch.setattr(Plugin, "_obedecer", nada)
    p.vueltas(450)
    assert "la palanca no responde: V5 ha dejado de mandar" in p.texto
    assert pitidos
    assert len(p.plugin.ordenes) == 4  # la primera y tres repeticiones


def test_un_fichero_ocupado_no_es_un_fallo(tmp_path: Path) -> None:
    p = mandando(tmp_path)
    de_verdad, ocupado = p.plugin.ordenar, [True]

    def ordenar(orden: OrdenTexto) -> None:
        if ocupado:
            ocupado.pop()
            raise PermissionError("en uso")
        de_verdad(orden)

    p.plugin.ordenar = ordenar
    hasta_que_frene(p)
    assert "ha fallado" not in p.texto


def test_avisa_si_se_cierra_frenando(tmp_path: Path) -> None:
    p = mandando(tmp_path)
    hasta_que_frene(p)
    p.acabar()
    assert "V5 estaba frenando: la palanca se queda donde está" in p.texto


def test_la_tecla_cuenta_una_vez_por_pulsacion(tmp_path: Path) -> None:
    estados = [0x8000, 0x8000, 0, 0x8001, 0x8000, 0, 1, 0]
    pulsada = flanco(lambda: estados.pop(0))  # la primera ya estaba abajo al arrancar
    assert [pulsada() for _ in range(7)] == [False, False, True, False, False, True, False]
    assert codigo_tecla("F11") == 0x7A
    with pytest.raises(ValueError, match="no admitida"):
        codigo_tecla("X")
    viejo = tmp_path / "PARAR"
    viejo.write_text("", encoding="utf-8")
    assert Parar(viejo, pulsada=lambda: False)() is None  # uno de otro día no para nada


# ---------------------------------------------------------------- el panel


def test_el_panel_cuenta_la_parada(tmp_path: Path) -> None:
    panel = EstadoPanel()
    p = mandando(tmp_path, panel=panel)
    assert panel.foto()["quien"] == "manda"
    hasta_que_frene(p)
    p.vueltas(900)
    foto = panel.foto()
    assert foto["sesion"]["servicio"] == "2G10"
    assert foto["ahora"]["modo"] == "parado"
    (parada,) = foto["paradas"]
    assert (parada["nombre"], parada["bien"], parada["quien"]) == ("Uno", True, "manda")
    assert foto["frenada"]["titulo"] == "Uno"


def test_si_el_panel_falla_v5_sigue(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def roto(*_: Any) -> None:
        raise ZeroDivisionError("ay")

    panel = EstadoPanel()
    p = mandando(tmp_path, panel=panel)
    hasta_que_frene(p)
    monkeypatch.setattr(panel, "ciclo", roto)
    p.vueltas(900)
    assert p.texto.count("El panel ha fallado") == 1
    assert p.plugin.v == 0.0
    assert 1170 - (p.plugin.s + 12.0) == pytest.approx(5.0, abs=2)


def test_no_puede_haber_dos_v5(tmp_path: Path) -> None:
    candado = tmp_path / "datos" / "agente.lock"
    with unico(candado), pytest.raises(YaHayOtro), unico(candado):
        pass
    with unico(candado):  # al acabar, queda libre
        pass


def test_si_otro_programa_configura_el_plugin_v5_lo_recupera(tmp_path: Path) -> None:
    p = mandando(tmp_path)
    p.vueltas(50)
    suya = p.plugin.configs[-1]
    p.plugin.configurar(replace(suya, gen=suya.gen + 3, escribir=()))
    hasta_que_frene(p)
    p.vueltas(900)
    assert p.texto.count("otro programa ha cambiado el plugin") == 1
    ultima = p.plugin.configs[-1]
    assert (ultima.escribir, ultima.paradas) == (suya.escribir, suya.paradas)
    assert p.plugin.v == 0.0
    assert 1170 - (p.plugin.s + 12.0) == pytest.approx(5.0, abs=2)


def test_tambien_lo_recupera_a_media_frenada(tmp_path: Path) -> None:
    p = mandando(tmp_path)
    hasta_que_frene(p)
    p.vueltas(5)
    suya = p.plugin.configs[-1]
    p.plugin.configurar(replace(suya, gen=suya.gen + 1, escribir=()))
    p.vueltas(900)
    assert "no responde" not in p.texto
    assert p.plugin.v == 0.0
    assert 1170 - (p.plugin.s + 12.0) == pytest.approx(5.0, abs=2)
