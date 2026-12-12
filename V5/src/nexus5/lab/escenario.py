"""Servicio del jugador de un escenario de TSC: paradas, horas y posición inicial (R-01).

    python -m nexus5.lab.escenario <carpeta del escenario o Scenario.bin>
    python -m nexus5.lab.escenario <...> --db backend/data/scenarios.db   # posición de los andenes

Convierte `Scenario.bin` a XML con `serz.exe` del juego (en `V5/datos/serz/`, nunca dentro de
`RailWorks`) y saca:

- el servicio del conductor con `PlayerDriver = 1`: nombre, hora de inicio, RV inicial;
- sus paradas en orden (`cDriverInstructionTarget`): nombre, entidad, hora (desde el inicio),
  duración, si es paso (`Waypoint`);
- la posición inicial del primer vehículo (`cFarMatrix`: tile × 1024 + desplazamiento) y su tile,
  que es lo que necesita `posicion.Seguidor`.

Con `--db` busca la posición de cada parada en la tabla `route_entities` de `scenarios.db` (la
generó `scenario_index.py` de V3 desde `Networks/Tracks.bin` de la ruta) y da la distancia en
línea recta desde el inicio.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from nexus5.lab import rutas
from nexus5.lab.posicion import Punto, mundo, tile_de


@dataclass(frozen=True)
class Parada:
    nombre: str
    entidad: str
    hora_s: float
    """Segundos desde el inicio del escenario (0 si no tiene)."""
    duracion_s: float
    paso: bool
    """Se pasa sin parar: `Waypoint` = 1, o `MinSpeed` > 0 (velocidad mínima de paso; 520 puntos en
    443 escenarios, ninguno de recoger pasajeros)."""
    tipo: str
    """Clase de la instrucción (`cStopAtDestinations`, `cPickupPassengers`, …)."""
    posicion: Punto | None = None


@dataclass(frozen=True)
class Servicio:
    nombre: str
    inicio_s: float
    """Hora del juego al empezar (segundos desde medianoche)."""
    rv_inicial: list[str]
    vehiculo: str
    blueprint: str
    posicion_inicial: Punto | None
    tile_inicial: tuple[int, int] | None
    paradas: list[Parada] = field(default_factory=lambda: list[Parada]())
    destino_final: str = ""


def serz() -> Path:
    return rutas.railworks() / "serz.exe"


def convertir(binario: Path, destino: Path) -> Path:
    """`.bin` → `.xml` con `serz.exe`. Copia el `.bin` a `destino` para no escribir en el juego."""
    destino.mkdir(parents=True, exist_ok=True)
    copia = destino / binario.name
    shutil.copyfile(binario, copia)
    xml = copia.with_suffix(".xml")
    resultado = subprocess.run(
        [str(serz()), str(copia), f"/xml:{xml}"],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if resultado.returncode != 0 or not xml.is_file():
        raise RuntimeError(f"serz falló con {binario}: {resultado.stdout} {resultado.stderr}")
    return xml


def _texto(nodo: ET.Element | None, ruta: str, defecto: str = "") -> str:
    if nodo is None:
        return defecto
    hallado = nodo.find(ruta)
    if hallado is None or hallado.text is None:
        return defecto
    return hallado.text.strip()


def _numero(nodo: ET.Element | None, ruta: str) -> float:
    try:
        return float(_texto(nodo, ruta, "0"))
    except ValueError:
        return 0.0


def _coordenada(eje: ET.Element | None) -> tuple[int, float] | None:
    if eje is None:
        return None
    tile = _texto(eje, ".//cRouteCoordinate/Distance")
    desplazamiento = _texto(eje, ".//cTileCoordinate/Distance")
    if not tile or not desplazamiento:
        return None
    return int(float(tile)), float(desplazamiento)


def posicion_far(entidad: ET.Element) -> tuple[Punto, tuple[int, int]] | None:
    """Primera `RFarPosition` de una entidad: punto del mundo y tile."""
    far = entidad.find(".//RFarPosition")
    if far is None:
        return None
    x = _coordenada(far.find(".//X"))
    z = _coordenada(far.find(".//Z"))
    if x is None or z is None:
        return None
    return Punto(mundo(*x), mundo(*z)), (x[0], z[0])


def _parada(instruccion: ET.Element, objetivo: ET.Element) -> Parada:
    return Parada(
        nombre=_texto(objetivo, "DisplayName"),
        entidad=_texto(objetivo, "EntityName"),
        hora_s=_numero(objetivo, "DueTime"),
        duracion_s=_numero(objetivo, "Duration"),
        paso=_texto(objetivo, "Waypoint") == "1" or _numero(objetivo, "MinSpeed") > 0,
        tipo=instruccion.tag,
    )


def leer_servicio(xml: Path) -> Servicio:
    raiz = ET.parse(xml).getroot()
    for consist in raiz.iter("cConsist"):
        conductor = next(
            (d for d in consist.iter("cDriver") if _texto(d, "PlayerDriver") == "1"), None
        )
        if conductor is None:
            continue
        vehiculo = consist.find(".//cOwnedEntity")
        pos = posicion_far(vehiculo) if vehiculo is not None else None
        paradas: list[Parada] = []
        contenedor = conductor.find(".//cDriverInstructionContainer/DriverInstruction")
        for instruccion in list(contenedor) if contenedor is not None else []:
            for objetivo in instruccion.iter("cDriverInstructionTarget"):
                paradas.append(_parada(instruccion, objetivo))
        return Servicio(
            nombre=_texto(conductor, "ServiceName//English"),
            inicio_s=_numero(conductor, "StartTime"),
            rv_inicial=[e.text or "" for e in conductor.findall("InitialRV/e")],
            vehiculo=_texto(vehiculo, "Name"),
            blueprint=_texto(
                vehiculo, ".//BlueprintID/iBlueprintLibrary-cAbsoluteBlueprintID/BlueprintID"
            ),
            posicion_inicial=pos[0] if pos else None,
            tile_inicial=pos[1] if pos else None,
            paradas=paradas,
            destino_final=_texto(conductor, "FinalDestination//DisplayName"),
        )
    raise ValueError(f"{xml}: no hay conductor del jugador (PlayerDriver = 1)")


def con_posiciones(servicio: Servicio, db: Path, ruta_id: str) -> Servicio:
    """Añade a cada parada su posición desde `route_entities` de `scenarios.db` (solo lectura)."""
    conexion = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        paradas: list[Parada] = []
        for p in servicio.paradas:
            fila = conexion.execute(
                "SELECT world_x, world_z FROM route_entities WHERE route_id = ? AND name = ?",
                (ruta_id, p.entidad),
            ).fetchone()
            punto = Punto(float(fila[0]), float(fila[1])) if fila else None
            paradas.append(replace(p, posicion=punto))
    finally:
        conexion.close()
    return replace(servicio, paradas=paradas)


def _hora(segundos: float) -> str:
    s = int(segundos) % 86400
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


def texto(servicio: Servicio) -> str:
    lineas = [
        f"Servicio: {servicio.nombre} · inicio {_hora(servicio.inicio_s)}",
        f"RV inicial: {servicio.rv_inicial}",
        f"Vehículo: {servicio.vehiculo} ({servicio.blueprint})",
        f"Posición inicial: {servicio.posicion_inicial} · tile {servicio.tile_inicial}",
        f"Destino final: {servicio.destino_final}",
        "",
    ]
    for i, p in enumerate(servicio.paradas, 1):
        hora = _hora(servicio.inicio_s + p.hora_s) if p.hora_s else "—"
        lugar = ""
        if p.posicion is not None:
            lugar = f" · ({p.posicion.x:.1f}, {p.posicion.z:.1f})"
            if servicio.posicion_inicial is not None:
                lugar += f" a {p.posicion.distancia(servicio.posicion_inicial):.0f} m en recta"
        marca = "paso " if p.paso else ""
        lineas.append(f"{i:2d}. {hora} {marca}{p.nombre} [{p.tipo}]{lugar}")
    return "\n".join(lineas)


def _localizar(origen: Path) -> tuple[Path, str]:
    """Devuelve (Scenario.bin, id de la ruta) desde la carpeta del escenario o el propio .bin."""
    binario = origen / "Scenario.bin" if origen.is_dir() else origen
    if not binario.is_file():
        raise SystemExit(f"No encuentro {binario}")
    # .../Routes/<ruta>/Scenarios/<escenario>/Scenario.bin
    ruta_id = binario.parent.parent.parent.name
    return binario, ruta_id


def linea_paradas(servicio: Servicio) -> str:
    """`NexusLab_paradas.txt`: el servicio y sus paradas sin repetir, en orden."""
    lineas = [f"servicio:{servicio.nombre}"]
    vistas: list[str] = []
    for parada in servicio.paradas:
        if parada.nombre and parada.nombre not in vistas:
            vistas.append(parada.nombre)
            lineas.append(f"parada:{parada.nombre}")
    return "\n".join(lineas) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("origen", type=Path, help="carpeta del escenario o Scenario.bin")
    parser.add_argument("--db", type=Path, help="scenarios.db de V3/V4 (route_entities)")
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--lab",
        action="store_true",
        help="dejar servicio y paradas en plugins/ para IsAtDestination del plugin (R-01)",
    )
    args = parser.parse_args(argv)
    binario, ruta_id = _localizar(args.origen)
    destino = rutas.datos() / "serz" / ruta_id / binario.parent.name
    servicio = leer_servicio(convertir(binario, destino))
    if args.db:
        servicio = con_posiciones(servicio, args.db, ruta_id)
    if args.lab:
        destino_lab = rutas.plugins() / rutas.PARADAS
        destino_lab.write_text(linea_paradas(servicio), encoding="utf-8")
        print(f"Servicio y paradas para el plugin en {destino_lab}")
    if args.json:
        print(json.dumps(asdict(servicio), ensure_ascii=False, indent=2))
    else:
        print(texto(servicio))
        if servicio.posicion_inicial is not None:
            x, z = servicio.posicion_inicial.x, servicio.posicion_inicial.z
            print(f"\nTile para el seguidor: ({tile_de(x)}, {tile_de(z)})")


if __name__ == "__main__":
    main()
