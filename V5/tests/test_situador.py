"""`SituadorVia`: cuándo se puede fiar V5 de la distancia a la parada (decisión 0004)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pytest

from nexus5.config.carga import cargar
from nexus5.montaje import situador_via
from nexus5.nucleo.lectura import Lectura
from nexus5.nucleo.medidas import Medidas
from nexus5.nucleo.mundo import Calidad, Situacion
from nexus5.situador import (
    Comparacion,
    MemoriaSituador,
    PerfilSituador,
    SituadorVia,
    comparar,
)
from nexus5.via.geometria import Anden, Segmento, Tramo, TrozoDeAnden
from nexus5.via.itinerario import Etapa
from nexus5.via.red import Conexion, Red
from nexus5.via.servicio import Parada

U = (0.8, 0.6)
"""En diagonal, para que la vía no se repita cada 1024 m."""
PERFIL = PerfilSituador(12.0, 24.0)


def en(s: float, lado: float = 0.0) -> tuple[float, float]:
    """A `s` metros por la vía principal y `lado` a su izquierda."""
    return s * U[0] - lado * U[1], s * U[1] + lado * U[0]


def red() -> Red:
    """A: 0–1000. En 1000, un desvío: B sigue recto hasta 2000 y C se separa despacio. D sigue a B
    hasta 3000, dibujada al revés."""
    c = math.atan2(U[1], U[0]) + 0.03
    tramos = {
        "A": Tramo([Segmento("cCurveStraight", 1000, (0.0, 0.0), U)]),
        "B": Tramo([Segmento("cCurveStraight", 1000, en(1000), U)]),
        "C": Tramo([Segmento("cCurveStraight", 1500, en(1000), (math.cos(c), math.sin(c)))]),
        "D": Tramo([Segmento("cCurveStraight", 1000, en(3000), (-U[0], -U[1]))]),
    }
    return Red(
        tramos,
        [
            [Conexion("A", 1), Conexion("B", 0), Conexion("C", 0)],
            [Conexion("B", 1), Conexion("D", 1)],
        ],
    )


def etapa(nombre: str, tramo: str, desde: float, hasta: float, paso: bool = False) -> Etapa:
    anden = Anden(nombre, [TrozoDeAnden(tramo, desde, hasta)], "Marker - platform")
    return Etapa(Parada(nombre, nombre, 0, 0, paso, "cPickUpPassengers"), anden)


UNO = etapa("Uno", "A", 600, 770)
DOS = etapa("Dos", "B", 500, 670)
"""De 1500 a 1670 m."""


def medir(t: float, v: float | None, valores: dict[str, float]) -> Medidas:
    return Medidas(t, v, None, None, (), (), dict(valores))


@dataclass
class Viaje:
    """Lleva el situador ciclo a ciclo. `s` es el centro del primer coche."""

    situador: SituadorVia
    memoria: MemoriaSituador = field(default_factory=MemoriaSituador)
    t: float = 0.0
    s: float = 0.0
    situacion: Situacion = field(default_factory=Situacion)

    def leer(
        self,
        s: float,
        v: float,
        dt: float = 0.1,
        punto: tuple[float, float] | None = None,
        valores: dict[str, float] | None = None,
    ) -> Situacion:
        self.t, self.s = self.t + dt, s
        x, z = punto or en(s)
        datos = {"nx": x % 1024, "nz": z % 1024, "v": v}
        lectura = Lectura(sesion="s", gen=1, seq=0, simt=self.t, datos=datos)
        medidas = medir(self.t, abs(v), {"longitud_m": 144.2, **(valores or {})})
        self.situacion, self.memoria = self.situador.situar(medidas, lectura, self.memoria)
        return self.situacion

    def ir(
        self, hasta: float, v: float = 20.0, valores: dict[str, float] | None = None
    ) -> Situacion:
        while self.s < hasta - 1e-6:
            self.leer(min(self.s + v * 0.1, hasta), v, valores=valores)
        return self.situacion

    def parar(self, segundos: float, valores: dict[str, float] | None = None) -> Situacion:
        for _ in range(round(segundos * 10)):
            self.leer(self.s, 0.0, valores=valores)
        return self.situacion


def viaje(*etapas: Etapa, desde: float = 100.0) -> Viaje:
    v = Viaje(SituadorVia(red(), etapas, PERFIL), s=desde)
    v.memoria = v.situador.al_empezar()
    return v


def calidad(s: Situacion) -> Calidad | None:
    return None if s.parada is None else s.parada.calidad


def test_distancia_desde_la_punta_hasta_el_final_del_anden() -> None:
    v = viaje(UNO)
    s = v.ir(400)
    assert s.parada is not None
    assert (s.parada.nombre, s.parada.calidad) == ("Uno", Calidad.BUENA)
    assert s.parada.distancia_fin_m == pytest.approx(770 - 412, abs=0.1)
    assert s.parada.anden_m == 170


def test_hasta_que_no_anda_3_m_no_sabe_hacia_donde_va() -> None:
    v = viaje(UNO)
    assert v.leer(100, 0.0).parada is None
    assert v.leer(101, 10.0).parada is None
    v.ir(110)
    assert calidad(v.situacion) is Calidad.BUENA


def test_la_parada_esta_hecha_al_cerrar_las_puertas() -> None:
    v = viaje(UNO, DOS)
    v.ir(750, valores={"puertas_cerradas": 1.0})
    assert v.parar(60, valores={"puertas_cerradas": 1.0}).parada is not None  # no las ha abierto
    assert v.parar(30, valores={"puertas_cerradas": 0.0}).parada is not None
    assert v.parar(0.5, valores={"puertas_cerradas": 1.0}).parada is None
    v.ir(760, valores={"puertas_cerradas": 1.0})
    assert v.situacion.parada is not None
    assert v.situacion.parada.nombre == "Dos"


def test_sin_puertas_que_leer_bastan_20_s() -> None:
    v = viaje(UNO, DOS)
    v.ir(750)
    assert v.parar(19).parada is not None
    assert v.parar(2).parada is None


def test_si_empieza_en_un_anden_de_ahi_se_sale() -> None:
    v = viaje(UNO, DOS, desde=740)
    v.ir(745, v=0.5)
    assert v.situacion.parada is None
    v.ir(760)
    assert v.situacion.parada is not None
    assert v.situacion.parada.nombre == "Dos"


def test_un_punto_de_paso_no_esconde_la_parada() -> None:
    v = viaje(etapa("Paso", "A", 500, 520, paso=True), DOS)
    s = v.ir(200)
    assert s.parada is not None
    assert s.parada.nombre == "Dos"
    assert s.parada.distancia_fin_m == pytest.approx(1670 - 212, abs=0.1)


def test_por_la_otra_rama_no_hay_distancia() -> None:
    v = viaje(DOS)
    v.ir(1000)
    assert calidad(v.situacion) is Calidad.BUENA
    c = math.atan2(U[1], U[0]) + 0.03
    for i in range(1, 100):
        x, z = en(1000)
        v.leer(1000 + i * 2, 20.0, punto=(x + i * 2 * math.cos(c), z + i * 2 * math.sin(c)))
    assert calidad(v.situacion) is Calidad.NINGUNA


def test_en_el_desvio_no_salta_de_rama() -> None:
    """Las dos casi se tocan: la más cercana puede no ser la del tren."""
    v = viaje(DOS)
    v.ir(1000)
    for i in range(1, 60):
        # 0,4 m hacia la rama que no es.
        v.leer(1000 + i, 10.0, punto=en(1000 + i, 0.4))
        assert calidad(v.situacion) is Calidad.BUENA
        assert v.situacion.parada is not None
        assert v.situacion.parada.distancia_fin_m == pytest.approx(670 - 12 - i, abs=1.0)


def test_unos_ciclos_fuera_de_la_via_no_sueltan_la_frenada() -> None:
    v = viaje(DOS)
    v.ir(800)
    for i in range(1, 11):
        v.leer(800 + i * 2, 20.0, punto=en(800 + i * 2, 6.0))
    assert v.situacion.parada is not None
    assert v.situacion.parada.calidad is Calidad.BUENA
    assert v.situacion.parada.distancia_fin_m == pytest.approx(1670 - 832, abs=1.0)
    for i in range(11, 60):
        v.leer(800 + i * 2, 20.0, punto=en(800 + i * 2, 6.0))
    assert calidad(v.situacion) in (None, Calidad.NINGUNA)


def test_si_no_baja_como_el_odometro_es_dudosa() -> None:
    antes, buena = comparar(None, 0, 1000.0, 0.0)
    assert buena
    c, buena = comparar(antes, 0, 900.0, 100.0)
    assert (c, buena) == (antes, True)
    dudosa, buena = comparar(antes, 0, 1100.0, 100.0)
    assert not buena
    assert dudosa.dudosa
    assert comparar(dudosa, 0, 1050.0, 150.0) == (dudosa, False)
    assert comparar(dudosa, 0, 1000.0, 200.0) == (Comparacion(0, 1000.0, 200.0), True)
    # Otra parada empieza de cero, y cada 500 m se renueva el punto.
    assert comparar(dudosa, 1, 5000.0, 120.0)[1]
    assert comparar(antes, 0, 495.0, 505.0) == (Comparacion(0, 495.0, 505.0), True)


def test_pasado_el_anden_la_parada_es_del_jugador() -> None:
    v = viaje(UNO)
    v.ir(765)
    assert calidad(v.situacion) is Calidad.BUENA
    v.ir(775)
    assert calidad(v.situacion) is Calidad.NINGUNA


def test_al_cambiar_de_sentido_se_vuelve_a_mirar() -> None:
    v = viaje(UNO, DOS)
    v.ir(400)
    v.leer(400, 0.0)
    # Parado, la velocidad baila: no es un cambio de sentido.
    v.leer(400, -0.01)
    assert calidad(v.situacion) is Calidad.BUENA
    v.leer(399.9, -1.0)
    assert v.memoria.rumbo is None
    assert calidad(v.situacion) is Calidad.NINGUNA


def test_tras_un_hueco_no_compara_con_el_odometro() -> None:
    v = viaje(DOS)
    v.ir(300)
    v.leer(900, 20.0, dt=30.0)
    v.leer(902, 20.0)
    assert calidad(v.situacion) is Calidad.BUENA


def test_la_pendiente_se_lee_en_la_punta_con_el_signo_de_su_tramo() -> None:
    """J33: D está dibujado al revés, así que el juego da ahí la pendiente con el signo cambiado, y
    lo hace desde que llega la punta, 12 m antes que el centro del primer coche."""
    v = viaje(etapa("Tres", "D", 100, 270))
    v.ir(1900, valores={"gradiente": 1.0})
    while v.s < 2050:
        punta = v.s + 2 + 12
        v.leer(v.s + 2, 20.0, valores={"gradiente": 1.0 if punta < 2000 else -1.0})
        assert v.situacion.por_coche_pct == (1.0,) * 6


def test_cada_coche_tiene_su_pendiente() -> None:
    v = viaje(UNO)
    v.ir(388, valores={"gradiente": 0.0})
    v.ir(438, valores={"gradiente": 2.0})  # la punta entró en la cuesta en 400
    # Centros de los coches: 438, 414, 390…
    assert v.situacion.por_coche_pct == (2.0, 2.0, 0.0, 0.0, 0.0, 0.0)
    # Tras 20 m: el primero pasa de la punta (450) y se supone la de ahora; el tercero ya sube.
    assert len(v.situacion.adelante_pct) == 16
    assert v.situacion.adelante_pct[1] == (2.0, 2.0, 2.0, 0.0, 0.0, 0.0)


def test_sin_posicion_no_hay_nada() -> None:
    v = viaje(UNO)
    lectura = Lectura(sesion="s", gen=1, seq=0, simt=0.0, datos={})
    s, _ = v.situador.situar(medir(0.0, None, {}), lectura, v.memoria)
    assert s == Situacion()


def test_el_perfil_sale_de_la_configuracion() -> None:
    cargado = cargar("class323", sesion={"longitud_m": 144.2})
    assert situador_via(cargado, red(), [UNO]).perfil == PERFIL
