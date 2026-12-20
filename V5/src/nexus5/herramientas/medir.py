"""Mide un tren nuevo con sesiones de V5, aunque aún no tenga `fisica.json` (deuda D8).

    python -m nexus5.herramientas.medir datos/sesiones/<sesión> [otra…]

Saca lo que pide `por_medir`, sin escribir nada en `trenes/`: propone, y decide el usuario.

- **Rodar:** sin freno ni tracción y en llano, `c0 + c2·v²`.
- **Cuesta:** lo que cambia por cada 1 %, con el tren entero en una pendiente que cuenta (J42).
- **Freno:** cada posición, quieta, por velocidad; sin el rodar ni la cuesta.
- **Del centro a la punta:** `Gradient` se lee en la punta y la altura en el centro del primer
  vehículo, así que el desfase con el que mejor encajan las dos es esa distancia (J54).
- **Freno interno:** qué marca con cada posición, para `interno_normal` (J53).
- **Tracción:** lo que acelera cada posición, por velocidad; sin el rodar ni la cuesta.
- **Respuesta:** a cuánto sube y baja el cilindro, y lo que frena cada bar.

La pendiente va en valor absoluto y el signo lo da la altura: no hace falta la ruta. Se supone que
no cambia de cabina dentro de una sesión (al cambiar, V5 empieza otra).
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from bisect import bisect_left
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from typing import Any

from nexus5.adaptadores.ficheros.sesion import SESION
from nexus5.config.tren import PaqueteTren, cargar_tren
from nexus5.herramientas.informe import lecturas_de, salida_utf8
from nexus5.nucleo.lectura import Lectura

UMBRAL_PCT = 0.75
"""Una pendiente menor no cuenta (J42). Es la de la 323; en la 377/2, una del 0,3 % tampoco."""
REPOSO_S = 4.0
"""Con los mandos quietos, lo que se espera a que el freno haga todo su efecto."""
VENTANA_S = 1.0
HUECO_S = 1.0
QUIETO = 0.01
V_MIN_MS = 1.0
BANDA_MS = 3.0
"""El freno se mide en bandas de esta anchura."""
BANDA_MIN_S = 1.0
"""Con menos rato que esto en una banda, no se da."""
COCHE_M = 20.0
"""Cada cuánto se mira la pendiente bajo el tren."""
TROZO_M, PASO_M, CAMBIO_PCT = 10.0, 5.0, 0.2
"""La altura y la pendiente se comparan en trozos así, donde la pendiente cambia al menos esto."""
DESFASE_MAX_M, DESFASE_PASO_M, TROZOS_MIN = 25.0, 0.5, 30
PA_POR_BAR = 1e5
RAMPA_S, RAMPA_MIN_BAR_S = 0.4, 0.5


@dataclass(frozen=True, slots=True)
class Punto:
    t: float
    x: float
    """Metros recorridos."""
    v: float
    freno: float
    """Cuánto se aparta la palanca de `suelto`, hacia donde frena."""
    traccion: float
    """Cuánto se aparta de `suelto`, hacia donde tira; 0, sin tracción."""
    pendiente: float
    """Valor absoluto, en %, bajo la punta."""
    altura: float
    cilindro: float | None
    interno: float | None


@dataclass(frozen=True, slots=True)
class Ventana:
    """Un rato corto con los mandos quietos."""

    v: float
    a: float
    """Deceleración."""
    freno: float
    cuestas: tuple[float, ...]
    """Con signo (+ = sube), repartidas por el tren; las que no cuentan, 0."""
    cilindro: float | None
    segundos: float
    traccion: float = 0.0


@dataclass(frozen=True, slots=True)
class Celda:
    v_ms: float
    a_ms2: float
    segundos: float


@dataclass(frozen=True, slots=True)
class Medicion:
    largo_m: float
    c0: float | None
    c2: float | None
    rodar_s: float
    cuesta_por_pct: float | None
    cuesta_s: float
    freno: Mapping[float, tuple[Celda, ...]]
    centro_a_punta_m: tuple[float, ...]
    """Uno por sesión."""
    interno: Mapping[float, float]
    sube_bar_s: float | None
    baja_bar_s: float | None
    ms2_por_bar: float | None
    traccion: Mapping[float, tuple[Celda, ...]] = field(
        default_factory=dict[float, tuple[Celda, ...]]
    )
    """Como `freno`, con lo que acelera."""


# ---------------------------------------------------------------- de la sesión a puntos


def puntos_de(lecturas: Iterable[Lectura], tren: PaqueteTren) -> tuple[list[Punto], float]:
    """Los puntos del viaje y el largo del tren."""
    mandos, campos = tren.tren["mandos"], tren.campos
    freno, traccion = mandos["freno"], mandos.get("traccion")
    cilindro = campos.get("cilindro_pa")
    interno = next((s["interno_mayor_que_palanca"] for s in tren.tren.get("seguridad", [])), None)
    salida: list[Punto] = []
    x = largo = 0.0
    for z in lecturas:
        v, ny, grad = (z.datos.get(k) for k in ("v", "ny", "grad"))
        palanca = z.mandos.get(freno["control"])
        if v is None or ny is None or grad is None or palanca is None:
            continue
        v = abs(v)
        largo = z.datos.get("long") or largo
        if salida and 0 <= z.simt - salida[-1].t <= HUECO_S:
            x += (salida[-1].v + v) / 2 * (z.simt - salida[-1].t)
        tira = 0.0
        if traccion is not None:
            m = z.mandos.get(traccion["control"])
            if m is not None:
                tira = max(round((m - traccion["suelto"]) * traccion.get("sentido", 1), 3), 0.0)
                tira = tira if tira > QUIETO else 0.0
        bar = None if cilindro is None else z.mandos.get(cilindro.get("mando", ""))
        if bar is not None and cilindro is not None:
            bar *= cilindro.get("factor", 1.0) / PA_POR_BAR
        salida.append(
            Punto(
                z.simt,
                x,
                v,
                round((palanca - freno["suelto"]) * freno["sentido"], 2),
                tira,
                abs(grad),
                ny,
                bar,
                None if interno is None else z.mandos.get(interno),
            )
        )
    return salida, largo


class Perfil:
    """La altura y la pendiente según los metros recorridos."""

    def __init__(self, puntos: Sequence[Punto]) -> None:
        unicos = [puntos[0]] if puntos else []
        for p in puntos:
            if p.x - unicos[-1].x > 0.05:
                unicos.append(p)
        self.p = unicos
        self.x = [p.x for p in unicos]

    def tramo(self, a: float, b: float) -> list[Punto]:
        return self.p[bisect_left(self.x, a) : bisect_left(self.x, b)]

    def altura(self, x_m: float) -> float | None:
        i = bisect_left(self.x, x_m)
        if not 0 < i < len(self.p) or (hueco := self.x[i] - self.x[i - 1]) > PASO_M:
            return None
        a, b = self.p[i - 1], self.p[i]
        return a.altura + (b.altura - a.altura) * (x_m - a.x) / hueco

    def cuesta(self, x_m: float) -> float | None:
        """La pendiente que había bajo la punta en ese metro, con signo; 0 si no cuenta."""
        if not self.x or not self.x[0] <= x_m <= self.x[-1]:
            return None
        valor = self.p[min(bisect_left(self.x, x_m), len(self.p) - 1)].pendiente
        if valor < UMBRAL_PCT:
            return 0.0
        # La altura es la del centro, que pasa por ahí unos metros después: basta para el signo.
        cerca = self.tramo(x_m + 5, x_m + 25) or self.tramo(x_m - 20, x_m)
        if len(cerca) < 2:
            return None
        return math.copysign(valor, cerca[-1].altura - cerca[0].altura)


def ventanas(puntos: Sequence[Punto], perfil: Perfil, largo_m: float) -> list[Ventana]:
    """Ratos de `VENTANA_S` con los mandos quietos desde hace `REPOSO_S`."""
    salida: list[Ventana] = []
    coches = max(1, round(largo_m / COCHE_M))
    quieto = i = 0
    for j, p in enumerate(puntos):
        q = puntos[max(j - 1, 0)]
        if (
            abs(p.freno - puntos[quieto].freno) > QUIETO
            or abs(p.traccion - puntos[quieto].traccion) > QUIETO
            or not (0 <= p.t - q.t <= HUECO_S)
        ):
            quieto = i = j
            continue
        a = puntos[i]
        if a.t - puntos[quieto].t < REPOSO_S:
            i = j
            continue
        if p.t - a.t < VENTANA_S:
            continue
        i = j
        if p.v < V_MIN_MS:
            continue
        cuestas = [perfil.cuesta(p.x - largo_m * (k + 0.5) / coches) for k in range(coches)]
        if any(c is None for c in cuestas):
            continue
        salida.append(
            Ventana(
                (a.v + p.v) / 2,
                (a.v - p.v) / (p.t - a.t),
                a.freno,
                tuple(c for c in cuestas if c is not None),
                p.cilindro,
                p.t - a.t,
                a.traccion,
            )
        )
    return salida


# ---------------------------------------------------------------- las cuentas


def rodar(vs: Sequence[Ventana]) -> tuple[float, float] | None:
    """`c0` y `c2` por mínimos cuadrados; `None` si no hay velocidades distintas."""
    if len(vs) < 10 or max(w.v for w in vs) - min(w.v for w in vs) < 5:
        return None
    xs, ys = [w.v * w.v for w in vs], [w.a for w in vs]
    recta = statistics.linear_regression(xs, ys)
    return recta.intercept, recta.slope


def centro_a_punta(perfil: Perfil) -> float | None:
    """El desfase con el que mejor encajan la pendiente (en la punta) y la altura (en el centro).

    `None` si la pendiente cambia poco en el viaje, o si el mejor es uno de los extremos.
    """
    trozos: list[tuple[float, float]] = []
    x = perfil.x[0] + DESFASE_MAX_M if perfil.x else 0.0
    while perfil.x and x < perfil.x[-1] - 2 * DESFASE_MAX_M:
        dentro = [p.pendiente for p in perfil.tramo(x - TROZO_M / 2, x + TROZO_M / 2)]
        cerca = [p.pendiente for p in perfil.tramo(x - 3 * TROZO_M, x + 3 * TROZO_M)]
        if len(dentro) >= 3 and max(cerca) - min(cerca) > CAMBIO_PCT:
            trozos.append((x, statistics.fmean(dentro)))
        x += PASO_M
    if len(trozos) < TROZOS_MIN:
        return None

    def error(desfase: float) -> float:
        peores: list[float] = []
        for x, g in trozos:
            a = perfil.altura(x + desfase - TROZO_M / 2)
            b = perfil.altura(x + desfase + TROZO_M / 2)
            if a is not None and b is not None:
                peores.append(abs(abs(b - a) / TROZO_M * 100 - g))
        return statistics.fmean(peores) if peores else math.inf

    pasos = [k * DESFASE_PASO_M for k in range(int(DESFASE_MAX_M / DESFASE_PASO_M) + 1)]
    mejor = min(pasos, key=error)
    return None if mejor in (pasos[0], pasos[-1]) else mejor


def ritmo(puntos: Sequence[Punto]) -> tuple[list[float], list[float]]:
    """Bar por segundo, al apretar y al soltar, en los ratos en plena rampa."""
    sube, baja = list[float](), list[float]()
    i = 0
    for p in puntos:
        while p.t - puntos[i].t > RAMPA_S:
            i += 1
        a = puntos[i]
        if a.cilindro is None or p.cilindro is None or p.t - a.t < RAMPA_S / 2:
            continue
        r = (p.cilindro - a.cilindro) / (p.t - a.t)
        if abs(r) > RAMPA_MIN_BAR_S:
            (sube if r > 0 else baja).append(abs(r))
    return sube, baja


def _rampa(xs: Sequence[float]) -> float | None:
    """En línea recta casi todos dan lo mismo; los de menos pillan un extremo."""
    return statistics.quantiles(xs, n=10)[7] if len(xs) >= 10 else None


def medir(viajes: Sequence[tuple[Sequence[Punto], float]]) -> Medicion:
    """Todo lo que se puede sacar de esas sesiones, del mismo tren y la misma formación."""
    todas: list[Ventana] = []
    tirando: list[Ventana] = []
    punta: list[float] = []
    interno: defaultdict[float, list[float]] = defaultdict(list)
    sube, baja = list[float](), list[float]()
    for puntos, largo in viajes:
        perfil = Perfil(puntos)
        for w in ventanas(puntos, perfil, largo):
            if w.traccion == 0:
                todas.append(w)
            elif w.freno <= QUIETO:
                tirando.append(w)
        if (d := centro_a_punta(perfil)) is not None:
            punta.append(d)
        s, b_ = ritmo(puntos)
        sube += s
        baja += b_
        for a, b in pairwise(puntos):
            if b.freno == a.freno and b.freno > QUIETO and b.v > V_MIN_MS and b.interno is not None:
                interno[b.freno].append(b.interno)

    libres = [w for w in todas if abs(w.freno) <= QUIETO and not (w.cilindro or 0) > 0.05]
    llano = [w for w in libres if not any(w.cuestas)]
    c = rodar(llano)
    c0, c2 = c or (None, None)

    def sin_rodar(w: Ventana) -> float:
        return w.a - ((c0 or 0.0) + (c2 or 0.0) * w.v * w.v)

    # Lo que frena en llano cada posición, para poder medir la cuesta también frenando.
    en_llano: defaultdict[tuple[float, int], list[float]] = defaultdict(list)
    for w in todas:
        if w.freno > QUIETO and not any(w.cuestas):
            en_llano[w.freno, int(w.v // BANDA_MS)].append(sin_rodar(w))
    en_cuesta: list[tuple[float, float, float]] = []
    """(pendiente, lo que cambia la deceleración, segundos)."""
    for w in todas:
        g = statistics.fmean(w.cuestas)
        if abs(g) < UMBRAL_PCT:
            continue
        if abs(w.freno) <= QUIETO and not (w.cilindro or 0) > 0.05:
            en_cuesta.append((g, sin_rodar(w), w.segundos))
        elif xs := en_llano.get((w.freno, int(w.v // BANDA_MS))):
            en_cuesta.append((g, sin_rodar(w) - statistics.median(xs), w.segundos))
    por_pct = None
    if c is not None and len(en_cuesta) >= 5:
        por_pct = sum(g * a for g, a, _ in en_cuesta) / sum(g * g for g, _, _ in en_cuesta)

    def neta(w: Ventana) -> float:
        return sin_rodar(w) - (por_pct or 0.0) * statistics.fmean(w.cuestas)

    def por_bandas(
        vs: Iterable[Ventana], posicion: Callable[[Ventana], float], signo: int
    ) -> dict[float, tuple[Celda, ...]]:
        celdas: defaultdict[float, defaultdict[int, list[Ventana]]] = defaultdict(
            lambda: defaultdict(list)
        )
        for w in vs:
            if por_pct is not None or not any(w.cuestas):
                celdas[posicion(w)][int(w.v // BANDA_MS)].append(w)
        tabla = {
            x: tuple(
                Celda(
                    statistics.fmean(w.v for w in ws),
                    signo * statistics.median(neta(w) for w in ws),
                    sum(w.segundos for w in ws),
                )
                for _, ws in sorted(bandas.items())
                if sum(w.segundos for w in ws) >= BANDA_MIN_S
            )
            for x, bandas in sorted(celdas.items())
        }
        return {x: cs for x, cs in tabla.items() if cs}

    freno = por_bandas((w for w in todas if w.freno > QUIETO), lambda w: w.freno, 1)
    # Lo que frena cada bar, despacio: ahí no hay freno eléctrico que lo tape (J52).
    lentas = sorted(
        (w for w in todas if w.freno > QUIETO and (w.cilindro or 0) > 0.3), key=lambda w: w.v
    )[:20]
    bar = statistics.median(neta(w) / (w.cilindro or 1.0) for w in lentas) if lentas else None

    return Medicion(
        largo_m=viajes[-1][1],
        c0=c0,
        c2=c2,
        rodar_s=sum(w.segundos for w in llano),
        cuesta_por_pct=por_pct,
        cuesta_s=sum(s for _, _, s in en_cuesta),
        freno=freno,
        centro_a_punta_m=tuple(punta),
        interno={x: statistics.median(ys) for x, ys in sorted(interno.items()) if len(ys) >= 20},
        sube_bar_s=_rampa(sube),
        baja_bar_s=_rampa(baja),
        ms2_por_bar=bar,
        traccion=por_bandas(tirando, lambda w: w.traccion, -1),
    )


# ---------------------------------------------------------------- contarlo


def _n(x: float | None, cifras: int) -> str:
    return "sin medir" if x is None else f"{x:.{cifras}f}".replace(".", ",")


def texto(m: Medicion, tren: PaqueteTren) -> str:
    freno = tren.tren["mandos"]["freno"]
    maximo = round((freno["servicio_maximo"] - freno["suelto"]) * freno["sentido"], 2)

    def palanca(x: float) -> str:
        return _n(freno["suelto"] + x * freno["sentido"], 2)

    lineas = [f"# Medidas de {tren.id}, {_n(m.largo_m, 1)} m", ""]
    if m.c0 is None:
        lineas.append(
            "- **Rodar:** sin medir: faltan ratos en neutro, en llano, deprisa y despacio"
        )
    else:
        lineas.append(
            f"- **Rodar:** c0 {_n(m.c0, 4)} m/s² · c2 {_n(m.c2, 6)} 1/m ({m.rodar_s:.0f} s)"
        )
    if m.cuesta_por_pct is None:
        lineas.append(f"- **Cuesta:** sin medir: falta una de más de un {_n(UMBRAL_PCT, 2)} %")
    else:
        lineas.append(
            f"- **Cuesta:** {_n(m.cuesta_por_pct, 4)} m/s² por cada 1 % ({m.cuesta_s:.0f} s). "
            "La teoría da 0,098"
        )
    if m.centro_a_punta_m:
        cada = " · ".join(_n(x, 1) for x in m.centro_a_punta_m)
        lineas.append(f"- **Del centro a la punta:** {cada} m (uno por sesión)")
    else:
        lineas.append("- **Del centro a la punta:** sin medir: la pendiente cambia poco")
    lineas.append(
        f"- **Cilindro:** sube a {_n(m.sube_bar_s, 2)} bar/s y baja a {_n(m.baja_bar_s, 2)}; "
        f"cada bar frena {_n(m.ms2_por_bar, 3)} m/s²"
    )
    if m.sube_bar_s and m.baja_bar_s and m.ms2_por_bar:
        lineas.append(
            f"- **Respuesta:** apretar {_n(m.sube_bar_s * m.ms2_por_bar, 3)} · "
            f"soltar {_n(m.baja_bar_s * m.ms2_por_bar, 3)} m/s³"
        )
    if m.interno:
        marcas = " · ".join(f"{palanca(x)} → {_n(y, 2)}" for x, y in m.interno.items())
        iguales = all(abs(x - y) <= 0.02 for x, y in m.interno.items())
        lineas.append(
            f"- **Freno interno:** {marcas}. "
            + ("Marca lo que la palanca" if iguales else "Distinto: hace falta `interno_normal`")
        )
    else:
        lineas.append("- **Freno interno:** sin medir, o el tren no dice cuál es (`seguridad`)")
    lineas += ["", "| Palanca | Velocidad | Frena | Segundos |", "|---|---|---|---|"]
    for x, celdas in m.freno.items():
        for c in celdas:
            mph = c.v_ms / 0.44704
            lineas.append(
                f"| {palanca(x)} | {_n(c.v_ms, 1)} m/s ({mph:.0f} mph) | {_n(c.a_ms2, 3)} m/s² "
                f"| {c.segundos:.0f} |"
            )
    muescas = [
        round((n["valor"] - freno["suelto"]) * freno["sentido"], 2)
        for n in tren.muescas[freno["control"]]["muescas"]
    ]
    faltan = [palanca(x) for x in sorted(muescas) if 0 < x <= maximo and x not in m.freno]
    if faltan:
        lineas += ["", f"**Sin medir:** {' · '.join(faltan)}."]
    traccion = tren.tren["mandos"].get("traccion")
    if m.traccion and traccion is not None:
        lineas += ["", "| Tracción | Velocidad | Acelera | Segundos |", "|---|---|---|---|"]
        for x, celdas in m.traccion.items():
            donde = _n(traccion["suelto"] + x * traccion.get("sentido", 1), 2)
            lineas += [
                f"| {donde} | {_n(c.v_ms, 1)} m/s ({c.v_ms / 0.44704:.0f} mph) "
                f"| {_n(c.a_ms2, 3)} m/s² | {c.segundos:.0f} |"
                for c in celdas
            ]
    return "\n".join(lineas)


def main(argv: Sequence[str] | None = None) -> int:
    salida_utf8()
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("sesiones", nargs="+", type=Path, help="carpetas del mismo tren y formación")
    args = p.parse_args(argv)
    carpetas: list[Path] = args.sesiones
    ids: set[str] = set()
    for c in carpetas:
        datos: dict[str, Any] = json.loads((c / SESION).read_text("utf-8"))
        ids.add(str(datos.get("tren")))
    if len(ids) != 1 or "None" in ids:
        p.error(f"hacen falta sesiones de un solo tren conocido, y son de {sorted(ids)}")
    tren = cargar_tren(ids.pop())
    viajes = [puntos_de(lecturas_de(c), tren) for c in carpetas]
    viajes = [v for v in viajes if v[0]]
    if not viajes:
        p.error("no hay ciclos que sirvan")
    largos = {round(largo) for _, largo in viajes}
    if len(largos) > 1:
        p.error(f"son formaciones distintas: {sorted(largos)} m")
    print(texto(medir(viajes), tren))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
