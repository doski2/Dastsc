"""Ensayo en seco de un servicio, antes de gastar una sesión de juego (R-01, ADR 0004).

    python -m nexus5.lab.ensayo <carpeta del escenario>

Un tren simulado sale de la posición inicial del escenario y recorre por la vía (la red de
`Tracks.bin`) todas las paradas del servicio. Escribe una captura como las del laboratorio en
`datos/ensayos/<escenario>.jsonl` y la pasa por el mismo código que las reales. Dice:

- si hay camino entre cada dos paradas, cuánto mide y dónde hay que cambiar de sentido;
- cuántos metros hacen falta para saber la tesela, saliendo del inicio y de cada parada;
- si `itinerario` sigue el servicio entero.

No simula física, agujas ni señales: el camino es el más corto, y puede no ser el del juego.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.escenario import leer_servicio
from nexus5.adaptadores.juego.serz import convertir
from nexus5.adaptadores.juego.tracks import cargar_ruta
from nexus5.lab.itinerario import recorrer
from nexus5.via.geometria import Anden, Punto2
from nexus5.via.itinerario import Etapa, etapas
from nexus5.via.red import PosicionEnVia, Red
from nexus5.via.tesela import Candidata, buscar_tesela

PASO_M = 5.0
V_MS = 20.0
PARADO_S = 30.0
CENTRO_A_PUNTA_M = 12.0
"""`getNearPosition` es el centro del primer coche (J30, medido en la 323)."""
MARGEN_M = 5.0
SALTO_ORIGEN_M = 800.0
"""A partir de aquí el origen de `NX/NZ` salta 1024 m (J31)."""


@dataclass(frozen=True)
class Punto:
    xz: Punto2
    v: float
    segundos: float
    """Tiempo hasta el punto siguiente."""


@dataclass(frozen=True)
class Trayecto:
    destino: str
    paso: bool
    anden_m: float
    metros: float | None
    """Por la vía hasta el punto de parada; `None` si no hay camino."""
    cambio_de_sentido: bool
    inicio: int
    """Índice del primer punto del trayecto en el recorrido."""


def dar_la_vuelta(pos: PosicionEnVia) -> PosicionEnVia:
    return replace(pos, sentido=-pos.sentido)


def falta(red: Red, pos: PosicionEnVia, anden: Anden) -> float | None:
    """Metros hasta el final del andén; `None` si no se llega o ya quedó atrás."""
    h = red.hasta_anden(pos, anden, maximo=80_000.0, atras=0.0)
    return None if h is None or h.fin <= 0 else h.fin


def sentido_de_salida(red: Red, pos: PosicionEnVia, lista: list[Etapa]) -> PosicionEnVia:
    """El tren suele empezar dentro del primer andén: el sentido lo da la etapa siguiente."""
    con_anden = [e.anden for e in lista if e.anden is not None]
    if not con_anden:
        return pos
    anden = con_anden[min(1, len(con_anden) - 1)]
    ida, vuelta = falta(red, pos, anden), falta(red, dar_la_vuelta(pos), anden)
    if vuelta is not None and (ida is None or vuelta < ida):
        return dar_la_vuelta(pos)
    return pos


def rama_hacia(red: Red, pos: PosicionEnVia, anden: Anden) -> PosicionEnVia | None:
    """El principio del tramo que sigue: en un desvío, el que deja el andén más cerca."""
    ramas = [
        PosicionEnVia(r, 0.0 if s > 0 else red.tramos[r].longitud, s, 0.0)
        for r, s in red.siguientes(pos.tramo, pos.sentido)
    ]
    faltan = [(f, i) for i, r in enumerate(ramas) if (f := falta(red, r, anden)) is not None]
    return ramas[min(faltan)[1]] if faltan else None


def avanzar(red: Red, pos: PosicionEnVia, anden: Anden, metros: float) -> Iterator[PosicionEnVia]:
    """Posiciones cada `PASO_M` hacia el andén; en cada desvío, la rama por la que falta menos."""
    hecho = 0.0
    while hecho < metros - 1e-6:
        largo = red.tramos[pos.tramo].longitud
        queda = largo - pos.d if pos.sentido > 0 else pos.d
        paso = min(PASO_M, metros - hecho)
        if paso <= queda:
            pos = replace(pos, d=pos.d + paso * pos.sentido)
            hecho += paso
            yield pos
            continue
        hecho += queda
        rama = rama_hacia(red, pos, anden)
        if rama is None:
            return
        pos = rama


def simular(red: Red, inicio: Punto2, lista: list[Etapa]) -> tuple[list[Punto], list[Trayecto]]:
    pos = red.situar(inicio)
    if pos is None:
        raise ValueError(f"la posición inicial {inicio} no cae sobre la vía")
    puntos: list[Punto] = []
    trayectos: list[Trayecto] = []
    pos = sentido_de_salida(red, pos, lista)
    for etapa in lista:
        if etapa.anden is None:
            continue
        ida, vuelta = falta(red, pos, etapa.anden), falta(red, dar_la_vuelta(pos), etapa.anden)
        girar = vuelta is not None and ida is None  # solo si de frente no se llega
        metros = vuelta if girar else ida
        inicio_i = len(puntos)
        if metros is None:
            trayectos.append(
                Trayecto(
                    etapa.parada.nombre,
                    etapa.parada.paso,
                    etapa.anden.longitud,
                    None,
                    False,
                    inicio_i,
                )
            )
            continue
        if girar:
            pos = dar_la_vuelta(pos)
        if not etapa.parada.paso:
            metros -= CENTRO_A_PUNTA_M + MARGEN_M
        for pos in avanzar(red, pos, etapa.anden, metros):  # noqa: B020 (se sigue desde aquí)
            puntos.append(Punto(red.tramos[pos.tramo].punto(pos.d), V_MS, PASO_M / V_MS))
        if not etapa.parada.paso:
            puntos.append(Punto(red.tramos[pos.tramo].punto(pos.d), 0.0, PARADO_S))
            puntos.append(Punto(red.tramos[pos.tramo].punto(pos.d), 0.0, 1.0))
        trayectos.append(
            Trayecto(
                etapa.parada.nombre,
                etapa.parada.paso,
                etapa.anden.longitud,
                max(metros, 0.0),
                girar,
                inicio_i,
            )
        )
    return puntos, trayectos


def origen_de(xz: Punto2, antes: Punto2 | None = None) -> Punto2:
    """El origen de `NX/NZ`: no se mueve hasta que el tren se aleja `SALTO_ORIGEN_M`."""
    if antes is None:
        return round(xz[0] / 1024) * 1024, round(xz[1] / 1024) * 1024

    def eje(x: float, origen: float) -> float:
        while x - origen > SALTO_ORIGEN_M:
            origen += 1024
        while x - origen < -SALTO_ORIGEN_M:
            origen -= 1024
        return origen

    return eje(xz[0], antes[0]), eje(xz[1], antes[1])


def locales(puntos: list[Punto]) -> list[Punto2]:
    """`NX/NZ` de cada punto, con un origen que salta como el del juego."""
    if not puntos:
        return []
    origen = origen_de(puntos[0].xz)
    salida: list[Punto2] = []
    for p in puntos:
        origen = origen_de(p.xz, origen)
        salida.append((p.xz[0] - origen[0], p.xz[1] - origen[1]))
    return salida


def escribir_captura(puntos: list[Punto], fichero: Path) -> None:
    fichero.parent.mkdir(parents=True, exist_ok=True)
    t = 0.0
    lineas: list[str] = []
    for p, (nx, nz) in zip(puntos, locales(puntos), strict=True):
        linea = f"llave:1|v:{p.v:.4f}|nx:{nx:.3f}|nz:{nz:.3f}"
        lineas.append(json.dumps({"tipo": "ciclo", "t": round(t, 3), "linea": linea}))
        t += p.segundos
    fichero.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def metros_hasta_la_tesela(red: Red, nxz: list[Punto2], desde: int) -> tuple[int, float | None]:
    """(teselas posibles al empezar, metros que hay que andar para quedarse con una)."""
    candidatas: tuple[Candidata, ...] = ()
    al_empezar = 0
    for i, (nx, nz) in enumerate(nxz[desde:]):
        candidatas = buscar_tesela(red, candidatas, nx, nz)
        if i == 0:
            al_empezar = len(candidatas)
        if len(candidatas) == 1:
            return al_empezar, i * PASO_M
    return al_empezar, None


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("escenario", type=Path, help="carpeta del escenario")
    args = p.parse_args(argv)
    escenario: Path = args.escenario
    ruta = escenario.parent.parent
    binario = escenario / "Scenario.bin"
    if not binario.is_file():
        p.error(f"no encuentro {binario}")
    servicio = leer_servicio(
        convertir(binario, rutas.datos() / "serz" / ruta.name / escenario.name)
    )
    if servicio.posicion_inicial is None:
        p.error("el escenario no dice dónde empieza el tren")
    andenes, red = cargar_ruta(ruta)
    lista = etapas(servicio, andenes)
    inicio = (servicio.posicion_inicial.x, servicio.posicion_inicial.z)
    puntos, trayectos = simular(red, inicio, lista)
    nxz = locales(puntos)
    print(f"{servicio.nombre} · {servicio.vehiculo}")
    for e in lista:
        if e.anden is None:
            print(f"  sin marcador, no se ensaya: {e.parada.nombre}")
    total = 0.0
    for t in trayectos:
        que = "paso " if t.paso else ""
        if t.metros is None:
            print(f"! {que}{t.destino}: no hay camino por la vía")
            continue
        total += t.metros
        n, metros = metros_hasta_la_tesela(red, nxz, t.inicio)
        tesela = "nunca" if metros is None else f"{metros:.0f} m"
        giro = " · cambio de sentido" if t.cambio_de_sentido else ""
        anden = "" if t.paso else f" · andén de {t.anden_m:.0f} m"
        print(
            f"  {que}{t.destino}: {t.metros:.0f} m{anden} · teselas {n}, se sabe en {tesela}{giro}"
        )
    print(f"Total: {total / 1000:.1f} km")
    captura = rutas.datos() / "ensayos" / f"{escenario.name}.jsonl"
    escribir_captura(puntos, captura)
    print(f"\nItinerario sobre la captura simulada ({captura.name}):")
    print("\n".join(recorrer(captura, lista, red)))


if __name__ == "__main__":
    main()
