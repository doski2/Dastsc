"""El servidor del panel, en un hilo aparte: `/` da la página y `/estado`, la foto en JSON.

Solo contesta a GET y solo a este PC (`127.0.0.1`). No escribe nada. Adaptado de TSW6 V3
(`panel/servidor.py`).
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from nexus5.panel.estado import EstadoPanel

PAGINA = Path(__file__).with_name("panel.html")


class _Http(ThreadingHTTPServer):
    allow_reuse_address = False
    """En Windows, con `True` dos programas compartirían el puerto."""
    daemon_threads = True


class Servidor:
    def __init__(self, estado: EstadoPanel, puerto: int) -> None:
        """`OSError` si el puerto está ocupado. Con 0, el que toque."""
        pagina = PAGINA.read_bytes()

        class Manejador(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                ruta = self.path.split("?", 1)[0]
                if ruta == "/":
                    self._enviar(200, "text/html", pagina)
                elif ruta == "/estado":
                    cuerpo = json.dumps(estado.foto(), ensure_ascii=False, allow_nan=False)
                    self._enviar(200, "application/json", cuerpo.encode())
                else:
                    self._enviar(404, "text/plain", b"no existe")

            def _enviar(self, codigo: int, tipo: str, cuerpo: bytes) -> None:
                self.send_response(codigo)
                self.send_header("Content-Type", f"{tipo}; charset=utf-8")
                self.send_header("Content-Length", str(len(cuerpo)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(cuerpo)

            def log_message(self, format: str, *args: object) -> None:
                """La consola es del agente."""

        self._http = _Http(("127.0.0.1", puerto), Manejador)
        self.direccion = f"http://127.0.0.1:{self._http.server_address[1]}/"
        threading.Thread(target=self._http.serve_forever, name="panel", daemon=True).start()

    def parar(self) -> None:
        self._http.shutdown()
        self._http.server_close()
