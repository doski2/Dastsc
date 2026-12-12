"""Panel del laboratorio: lo que escribe el plugin, en el navegador y solo de lectura.

    python -m nexus5.lab.panel            # http://127.0.0.1:8766/

Lee `NexusLab_ciclo.txt` y `NexusLab_saludo.txt` en cada petición (no guarda nada: para grabar,
`nexus5.lab.captura` en otra consola). Sirve solo en 127.0.0.1 (A.4).
"""

from __future__ import annotations

import argparse
import contextlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from nexus5.adaptadores.juego import rutas
from nexus5.lab.contrato import CicloInvalido, leer_ciclo, leer_saludo

PAGINA = Path(__file__).with_name("panel.html")


def estado(carpeta: Path) -> dict[str, Any]:
    """Lo que la página pide cada 200 ms."""
    salida: dict[str, Any] = {"ciclo": None, "saludo": None, "error": None, "aviso": ""}
    try:
        c = leer_ciclo((carpeta / rutas.CICLO).read_text(encoding="utf-8", errors="replace"))
        salida["ciclo"] = {"sesion": c.sesion, "seq": c.seq, "simt": c.simt, **c.valores}
    except FileNotFoundError:
        salida["aviso"] = "Sin NexusLab_ciclo.txt: ¿plugin instalado y en cabina?"
    except (OSError, CicloInvalido) as e:
        salida["aviso"] = f"Ciclo ilegible: {e}"
    try:
        cabecera, mandos = leer_saludo(
            (carpeta / rutas.SALUDO).read_text(encoding="utf-8", errors="replace")
        )
        salida["saludo"] = {
            **cabecera,
            "mandos": {n: [r.minimo, r.maximo] for n, r in mandos.items()},
        }
    except OSError:
        pass
    with contextlib.suppress(OSError):
        salida["error"] = (carpeta / rutas.ERROR).read_text(encoding="utf-8", errors="replace")
    return salida


def servidor(carpeta: Path, puerto: int) -> ThreadingHTTPServer:
    class Manejador(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path.startswith("/estado"):
                cuerpo = json.dumps(estado(carpeta), ensure_ascii=False).encode("utf-8")
                tipo = "application/json; charset=utf-8"
            elif self.path in ("/", "/index.html"):
                cuerpo = PAGINA.read_bytes()
                tipo = "text/html; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", tipo)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, format: str, *args: Any) -> None:
            pass

    return ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--puerto", type=int, default=8766)
    args = parser.parse_args(argv)
    srv = servidor(rutas.plugins(), args.puerto)
    print(f"Panel del laboratorio en http://127.0.0.1:{args.puerto}/ (Ctrl+C para parar)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
