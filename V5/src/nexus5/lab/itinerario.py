"""El andén de la parada siguiente del servicio del jugador, y la distancia por la vía (R-01).

    python -m nexus5.lab.itinerario <carpeta del escenario>                  # etapas y andenes
    python -m nexus5.lab.itinerario <carpeta del escenario> --captura datos/lab/<c>.jsonl

Une las paradas del servicio (`nexus5.lab.escenario`) con los marcadores de `Tracks.bin`
(`nexus5.lab.vias`) por su nombre: en Cross City casan todas, andenes («Marker - platform») y
puntos de paso («Marker - destination»).
La regla para saber cuál es la siguiente está en `nexus5.via.itinerario`.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.escenario import leer_servicio
from nexus5.adaptadores.juego.serz import convertir
from nexus5.adaptadores.juego.tracks import cargar_ruta
from nexus5.lab.tren_en_via import posiciones_de_captura
from nexus5.via.itinerario import PARADO_MS, Estado, Etapa, SeguidorDeItinerario, etapas
from nexus5.via.red import Red


def cargar(escenario: Path) -> tuple[list[Etapa], Red]:
    """Etapas del servicio del jugador y red de su ruta, desde la carpeta del escenario."""
    binario = escenario / "Scenario.bin" if escenario.is_dir() else escenario
    carpeta_ruta = binario.parent.parent.parent
    destino = rutas.datos() / "serz" / carpeta_ruta.name / binario.parent.name
    servicio = leer_servicio(convertir(binario, destino))
    andenes, red = cargar_ruta(carpeta_ruta)
    return etapas(servicio, andenes), red


def _nombre(etapas: list[Etapa], indice: int) -> str:
    return etapas[indice].parada.nombre if indice < len(etapas) else "(fin del servicio)"


def recorrer(captura: Path, etapas: list[Etapa], red: Red) -> list[str]:
    """Lo que pasa en una captura: cada cambio de parada siguiente y cada parada hecha."""
    seguidor = SeguidorDeItinerario(etapas, red)
    lineas: list[str] = []
    indice: int | None = None
    quieto: Estado | None = None
    """El último estado parado en el andén de la etapa: donde quedó el tren."""
    for m in posiciones_de_captura(captura, red):
        estado = seguidor.paso(m.pos, m.v, m.t)
        if estado.indice != indice:
            if indice is not None:
                anden = etapas[indice].anden
                if quieto is not None and quieto.hasta is not None and anden is not None:
                    respecto = anden.longitud / 2 - quieto.hasta.fin
                    lineas.append(f"   parada hecha: {respecto:+.1f} m respecto al centro")
                else:
                    lineas.append("   pasada")
            a = f" a {estado.hasta.entrada:.0f} m por la vía" if estado.hasta else ""
            lineas.append(f"→ {estado.indice + 1:2d}. {_nombre(etapas, estado.indice)}{a}")
            indice = estado.indice
            quieto = None
        if estado.parado_desde is not None and abs(m.v) < PARADO_MS:
            quieto = estado
    return lineas


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("escenario", type=Path, help="carpeta del escenario (o su Scenario.bin)")
    p.add_argument("--captura", type=Path, help="seguir el servicio en una captura")
    args = p.parse_args(argv)
    lista, red = cargar(args.escenario)
    if args.captura:
        print("\n".join(recorrer(args.captura, lista, red)))
        return
    for i, e in enumerate(lista, 1):
        if e.anden is None:
            sitio = "sin marcador en Tracks.bin"
        else:
            sitio = f"{e.anden.tipo}, {e.anden.longitud:.0f} m"
        marca = "paso " if e.parada.paso else ""
        print(f"{i:2d}. {marca}{e.parada.nombre} · {sitio}")


if __name__ == "__main__":
    main()
