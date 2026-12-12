"""Geometría de la vía y andenes de una ruta de TSC, desde `Networks/` (R-01).

    python -m nexus5.lab.vias <carpeta de la ruta>                 # resumen
    python -m nexus5.lab.vias <carpeta de la ruta> --anden "Erdington Platform 2"
    python -m nexus5.lab.vias <carpeta de la ruta> --guardar       # datos/rutas/<id>/andenes.json

Convierte con `serz.exe` (en `V5/datos/serz/<ruta>/Networks/`, nunca dentro de `RailWorks`):

- `Tracks.bin`: los tramos de vía (`Network-cTrackRibbon`) y los marcadores de andén colocados
  sobre ellos (`Network-cTrackMarkerProperty`: `_start` y `_end` a lo largo del tramo). Un andén
  puede ocupar varios tramos: las continuaciones apuntan a la entidad del primero.
- `Track Tiles/*.bin`: la curva de cada tramo, como segmentos (`cCurveStraight`, `cCurveArc` y
  `cCurveEasement`) con punto inicial, dirección y longitud.

Lo medido en el juego (2026-12-12, Cross City, 5 andenes): la zona de
`ScenarioManager:IsAtDestination` es exactamente el andén de `Tracks.bin` (longitudes iguales al
metro), el marcador de `scenarios.db` está en su centro, y la posición del plugin
(`getNearPosition`) es el centro del primer coche (≈ 12 m por detrás de la punta en la 323).
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

from nexus5.lab import rutas
from nexus5.lab.escenario import serz

DELTA = "{http://www.kuju.com/TnT/2003/Delta}"
Punto2 = tuple[float, float]


# ---------------------------------------------------------------- geometría


@dataclass(frozen=True)
class Segmento:
    tipo: str
    """`cCurveStraight`, `cCurveArc` o `cCurveEasement`."""
    longitud: float
    inicio: Punto2
    tangente: Punto2
    giro: float = 0.0
    """Curvatura con signo para `cCurveArc` (rad/m); el convenio se comprobó con los 651 arcos de
    Cross City (error máximo al empalmar con el segmento siguiente: 5 mm)."""


def _far(nodo: ET.Element) -> Punto2:
    def eje(e: str) -> float:
        tile = float(
            nodo.findtext(f"{e}/cFarCoordinate/RouteCoordinate/cRouteCoordinate/Distance") or 0
        )
        local = float(
            nodo.findtext(f"{e}/cFarCoordinate/TileCoordinate/cTileCoordinate/Distance") or 0
        )
        return tile * 1024 + local

    return eje("X"), eje("Z")


def _segmento(s: ET.Element) -> Segmento:
    inicio = s.find("StartPos/cFarVector2")
    tx, tz = (float(v) for v in (s.findtext("StartTangent") or "1 0").split()[:2])
    giro = 0.0
    if s.tag == "cCurveArc":
        giro = -float(s.findtext("Curvature") or 0) * float(s.findtext("CurveSign") or 1)
    return Segmento(
        s.tag,
        float(s.findtext("Length") or 0),
        _far(inicio) if inicio is not None else (0.0, 0.0),
        (tx, tz),
        giro,
    )


@dataclass
class Tramo:
    """Un tramo de vía (ribbon) como lista de segmentos."""

    segmentos: list[Segmento] = field(default_factory=lambda: list[Segmento]())

    @property
    def longitud(self) -> float:
        return sum(s.longitud for s in self.segmentos)

    def punto(self, d: float) -> Punto2:
        """Posición en el mundo a `d` metros del principio del tramo."""
        acum = 0.0
        for i, s in enumerate(self.segmentos):
            ultimo = i == len(self.segmentos) - 1
            if d <= acum + s.longitud or ultimo:
                u = d - acum
                (x, z), (tx, tz) = s.inicio, s.tangente
                if s.tipo == "cCurveArc" and s.giro != 0:
                    a0 = math.atan2(tz, tx)
                    a = a0 + s.giro * u
                    return x + (math.sin(a) - math.sin(a0)) / s.giro, z - (
                        math.cos(a) - math.cos(a0)
                    ) / s.giro
                if s.tipo == "cCurveEasement" and not ultimo and s.longitud > 0:
                    # Clotoide corta: cuerda hasta el inicio del segmento siguiente (error < 1,5 m
                    # en mitad; exacta en los extremos).
                    qx, qz = self.segmentos[i + 1].inicio
                    f = u / s.longitud
                    return x + (qx - x) * f, z + (qz - z) * f
                return x + tx * u, z + tz * u
            acum += s.longitud
        return self.segmentos[0].inicio if self.segmentos else (0.0, 0.0)


def leer_teselas(xmls: list[Path]) -> dict[str, Tramo]:
    """Curvas de las `Track Tiles` convertidas, por `RibbonID`."""
    tramos: dict[str, Tramo] = {}
    for xml in xmls:
        for cc in (
            ET.parse(xml)
            .getroot()
            .iter("Network-cNetworkRibbonUnstreamed-cCurveContainerUnstreamed")
        ):
            rid = cc.findtext(".//RibbonID/cGUID/DevString") or ""
            curva = cc.find("Curve")
            if not rid or curva is None or len(curva) == 0:
                continue
            tramos.setdefault(rid, Tramo()).segmentos.extend(_segmento(s) for s in curva)
    return tramos


# ---------------------------------------------------------------- andenes


@dataclass(frozen=True)
class TrozoDeAnden:
    tramo: str
    desde: float
    hasta: float


@dataclass
class Anden:
    nombre: str
    trozos: list[TrozoDeAnden] = field(default_factory=lambda: list[TrozoDeAnden]())
    tipo: str = ""
    """Nombre de la entidad del marcador («Marker - platform»; los `[Railfan]` son otra cosa)."""
    extremos: tuple[Punto2, Punto2] | None = None
    """Los dos extremos del andén en el mundo (sin orden: el sentido lo da la marcha)."""
    centro: Punto2 | None = None
    """Punto medio a lo largo de la vía (no de la cuerda: en curva se separan metros). Es donde
    está el marcador de `scenarios.db`."""

    @property
    def longitud(self) -> float:
        return sum(abs(t.hasta - t.desde) for t in self.trozos)


def leer_andenes(tracks_xml: Path) -> dict[str, Anden]:
    """Marcadores de andén de `Tracks.bin` (XML), con sus trozos sobre cada tramo."""
    nombres: dict[str, str] = {}
    tipos: dict[str, str] = {}
    trozos: dict[str, list[TrozoDeAnden]] = defaultdict(list)
    for rib in ET.parse(tracks_xml).getroot().iter("Network-cTrackRibbon"):
        rid = rib.findtext("RibbonID/cGUID/DevString") or ""
        for marca in rib.iter("Network-cTrackMarkerProperty"):
            entidad = marca.find("Entity/cOwnedEntity")
            if entidad is None:
                continue
            nombre = marca.findtext(".//Network-cTrackMarkerComponent/DisplayName")
            # El primer trozo trae la entidad (d:id); las continuaciones, una referencia a ella.
            clave = entidad.get(DELTA + "id") if nombre else (entidad.text or "").strip()
            if not clave:
                continue
            if nombre:
                nombres[clave] = nombre
                tipos[clave] = entidad.findtext("Name") or ""
            trozos[clave].append(
                TrozoDeAnden(
                    rid, float(marca.findtext("_start") or 0), float(marca.findtext("_end") or 0)
                )
            )
    return {
        nombres[k]: Anden(nombres[k], v, tipos.get(k, ""))
        for k, v in trozos.items()
        if k in nombres
    }


def situar(andenes: dict[str, Anden], tramos: dict[str, Tramo]) -> None:
    """Rellena los extremos de cada andén: los dos puntos más alejados entre sus trozos."""
    for anden in andenes.values():
        puntos: list[Punto2] = []
        for t in anden.trozos:
            tramo = tramos.get(t.tramo)
            if tramo is not None:
                puntos += [tramo.punto(t.desde), tramo.punto(t.hasta)]
        if len(puntos) >= 2:
            anden.extremos = max(
                ((p, q) for p in puntos for q in puntos), key=lambda pq: math.dist(pq[0], pq[1])
            )
        anden.centro = _mitad_por_la_via(anden, tramos)


def _mitad_por_la_via(anden: Anden, tramos: dict[str, Tramo]) -> Punto2 | None:
    """El punto a media longitud recorriendo los trozos en el orden de `Tracks.bin` (el primero es
    el que lleva el nombre; con varios trozos se supone que siguen ese orden)."""
    mitad = anden.longitud / 2
    for t in anden.trozos:
        largo = abs(t.hasta - t.desde)
        tramo = tramos.get(t.tramo)
        if mitad <= largo and tramo is not None:
            paso = mitad if t.hasta >= t.desde else -mitad
            return tramo.punto(t.desde + paso)
        mitad -= largo
    return None


# ---------------------------------------------------------------- conversión y CLI


def _convertir(binario: Path, xml: Path) -> Path:
    if xml.is_file():
        return xml
    xml.parent.mkdir(parents=True, exist_ok=True)
    copia = xml.with_suffix(".bin")
    shutil.copyfile(binario, copia)
    subprocess.run(
        [str(serz()), str(copia), f"/xml:{xml}"], capture_output=True, timeout=120, check=False
    )
    if not xml.is_file():
        raise RuntimeError(f"serz no pudo convertir {binario}")
    return xml


def cargar_ruta(carpeta: Path) -> dict[str, Anden]:
    """Convierte (o reutiliza) `Tracks.bin` y las teselas, y devuelve los andenes situados."""
    red = carpeta / "Networks"
    destino = rutas.datos() / "serz" / carpeta.name / "Networks"
    tracks = _convertir(red / "Tracks.bin", destino / "Tracks.xml")
    teselas = [
        _convertir(b, destino / "tiles" / (b.stem + ".xml"))
        for b in sorted((red / "Track Tiles").glob("*.bin"))
    ]
    andenes = leer_andenes(tracks)
    situar(andenes, leer_teselas(teselas))
    return andenes


def _plano(anden: Anden) -> dict[str, object]:
    d = asdict(anden)
    d["longitud"] = round(anden.longitud, 2)
    return d


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("ruta", type=Path, help="carpeta de la ruta (Content/Routes/<id>)")
    p.add_argument("--anden", help="solo los andenes cuyo nombre contenga este texto")
    p.add_argument("--guardar", action="store_true", help="datos/rutas/<id>/andenes.json")
    args = p.parse_args(argv)

    andenes = cargar_ruta(args.ruta)
    if args.guardar:
        salida = rutas.datos() / "rutas" / args.ruta.name / "andenes.json"
        salida.parent.mkdir(parents=True, exist_ok=True)
        planos = {n: _plano(a) for n, a in sorted(andenes.items())}
        salida.write_text(json.dumps(planos, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(andenes)} andenes en {salida}")
    filtro = (args.anden or "").lower()
    for nombre, a in sorted(andenes.items()):
        if filtro and filtro not in nombre.lower():
            continue
        c = a.centro
        sitio = f"centro ({c[0]:.1f}, {c[1]:.1f})" if c else "sin geometría"
        print(f"{nombre:40s} {a.longitud:6.1f} m · {len(a.trozos)} trozo(s) · {sitio}")


if __name__ == "__main__":
    main()
