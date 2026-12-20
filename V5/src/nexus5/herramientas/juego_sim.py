"""Un juego de mentira para `nexus5.herramientas.medir_tren`: mismo contrato, tren simulado.

Hace lo que haría el plugin (configuración, rangos, caducidad, eco y vigilante) y mueve el tren con
`nexus5.simulador`. Cada `ciclo()` son 0,1 s de juego. Sirve para cualquier tren con ficha: si no
tiene `fisica.json`, frena y resiste con unos números inventados.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from nexus5.adaptadores.juego.contrato import CONTRATO, Config, OrdenTexto, Saludo, leer_ciclo
from nexus5.config.carga import cargar
from nexus5.config.tren import PaqueteTren
from nexus5.herramientas.medir import PA_POR_BAR
from nexus5.herramientas.plan_pruebas import Mandos, mandos_de
from nexus5.nucleo.lectura import Lectura
from nexus5.simulador.escenario import Escenario
from nexus5.simulador.tren import Fisica, Tren, avanzar

PASO_S = 0.1
CONFIGURA_S = 2.0
MS2_POR_BAR = 0.33
TIRA_MS2, HASTA_MS = 0.6, 10.0
"""Lo que acelera la tracción entera, y hasta qué velocidad; de ahí en adelante, cada vez menos."""
CENTRO_A_PUNTA_M = 10.0

LINEA = Escenario(
    nombre="línea de medir",
    v0_ms=0.0,
    limites=((0.0, 13.4), (900.0, 26.8), (30_000.0, 17.9)),
    fin_m=60_000.0,
    cuestas=tuple(
        (k * 8000.0 + x, g)
        for k in range(8)
        for x, g in ((0.0, 0.0), (5000.0, 1.2), (5500.0, 0.0), (6500.0, -1.0), (7000.0, 0.0))
    ),
    longitud_m=80.4,
    coche_m=20.1,
)
"""Una línea corriente: límite bajo al salir, 60 mph después, y alguna cuesta."""


def fisica_de(tren: PaqueteTren, mandos: Mandos) -> tuple[Fisica, bool]:
    """La medida y `True`, o una inventada y `False`."""
    if tren.fisica is not None:
        return Fisica.de_config(cargar(tren.id).config), True
    fuerte = mandos.frenos[-1]
    curva = [(0.0, (0.0, 0.0)), *((x, (0.8 * x / fuerte, 0.7 * x / fuerte)) for x in mandos.frenos)]
    return Fisica(
        suelto=mandos.suelto,
        sentido=mandos.sentido,
        bandas_ms=(5.0, 30.0),
        curva=tuple(curva),
        apretar_ms3=0.3,
        soltar_ms3=0.2,
        c0_ms2=0.015,
        c2_s2_m=0.00006,
        pendiente_ms2_por_pct=0.098,
        umbral_pendiente_pct=0.75,
        coche_m=20.1,
    ), False


@dataclass
class JuegoSim:
    tren: PaqueteTren
    esc: Escenario = LINEA
    palancas: dict[str, float] = field(default_factory=dict[str, float])
    otros: dict[str, float] = field(default_factory=dict[str, float])
    """Más mandos que leer, con su valor."""
    al_ciclo: Callable[[JuegoSim], None] = lambda _: None
    """Lo que pasa fuera de V5 en cada ciclo: el jugador, una penalización…"""
    vigila: bool = True
    """`False`: un plugin viejo, que no sabe vigilar."""
    avisa: bool = True
    """`False`: el freno no entra aunque se avise al script."""

    sesion: str = "simulada"
    t: float = 10.0
    penaliza_ms2: float = 0.0
    """Lo que frena el tren por su cuenta."""
    arranca: bool = True
    crudo: str = ""

    def __post_init__(self) -> None:
        self.mandos = mandos_de(self.tren)
        self.fisica, _ = fisica_de(self.tren, self.mandos)
        self.fis = Tren(1.0, 0.0, 0.0)
        self.altura = 100.0
        self.seq = 0
        self.config: Config | None = None
        self._pedida: tuple[float, Config] | None = None
        self._orden: OrdenTexto | None = None
        self._orden_seq, self._orden_t, self._rech, self._motivo = -1, -1.0, -1, ""
        self._vigila = 0
        for mando, valor in self.mandos.valores(self.mandos.seguro).items():
            self.palancas.setdefault(mando, valor)
        self._freno = self.palancas[self.mandos.freno]
        """El que ha entrado: donde hay que avisar al script, puede no ser el de la palanca."""

    # ------------------------------------------------------------ lo que ve Python

    def saludo(self) -> Saludo | None:
        return Saludo("simulado", self.sesion, "1", 0 if self.config is None else self.config.gen)

    def configurar(self, config: Config) -> None:
        self._pedida = (self.t, config)

    def ordenar(self, orden: OrdenTexto) -> None:
        self._orden = orden

    def ciclo(self) -> Lectura | None:
        self.t = round(self.t + PASO_S, 3)
        self.seq += 1
        if self._pedida is not None and self.t - self._pedida[0] >= CONFIGURA_S:
            self.config, self._pedida = self._pedida[1], None
        self._aplicar()
        self._vigilar()
        antes = self.palancas[self.mandos.freno]
        self.al_ciclo(self)
        if self.palancas[self.mandos.freno] != antes:
            self._freno = self.palancas[self.mandos.freno]  # la tecla del jugador siempre vale
        self._mover()
        self.crudo = self._texto()
        return leer_ciclo(self.crudo)

    # ------------------------------------------------------------ lo que hace el plugin

    def _aplicar(self) -> None:
        o, self._orden = self._orden, None
        if o is None:
            return
        c = self.config
        rangos = {} if c is None else {r.mando: r for r in c.escribir}
        motivo = ""
        if o.sesion != self.sesion:
            motivo = "sesion"
        elif c is None or o.gen != c.gen:
            motivo = "gen"
        elif o.seq <= self._orden_seq:
            motivo = "vieja"
        elif self.t > o.caduca:
            motivo = "caducada"
        elif any(m not in rangos for m in o.mandos):
            motivo = "mando"
        elif any(not rangos[m].minimo <= x <= rangos[m].maximo for m, x in o.mandos.items()):
            motivo = "rango"
        if motivo:
            self._rech, self._motivo = o.seq, motivo
            return
        self._poner(o.mandos)
        self._orden_seq, self._orden_t, self._vigila = o.seq, self.t, 1

    def _poner(self, valores: Mapping[str, float]) -> None:
        self.palancas.update(valores)
        m = self.mandos.freno
        if m in valores and self.config is not None and m in self.config.avisa and self.avisa:
            self._freno = valores[m]

    def _vigilar(self) -> None:
        c = self.config
        if c is None or not c.vigila_s or self._vigila != 1 or not self.vigila:
            return
        if self.t - self._orden_t > c.vigila_s:
            self._poner(dict(c.reposo))
            self._vigila = 2

    # ------------------------------------------------------------ lo que hace el tren

    def pide(self) -> tuple[float, float]:
        """(posición de la palanca de freno, tracción de 0 a 1) que hay puestas."""
        m = self.mandos
        tira = (self.palancas[m.traccion] - m.sin_tirar) * m.sentido_traccion
        freno = self._freno if self.tren.avisar else self.palancas[m.freno]
        if (freno - m.suelto) * m.sentido < 0:
            freno = m.suelto
        return freno, max(tira, 0.0) / m.tracciones[-1]

    def _mover(self) -> None:
        freno, tira = self.pide()
        v = self.fis.v_ms
        empuje = TIRA_MS2 * tira * min(1.0, HASTA_MS / max(v, 0.1)) if self.arranca else 0.0
        antes = self.fis.x_m
        cuestas = self.esc.por_coche_pct(antes)
        resta = self.penaliza_ms2 if v > 0 else 0.0
        self.fis = avanzar(
            self.fisica,
            self.fis,
            freno,
            PASO_S,
            cuestas,
            empuje - resta,
            self.esc.factor_real,
        )
        centro = self.fis.x_m - CENTRO_A_PUNTA_M
        self.altura += (self.fis.x_m - antes) * self.esc.cuesta(centro) / 100

    def _leidos(self) -> Mapping[str, float]:
        cilindro = self.tren.campos.get("cilindro_pa", {})
        bar = (self.fis.freno_ms2 + self.penaliza_ms2) / MS2_POR_BAR
        inversor = str(self.tren.tren["mandos"].get("inversor", {}).get("control"))
        interno = [s["interno_mayor_que_palanca"] for s in self.tren.tren.get("seguridad", [])]
        marca = (self.pide()[0] - self.mandos.suelto) * self.mandos.sentido
        puertas = str(self.tren.campos.get("puertas_cerradas", {}).get("mando"))
        return {
            inversor: 1.0,
            puertas: 1.0,
            **dict.fromkeys(interno, marca),
            str(cilindro.get("mando")): bar * PA_POR_BAR / cilindro.get("factor", 1.0),
            **self.otros,
            **self.palancas,
        }

    def _texto(self) -> str:
        x, c = self.fis.x_m, self.config
        partes = [
            f"contrato:{CONTRATO}|build:simulado|sesion:{self.sesion}",
            f"gen:{0 if c is None else c.gen}|seq:{self.seq}|rv:1",
            f"v:{self.fis.v_ms:.4f}|acel:{self.fis.acel_ms2:.4f}|nx:{x:.3f}|ny:{self.altura:.3f}",
            f"nz:0|grad:{abs(self.esc.cuesta(x)):.4f}|masa:160|long:{self.esc.longitud_m}",
            f"hora:{30000 + self.t:.2f}|esc_t:{self.t:.2f}",
            f"lim_via:{self.esc.limite(x):.4f}|lim_senal:nil",
        ]
        if c is not None:
            for i, k in enumerate(self.esc.carteles(x), 1):
                partes.append(f"l{i}_t:{k.tipo}|l{i}_v:{k.limite}|l{i}_d:{k.distancia:.1f}")
            for i, s in enumerate(self.esc.leer_senales(x, self.t), 1):
                partes.append(
                    f"s{i}_r:{s.resultado}|s{i}_e:{s.basico}|s{i}_p:{s.pro}|s{i}_d:{s.distancia:.1f}"
                )
            leidos = self._leidos()
            partes += [f"c_{m}:{leidos.get(m, 0.0):.4f}" for m in c.leer]
            partes.append(f"orden_seq:{self._orden_seq}|orden_t:{self._orden_t:.3f}|orden_antes:")
            partes.append(f"orden_rech:{self._rech}|orden_motivo:{self._motivo}")
            if c.avisa:
                partes.append("avisa:1")
            if c.vigila_s and self.vigila:
                partes.append(f"vigila:{self._vigila}")
        return "|".join([*partes, f"ms:1|error_n:0|simt:{self.t:.3f}"])
