"""Resolución de capas (estructura.md § 8): para cada clave gana la primera capa que la tenga.

`esquemas/claves.json` dice qué capas pueden definir cada clave; manda el prefijo más largo. Los
objetos se mezclan clave a clave; números, textos y listas se sustituyen enteros. Las claves que
empiezan por `_` son comentarios. Adaptado de TSW6 V3 (`config/capas.py`).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Any, cast

from nexus5.config.errores import ErrorDeConfig

Ruta = tuple[str, ...]


class Capa(StrEnum):
    """De la más concreta a la más general."""

    SESION = "sesion"
    FORMACION = "formacion"
    TREN = "tren"
    RUTA = "ruta"
    USUARIO = "usuario"
    DEFECTO = "defecto"


ORDEN: tuple[Capa, ...] = tuple(Capa)


@dataclass(frozen=True, slots=True)
class Aporte:
    """Lo que una capa pone en la configuración."""

    capa: Capa
    fichero: str | None
    datos: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class Origen:
    capa: Capa
    fichero: str | None


def _objeto(x: object) -> Mapping[str, object] | None:
    return cast("Mapping[str, object]", x) if isinstance(x, dict | MappingProxyType) else None


def _hojas(datos: Mapping[str, object], prefijo: Ruta = ()) -> Iterator[tuple[Ruta, object]]:
    for k, v in datos.items():
        if k.startswith("_"):
            continue
        dentro = _objeto(v)
        if dentro is not None:  # un objeto vacío no define nada
            yield from _hojas(dentro, (*prefijo, k))
        else:
            yield (*prefijo, k), v


def _congelar(x: object) -> object:
    d = _objeto(x)
    if d is not None:
        return MappingProxyType({k: _congelar(v) for k, v in d.items()})
    return tuple(_congelar(v) for v in cast("list[object]", x)) if isinstance(x, list) else x


@dataclass(frozen=True, slots=True)
class ConfigResuelta:
    """La configuración de una sesión: no cambia, y cada valor sabe de dónde sale."""

    valores: Mapping[str, object]
    origenes: Mapping[Ruta, Origen]

    def valor(self, clave: str) -> Any:
        x: object = self.valores
        for parte in clave.split("."):
            nodo = _objeto(x)
            if nodo is None or parte not in nodo:
                raise KeyError(f"la configuración no tiene «{clave}»")
            x = nodo[parte]
        return x

    def numero(self, clave: str) -> float:
        x = self.valor(clave)
        if isinstance(x, bool) or not isinstance(x, int | float):
            raise TypeError(f"«{clave}» no es un número: {x!r}")
        return float(x)

    def origen(self, clave: str) -> Origen:
        return self.origenes[tuple(clave.split("."))]


def _capas_de(ruta: Ruta, claves: Mapping[str, Any]) -> list[str] | None:
    for n in range(len(ruta), 0, -1):
        declarada = claves.get(".".join(ruta[:n]))
        if declarada is not None:
            return declarada["capas"]
    return None


def resolver(aportes: Sequence[Aporte], claves: Mapping[str, Any]) -> ConfigResuelta:
    """Comprueba que cada capa solo pone lo que puede, y mezcla de lo general a lo concreto."""
    arbol: dict[str, object] = {}
    origenes: dict[Ruta, Origen] = {}
    for ap in sorted(aportes, key=lambda a: -ORDEN.index(a.capa)):
        for ruta, valor in _hojas(ap.datos):
            capas = _capas_de(ruta, claves)
            nombre = ".".join(ruta)
            if capas is None:
                raise ErrorDeConfig(ap.fichero, nombre, "clave sin declarar en claves.json")
            if ap.capa is not Capa.DEFECTO and ap.capa not in capas:
                motivo = f"la capa «{ap.capa}» no puede definirla (solo: {', '.join(capas)})"
                raise ErrorDeConfig(ap.fichero, nombre, motivo)
            nodo = arbol
            for parte in ruta[:-1]:
                nodo = cast("dict[str, object]", nodo.setdefault(parte, {}))
            nodo[ruta[-1]] = valor
            origenes[ruta] = Origen(ap.capa, ap.fichero)
    valores = cast("Mapping[str, object]", _congelar(arbol))
    return ConfigResuelta(valores, MappingProxyType(origenes))
