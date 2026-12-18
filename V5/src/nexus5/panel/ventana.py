"""El panel en una ventana propia, sin navegador: `python -m nexus5.panel.ventana <dirección>`.

Es un programa aparte del agente: si la ventana falla o se cierra, V5 sigue frenando. Enseña la
misma página que sirve `servidor`, con el WebView2 de Windows (pywebview). Con dos pantallas sale
maximizada en la segunda; con una, encima de las demás ventanas. Si no se puede abrir, el panel sale
en el navegador.
"""

from __future__ import annotations

import subprocess
import sys
import webbrowser
from collections.abc import Callable, Sequence
from importlib import import_module
from typing import Any, Protocol

ANCHO, ALTO = 960, 640
"""Sin maximizar. La página se escala entera a lo que mida la ventana."""
FONDO = "#111110"
MOTOR = "edgechromium"
"""Sin WebView2, pywebview usaría Internet Explorer, que no entiende la página."""


class Pantalla(Protocol):
    x: int
    y: int


def segunda[P: Pantalla](pantallas: Sequence[P]) -> P | None:
    """La primera que no es la principal, que en Windows es la que empieza en (0, 0)."""
    return next((p for p in pantallas if (p.x, p.y) != (0, 0)), None)


def mostrar(direccion: str) -> None:
    """Abre la ventana y espera a que se cierre. Falla si no hay con qué pintarla."""
    # Aquí, porque el agente no lo necesita para conducir; `Any`, porque sus tipos están a medias.
    webview: Any = import_module("webview")

    motor = webview.initialize().renderer
    if motor != MOTOR:
        raise RuntimeError("falta WebView2")
    otra = segunda(webview.screens)
    webview.create_window(
        "Nexus V5",
        direccion,
        width=ANCHO,
        height=ALTO,
        screen=otra,
        maximized=otra is not None,
        on_top=otra is None,  # en la segunda taparía todo lo demás que se abra ahí
        background_color=FONDO,
    )
    webview.start()


def lanzar(direccion: str) -> subprocess.Popen[bytes]:
    """La abre en otro proceso. El Ctrl+C de la consola no le llega: la cierra quien la lanzó."""
    return subprocess.Popen(
        [sys.executable, "-m", "nexus5.panel.ventana", direccion],
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )


def main(
    argv: Sequence[str] | None = None,
    mostrar: Callable[[str], None] = mostrar,
    navegador: Callable[[str], object] = webbrowser.open,
) -> int:
    (direccion,) = sys.argv[1:] if argv is None else argv
    try:
        mostrar(direccion)
    except Exception as e:  # sea lo que sea, el panel se tiene que ver
        print(f"Sin ventana propia ({e}): el panel se abre en el navegador.", flush=True)
        navegador(direccion)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
