"""Validación con los JSON Schema de `V5/esquemas/` (estructura.md § 1, regla 5).

Cada fichero de datos dice su esquema y su versión (`"nexus5-tren/1"`), que está en
`esquemas/tren.v1.json`. Adaptado de TSW6 V3 (`config/esquemas.py`).
"""

from __future__ import annotations

import json
import math
import re
import tomllib
from functools import cache
from pathlib import Path
from typing import Any, cast

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from nexus5.config.errores import ErrorDeConfig

RAIZ = Path(__file__).resolve().parents[3]
"""La carpeta `V5/`."""

Json = dict[str, Any]

_ID = re.compile(r"^nexus5-([a-z]+)/([0-9]+)$")


@cache
def _validador(tipo: str, version: str) -> Draft202012Validator:
    ruta = RAIZ / "esquemas" / f"{tipo}.v{version}.json"
    if not ruta.is_file():
        raise ErrorDeConfig(ruta, None, "no existe ese esquema")
    esquema = json.loads(ruta.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(esquema)
    return Draft202012Validator(esquema)


def _motivo(e: ValidationError) -> str:
    """El error en español; los poco frecuentes, como los da `jsonschema`."""
    regla, pedido = cast("str", e.validator), cast("Any", e.validator_value)
    valor = cast("Any", e.instance)
    if regla == "required":
        return "falta " + ", ".join(f"«{c}»" for c in pedido if c not in valor)
    if regla == "additionalProperties" and isinstance(valor, dict):
        conocidas = cast("Json", e.schema).get("properties", {})
        sobran = [k for k in cast("Json", valor) if k not in conocidas and not k.startswith("_")]
        return "clave desconocida: " + ", ".join(f"«{k}»" for k in sobran)
    if regla in ("enum", "const", "type", "pattern"):
        return f"{valor!r} no vale; se esperaba {pedido}"
    if regla in ("minimum", "maximum", "exclusiveMinimum"):
        limite = {"minimum": "al menos", "maximum": "como mucho"}.get(regla, "más de")
        return f"{valor!r} fuera de rango: {limite} {pedido}"
    return e.message


def _no_finito(x: object) -> bool:
    """`NaN` pasa cualquier mínimo y máximo: hay que buscarlo aparte."""
    if isinstance(x, float):
        return not math.isfinite(x)
    if isinstance(x, dict):
        return any(_no_finito(v) for v in cast("Json", x).values())
    return isinstance(x, list) and any(_no_finito(v) for v in cast("list[object]", x))


def _sin_repetir(pares: list[tuple[str, object]]) -> Json:
    """JSON deja repetir una clave y se queda con la última sin decir nada."""
    salida: Json = {}
    for k, v in pares:
        if k in salida:
            raise ValueError(f"clave repetida: «{k}»")
        salida[k] = v
    return salida


def validar(datos: object, fichero: Path | str, tipo: str) -> Json:
    """Los datos, si cumplen el esquema que dicen y son del `tipo` que toca."""
    if not isinstance(datos, dict):
        raise ErrorDeConfig(fichero, None, "no es un objeto")
    d = cast("Json", datos)
    m = _ID.match(str(d.get("esquema")))
    if m is None or m.group(1) != tipo:
        motivo = f"{d.get('esquema')!r} no vale; se esperaba nexus5-{tipo}/<versión>"
        raise ErrorDeConfig(fichero, "esquema", motivo)
    for k, v in d.items():
        if _no_finito(v):
            raise ErrorDeConfig(fichero, k, "tiene un número que no es finito (NaN o infinito)")
    encontrados = cast(
        "list[ValidationError]",
        list(_validador(tipo, m.group(2)).iter_errors(d)),  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
    )
    if encontrados:
        errores = sorted(encontrados, key=lambda e: [str(p) for p in e.absolute_path])
        clave = ".".join(str(p) for p in errores[0].absolute_path) or None
        mas = f" (y {len(errores) - 1} más)" if len(errores) > 1 else ""
        raise ErrorDeConfig(fichero, clave, _motivo(errores[0]) + mas)
    return d


def _texto(ruta: Path) -> str:
    try:
        return ruta.read_text(encoding="utf-8-sig")  # el Bloc de notas puede poner BOM
    except FileNotFoundError:
        raise ErrorDeConfig(ruta, None, "no existe") from None
    except UnicodeDecodeError:
        raise ErrorDeConfig(ruta, None, "no está en UTF-8") from None


def leer_json(ruta: Path, tipo: str) -> Json:
    try:
        datos: object = json.loads(_texto(ruta), object_pairs_hook=_sin_repetir)
    except json.JSONDecodeError as e:
        raise ErrorDeConfig(ruta, None, f"JSON mal formado (línea {e.lineno}): {e.msg}") from None
    except ValueError as e:
        raise ErrorDeConfig(ruta, None, str(e)) from None
    return validar(datos, ruta, tipo)


def leer_toml(ruta: Path, tipo: str) -> Json:
    try:
        datos = tomllib.loads(_texto(ruta))
    except tomllib.TOMLDecodeError as e:
        raise ErrorDeConfig(ruta, None, f"TOML mal formado: {e}") from None
    return validar(datos, ruta, tipo)
