"""Los ficheros `NexusV5_*.txt` de `RailWorks\\plugins\\` (contrato § 3).

Lee lo que escribe el plugin y le deja la configuración y las órdenes. Python escribe en un temporal
y lo renombra; si el plugin lo tiene abierto, Windows no deja y se reintenta.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from nexus5.adaptadores.juego.contrato import (
    Config,
    OrdenTexto,
    Saludo,
    TextoInvalido,
    VersionDistinta,
    leer_ciclo,
    leer_saludo,
    texto_config,
    texto_orden,
)
from nexus5.nucleo.lectura import Lectura

SALUDO = "NexusV5_saludo.txt"
CICLO = "NexusV5_ciclo.txt"
ERROR = "NexusV5_error.txt"
CONFIG = "NexusV5_config.txt"
ORDEN = "NexusV5_orden.txt"

REINTENTOS = 25
ESPERA_REINTENTO_S = 0.002


class Enlace:
    def __init__(self, carpeta: Path) -> None:
        self.carpeta = carpeta
        self.crudo = self._leer(CICLO)
        """El texto del último ciclo leído, para el log técnico. El que ya estaba al empezar puede
        ser de otro día: no cuenta como nuevo."""
        self._ultimo: tuple[str, int] | None = None

    def _leer(self, nombre: str) -> str:
        try:
            return (self.carpeta / nombre).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def saludo(self) -> Saludo | None:
        """El último saludo entero; `None` si no hay. `VersionDistinta` si habla otro contrato."""
        try:
            return leer_saludo(self._leer(SALUDO))
        except VersionDistinta:
            raise
        except TextoInvalido:
            return None

    def ciclo(self) -> Lectura | None:
        """El ciclo nuevo, o `None` si es el mismo de antes, está a medias o no hay."""
        texto = self._leer(CICLO)
        if not texto or texto == self.crudo:
            return None
        try:
            lectura = leer_ciclo(texto)
        except VersionDistinta:
            raise
        except TextoInvalido:
            return None
        if (lectura.sesion, lectura.seq) == self._ultimo:
            return None
        self._ultimo = (lectura.sesion, lectura.seq)
        self.crudo = texto
        return lectura

    def error(self) -> str:
        """El último error del plugin, tal como lo escribió."""
        return self._leer(ERROR)

    def configurar(self, config: Config) -> None:
        self._escribir(CONFIG, texto_config(config))

    def ordenar(self, orden: OrdenTexto) -> None:
        self._escribir(ORDEN, texto_orden(orden))

    def _escribir(self, nombre: str, texto: str) -> None:
        destino = self.carpeta / nombre
        temporal = destino.with_suffix(".tmp")
        temporal.write_text(texto, encoding="utf-8", newline="\n")
        for intento in range(REINTENTOS):
            try:
                os.replace(temporal, destino)
                return
            except PermissionError:
                if intento == REINTENTOS - 1:
                    raise
                time.sleep(ESPERA_REINTENTO_S)


def primer_seq(lectura: Lectura) -> int:
    """El primer `seq` libre al arrancar en una sesión que ya puede llevar órdenes.

    Un rechazo por `sesion` no cuenta: habla de un fichero de otro día, con su propia cuenta."""
    eco = lectura.eco
    rechazada = eco.rechazada if eco.motivo != "sesion" else -1
    return max(eco.seq, rechazada, 0) + 1
