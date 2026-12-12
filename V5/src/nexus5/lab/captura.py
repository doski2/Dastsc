"""Graba los ciclos del plugin NexusLab en `V5/datos/lab/<fecha>.jsonl`.

    python -m nexus5.lab.captura                 # hasta Ctrl+C
    python -m nexus5.lab.captura --segundos 120 --cada 2 --escritura rename

Cada línea del JSONL es un evento:

- `{"tipo": "ciclo", "t": <reloj del PC>, "linea": "<línea tal cual>"}`
- `{"tipo": "saludo", ...}` cuando cambia `NexusLab_saludo.txt`
- `{"tipo": "ilegible", "t": ..., "linea": ..., "motivo": ...}` si la línea estaba a medias
- `{"tipo": "error_plugin", ...}` si aparece `NexusLab_error.txt`
- `{"tipo": "diag", ...}` con `NexusLab_diag.txt` entero cada vez que crece (vehículos sin llave)
- `{"tipo": "dll", "t": ..., "valores": {...}}` si el plugin se calla: los mandos leídos por la DLL
- `{"tipo": "config", ...}` con la configuración escrita al empezar

Se guarda la línea cruda para poder volver a leerla con otro contrato. Nada se borra.
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TextIO

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.dll import RailDriver
from nexus5.lab.contrato import CicloInvalido, Config, leer_ciclo, linea_config

SONDEO_S = 0.01
SILENCIO_S = 2.0
"""Sin ciclos durante este tiempo, se graban los mandos por la DLL (P42DC, 2026-12-12: el plugin
se calló a los 0,5 s y la prueba se perdió entera)."""
CADA_DLL_S = 0.1


@dataclass
class Fichero:
    """Un fichero del plugin que se vigila por fecha de modificación y contenido."""

    ruta: Path
    mtime: float = -1.0
    texto: str = ""

    def nuevo(self) -> str | None:
        """El contenido si cambió desde la última vez; `None` si no hay nada nuevo."""
        try:
            mtime = self.ruta.stat().st_mtime
        except FileNotFoundError:
            return None
        if mtime == self.mtime:
            return None
        try:
            texto = self.ruta.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None  # el plugin lo está renombrando: se reintenta en el siguiente sondeo
        self.mtime = mtime
        if texto == self.texto:
            return None
        self.texto = texto
        return texto


def escribir_config(config: Config, carpeta: Path | None = None) -> Path:
    ruta = (carpeta or rutas.plugins()) / rutas.CONFIG
    ruta.write_text(linea_config(config), encoding="utf-8")
    return ruta


def _evento(salida: TextIO, tipo: str, **datos: object) -> None:
    salida.write(json.dumps({"tipo": tipo, "t": round(time.time(), 4), **datos}) + "\n")


def capturar(
    carpeta: Path,
    salida: TextIO,
    segundos: float | None,
    consola: bool = True,
    cada_segundo: Callable[[], None] | None = None,
    leer_dll: Callable[[], dict[str, float]] | None = None,
) -> dict[str, int]:
    """Bucle de captura. Devuelve cuántos eventos de cada tipo se guardaron."""
    ciclo = Fichero(carpeta / rutas.CICLO)
    saludo = Fichero(carpeta / rutas.SALUDO)
    error = Fichero(carpeta / rutas.ERROR)
    diag = Fichero(carpeta / rutas.DIAG)
    cuentas = {"ciclo": 0, "ilegible": 0, "saludo": 0, "error_plugin": 0, "diag": 0, "dll": 0}
    inicio = time.monotonic()
    ultimo_aviso = inicio
    ciclos_desde_aviso = 0
    ultimo_texto = ""
    ultimo_ciclo = inicio
    ultima_dll = inicio
    valores_dll: dict[str, float] = {}
    while segundos is None or time.monotonic() - inicio < segundos:
        texto = ciclo.nuevo()
        if texto is not None:
            try:
                leer_ciclo(texto)
                _evento(salida, "ciclo", linea=texto)
                cuentas["ciclo"] += 1
                ciclos_desde_aviso += 1
                ultimo_texto = texto
                ultimo_ciclo = time.monotonic()
            except CicloInvalido as motivo:
                _evento(salida, "ilegible", linea=texto, motivo=str(motivo))
                cuentas["ilegible"] += 1
        for nombre, fichero in (("saludo", saludo), ("error_plugin", error), ("diag", diag)):
            nuevo = fichero.nuevo()
            if nuevo is not None:
                _evento(salida, nombre, linea=nuevo)
                cuentas[nombre] += 1
                if consola and nombre != "diag":
                    print(f"[{nombre}] {nuevo[:200]}")
        ahora = time.monotonic()
        callado = ahora - ultimo_ciclo >= SILENCIO_S
        if callado and leer_dll is not None and ahora - ultima_dll >= CADA_DLL_S:
            ultima_dll = ahora
            valores = leer_dll()
            if valores and valores != valores_dll:  # en pausa no cambia nada: no se graba
                _evento(salida, "dll", valores=valores)
                cuentas["dll"] += 1
                valores_dll = valores
        if ahora - ultimo_aviso >= 1.0:
            if cada_segundo is not None:
                cada_segundo()
            if consola:
                print(_linea_consola(ultimo_texto, ciclos_desde_aviso / (ahora - ultimo_aviso)))
                if callado:
                    print(
                        f"*** EL PLUGIN LLEVA {ahora - ultimo_ciclo:.0f} s CALLADO "
                        f"(normal en pausa) · muestras por la DLL: {cuentas['dll']} ***"
                    )
            salida.flush()
            ultimo_aviso = ahora
            ciclos_desde_aviso = 0
        time.sleep(SONDEO_S)
    salida.flush()
    return cuentas


def _linea_consola(texto: str, por_segundo: float) -> str:
    if not texto:
        return f"{por_segundo:4.1f} ciclos/s · sin ciclos (¿juego en cabina? ¿plugin instalado?)"
    c = leer_ciclo(texto)
    v = c.numero("v")
    partes = [
        f"{por_segundo:4.1f} ciclos/s",
        f"seq {c.seq}",
        f"simt {c.simt:8.2f}",
        f"llave {'sí' if c.llave else 'no'}",
    ]
    if v is not None:
        partes.append(f"v {v:5.2f} m/s")
    for clave in ("nx", "nz", "est_d", "l1_v", "l1_d", "s1_d", "orden_seq"):
        valor = c.numero(clave)
        if valor is not None:
            partes.append(f"{clave} {valor:g}")
    return " · ".join(partes)


def escribir_mandos(nombres: list[str], carpeta: Path) -> None:
    """La lista de mandos que lee el plugin en lugar de su lista fija (uno por línea)."""
    limpios = [n for n in nombres if n and not any(c in n for c in "|:\n\r")]
    (carpeta / rutas.MANDOS).write_text("\n".join(limpios) + "\n", encoding="utf-8")


def _refresco_de_mandos(conexion: RailDriver, carpeta: Path) -> Callable[[], None]:
    """Cada segundo: si cambia el tren del jugador, reescribe la lista de mandos de la DLL."""
    estado = {"loco": ""}

    def refrescar() -> None:
        try:
            loco = conexion.loco()
            if loco and loco != estado["loco"]:
                nombres = conexion.nombres()
                if nombres:
                    escribir_mandos(nombres, carpeta)
                    estado["loco"] = loco
                    print(f"Mandos de la DLL para {loco}: {len(nombres)}")
        except OSError as fallo:
            print(f"AVISO: no se pudo leer la DLL ({fallo})")

    return refrescar


def _lector_dll(conexion: RailDriver) -> Callable[[], dict[str, float]]:
    def leer() -> dict[str, float]:
        try:
            return conexion.valores(posicion=True)
        except OSError:
            return {}  # `_refresco_de_mandos` ya avisa del fallo

    return leer


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--segundos", type=float, default=None, help="por defecto, hasta Ctrl+C")
    parser.add_argument("--cada", type=int, default=5, help="frames por ciclo (1–60)")
    parser.add_argument("--escritura", choices=["directo", "rename"], default="directo")
    parser.add_argument("--carteles", type=int, default=5)
    parser.add_argument("--senales", type=int, default=4)
    parser.add_argument("--sin-mandos", action="store_true", help="no leer mandos cada ciclo")
    parser.add_argument("--nota", default="", help="qué se está probando (va al fichero)")
    parser.add_argument(
        "--sin-raildriver",
        action="store_true",
        help="no conectar RailDriver64.dll (sin conexión, el juego no llama al Update del plugin)",
    )
    args = parser.parse_args(argv)

    config = Config(
        cada=args.cada,
        escritura=args.escritura,
        carteles=args.carteles,
        senales=args.senales,
        mandos=not args.sin_mandos,
    )
    carpeta = rutas.plugins()
    if not carpeta.is_dir():
        raise SystemExit(f"No existe {carpeta} (¿NEXUS_RAILWORKS_DIR?)")
    escribir_config(config, carpeta)
    (carpeta / rutas.DIAG).unlink(missing_ok=True)  # el plugin solo añade líneas

    # TSC solo ejecuta el Update del plugin con un RailDriver «conectado» (como hace V4 en
    # backend/core/raildriver.py). El objeto se guarda hasta el final para no soltar la DLL.
    conexion = None
    if not args.sin_raildriver:
        try:
            conexion = RailDriver()
            print("RailDriver64.dll conectado (SetRailDriverConnected)")
        except (OSError, FileNotFoundError) as fallo:
            print(f"AVISO: no se pudo conectar RailDriver64.dll ({fallo}); el plugin no correrá")

    destino = rutas.datos() / "lab"
    destino.mkdir(parents=True, exist_ok=True)
    ruta = destino / f"{datetime.now():%Y%m%dT%H%M%S}.jsonl"
    refrescar = None
    leer_dll = None
    if conexion is not None:
        refrescar = _refresco_de_mandos(conexion, carpeta)
        refrescar()
        leer_dll = _lector_dll(conexion)
    print(f"Capturando en {ruta} (Ctrl+C para parar)")
    with ruta.open("w", encoding="utf-8") as salida:
        _evento(salida, "config", linea=linea_config(config), nota=args.nota)
        try:
            cuentas = capturar(
                carpeta, salida, args.segundos, cada_segundo=refrescar, leer_dll=leer_dll
            )
        except KeyboardInterrupt:
            cuentas = None
    print(f"Guardado {ruta}" + (f": {cuentas}" if cuentas else ""))
    del conexion
    print(f"Resumen: python -m nexus5.lab.resumen {ruta}")


if __name__ == "__main__":
    main()
