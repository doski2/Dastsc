"""El proceso en vivo con una captura en vez del juego: los mismos logs, sin abrir TSC.

    python -m nexus5.lab.en_vivo class323 datos/lab/<captura>.jsonl [--escenario <carpeta>]
    python -m nexus5.lab.en_vivo class323 datos/sesiones/<sesión>     # repite una sesión de V5

La captura hace de plugin: hasta que no llega la configuración solo da los datos comunes, como el de
verdad (contrato § 4). Va tan deprisa como puede. Sirve con capturas de NexusLab y con las de la
prueba de humo, que ya son del plugin de V5.

Las capturas de NexusLab anteriores a la R-09 no dicen a qué hora empezó el escenario: hace falta
`--escenario`.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

from nexus5.adaptadores.ficheros.sesion import leer_tecnico
from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.contrato import Config, OrdenTexto, Saludo, TextoInvalido, leer_ciclo
from nexus5.adaptadores.juego.pares import leer_pares
from nexus5.agente.bucle import Agente, Entorno
from nexus5.agente.preparar import en_el_momento, por_carpeta, por_huella
from nexus5.lab.contrato import CicloInvalido
from nexus5.lab.contrato import leer_ciclo as leer_lab
from nexus5.lab.repeticion import a_lectura
from nexus5.nucleo.lectura import Lectura

BUILD = "captura"


def _lineas(captura: Path) -> Iterator[str]:
    if captura.is_dir():
        yield from (str(x["linea"]) for x in leer_tecnico(captura))
        return
    with captura.open(encoding="utf-8") as f:
        for texto in f:
            apunte = json.loads(texto)
            if apunte.get("tipo") == "ciclo":
                yield str(apunte["linea"])


def ciclos(captura: Path) -> Iterator[tuple[str, Lectura]]:
    for linea in _lineas(captura):
        try:
            if not linea.startswith("lab:"):
                yield linea, leer_ciclo(linea)
                continue
            c = leer_lab(linea)
        except (CicloInvalido, TextoInvalido):
            continue
        if c.llave:
            lectura = a_lectura(c)
            comunes = {**lectura.datos, "esc_t": c.numero("esc_t")}
            yield linea, replace(lectura, rv=leer_pares(linea).get("rv", ""), datos=comunes)


class Captura:
    """Una `Fuente` para el agente."""

    def __init__(self, fichero: Path) -> None:
        self.crudo = ""
        self._ciclos = ciclos(fichero)
        self._config: Config | None = None
        self._sesion = ""
        self.acabada = False

    def saludo(self) -> Saludo | None:
        gen = 0 if self._config is None else self._config.gen
        return Saludo(BUILD, self._sesion, "", gen)

    def configurar(self, config: Config) -> None:
        self._config = config

    def ordenar(self, orden: OrdenTexto) -> None:
        raise NotImplementedError("una captura no se puede conducir")

    def ciclo(self) -> Lectura | None:
        siguiente = next(self._ciclos, None)
        if siguiente is None:
            self.acabada = True
            return None
        self.crudo, lectura = siguiente
        if lectura.sesion != self._sesion:
            self._sesion, self._config = lectura.sesion, None
        if self._config is None:
            return replace(lectura, gen=0, mandos={}, carteles=(), senales=())
        mandos = {m: lectura.mandos.get(m) for m in self._config.leer}
        return replace(lectura, gen=self._config.gen, mandos=mandos)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("tren", help="carpeta de trenes/ (p. ej. class323)")
    p.add_argument("captura", type=Path, help="un .jsonl, o la carpeta de una sesión")
    p.add_argument("--escenario", type=Path, help="el que se jugaba, si la captura no lo dice")
    args = p.parse_args(argv)
    fuente = Captura(args.captura)
    agente = Agente(
        Entorno(
            fuente=fuente,
            loco=lambda: (),
            viaje=por_huella if args.escenario is None else por_carpeta(args.escenario),
            lanzar=en_el_momento,
            sesiones=rutas.datos() / "ensayos" / "sesiones",
            tren=args.tren,
            con_huella=args.escenario is None,
        )
    )
    while not fuente.acabada:
        agente.vuelta()
    agente.cerrar()


if __name__ == "__main__":
    main()
