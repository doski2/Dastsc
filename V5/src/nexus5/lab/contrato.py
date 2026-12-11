"""Contrato del plugin de laboratorio (`lab-1`): ciclo, saludo, configuración y orden.

Formato de los ficheros de `RailWorks\\plugins\\`: una línea de pares `clave:valor` separados por
`|`. El valor es todo lo que va tras el primer `:` (como `GetData.txt` de V4).

- `NexusLab_ciclo.txt` y `NexusLab_saludo.txt`: los escribe el plugin.
- `NexusLab_config.txt` y `NexusLab_orden.txt`: los escribe Python.

Una orden solo se aplica si es de la sesión actual del plugin, no ha caducado (tiempo del juego) y
su número es nuevo: una orden vieja que se quede en disco no hace nada (R-02).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

CONTRATO = "lab-1"
"""Versión del contrato que entiende este módulo."""

Valor = float | str
"""Un valor del ciclo: número si se puede leer como tal, texto si no."""


def leer_pares(linea: str) -> dict[str, str]:
    """Separa una línea `a:1|b:x:y` en `{"a": "1", "b": "x:y"}`. Ignora trozos sin `:`."""
    pares: dict[str, str] = {}
    for trozo in linea.replace("\r", "").replace("\n", "|").split("|"):
        clave, sep, valor = trozo.partition(":")
        if sep and clave:
            pares[clave] = valor
    return pares


def a_valor(texto: str) -> Valor:
    """`"1.5"` → 1.5; `"nan"` → nan; lo que no es número se queda como texto."""
    try:
        return float(texto)
    except ValueError:
        return texto


@dataclass(frozen=True)
class Ciclo:
    """Un ciclo del plugin, con los campos que se usan a menudo ya separados."""

    sesion: str
    seq: int
    simt: float
    llave: bool
    valores: dict[str, Valor] = field(default_factory=lambda: dict[str, Valor]())

    def numero(self, clave: str) -> float | None:
        """El valor como número, o `None` si falta, es texto o es `nan`."""
        valor = self.valores.get(clave)
        if isinstance(valor, float) and not math.isnan(valor):
            return valor
        return None

    def mandos(self) -> dict[str, float]:
        """Valores de los mandos del ciclo (`c_<nombre>`), sin el prefijo."""
        return {
            clave[2:]: valor
            for clave, valor in self.valores.items()
            if clave.startswith("c_") and isinstance(valor, float)
        }


class CicloInvalido(ValueError):
    """La línea no es un ciclo completo del contrato `lab-1`."""


def leer_ciclo(linea: str) -> Ciclo:
    """Convierte la línea de `NexusLab_ciclo.txt` en un `Ciclo`.

    Una línea a medias (el plugin escribía mientras se leía) no acaba en `simt:<número>`:
    se rechaza con `CicloInvalido`, como hizo V4 con `GetData.txt` (F6).
    """
    pares = leer_pares(linea.strip())
    if pares.get("lab") != "NexusLab":
        raise CicloInvalido("no es un ciclo de NexusLab")
    if pares.get("contrato") != CONTRATO:
        raise CicloInvalido(f"contrato {pares.get('contrato')!r}; se esperaba {CONTRATO!r}")
    if not linea.rstrip().rsplit("|", 1)[-1].startswith("simt:"):
        raise CicloInvalido("línea incompleta (no acaba en simt)")
    try:
        seq = int(float(pares["seq"]))
        simt = float(pares["simt"])
    except (KeyError, ValueError) as error:
        raise CicloInvalido(f"seq o simt ilegibles: {error}") from error
    valores = {clave: a_valor(texto) for clave, texto in pares.items()}
    return Ciclo(
        sesion=pares.get("sesion", ""),
        seq=seq,
        simt=simt,
        llave=pares.get("llave") == "1",
        valores=valores,
    )


@dataclass(frozen=True)
class Rango:
    """Mínimo y máximo de un mando según el juego (`GetControlMinimum/Maximum`)."""

    minimo: float | None
    maximo: float | None


def leer_saludo(linea: str) -> tuple[dict[str, str], dict[str, Rango]]:
    """Devuelve (cabecera, mandos existentes con su rango) de `NexusLab_saludo.txt`."""
    pares = leer_pares(linea.strip())
    cabecera: dict[str, str] = {}
    mandos: dict[str, Rango] = {}
    for clave, valor in pares.items():
        if clave.startswith("m_"):
            minimo, _, maximo = valor.partition("/")
            mandos[clave[2:]] = Rango(_numero_o_none(minimo), _numero_o_none(maximo))
        else:
            cabecera[clave] = valor
    return cabecera, mandos


def _numero_o_none(texto: str) -> float | None:
    valor = a_valor(texto)
    if isinstance(valor, float) and not math.isnan(valor):
        return valor
    return None


@dataclass(frozen=True)
class Config:
    """Lo que el plugin lee de `NexusLab_config.txt` (cada ~2 s de juego)."""

    cada: int = 5
    """Frames por ciclo (1–60)."""
    escritura: str = "directo"
    """`directo` (como V4) o `rename` (temporal + renombrar, R-02)."""
    carteles: int = 5
    senales: int = 4
    mandos: bool = True

    def __post_init__(self) -> None:
        if not 1 <= self.cada <= 60:
            raise ValueError("cada: de 1 a 60 frames")
        if self.escritura not in ("directo", "rename"):
            raise ValueError("escritura: directo o rename")
        if not (0 <= self.carteles <= 10 and 0 <= self.senales <= 10):
            raise ValueError("carteles y señales: de 0 a 10")


def linea_config(config: Config) -> str:
    return (
        f"cada:{config.cada}|escritura:{config.escritura}|carteles:{config.carteles}"
        f"|senales:{config.senales}|mandos:{1 if config.mandos else 0}"
    )


ENTERO_EXACTO_LUA = 2**24
"""El Lua del juego guarda los números en float de 32 bits (2026-12-12: una orden con seq
1031966337 volvió como 1031966336). Los enteros solo son exactos por debajo de 2**24."""


def linea_orden(seq: int, sesion: str, caduca: float, mandos: Mapping[str, float]) -> str:
    """La línea de `NexusLab_orden.txt`.

    `caduca` es el tiempo del juego (`simt`) a partir del cual el plugin ya no la aplica.
    """
    if not sesion:
        raise ValueError("hace falta la sesión del plugin (sale en cada ciclo)")
    if not mandos:
        raise ValueError("una orden necesita al menos un mando")
    if not 0 < seq < ENTERO_EXACTO_LUA:
        raise ValueError(f"seq fuera de rango (1..{ENTERO_EXACTO_LUA - 1}): {seq}")
    for nombre in mandos:
        if not nombre or any(c in nombre for c in "|:\n"):
            raise ValueError(f"nombre de mando no válido: {nombre!r}")
    partes = [f"seq:{seq}", f"sesion:{sesion}", f"caduca:{caduca:.3f}"]
    partes += [f"{nombre}:{valor:.4f}" for nombre, valor in mandos.items()]
    return "|".join(partes)
