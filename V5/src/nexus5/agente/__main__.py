"""V5 en vivo, solo mirando: tú conduces y V5 apunta qué habría hecho.

    python -m nexus5.agente                          # reconoce el tren y el escenario
    python -m nexus5.agente --escenario <carpeta>    # si no acierta con el escenario

Hace falta el plugin de V5 puesto **antes** de cargar el escenario (`lab_instalar.ps1 -Modo v5`).
Se puede arrancar antes o después de entrar en cabina. Se para con Ctrl+C. Los logs quedan en
`datos/sesiones/`.
"""

from __future__ import annotations

import argparse
import contextlib
import time
from collections.abc import Callable
from pathlib import Path

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.contrato import VersionDistinta
from nexus5.adaptadores.juego.enlace import Enlace
from nexus5.agente.bucle import Agente, Entorno
from nexus5.agente.preparar import Locomotora, en_otro_hilo, por_carpeta, por_huella

ESPERA_S = 0.01
CALLADO_S = 15.0


def decir(texto: str) -> None:
    print(texto, flush=True)


def correr(
    agente: Agente,
    decir: Callable[[str], None] = decir,
    reloj: Callable[[], float] = time.monotonic,
    dormir: Callable[[float], None] = time.sleep,
) -> None:
    """Hasta Ctrl+C. Va al ritmo del plugin."""
    ultimo, callado = reloj(), False
    while True:
        if agente.vuelta():
            if callado:
                decir("          Llegan ciclos.")
            ultimo, callado = reloj(), False
            continue
        if not callado and reloj() - ultimo > CALLADO_S:
            callado = True
            decir(
                "          No llegan ciclos: el juego está en pausa, no estás en cabina, o el "
                "plugin de V5 no estaba puesto al cargar el escenario."
            )
        dormir(ESPERA_S)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("--tren", help="carpeta de trenes/; sin ella, lo reconoce")
    p.add_argument("--escenario", type=Path, help="carpeta del escenario; sin ella, lo reconoce")
    args = p.parse_args(argv)
    agente = Agente(
        Entorno(
            fuente=Enlace(rutas.plugins()),
            loco=Locomotora(),
            viaje=por_huella if args.escenario is None else por_carpeta(args.escenario),
            lanzar=en_otro_hilo,
            sesiones=rutas.datos() / "sesiones",
            decir=decir,
            tren=args.tren,
            con_huella=args.escenario is None,
        )
    )
    decir("V5 mirando: conduces tú y V5 no toca nada. Ctrl+C para acabar.")
    try:
        with contextlib.suppress(KeyboardInterrupt):
            correr(agente)
    except VersionDistinta as e:
        print(f"V5 no sigue: {e}")
        return 1
    finally:
        agente.cerrar()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
