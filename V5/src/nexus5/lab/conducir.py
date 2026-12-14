"""V5 conduce un servicio entero por la vía real de la ruta, sin el juego (arquitectura.md § 10).

    python -m nexus5.lab.conducir class323 <carpeta del escenario> [--mph 60] [--llano]

El tren es el del simulador, pero `NX/NZ`, la pendiente y las puertas se leen como en el juego: con
el origen que salta, el signo del tramo y el punto del centro del primer coche. El situador es el de
verdad. La precisión se mide sobre el recorrido, no con lo que cree V5.

El camino es el más corto, como en `nexus5.lab.ensayo`; si el servicio cambia de sentido, se acaba
ahí. Ni los límites ni las cuestas son los de la ruta: un límite fijo y cuestas inventadas, más
duras que las de verdad en los andenes.
"""

from __future__ import annotations

import argparse
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.escenario import leer_servicio
from nexus5.adaptadores.juego.serz import convertir
from nexus5.adaptadores.juego.tracks import cargar_ruta
from nexus5.config.carga import Cargado, cargar
from nexus5.lab.ensayo import dar_la_vuelta, falta, origen_de, rama_hacia, sentido_de_salida
from nexus5.montaje import montar, situador_via
from nexus5.nucleo.mundo import Calidad
from nexus5.nucleo.paso import Traza
from nexus5.simulador.bucle import LeidoEnLaVia, Resultado, simular
from nexus5.simulador.escenario import Anden as AndenSim
from nexus5.simulador.escenario import Escenario
from nexus5.simulador.tren import Fisica
from nexus5.via.geometria import Punto2
from nexus5.via.itinerario import Etapa, etapas
from nexus5.via.red import PosicionEnVia, Red

MPH = 0.44704
CUESTAS = (0.0, 1.35, 1.35, 0.3, -1.1, 0.0, -1.4, 0.9)
CUESTA_M = 700.0
ABRE_S, CIERRA_S = 4.0, 30.0
"""Cuándo se abren y se cierran las puertas tras parar."""
DE_MAS_M = 400.0


@dataclass(frozen=True, slots=True)
class Parte:
    """Un trozo del recorrido dentro de un tramo."""

    desde_m: float
    """Distancia recorrida al entrar."""
    pos: PosicionEnVia
    metros: float


@dataclass(frozen=True, slots=True)
class Recorrido:
    partes: tuple[Parte, ...]
    paradas: tuple[tuple[Etapa, float], ...]
    """Cada andén en el que hay que parar y dónde acaba, en metros de recorrido."""
    sin_camino: tuple[str, ...]
    cambia_de_sentido: str | None
    """El andén al que solo se llega dando la vuelta: ahí se acaba."""

    def en(self, m: float) -> PosicionEnVia:
        i = max(bisect_right(self.partes, m, key=lambda p: p.desde_m) - 1, 0)
        p = self.partes[i]
        dentro = min(max(m - p.desde_m, 0.0), p.metros)
        return replace(p.pos, d=p.pos.d + dentro * p.pos.sentido)


def recorrer(
    red: Red, inicio: Punto2, lista: Sequence[Etapa], centro_a_punta_m: float
) -> Recorrido:
    """Empieza parado en el primer andén, con la punta en su final."""
    pos = red.situar(inicio)
    if pos is None:
        raise ValueError(f"la posición inicial {inicio} no cae sobre la vía")
    pos = sentido_de_salida(red, pos, list(lista))
    partes: list[Parte] = []
    paradas: list[tuple[Etapa, float]] = []
    sin_camino: list[str] = []
    hecho, vuelta = 0.0, None

    def seguir(pos: PosicionEnVia, etapa: Etapa, metros: float) -> PosicionEnVia:
        nonlocal hecho
        assert etapa.anden is not None
        while True:
            largo = red.tramos[pos.tramo].longitud
            queda = largo - pos.d if pos.sentido > 0 else pos.d
            trozo = min(metros, queda)
            partes.append(Parte(hecho, pos, trozo))
            hecho += trozo
            metros -= trozo
            rama = rama_hacia(red, pos, etapa.anden) if metros > 1e-6 else None
            if rama is None:
                return replace(pos, d=pos.d + trozo * pos.sentido)
            pos = rama

    for etapa in lista:
        if etapa.anden is None:
            continue
        metros = falta(red, pos, etapa.anden)
        if metros is None:
            if falta(red, dar_la_vuelta(pos), etapa.anden) is not None:
                vuelta = etapa.parada.nombre
                break
            sin_camino.append(etapa.parada.nombre)
            continue
        pos = seguir(pos, etapa, metros if etapa.parada.paso else metros - centro_a_punta_m)
        if not etapa.parada.paso:
            if not paradas:
                partes.clear()  # de aquí se sale
                hecho = 0.0
            paradas.append((etapa, hecho))
    return Recorrido(tuple(partes), tuple(paradas[1:]), tuple(sin_camino), vuelta)


@dataclass
class ViaLeida:
    """Lo que leería el plugin con la punta a `x_m` metros del principio."""

    red: Red
    recorrido: Recorrido
    esc: Escenario
    centro_a_punta_m: float
    origen: Punto2 | None = None
    parado_desde: float | None = None
    teselas: set[Punto2] = field(default_factory=lambda: set[Punto2]())

    def __call__(self, x_m: float, v_ms: float, t_s: float) -> LeidoEnLaVia:
        pos = self.recorrido.en(x_m)
        punto = self.red.tramos[pos.tramo].punto(pos.d)
        self.origen = origen_de(punto, self.origen)
        self.teselas.add(self.origen)
        if v_ms > 0:
            self.parado_desde = None
        elif self.parado_desde is None:
            self.parado_desde = t_s
        parado = 0.0 if self.parado_desde is None else t_s - self.parado_desde
        abiertas = x_m > 0 and ABRE_S <= parado < CIERRA_S
        punta = self.recorrido.en(x_m + self.centro_a_punta_m)
        return LeidoEnLaVia(
            {
                "nx": punto[0] - self.origen[0],
                "nz": punto[1] - self.origen[1],
                "grad": self.esc.cuesta(x_m) * punta.sentido,
            },
            {"DoorInterlock": 0.0 if abiertas else 1.0},
        )


@dataclass(frozen=True, slots=True)
class Conduccion:
    recorrido: Recorrido
    resultado: Resultado
    calidades: dict[str, int]
    """Ciclos con cada calidad de la distancia a la parada, mientras había una."""
    error_max_m: float
    """Lo más que se ha separado la distancia que cree V5 de la de verdad, siendo `buena`."""
    error_cuesta_max: float
    origenes: int


def conducir(
    cargado: Cargado,
    red: Red,
    lista: Sequence[Etapa],
    inicio: Punto2,
    mph: float,
    llano: bool,
    hora_inicio_s: float | None = None,
) -> Conduccion:
    c = cargado.config
    punta = c.numero("tren.parada.centro_a_punta_m")
    recorrido = recorrer(red, inicio, lista, punta)
    if not recorrido.paradas:
        raise ValueError("no hay ninguna parada a la que se llegue sin dar la vuelta")
    fin = recorrido.paradas[-1][1]
    cortes = range(int(fin / CUESTA_M) + 2)
    cuestas = [(i * CUESTA_M, 0.0 if llano else CUESTAS[i % len(CUESTAS)]) for i in cortes]
    v = mph * MPH
    esc = Escenario(
        "vía real",
        0.0,
        ((0.0, v),),
        fin + DE_MAS_M,
        tuple(
            AndenSim(e.parada.nombre, f, e.anden.longitud) for e, f in recorrido.paradas if e.anden
        ),
        cuestas=tuple(cuestas),
        longitud_m=c.numero("sesion.longitud_m"),
        coche_m=c.numero("fisica.resistencia.coche_m"),
        duracion_max_s=2 * fin / v + 180.0 * len(recorrido.paradas),
        hora_inicio_s=hora_inicio_s,
    )
    via = ViaLeida(red, recorrido, esc, punta)
    x = 0.0
    calidades: dict[str, int] = {}
    error = error_cuesta = 0.0
    finales = {e.parada.nombre: f for e, f in recorrido.paradas}

    def leer(x_m: float, v_ms: float, t_s: float) -> LeidoEnLaVia:
        nonlocal x
        x = x_m
        return via(x_m, v_ms, t_s)

    def mirar(traza: Traza) -> None:
        nonlocal error, error_cuesta
        situacion = traza.mundo.situacion
        p = situacion.parada
        if p is not None:
            calidades[p.calidad.value] = calidades.get(p.calidad.value, 0) + 1
            if p.calidad is Calidad.BUENA and p.nombre in finales:
                error = max(error, abs(p.distancia_fin_m - (finales[p.nombre] - x)))
        if x > esc.longitud_m and situacion.por_coche_pct:
            pares = zip(situacion.por_coche_pct, esc.por_coche_pct(x), strict=True)
            medio = sum(a - b for a, b in pares) / len(situacion.por_coche_pct)
            error_cuesta = max(error_cuesta, abs(medio))

    piezas = montar(cargado, situador_via(cargado, red, lista))
    margen = c.numero("frenado.margen_parada_m")
    r = simular(esc, piezas, Fisica.de_config(c), margen, al_ciclo=mirar, en_la_via=leer)
    return Conduccion(recorrido, r, calidades, error, error_cuesta, len(via.teselas))


def informe(c: Conduccion) -> str:
    lineas: list[str] = []
    for nombre, error in c.resultado.paradas:
        lineas.append(f"  {nombre}: " + ("no para" if error is None else f"{error:+.2f} m"))
    lineas += [f"! sin camino por la vía: {n}" for n in c.recorrido.sin_camino]
    if c.recorrido.cambia_de_sentido is not None:
        lineas.append(f"  se acaba aquí: a {c.recorrido.cambia_de_sentido} se va dando la vuelta")
    calidades = " · ".join(f"{k} {n}" for k, n in sorted(c.calidades.items()))
    r = c.resultado
    km, minutos = r.muestras[-1].x_m / 1000, r.muestras[-1].t_s / 60
    lineas += [
        f"{km:.1f} km en {minutos:.0f} min simulados · {c.origenes} orígenes de NX/NZ",
        f"Distancia a la parada: {calidades}; siendo buena, se aparta {c.error_max_m:.2f} m",
        f"Cuesta media del tren: se aparta {c.error_cuesta_max:.2f} %",
        f"Freno máximo {r.decel_max_ms2:.2f} m/s² · {r.cambios} movimientos de palanca",
    ]
    lineas += [f"- aviso: {a}" for a in r.avisos]
    return "\n".join(lineas)


def main(argv: Sequence[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("tren", help="carpeta de trenes/ (p. ej. class323)")
    p.add_argument("escenario", type=Path, help="carpeta del escenario")
    p.add_argument("--mph", type=float, default=60.0)
    p.add_argument("--llano", action="store_true", help="sin cuestas inventadas")
    args = p.parse_args(argv)
    escenario: Path = args.escenario
    ruta = escenario.parent.parent
    destino = rutas.datos() / "serz" / ruta.name / escenario.name
    servicio = leer_servicio(convertir(escenario / "Scenario.bin", destino))
    if servicio.posicion_inicial is None:
        p.error("el escenario no dice dónde empieza el tren")
    andenes, red = cargar_ruta(ruta)
    inicio = (servicio.posicion_inicial.x, servicio.posicion_inicial.z)
    cargado = cargar(args.tren, sesion={"longitud_m": 144.2})
    lista = etapas(servicio, andenes)
    print(f"{servicio.nombre} · {servicio.vehiculo}")
    c = conducir(cargado, red, lista, inicio, args.mph, args.llano, servicio.inicio_s)
    print(informe(c))


if __name__ == "__main__":
    main()
