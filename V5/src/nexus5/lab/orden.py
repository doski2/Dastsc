"""Manda una orden de prueba al plugin NexusLab y mide cuánto tarda en volver el eco (R-02).

    python -m nexus5.lab.orden TrainBrakeControl=0.25
    python -m nexus5.lab.orden ThrottleAndBrake=-0.5 --caduca 3

Lee la sesión y el tiempo del juego del último ciclo, escribe `NexusLab_orden.txt` con
`seq` nuevo y caducidad (por defecto 3 s de juego) y espera a que el ciclo diga
`orden_seq:<seq>`. El fichero no se borra: una orden caducada no hace nada.

¡Ojo! Mueve de verdad los mandos del tren: usar parado o con la mano en la palanca.
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass
from pathlib import Path

from nexus5.adaptadores.juego import rutas
from nexus5.lab.contrato import Ciclo, CicloInvalido, leer_ciclo, linea_orden


@dataclass(frozen=True)
class Eco:
    seq: int
    espera_s: float
    """Tiempo del PC desde escribir la orden hasta ver el eco."""
    simt_orden: float | None
    """Tiempo del juego en que el plugin la aplicó."""
    rechazo: str
    mandos: dict[str, float]


def leer_ultimo_ciclo(carpeta: Path) -> Ciclo | None:
    try:
        return leer_ciclo((carpeta / rutas.CICLO).read_text(encoding="utf-8", errors="replace"))
    except (OSError, CicloInvalido):
        return None


def parsear_mandos(textos: list[str]) -> dict[str, float]:
    mandos: dict[str, float] = {}
    for texto in textos:
        nombre, sep, valor = texto.partition("=")
        if not sep:
            raise ValueError(f"se esperaba Mando=valor: {texto!r}")
        mandos[nombre.strip()] = float(valor)
    return mandos


def mandar(
    carpeta: Path,
    mandos: dict[str, float],
    caduca_s: float = 3.0,
    espera_max_s: float = 5.0,
) -> Eco:
    ciclo = leer_ultimo_ciclo(carpeta)
    if ciclo is None or not ciclo.llave:
        raise RuntimeError("No hay un ciclo válido en cabina: ¿juego abierto y plugin instalado?")
    # El Lua del juego usa float de 32 bits: el seq tiene que ser un entero pequeño (< 2**24).
    # El siguiente al último APLICADO en esta sesión, así siempre crece. Los rechazos no cuentan:
    # al cargar el escenario, la orden vieja del fichero se rechaza por sesión y su seq es ajeno.
    ultimo = ciclo.numero("orden_seq") or 0
    seq = max(int(ultimo), 0) + 1
    linea = linea_orden(seq, ciclo.sesion, ciclo.simt + caduca_s, mandos)
    (carpeta / rutas.ORDEN).write_text(linea, encoding="utf-8")
    inicio = time.monotonic()
    while time.monotonic() - inicio < espera_max_s:
        actual = leer_ultimo_ciclo(carpeta)
        if actual is not None:
            aplicada = actual.numero("orden_seq") == seq
            rechazada = actual.numero("orden_rech_seq") == seq
            if aplicada or rechazada:
                return Eco(
                    seq=seq,
                    espera_s=time.monotonic() - inicio,
                    simt_orden=actual.numero("orden_t") if aplicada else None,
                    rechazo="" if aplicada else str(actual.valores.get("orden_rechazo", "?")),
                    mandos={n: v for n, v in actual.mandos().items() if n in mandos},
                )
        time.sleep(0.005)
    return Eco(seq, espera_max_s, None, "sin eco", {})


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("mandos", nargs="+", help="Mando=valor (p. ej. TrainBrakeControl=0.25)")
    parser.add_argument("--caduca", type=float, default=3.0, help="segundos de juego")
    args = parser.parse_args(argv)
    eco = mandar(rutas.plugins(), parsear_mandos(args.mandos), caduca_s=args.caduca)
    if eco.rechazo:
        print(f"Orden {eco.seq}: NO aplicada ({eco.rechazo}) tras {eco.espera_s * 1000:.0f} ms")
    else:
        print(
            f"Orden {eco.seq}: eco en {eco.espera_s * 1000:.0f} ms (simt {eco.simt_orden}); "
            f"valores leídos: {eco.mandos}"
        )


if __name__ == "__main__":
    main()
