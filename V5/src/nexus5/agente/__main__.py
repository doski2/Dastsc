"""V5 en vivo: solo mirando, o llevando el freno.

    python -m nexus5.agente                          # mira: apunta qué habría hecho, y no toca nada
    python -m nexus5.agente --mandar                 # lleva el freno; la tracción es tuya
    python -m nexus5.agente --abrir                  # además, abre el panel en el navegador
    python -m nexus5.agente --escenario <carpeta>    # si no acierta con el escenario

Hace falta el plugin de V5 puesto **antes** de cargar el escenario (`lab_instalar.ps1 -Modo v5`).
Se puede arrancar antes o después de entrar en cabina, pero solo uno a la vez. Se para con Ctrl+C.
Los logs quedan en `datos/sesiones/`, y el panel, en http://127.0.0.1:8767/ (el puerto se cambia en
`config/usuario.toml`).

Con `--mandar`, **F11** le quita la palanca a V5 y otra F11 se la devuelve. El fichero `datos/PARAR`
y Ctrl+C también lo paran, sin vuelta. Ojo: si el juego se ejecuta como administrador y V5 no,
Windows no deja que V5 vea la tecla con el juego delante. Se pare como se pare, la palanca se queda
donde está. Si mueves tú el freno mientras frena V5, esa frenada es tuya.
"""

from __future__ import annotations

import argparse
import contextlib
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from pathlib import Path

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.contrato import VersionDistinta
from nexus5.adaptadores.juego.enlace import Enlace
from nexus5.agente.bucle import Agente, Entorno
from nexus5.agente.parar import FICHERO, TECLA, Parar, codigo_tecla
from nexus5.agente.preparar import Locomotora, en_otro_hilo, por_carpeta, por_huella
from nexus5.agente.unico import YaHayOtro, candado, unico
from nexus5.config.carga import preferencia
from nexus5.config.errores import ErrorDeConfig
from nexus5.panel.estado import EstadoPanel
from nexus5.panel.servidor import Servidor

ESPERA_S = 0.01
CALLADO_S = 15.0


def decir(texto: str) -> None:
    print(texto, flush=True)


def pitar() -> None:
    """Suena aunque los sonidos de Windows estén desactivados, y sin parar el programa."""
    if sys.platform == "win32":
        import winsound

        threading.Thread(target=winsound.Beep, args=(880, 300), daemon=True).start()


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


def abrir_panel(estado: EstadoPanel, abrir: bool) -> None:
    """Sin panel se conduce igual: si no puede, lo dice y sigue."""
    try:
        servidor = Servidor(estado, int(preferencia("panel.puerto")))
    except (OSError, ErrorDeConfig) as e:
        decir(f"Sin panel: {e}")
        return
    decir(f"Panel: {servidor.direccion}")
    if abrir:
        webbrowser.open(servidor.direccion)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("--tren", help="carpeta de trenes/; sin ella, lo reconoce")
    p.add_argument("--escenario", type=Path, help="carpeta del escenario; sin ella, lo reconoce")
    p.add_argument("--mandar", action="store_true", help="V5 mueve el freno")
    p.add_argument("--tecla", default=TECLA, help="con --mandar, la que le quita la palanca")
    p.add_argument("--abrir", action="store_true", help="abre el panel en el navegador")
    args = p.parse_args(argv)
    try:
        codigo_tecla(args.tecla)
    except ValueError as e:
        p.error(str(e))
    try:
        with unico(candado()):
            return _llevar(args)
    except YaHayOtro as e:
        print(f"V5 no arranca: {e}.")
        return 1


def _llevar(args: argparse.Namespace) -> int:
    estado = EstadoPanel()
    parar = Parar(rutas.datos() / FICHERO, args.tecla) if args.mandar else None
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
            manda=args.mandar,
            parar=parar or (lambda: None),
            pitar=pitar,
            panel=estado,
        )
    )
    abrir_panel(estado, args.abrir)
    if parar is None:
        decir("V5 mirando: conduces tú y V5 no toca nada. Ctrl+C para acabar.")
    else:
        tecla = f"{parar.tecla} (otra vez: vuelve a mandar), " if parar.pulsada else ""
        decir("V5 LLEVA EL FRENO. La tracción, las puertas y el AWS son tuyos.")
        decir(f"Para quitárselo: {tecla}mover tú el freno, el fichero {parar.fichero} o Ctrl+C.")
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
