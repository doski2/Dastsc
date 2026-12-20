"""Cómo conducir sin peligro las pruebas de un tren nuevo (ADR 0011).

Solo decide: recibe un ciclo del juego y dice dónde va cada palanca. Quien habla con el juego es
`nexus5.herramientas.medir_tren`.

Vale para cualquier tren con plan en `nexus5.herramientas.plan_pruebas`, porque lo que cambia de uno
a otro sale de sus ficheros: qué palancas tiene (una o dos), sus posiciones y lo que ya se sabe.

Cada prueba es igual: acelerar, rodar en neutro, frenar hasta parar con una posición fija y esperar
parado. Empieza despacio y con el freno más fuerte; va más deprisa cuando ya sabe lo que frena.
Manda siempre el sitio libre por delante: rojos, límites y los metros que haya dado el usuario.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from nexus5.herramientas.medir import REPOSO_S
from nexus5.herramientas.plan_pruebas import BASTA, LENTA_MS, MEDIA_MS, Mandos, Pide, Prueba
from nexus5.nucleo.lectura import Lectura, SenalLeida
from nexus5.nucleo.medidas import normalizar
from nexus5.nucleo.mundo import es_rojo

BAJO_LIMITE_MS = 1.5
"""Se acelera hasta esto por debajo del límite; con uno bajo, hasta un 10 % por debajo."""
MANTENER_MS = 0.3
"""Lo que se deja caer la velocidad, esperando a que suba el límite, antes de volver a acelerar."""
ANTES_DEL_ROJO_M, ANTES_DEL_CARTEL_M = 60.0, 20.0
ANTES_DEL_FIN_M = 200.0
"""Los km los dice el usuario a ojo, y al final puede haber un tope de vía."""
RODAR_S = 12.0
ESCALON_S = 20.0
"""Lo que dura cada posición de tracción; después, la siguiente."""
NO_ARRANCA_S = 45.0
PARADO_S = 3.0
PARADO_MS = 0.05
REACCION_S = 3.0
"""Lo que se cuenta de más al mirar si hay sitio: la palanca, el aire y el ciclo."""
SUPUESTA_MS2 = 0.3
"""Lo que se cree que frena el servicio máximo de un tren del que no se sabe nada. Es poco a
propósito: los medidos dan 1,1."""
CONFIANZA = 0.7
"""De lo ya medido, lo que se da por seguro."""
A_MIN_MS2 = 0.03
ARRANCAR_MS2 = 0.2
"""Aceleración para calcular si hay sitio para empezar."""
CUESTA_PCT, MS2_POR_PCT = 0.5, 0.1
SE_FRENA_SOLO_BAR = 0.5
SIN_LIMITE_ALTO_S = 600.0
"""Lo que se sigue despacio, en una prueba deprisa, esperando a que suba el límite."""
NO_FRENA_S, NO_FRENA_MS2 = 8.0, 0.02
ENTRA_S, ENTRA_BAR = 15.0, 0.5
"""Parado y con el freno puesto, lo que se espera a ver aire en el cilindro antes de no salir."""
OTRA_S = 20.0
"""Lo que se espera a que haya sitio para una prueba antes de mirar la siguiente."""
INTENTOS = 2
ROJO = "señal en rojo"


# ---------------------------------------------------------------- conducirlas


class Fase(StrEnum):
    ESPERA = "espera"
    ACELERA = "acelera"
    RUEDA = "rueda"
    FRENA = "frena"
    ASEGURA = "asegura"
    """Parar con el servicio máximo y acabar."""
    FIN = "fin"


@dataclass(frozen=True, slots=True)
class Tramo:
    """Algo por delante: a esa distancia hay que ir como mucho a esa velocidad."""

    d_m: float
    v_ms: float


def _parece_rojo(s: SenalLeida) -> bool:
    """Como V5, y además una señal que no dice cómo está: aquí no hay prisa."""
    return es_rojo(s) or (s.basico is None and s.pro is None)


def _hasta(rojo: SenalLeida) -> Tramo:
    return Tramo((rojo.distancia or 0.0) - ANTES_DEL_ROJO_M, 0.0)


def por_delante(z: Lectura) -> tuple[float | None, list[Tramo]]:
    """El límite de ahora y lo que obliga a ir más despacio."""
    m = normalizar(z, {})
    tramos = [
        Tramo(c.distancia - ANTES_DEL_CARTEL_M, c.limite)
        for c in m.carteles
        if c.distancia is not None and c.limite is not None
    ]
    tramos += [_hasta(s) for s in z.senales if _parece_rojo(s)]
    return m.limite_ms, tramos


def cabe(v_ms: float, a_ms2: float, tramos: Sequence[Tramo], antes_m: float) -> bool:
    """¿Se llega a todo lo de delante frenando a `a_ms2`, tras recorrer `antes_m` sin frenar?"""
    return all(
        antes_m + (v_ms**2 - t.v_ms**2) / (2 * a_ms2) <= t.d_m for t in tramos if v_ms > t.v_ms
    )


@dataclass
class Conductor:
    mandos: Mandos
    pruebas: list[Prueba]
    sabido: dict[float, float] = field(default_factory=dict[float, float])
    """Lo menos que ha frenado cada posición, en m/s²."""
    v_max_ms: float = math.inf
    metros: float = math.inf
    """Los que el usuario da por libres: el juego no dice dónde acaba la vía."""
    cilindro: tuple[str, float] | None = None
    """El mando del cilindro y lo que hay que multiplicar para tener bar."""
    decir: Callable[[str], None] = print

    fase: Fase = Fase.ESPERA
    motivo: str = ""
    hechas: int = 0
    recorrido_m: float = 0.0
    _t: float | None = None
    _desde: float = 0.0
    _v_desde: float = 0.0
    _traccion: int = 0
    _escalon: float = 0.0
    _prueba: Prueba | None = None
    _intentos: int = 0
    _miradas: int = 0
    """Pruebas seguidas para las que no había sitio."""
    _meta: float = 0.0
    _deja_ir: bool = False
    _manteniendo: bool = False
    _estropeada: bool = False
    _asentado: tuple[float, float] | None = None
    """(cuándo, a qué velocidad) empezó a contar esta frenada."""
    _sin_aire: float | None = None
    """Desde cuándo está parado, con el freno puesto y sin aire en el cilindro."""
    _bar_base: float | None = None
    _solo: int = 0
    _dicho: str = ""
    no_frena: bool = False
    """Con el servicio máximo puesto, el tren sigue igual: tiene que frenar el jugador."""
    _fuerte: tuple[float, float] | None = None
    """(cuándo, a qué velocidad) se puso el servicio máximo."""

    def __post_init__(self) -> None:
        self.total = len(self.pruebas)

    # ------------------------------------------------------------ lo que se sabe del freno

    def frena(self, posicion: float, pendiente_pct: float = 0.0) -> float:
        """Lo que se da por seguro que frena una posición, en m/s². Una más fuerte frena al menos
        como la más floja; y la cuesta se cuenta siempre como bajada, porque no tiene signo."""
        mias = [a * CONFIANZA for x, a in self.sabido.items() if x <= posicion + 0.01]
        a = max(mias, default=SUPUESTA_MS2 * posicion / self.mandos.frenos[-1])
        if pendiente_pct >= CUESTA_PCT:
            a -= MS2_POR_PCT * pendiente_pct
        return max(a, A_MIN_MS2)

    def _aprender(self, t: float) -> None:
        if self._asentado is None or self._prueba is None or self._estropeada:
            return
        t0, v0 = self._asentado
        if t - t0 < 1.0 or v0 < 1.0:
            return
        a, x = v0 / (t - t0), self._prueba.freno
        self.sabido[x] = min(self.sabido.get(x, math.inf), a)

    # ------------------------------------------------------------ un ciclo

    def asegurar(self, motivo: str) -> None:
        """Parar ya, con el servicio máximo, y no seguir."""
        if self.fase not in (Fase.ASEGURA, Fase.FIN):
            self.fase, self.motivo = Fase.ASEGURA, motivo

    def decide(self, z: Lectura) -> Pide:
        pide = self._decide(z)
        self._mirar_si_frena(z, pide)
        return pide

    def _mirar_si_frena(self, z: Lectura, pide: Pide) -> None:
        """El último recurso también puede fallar: la palanca se mueve y el freno no entra."""
        v = abs(z.datos.get("v") or 0.0)
        if pide != self.mandos.seguro or v < 1.0:
            self._fuerte, self.no_frena = None, False
            return
        if self._fuerte is None:
            self._fuerte = (z.simt, v)
        t0, v0 = self._fuerte
        if z.simt - t0 < NO_FRENA_S:
            return
        self.no_frena = v0 - v < NO_FRENA_MS2 * (z.simt - t0)
        self._fuerte = (z.simt, v)
        if self.no_frena:
            self._decir_una("¡FRENA TÚ! La palanca está puesta y el tren no frena")
            self.asegurar("el freno no entra: la palanca se mueve y el tren no frena")

    def _decide(self, z: Lectura) -> Pide:
        v = z.datos.get("v")
        if v is None:
            self.asegurar("el juego ha dejado de dar la velocidad")
            return self.mandos.seguro
        v, t = abs(v), z.simt
        dt = 0.0 if self._t is None else max(t - self._t, 0.0)
        self._t = t
        self.recorrido_m += v * dt
        limite, tramos = por_delante(z)
        if math.isfinite(self.metros):
            tramos.append(self._fin())
        bar = self._bar(z)
        cuesta = abs(z.datos.get("grad") or 0.0)
        if self.fase is Fase.ESPERA:
            if bar is not None and bar < ENTRA_BAR and self.pruebas:
                if v < PARADO_MS and self._sin_aire is None:
                    self._sin_aire = t
                if self._sin_aire is not None and t - self._sin_aire >= ENTRA_S:
                    self.asegurar(
                        "con la palanca en el freno, el cilindro sigue sin aire: no salgo"
                    )
                return self.mandos.seguro
            self._sin_aire = None
            return self._espera(t, v, limite, tramos, cuesta, z.senales)
        if self.fase in (Fase.ASEGURA, Fase.FIN):
            if v < PARADO_MS:
                self.fase = Fase.FIN
            return self.mandos.seguro
        if self._frena_solo(bar):
            self.asegurar("el tren frena por su cuenta: mira el AWS y el hombre muerto")
            return self.mandos.seguro
        if self.fase is Fase.ACELERA:
            return self._acelera(t, v, limite, tramos, cuesta)
        if self.fase is Fase.RUEDA:
            return self._rueda(t, v, limite, tramos, cuesta)
        return self._frena(t, v, limite, tramos, cuesta)

    def _fin(self) -> Tramo:
        """Donde se acaban los km que dio el usuario."""
        return Tramo(self.metros - ANTES_DEL_FIN_M - self.recorrido_m, 0.0)

    def _pasar(self, fase: Fase, t: float, v: float) -> None:
        self.fase, self._desde, self._v_desde = fase, t, v
        self._bar_base, self._solo = None, 0

    def _tope(self, limite: float | None) -> float:
        """Lo más deprisa que se puede ir aquí. Sin límite leído, despacio."""
        if limite is None:
            return min(LENTA_MS, self.v_max_ms)
        return min(limite - min(BAJO_LIMITE_MS, 0.1 * limite), self.v_max_ms)

    # ------------------------------------------------------------ cada fase

    def _espera(
        self,
        t: float,
        v: float,
        limite: float | None,
        tramos: Sequence[Tramo],
        cuesta: float,
        senales: Sequence[SenalLeida],
    ) -> Pide:
        if v >= PARADO_MS or self._desde == 0.0:
            self._desde = t
            return self.mandos.seguro
        if t - self._desde < PARADO_S:
            return self.mandos.seguro
        if not self.pruebas:
            self.fase, self.motivo = Fase.FIN, "no quedan pruebas"
            return self.mandos.seguro
        p = self.pruebas[0]
        tope = self._tope(limite)
        # Sitio para una prueba que sirva de algo: despacio, y con el freno que toca.
        limites = [x.v_ms for x in tramos if x.v_ms > 0]
        corta = min(p.v_ms, tope, LENTA_MS, *limites)
        acelerar = corta**2 / (2 * ARRANCAR_MS2) + corta * RODAR_S
        a = self.frena(p.freno, cuesta)
        if not cabe(corta, a, tramos, acelerar):
            # La culpa es de un rojo solo si es él quien no deja sitio; lejos no estorba.
            km = not cabe(corta, a, [self._fin()], acelerar)
            rojos = (x for x in senales if _parece_rojo(x))
            estorba = (x for x in rojos if not cabe(corta, a, [_hasta(x)], acelerar))
            return self._sin_sitio(t, None if km else next(estorba, None), km)
        self._prueba, self._traccion, self._dicho, self._miradas = p, p.traccion, "", 0
        self._estropeada, self._asentado, self._escalon = False, None, t
        self._deja_ir = self._manteniendo = False
        # Si el límite es bajo, una prueba deprisa no está hecha por llegar a él.
        self._meta = min(p.v_ms, self.v_max_ms, max(tope, MEDIA_MS))
        self._pasar(Fase.ACELERA, t, v)
        self.decir(
            f"prueba {self.total - len(self.pruebas) + 1} de {self.total}: freno "
            f"{self.mandos.suelto + self.mandos.sentido * p.freno:g} desde {_mph(self._meta)}"
        )
        return Pide(traccion=self.mandos.tracciones[self._traccion])

    def _sin_sitio(self, t: float, rojo: SenalLeida | None, km: bool) -> Pide:
        """Se espera parado, mirando si cabe otra prueba: la que frena poco pide mucho sitio cuesta
        abajo. Si no hay un rojo que se pueda abrir, esperar no arregla nada."""
        if rojo is None:
            que = "en los km que me diste" if km else "aquí"
            self._decir_una(f"esta prueba no cabe {que}: miro si cabe otra")
        elif self._dicho != ROJO:
            self._dicho = ROJO
            self.decir(f"{ROJO} a {rojo.distancia or 0:.0f} m: espero parado a que se abra")
        if t - self._desde > OTRA_S:
            self.pruebas.append(self.pruebas.pop(0))
            self._desde, self._intentos, self._miradas = t, 0, self._miradas + 1
            if self._miradas >= len(self.pruebas) and rojo is None:
                self.fase = Fase.FIN
                self.motivo = (
                    f"se acaban los {self.metros / 1000:g} km que me diste"
                    if km
                    else "no caben más pruebas en la vía que queda"
                )
        return self.mandos.seguro

    def _acelera(
        self, t: float, v: float, limite: float | None, tramos: Sequence[Tramo], cuesta: float
    ) -> Pide:
        assert self._prueba is not None
        a = self.frena(self._prueba.freno, cuesta)
        meta = min(self._prueba.v_ms, self._tope(limite))
        hay_sitio = cabe(v, a, tramos, v * (RODAR_S + REACCION_S))
        if hay_sitio and BASTA * self._meta > meta and t - self._desde < SIN_LIMITE_ALTO_S:
            # El límite de aquí es bajo para esta prueba: se sigue, sin pasarlo, hasta que suba.
            antes, self._deja_ir = (
                self._deja_ir,
                v >= meta or (self._deja_ir and v > meta - MANTENER_MS),
            )
            if self._deja_ir and not antes:
                # Para mantener, cada vez menos tracción: con toda, son tirones cada 3 s.
                self._traccion = max(self._traccion - 1, 0)
                self._manteniendo = True
            if self._deja_ir:
                self._escalon, self._v_desde = t, v
                if limite is None or v <= limite:
                    return Pide()
        elif self._manteniendo:  # ha subido el límite
            self._manteniendo = False
            self._traccion = max(self._traccion, self._prueba.traccion)
        if v >= meta or not hay_sitio:
            self._pasar(Fase.RUEDA, t, v)
            return Pide()
        if t - self._escalon >= ESCALON_S:
            if self._traccion < len(self.mandos.tracciones) - 1:
                self._traccion, self._escalon, self._v_desde = self._traccion + 1, t, v
            elif v < 0.5 and t - self._desde >= NO_ARRANCA_S:
                self.asegurar("el tren no arranca: puertas, inversor o algo que no sé")
                return self.mandos.seguro
            elif v - self._v_desde < 0.5 and v > 3.0:  # no da más de sí
                self._pasar(Fase.RUEDA, t, v)
                return Pide()
            else:
                self._escalon, self._v_desde = t, v
        return Pide(traccion=self.mandos.tracciones[self._traccion])

    def _rueda(
        self, t: float, v: float, limite: float | None, tramos: Sequence[Tramo], cuesta: float
    ) -> Pide:
        assert self._prueba is not None
        a = self.frena(self._prueba.freno, cuesta)
        deprisa = limite is not None and v > limite
        if (
            t - self._desde < RODAR_S
            and not deprisa
            and v > 2.0
            and cabe(v, a, tramos, v * REACCION_S)
        ):
            return Pide()
        self._pasar(Fase.FRENA, t, v)
        return Pide(freno=self._prueba.freno)

    def _frena(
        self, t: float, v: float, limite: float | None, tramos: Sequence[Tramo], cuesta: float
    ) -> Pide:
        assert self._prueba is not None
        lleva = t - self._desde
        if v < PARADO_MS:
            self._acabada(t)
            return self.mandos.seguro
        if self._asentado is None and lleva >= REPOSO_S:
            self._asentado = (t, v)
        if not self._estropeada:
            fuerte = self.frena(self.mandos.frenos[-1], cuesta)
            mal = ""
            if not cabe(v, fuerte, tramos, v * 1.0):
                mal = "no llega a lo que hay delante"
            elif limite is not None and v > limite + 1.0 and lleva > 2 * REPOSO_S:
                mal = "va por encima del límite"
            elif lleva > NO_FRENA_S and (self._v_desde - v) / lleva < NO_FRENA_MS2:
                mal = "con esta posición el tren no frena aquí"
            if mal and self._prueba.freno < self.mandos.frenos[-1]:
                self._estropeada = True
                self.decir(f"freno más fuerte: {mal}")
        return self.mandos.seguro if self._estropeada else Pide(freno=self._prueba.freno)

    def _acabada(self, t: float) -> None:
        assert self._prueba is not None
        self._aprender(t)
        self._intentos += 1
        buena = not self._estropeada and self._v_desde >= BASTA * self._meta
        if buena or self._intentos >= INTENTOS:
            self.pruebas.pop(0)
            self._intentos = 0
            self.hechas += buena
            if not buena:
                self.decir("esta prueba no ha salido en dos intentos: la dejo")
        self._pasar(Fase.ESPERA, t, 0.0)

    # ------------------------------------------------------------ vigilar

    def _bar(self, z: Lectura) -> float | None:
        if self.cilindro is None:
            return None
        x = z.mandos.get(self.cilindro[0])
        return None if x is None else x * self.cilindro[1]

    def _frena_solo(self, bar: float | None) -> bool:
        """Sin freno pedido, el cilindro sube (A4). Al soltar tarda en vaciarse: cuenta desde lo más
        bajo que ha estado. Frenando no se mira: en algunos trenes el aire sube solo, al irse el
        eléctrico."""
        if bar is None or self.fase not in (Fase.ACELERA, Fase.RUEDA):
            return False
        self._bar_base = bar if self._bar_base is None else min(self._bar_base, bar)
        self._solo = self._solo + 1 if bar > self._bar_base + SE_FRENA_SOLO_BAR else 0
        return self._solo >= 3

    def _decir_una(self, texto: str) -> None:
        if texto != self._dicho:
            self._dicho = texto
            self.decir(texto)


def _mph(v_ms: float | None) -> str:
    return "no sé cuánto" if v_ms is None else f"{v_ms / 0.44704:.0f} mph"
