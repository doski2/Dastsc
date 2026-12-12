"""Catálogo de la cabina con `RailDriver64.dll` (R-03, C.4: la DLL solo identifica y cataloga).

    python -m nexus5.lab.dll                    # imprime y guarda en V5/datos/catalogos/
    python -m nexus5.lab.dll --posicion         # además lat/lon y demás índices virtuales

Con el juego en cabina: nombre de la loco (`GetLocoName`), lista de mandos con índice, valor,
mínimo y máximo (`GetControllerList`, `GetControllerValue(i, 0/1/2)`) y, con `--posicion`, los
índices virtuales 400–408 (latitud, longitud, combustible, gradiente, rumbo, hora…; R-01).

Las llamadas son síncronas (ctypes): en V5 irán en un hilo aparte (V4 F15).
Sabido de V4 (`backend/core/raildriver.py`): `GetLocoName` separa con `.:.` y
`GetControllerList` con `::`.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from nexus5.lab import rutas

VALOR, MINIMO, MAXIMO = 0, 1, 2
VIRTUALES = {
    400: "latitud",
    401: "longitud",
    402: "combustible",
    403: "gradiente",
    404: "rumbo",
    405: "altura",
    406: "hora_h",
    407: "hora_m",
    408: "hora_s",
}
"""Índices virtuales de la DLL. Los nombres de 405–408 son la suposición de V4: comprobar."""


@dataclass(frozen=True)
class Mando:
    indice: int
    nombre: str
    valor: float
    minimo: float
    maximo: float


@dataclass
class Catalogo:
    loco: list[str]
    mandos: list[Mando] = field(default_factory=lambda: list[Mando]())
    virtuales: dict[str, float] = field(default_factory=lambda: dict[str, float]())
    hora_pc: str = ""


def dividir_loco(texto: str) -> list[str]:
    return [p.strip() for p in texto.split(".:.") if p.strip()]


def dividir_mandos(texto: str) -> list[str]:
    return texto.split("::") if texto else []


class RailDriver:
    def __init__(self, ruta: Path | None = None) -> None:
        self.ruta = ruta or rutas.plugins() / "RailDriver64.dll"
        if not self.ruta.is_file():
            raise FileNotFoundError(self.ruta)
        dll = ctypes.CDLL(str(self.ruta))
        dll.SetRailDriverConnected.argtypes = [ctypes.c_bool]
        dll.SetRailDriverConnected.restype = None
        dll.GetLocoName.argtypes = []
        dll.GetLocoName.restype = ctypes.c_char_p
        dll.GetControllerList.argtypes = []
        dll.GetControllerList.restype = ctypes.c_char_p
        dll.GetControllerValue.argtypes = [ctypes.c_int, ctypes.c_int]
        dll.GetControllerValue.restype = ctypes.c_float
        dll.SetRailDriverConnected(True)
        self._dll = dll

    @staticmethod
    def _texto(crudo: bytes | None) -> str:
        return crudo.decode("utf-8", errors="replace") if crudo else ""

    def loco(self) -> str:
        return self._texto(self._dll.GetLocoName())

    def nombres(self) -> list[str]:
        """Nombres de los mandos del tren del jugador, sin repetidos y en orden."""
        vistos: list[str] = []
        for nombre in dividir_mandos(self._texto(self._dll.GetControllerList())):
            if nombre and nombre not in vistos:
                vistos.append(nombre)
        return vistos

    def valores(self, posicion: bool = False) -> dict[str, float]:
        """Solo el valor de cada mando: lectura rápida, para repetirla varias veces por segundo."""
        dll = self._dll
        valores: dict[str, float] = {}
        for i, nombre in enumerate(dividir_mandos(self._texto(dll.GetControllerList()))):
            if nombre and nombre not in valores:
                valores[nombre] = round(float(dll.GetControllerValue(i, VALOR)), 5)
        if posicion and valores:
            for i, nombre in VIRTUALES.items():
                valores[f"v_{nombre}"] = round(float(dll.GetControllerValue(i, VALOR)), 6)
        return valores

    def catalogo(self, posicion: bool = False) -> Catalogo:
        dll = self._dll
        cat = Catalogo(loco=dividir_loco(self._texto(dll.GetLocoName())))
        for i, nombre in enumerate(dividir_mandos(self._texto(dll.GetControllerList()))):
            if not nombre:
                continue
            cat.mandos.append(
                Mando(
                    i,
                    nombre,
                    float(dll.GetControllerValue(i, VALOR)),
                    float(dll.GetControllerValue(i, MINIMO)),
                    float(dll.GetControllerValue(i, MAXIMO)),
                )
            )
        if posicion:
            cat.virtuales = {
                nombre: float(dll.GetControllerValue(i, VALOR)) for i, nombre in VIRTUALES.items()
            }
        cat.hora_pc = datetime.now().isoformat(timespec="seconds")
        return cat


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--posicion", action="store_true", help="índices virtuales 400–408")
    parser.add_argument(
        "--repetir", type=float, default=0, help="segundos entre lecturas (0 = una)"
    )
    args = parser.parse_args(argv)
    rd = RailDriver()
    destino = rutas.datos() / "catalogos"
    destino.mkdir(parents=True, exist_ok=True)
    while True:
        cat = rd.catalogo(posicion=args.posicion)
        if not cat.mandos:
            print("Sin mandos: ¿el juego está en cabina?")
        nombre = "_".join(cat.loco[-1:]).replace(" ", "_").replace("/", "-") or "sin_loco"
        ruta = destino / f"{datetime.now():%Y%m%dT%H%M%S}_{nombre}.json"
        ruta.write_text(json.dumps(asdict(cat), ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Loco: {' / '.join(cat.loco)} · {len(cat.mandos)} mandos · {ruta.name}")
        for m in cat.mandos:
            print(f"  {m.indice:3d} {m.nombre:40s} {m.valor:9.3f}  [{m.minimo:g} … {m.maximo:g}]")
        for k, v in cat.virtuales.items():
            print(f"  {k:12s} {v:.6f}")
        if args.repetir <= 0:
            break
        time.sleep(args.repetir)


if __name__ == "__main__":
    main()
