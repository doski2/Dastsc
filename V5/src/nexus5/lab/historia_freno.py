"""Qué hizo el freno en cada posición de la palanca, sacado de una captura (R-07).

    python -m nexus5.lab.historia_freno datos/lab/<captura>.jsonl
    python -m nexus5.lab.historia_freno <captura> --palanca VirtualBrake

Lee los ciclos del plugin y las muestras de la DLL. Parte el viaje en tramos con la palanca quieta
y da de cada uno la tubería y el cilindro al empezar y al acabar, y la deceleración del final.
Las presiones van en la unidad del tren (psi o bar). La deceleración no descuenta la pendiente.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from nexus5.lab.contrato import CicloInvalido, leer_ciclo
from nexus5.lab.resumen import leer_captura

PALANCA = "TrainBrakeControl"
QUIETA = 0.015
"""Cambio de la palanca, frente al inicio del tramo, que ya cuenta como movimiento."""
TRAMO_MINIMO_S = 1.0
HUECO_S = 3.0
"""Un hueco mayor entre muestras (pausa, recarga) corta el tramo."""
VENTANA_DECEL_S = 2.0

_TUBERIA = ("AirBrakePipePressurePSI", "BrakePipePressurePSI", "BrakePipePressureBAR")
_CILINDRO = (
    "TrainBrakeCylinderPressurePSI",
    "BrakeCylinderPressurePSI",
    "TrainBrakeCylinderPressureBAR",
    "BrakeCylinderPressureBAR",
)
_VELOCIMETRO = {"SpeedometerMPH": 0.44704, "SpeedometerKPH": 1 / 3.6}


@dataclass(frozen=True)
class Muestra:
    t: float
    v: float
    """m/s."""
    palanca: float
    tuberia: float | None
    cilindro: float | None


@dataclass(frozen=True)
class Tramo:
    palanca: float
    inicio: Muestra
    fin: Muestra
    decel: float | None
    """m/s² en los últimos segundos del tramo; positiva si frena. `None` con el tren parado."""

    @property
    def segundos(self) -> float:
        return self.fin.t - self.inicio.t


def _primero(valores: Mapping[str, float], nombres: Iterable[str]) -> float | None:
    return next((valores[n] for n in nombres if n in valores), None)


def _muestra(
    t: float, v: float | None, mandos: Mapping[str, float], palanca: str
) -> Muestra | None:
    if v is None:
        v = next((mandos[n] * k for n, k in _VELOCIMETRO.items() if n in mandos), None)
    if v is None or palanca not in mandos:
        return None
    return Muestra(
        t, abs(v), mandos[palanca], _primero(mandos, _TUBERIA), _primero(mandos, _CILINDRO)
    )


def muestras(
    eventos: Iterable[tuple[str, dict[str, Any]]], palanca: str = PALANCA
) -> list[list[Muestra]]:
    """Series seguidas. Se corta al cambiar de fuente o de sesión: cada una lleva su reloj (el del
    juego en los ciclos, el del PC en la DLL)."""
    series: list[list[Muestra]] = []
    origen = ""
    for tipo, evento in eventos:
        if tipo == "ciclo":
            try:
                c = leer_ciclo(str(evento["linea"]))
            except CicloInvalido:
                continue
            nuevo, m = c.sesion, _muestra(c.simt, c.numero("v"), c.mandos(), palanca)
        elif tipo == "dll":
            valores = cast(dict[str, float], evento["valores"])
            nuevo, m = "dll", _muestra(float(evento["t"]), None, valores, palanca)
        else:
            continue
        if m is None:
            continue
        if not series or nuevo != origen or not 0 <= m.t - series[-1][-1].t <= HUECO_S:
            series.append([])
            origen = nuevo
        series[-1].append(m)
    return series


def _decel(serie: list[Muestra]) -> float | None:
    fin = serie[-1]
    # Solo con el tren en marcha: al pararse, la media saldría a medias.
    rodando = [m for m in serie if m.v > 0.5]
    if not rodando:
        return None
    ultima = rodando[-1]
    ventana = [m for m in rodando if ultima.t - m.t <= VENTANA_DECEL_S]
    dt = fin.t - ventana[0].t if ultima is fin else ultima.t - ventana[0].t
    if dt < VENTANA_DECEL_S / 2:
        return None
    return (ventana[0].v - ultima.v) / dt


def tramos(serie: list[Muestra]) -> list[Tramo]:
    """Los trozos de al menos `TRAMO_MINIMO_S` con la palanca quieta."""
    salida: list[Tramo] = []
    actual: list[Muestra] = []

    def cerrar() -> None:
        if actual and actual[-1].t - actual[0].t >= TRAMO_MINIMO_S:
            salida.append(Tramo(actual[-1].palanca, actual[0], actual[-1], _decel(actual)))

    for m in serie:
        if actual and abs(m.palanca - actual[0].palanca) > QUIETA:
            cerrar()
            actual = []
        actual.append(m)
    cerrar()
    return salida


def _num(x: float | None, formato: str) -> str:
    return "—" if x is None else format(x, formato)


def informe(series: list[list[Muestra]]) -> str:
    lineas = ["| t (s) | Dura | Palanca | Tubería | Cilindro | Velocidad (m/s) | Deceleración |"]
    lineas.append("|---|---|---|---|---|---|---|")
    for serie in series:
        for x in tramos(serie):
            a, b = x.inicio, x.fin
            lineas.append(
                f"| {a.t - serie[0].t:.1f} | {x.segundos:.1f} | {x.palanca:.2f} "
                f"| {_num(a.tuberia, '.1f')} → {_num(b.tuberia, '.1f')} "
                f"| {_num(a.cilindro, '.1f')} → {_num(b.cilindro, '.1f')} "
                f"| {a.v:.1f} → {b.v:.1f} | {_num(x.decel, '.2f')} |"
            )
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("captura", type=Path)
    parser.add_argument(
        "--palanca", default=PALANCA, help=f"mando del freno (por defecto {PALANCA})"
    )
    args = parser.parse_args(argv)
    with args.captura.open(encoding="utf-8") as f:
        series = muestras(leer_captura(f), args.palanca)
    if not series:
        raise SystemExit(f"La captura no tiene velocidad y {args.palanca}")
    print(informe(series))


if __name__ == "__main__":
    main()
