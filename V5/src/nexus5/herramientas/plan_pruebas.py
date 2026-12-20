"""Qué hay que probar en un tren nuevo: sus palancas, el plan de su familia y lo que ya se sabe.

Lo conduce `nexus5.herramientas.pruebas`.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from nexus5.config.tren import PaqueteTren
from nexus5.herramientas.medir import REPOSO_S, Medicion

LENTA_MS, MEDIA_MS = 9.0, 18.0
"""20 y 40 mph: las velocidades de las primeras pruebas."""
TOPE_SIN_SABER_MS = 25.0
"""Lo que se llama «deprisa» cuando el usuario no ha dicho un máximo (56 mph)."""
VALE_MS2 = 0.05
"""Con menos que esto, esa posición no frenaba: no cuenta como medida."""
BASTA = 0.7
"""Una prueba vale si se ha frenado al menos desde esta parte de su velocidad."""


class NoSirve(Exception):
    """Este tren no se puede medir así. El texto dice por qué."""


@dataclass(frozen=True, slots=True)
class Pide:
    """Dónde van las palancas, por cuánto se apartan de «suelto». Nunca las dos a la vez."""

    freno: float = 0.0
    traccion: float = 0.0


# ---------------------------------------------------------------- las palancas de cada tren


@dataclass(frozen=True, slots=True)
class Mandos:
    freno: str
    suelto: float
    sentido: int
    traccion: str
    sin_tirar: float
    sentido_traccion: int
    frenos: tuple[float, ...]
    """Posiciones de servicio, de menos a más freno. La emergencia no está."""
    tracciones: tuple[float, ...]

    @property
    def combinada(self) -> bool:
        return self.freno == self.traccion

    @property
    def seguro(self) -> Pide:
        """Lo que se pone ante cualquier duda: servicio máximo, sin tracción."""
        return Pide(freno=self.frenos[-1])

    def valores(self, pide: Pide) -> dict[str, float]:
        """En el orden en que hay que moverlas: primero se quita lo que sobra."""
        freno = round(self.suelto + self.sentido * pide.freno, 4)
        tirar = round(self.sin_tirar + self.sentido_traccion * pide.traccion, 4)
        if self.combinada:
            return {self.freno: tirar if pide.traccion else freno}
        if pide.traccion:
            return {self.freno: freno, self.traccion: tirar}
        return {self.traccion: tirar, self.freno: freno}

    def rangos(self) -> dict[str, tuple[float, float]]:
        """Hasta dónde puede mover el plugin cada palanca: la emergencia queda fuera."""
        puntos: dict[str, list[float]] = {self.freno: [], self.traccion: []}
        for pide in (Pide(), self.seguro, Pide(traccion=self.tracciones[-1])):
            for mando, valor in self.valores(pide).items():
                puntos[mando].append(valor)
        return {mando: (min(xs), max(xs)) for mando, xs in puntos.items()}


CONTINUA = (0.25, 0.5, 0.75, 1.0)
"""Una palanca sin muescas se prueba en estas partes de su recorrido."""


def _posiciones(
    tren: PaqueteTren, mando: str, suelto: float, sentido: int, fin: float | None
) -> tuple[float, ...]:
    """Lo que se aparta de `suelto` cada posición, de menos a más, sin pasar de `fin`."""
    palanca = tren.muescas.get(mando)
    if palanca is None:
        raise NoSirve(f"{mando} no está en muescas.json")
    if palanca["continuo"]:
        tope = fin if fin is not None else palanca["maximo" if sentido > 0 else "minimo"]
        if tope is None:
            raise NoSirve(f"no se sabe hasta dónde llega {mando}")
        return tuple(round(abs(tope - suelto) * parte, 4) for parte in CONTINUA)
    tope = math.inf if fin is None else (fin - suelto) * sentido
    todas = {round((m["valor"] - suelto) * sentido, 4) for m in palanca["muescas"]}
    return tuple(sorted(x for x in todas if 1e-3 < x <= tope + 1e-3))


def mandos_de(tren: PaqueteTren) -> Mandos:
    """Las palancas, sacadas de los ficheros del tren. `NoSirve` si falta algo."""
    familia = tren.tren["familia"]
    if familia not in PLANES:
        sabe = ", ".join(PLANES)
        raise NoSirve(f"su freno es de la familia «{familia}» y solo hay pruebas para: {sabe}")
    freno, traccion = tren.freno, tren.tren["mandos"].get("traccion")
    if freno is None or freno["suelto"] is None or freno["servicio_maximo"] is None:
        raise NoSirve("no se sabe el freno suelto o el servicio máximo")
    if traccion is None or traccion.get("suelto") is None:
        raise NoSirve("no se sabe cuál es la palanca de tracción")
    sentido, tirar = freno["sentido"], traccion.get("sentido", 1)
    if freno["control"] == traccion["control"] and sentido == tirar:
        raise NoSirve("el freno y la tracción van en la misma palanca y hacia el mismo lado")
    frenos = _posiciones(tren, freno["control"], freno["suelto"], sentido, freno["servicio_maximo"])
    tracciones = _posiciones(tren, traccion["control"], traccion["suelto"], tirar, None)
    if not frenos or not tracciones:
        raise NoSirve("no hay posiciones de freno o de tracción que probar")
    return Mandos(
        freno=freno["control"],
        suelto=freno["suelto"],
        sentido=sentido,
        traccion=traccion["control"],
        sin_tirar=traccion["suelto"],
        sentido_traccion=tirar,
        frenos=frenos,
        tracciones=tracciones,
    )


def mal_el_inversor(tren: PaqueteTren, valor: float | None) -> str:
    """Por qué no se puede salir con el inversor así; vacío si vale o no se sabe."""
    inversor = tren.tren["mandos"].get("inversor")
    if inversor is None or valor is None:
        return ""
    palanca = tren.muescas.get(inversor["control"], {})
    muescas = palanca.get("muescas") or []
    cerca = min(muescas, key=lambda m: abs(m["valor"] - valor), default=None)
    nombre = "" if cerca is None else str(cerca["nombre"]).lower()
    atras = (palanca.get("minimo") or 0.0) < 0 and valor <= 0
    if atras or nombre in ("reverse", "neutral"):
        return "el inversor no está adelante"
    return ""


# ---------------------------------------------------------------- qué hay que probar


@dataclass(frozen=True, slots=True)
class Prueba:
    freno: float
    v_ms: float
    """A qué velocidad llegar antes de frenar; infinito, la que deje el límite."""
    traccion: int
    """La posición con la que se empieza a acelerar (índice de `Mandos.tracciones`)."""


def plan_curva(mandos: Mandos) -> list[Prueba]:
    """La posición de la palanca dice cuánto frena: una frenada con cada una, despacio y deprisa.

    De más a menos freno, para conocer antes el que sirve de salvavidas. Y la tracción va rotando,
    para que entre todas las pruebas se usen todas."""
    fuertes = tuple(reversed(mandos.frenos))
    casi = [(f, LENTA_MS) for f in fuertes]
    casi.append((fuertes[0], MEDIA_MS))
    casi += [(f, math.inf) for f in fuertes]
    n = len(mandos.tracciones)
    return [Prueba(f, v, (n // 2 + i) % n) for i, (f, v) in enumerate(casi)]


PLANES: Mapping[str, Callable[[Mandos], list[Prueba]]] = {"curva": plan_curva}
"""Las pruebas de cada familia de freno. Una nueva necesita aquí su plan, y nada más si se puede
medir acelerando, rodando y frenando con la palanca quieta."""


@dataclass(frozen=True, slots=True)
class YaMedido:
    """Lo de otras sesiones: para no repetir, y para saber cuánto frena."""

    hasta_ms: Mapping[float, float] = field(default_factory=dict[float, float])
    """Desde qué velocidad se ha frenado con cada posición."""
    frena_ms2: Mapping[float, float] = field(default_factory=dict[float, float])
    """Lo menos que ha frenado cada posición."""

    @classmethod
    def de(cls, m: Medicion) -> YaMedido:
        """Los primeros segundos de una frenada no salen en las medidas: aquí se le suman."""
        buenas = {x: cs for x, cs in m.freno.items() if cs and min(c.a_ms2 for c in cs) >= VALE_MS2}
        return cls(
            {x: max(c.v_ms + REPOSO_S * c.a_ms2 for c in cs) for x, cs in buenas.items()},
            {x: min(c.a_ms2 for c in cs) for x, cs in buenas.items()},
        )


def que_falta(pruebas: Sequence[Prueba], ya: YaMedido, v_max_ms: float) -> list[Prueba]:
    """Las que no repiten lo medido: cuenta llegar al `BASTA` de la velocidad de la prueba."""
    tope = min(v_max_ms, TOPE_SIN_SABER_MS)

    def desde(p: Prueba) -> float:
        return next((v for x, v in ya.hasta_ms.items() if abs(x - p.freno) < 0.01), 0.0)

    return [p for p in pruebas if desde(p) < BASTA * min(p.v_ms, tope)]
