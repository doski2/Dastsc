"""Lee lo que dejó escrito V4: frenadas (`brake_events.json`) y registros de sesión (R-05).

Solo lee, y lo pasa a SI y a tipos. Lo que hay que saber de esos datos (FACT, código de V4):

- **Frenadas** (`nexus-agent/src/brake/brakeLearningSession.ts`): V4 apunta cualquier frenada, la
  mande él o el jugador, y no guarda quién fue. `notch` es la muesca que más tiempo estuvo puesta,
  no la única. La deceleración que guarda es una media de muestras con ruido: aquí se calcula con la
  velocidad y el tiempo. La pendiente es la del tramo de vía al acabar, sin signo fiable (J33).
- **Sesiones** (`logs/nexus-v4/session_*.json`): el registro arranca con la muestra inventada de la
  interfaz (323 a 67 mph hacia Ashford), que se descarta.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, cast

from nexus5.adaptadores.juego import rutas

V4 = rutas.V5.parent
FRENADAS = V4 / "backend" / "data" / "brake_events.json"
SESIONES = V4 / "logs" / "nexus-v4"
MPH_A_MS = 0.44704
KMH_A_MS = 1 / 3.6
ESTACION_INVENTADA = "Ashford"

Json = Mapping[str, Any]


class RegistroInvalido(Exception):
    """El fichero no es lo que escribe V4."""


@dataclass(frozen=True, slots=True)
class Frenada:
    loco: tuple[str, ...]
    """Como `GetLocoName()`: proveedor, producto y nombre."""
    inicio_s: float
    fin_s: float
    v0_ms: float
    v1_ms: float
    distancia_m: float
    muesca: str
    """La que más tiempo estuvo puesta."""
    pendiente_permil: float
    """Valor absoluto: el signo de V4 no es fiable."""
    masa_t: float
    longitud_m: float

    @property
    def duracion_s(self) -> float:
        return self.fin_s - self.inicio_s

    @property
    def decel_ms2(self) -> float:
        return (self.v0_ms - self.v1_ms) / self.duracion_s

    @property
    def cuadra(self) -> bool:
        """Frenando, la distancia está entre ir siempre a `v1` y siempre a `v0` (con un 5 %)."""
        d, t = self.distancia_m, self.duracion_s
        return 0.95 * self.v1_ms * t - 1 <= d <= 1.05 * self.v0_ms * t + 1


def es_prueba(evento: Json) -> bool:
    loco = str(evento.get("loco") or "")
    return (
        loco in ("", "DETECTING...") or "test" in loco.lower() or evento.get("profile") == "unknown"
    )


def leer_eventos(fichero: Path = FRENADAS) -> list[dict[str, Any]]:
    datos: object = json.loads(fichero.read_text(encoding="utf-8"))
    if not isinstance(datos, list):
        raise RegistroInvalido(f"{fichero}: no es una lista de frenadas")
    return cast("list[dict[str, Any]]", datos)


def frenadas(eventos: Iterable[Json]) -> list[Frenada]:
    """Las frenadas de verdad, por orden de tiempo."""
    salida = [
        Frenada(
            loco=tuple(p.strip() for p in str(e["loco"]).split(" / ")),
            inicio_s=float(e["timestamp"]) - float(e["duration_s"]),
            fin_s=float(e["timestamp"]),
            v0_ms=float(e["start_speed_ms"]),
            v1_ms=float(e["end_speed_ms"]),
            distancia_m=float(e["distance_m"]),
            muesca=str(e["notch"]),
            pendiente_permil=abs(float(e["gradient"])),
            masa_t=float(e["train_mass"]),
            longitud_m=float(e["train_length"]),
        )
        for e in eventos
        if not es_prueba(e) and float(e["duration_s"]) > 0
    ]
    return sorted(salida, key=lambda f: f.inicio_s)


# ---------------------------------------------------------------- sesiones


@dataclass(frozen=True, slots=True)
class Muestra:
    t_s: float
    velocidad_ms: float
    limite_ms: float | None
    cartel_ms: float | None
    """Límite del próximo cartel."""
    cartel_m: float | None


@dataclass(frozen=True, slots=True)
class Orden:
    t_s: float
    mando: str
    valor: float
    motivo: str


@dataclass(frozen=True, slots=True)
class Sesion:
    nombre: str
    loco: tuple[str, ...] | None
    perfil: str | None
    """El perfil que usó V4, que puede no ser el de ese tren."""
    muestras: tuple[Muestra, ...]
    ordenes: tuple[Orden, ...]
    descartadas: int
    """Muestras inventadas o repetidas."""


def _segundos(wall: str) -> float:
    return datetime.fromisoformat(wall).timestamp()


def _factor(unidad: str) -> float:
    return MPH_A_MS if unidad.upper() == "MPH" else KMH_A_MS


def _muestra(e: Json) -> Muestra:
    k = _factor(str(e["speed"].get("unit") or "MPH"))
    limites = cast("dict[str, Any]", e.get("limits") or {})
    cartel = cast("dict[str, Any]", limites.get("next") or {})

    def ms(x: object) -> float | None:
        return float(x) * k if isinstance(x, int | float) and x > 0 else None

    metros = cartel.get("distanceM")
    return Muestra(
        t_s=_segundos(str(e["wall"])),
        velocidad_ms=float(e["speed"]["ms"]),
        limite_ms=ms(limites.get("effective")),
        cartel_ms=ms(cartel.get("speed")),
        cartel_m=float(metros) if isinstance(metros, int | float) and metros >= 0 else None,
    )


def leer_sesion(fichero: Path) -> Sesion:
    datos = cast("dict[str, Any]", json.loads(fichero.read_text(encoding="utf-8")))
    eventos = cast("list[dict[str, Any]]", datos.get("events"))
    if not isinstance(datos.get("events"), list):
        raise RegistroInvalido(f"{fichero}: no tiene «events»")
    muestras: list[Muestra] = []
    ordenes: list[Orden] = []
    descartadas = 0
    loco: tuple[str, ...] | None = None
    perfil: str | None = None
    for e in sorted(eventos, key=lambda x: _segundos(str(x["wall"]))):
        tipo = e.get("type")
        if tipo in ("tick", "tick_change"):
            if cast("Json", e.get("station") or {}).get("nameOcr") == ESTACION_INVENTADA:
                descartadas += 1
                continue
            m = _muestra(e)
            if muestras and m.t_s <= muestras[-1].t_s:
                descartadas += 1
                continue
            muestras.append(m)
            perfil = str(e["profileId"]) if e.get("profileId") else perfil
        elif tipo == "backend_tick" and cast("Json", e.get("train") or {}).get("name"):
            loco = tuple(p.strip() for p in str(e["train"]["name"]).split(" / "))
        elif tipo == "command":
            mando, motivo = str(e["command"]), str(e.get("reason") or "")
            ordenes.append(Orden(_segundos(str(e["wall"])), mando, float(e["value"]), motivo))
    return Sesion(
        nombre=fichero.stem,
        loco=loco,
        perfil=perfil,
        muestras=tuple(muestras),
        ordenes=tuple(ordenes),
        descartadas=descartadas,
    )
