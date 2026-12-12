"""Cómo frenaba V4: la línea base y los episodios con los que se compara V5 (0001, R-05).

    python -m nexus5.herramientas.linea_base class323             # escribe los dos ficheros
    python -m nexus5.herramientas.linea_base class323 --ver       # solo lo enseña
    python -m nexus5.herramientas.linea_base --sesion <registro>  # un registro de sesión de V4

Escribe `trenes/<id>/linea_base_v4.json` (el resumen) y `trenes/<id>/tests/episodios_v4.json` (cada
frenada entera: de qué velocidad a cuál, en cuántos metros y con qué deceleración). V4 no guardó
dónde paró, ni los carteles, ni quién frenaba: eso va en `no_medible` y no se inventa.
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

from nexus5.adaptadores.ficheros import v4
from nexus5.adaptadores.juego import rutas
from nexus5.config.esquemas import validar
from nexus5.config.tren import reconocer

HUECO_S = 5.0
"""Dos tramos con menos hueco son la misma frenada: V4 la corta a los 3 s de soltar."""
SALTO_MS = 1.0
"""Entre los dos tramos la velocidad casi no ha cambiado."""
PARADO_MS = 0.5
"""Por debajo V4 da la frenada por acabada."""
DECEL_MAX_MS2 = 1.0
EXCESO_MS = v4.MPH_A_MS
"""A.3: ningún cartel pasado a más de +1 mph."""

NO_MEDIBLE = {
    "distancia_al_punto_de_parada": "V4 no la guardó en las frenadas",
    "carteles_pasados": "no queda ningún registro de sesión con este tren",
    "mandos_repetidos": "no queda ningún registro de sesión con este tren",
    "quien_frenaba": "V4 apuntaba igual las frenadas suyas y las del jugador",
}

Json = dict[str, Any]


@dataclass(frozen=True, slots=True)
class Episodio:
    """Una frenada entera, con los tramos en que la partió V4."""

    tramos: tuple[v4.Frenada, ...]

    @property
    def v0_ms(self) -> float:
        return self.tramos[0].v0_ms

    @property
    def v1_ms(self) -> float:
        return self.tramos[-1].v1_ms

    @property
    def parada(self) -> bool:
        return self.v1_ms <= PARADO_MS

    @property
    def duracion_s(self) -> float:
        return self.tramos[-1].fin_s - self.tramos[0].inicio_s

    @property
    def sin_medir_m(self) -> float:
        """Lo recorrido entre tramos, que V4 no apuntó: velocidad por tiempo."""
        return sum((a.v1_ms + b.v0_ms) / 2 * _hueco(a, b) for a, b in pairwise(self.tramos))

    @property
    def distancia_m(self) -> float:
        return sum(t.distancia_m for t in self.tramos) + self.sin_medir_m

    @property
    def decel_ms2(self) -> float:
        return (self.v0_ms - self.v1_ms) / self.duracion_s

    @property
    def decel_max_ms2(self) -> float:
        """La del tramo que más frena; el máximo de V4 es ruido (R-05)."""
        return max(t.decel_ms2 for t in self.tramos)


def _hueco(a: v4.Frenada, b: v4.Frenada) -> float:
    return max(0.0, b.inicio_s - a.fin_s)


def encadenar(frenadas: Sequence[v4.Frenada]) -> list[Episodio]:
    """Junta los tramos seguidos de una misma frenada. Espera las frenadas por orden de tiempo."""
    grupos: list[list[v4.Frenada]] = []
    for f in frenadas:
        previa = grupos[-1][-1] if grupos else None
        if (
            previa is not None
            and previa.loco == f.loco
            and previa.v1_ms > PARADO_MS
            and f.inicio_s - previa.fin_s <= HUECO_S
            and abs(f.v0_ms - previa.v1_ms) <= SALTO_MS
        ):
            grupos[-1].append(f)
        else:
            grupos.append([f])
    return [Episodio(tuple(g)) for g in grupos]


def percentil(valores: Sequence[float], p: float) -> float:
    """El valor que deja por debajo la fracción `p`, sin interpolar."""
    orden = sorted(valores)
    return orden[min(len(orden) - 1, int(p * len(orden)))]


def _resumen(episodios: Sequence[Episodio]) -> Json:
    if not episodios:
        return {"n": 0}
    decel = [e.decel_ms2 for e in episodios]
    maximas = [e.decel_max_ms2 for e in episodios]
    return {
        "n": len(episodios),
        "decel_mediana_ms2": round(statistics.median(decel), 3),
        "decel_p95_ms2": round(percentil(decel, 0.95), 3),
        "decel_tramo_max_ms2": round(max(maximas), 3),
        "con_tramo_sobre_1_ms2": sum(m > DECEL_MAX_MS2 for m in maximas),
        "con_emergencia": sum(any(t.muesca == "EMG" for t in e.tramos) for e in episodios),
    }


def _fecha(t_s: float) -> str:
    return datetime.fromtimestamp(t_s, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def linea_base(id_tren: str, frenadas: Sequence[v4.Frenada]) -> tuple[Json, Json]:
    """El resumen y los episodios de un tren, listos para escribir."""
    buenas = [f for f in frenadas if f.cuadra]
    episodios = encadenar(buenas)
    resumen: Json = {
        "esquema": "nexus5-lineabase/1",
        "_doc": "Generado con nexus5.herramientas.linea_base. No editar.",
        "tren": id_tren,
        "fuente": "brake_events.json de V4 (R-05)",
        "desde": _fecha(buenas[0].inicio_s),
        "hasta": _fecha(buenas[-1].fin_s),
        "tramos": len(frenadas),
        "tramos_que_no_cuadran": len(frenadas) - len(buenas),
        "paradas": _resumen([e for e in episodios if e.parada]),
        "reducciones": _resumen([e for e in episodios if not e.parada]),
        "no_medible": NO_MEDIBLE,
    }
    lista: Json = {
        "esquema": "nexus5-episodios/1",
        "_doc": "Generado con nexus5.herramientas.linea_base. No editar.",
        "tren": id_tren,
        "episodios": [
            {
                "id": _fecha(e.tramos[0].inicio_s),
                "clase": "parada" if e.parada else "reduccion",
                "v0_ms": e.v0_ms,
                "v1_ms": e.v1_ms,
                "distancia_m": round(e.distancia_m, 1),
                "sin_medir_m": round(e.sin_medir_m, 1),
                "duracion_s": round(e.duracion_s, 1),
                "decel_ms2": round(e.decel_ms2, 3),
                "decel_tramo_max_ms2": round(e.decel_max_ms2, 3),
                "muescas": [t.muesca for t in e.tramos],
                "pendiente_abs_pct": round(max(t.pendiente_permil for t in e.tramos) / 10, 3),
                "masa_t": e.tramos[0].masa_t,
                "longitud_m": e.tramos[0].longitud_m,
            }
            for e in episodios
        ],
    }
    return validar(resumen, "línea base", "lineabase"), validar(lista, "episodios", "episodios")


# ---------------------------------------------------------------- sesiones


@dataclass(frozen=True, slots=True)
class ResumenSesion:
    duracion_s: float
    ordenes: int
    cambios: int
    """Órdenes con un valor distinto al anterior de ese mando."""
    cambios_seguidos: int
    """Los que llegan a menos de 2 s del cambio anterior: la palanca va y viene."""
    excesos_s: float
    """Tiempo a más de +1 mph sobre el límite."""
    exceso_max_ms: float
    motivos: dict[str, int]


def resumir_sesion(s: v4.Sesion) -> ResumenSesion:
    puesto: dict[str, float] = {}
    cambios: list[float] = []
    for o in s.ordenes:
        if puesto.get(o.mando) != o.valor:
            cambios.append(o.t_s)
            puesto[o.mando] = o.valor
    excesos_s = exceso_max = 0.0
    for a, b in pairwise(s.muestras):
        if a.limite_ms is None:
            continue
        exceso = a.velocidad_ms - a.limite_ms
        exceso_max = max(exceso_max, exceso)
        if exceso > EXCESO_MS:
            excesos_s += b.t_s - a.t_s
    return ResumenSesion(
        duracion_s=s.muestras[-1].t_s - s.muestras[0].t_s if s.muestras else 0.0,
        ordenes=len(s.ordenes),
        cambios=len(cambios),
        cambios_seguidos=sum(b - a < 2.0 for a, b in pairwise(cambios)),
        excesos_s=excesos_s,
        exceso_max_ms=exceso_max,
        motivos=dict(Counter(o.motivo for o in s.ordenes).most_common()),
    )


def _ensenar_sesion(fichero: Path) -> None:
    s = v4.leer_sesion(fichero)
    r = resumir_sesion(s)
    print(f"{s.nombre}: {' / '.join(s.loco or ('tren desconocido',))} · perfil {s.perfil}")
    print(f"  {r.duracion_s / 60:.1f} min · {len(s.muestras)} muestras · {s.descartadas} fuera")
    print(f"  {r.ordenes} órdenes para {r.cambios} cambios ({r.cambios_seguidos} en menos de 2 s)")
    exceso = r.exceso_max_ms / v4.MPH_A_MS
    print(f"  exceso máximo {exceso:.1f} mph · {r.excesos_s:.0f} s a más de +1 mph")
    for motivo, n in r.motivos.items():
        print(f"  {n:5}  {motivo}")


def _escribir(fichero: Path, datos: Json) -> None:
    fichero.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(datos, ensure_ascii=False, indent=1) + "\n"
    fichero.write_text(texto, encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("tren", nargs="?", help="carpeta de trenes/ (p. ej. class323)")
    p.add_argument("--ver", action="store_true", help="enseñar el resumen sin escribir")
    p.add_argument("--frenadas", type=Path, default=v4.FRENADAS)
    p.add_argument("--sesion", type=Path, help="resumir un registro de sesión de V4")
    args = p.parse_args(argv)
    if args.sesion:
        _ensenar_sesion(args.sesion)
        return
    if not args.tren:
        p.error("da un tren o --sesion")
    todas = v4.frenadas(v4.leer_eventos(args.frenadas))
    de_quien = {loco: reconocer(loco) for loco in {f.loco for f in todas}}
    suyas = [f for f in todas if de_quien[f.loco] == args.tren]
    if not any(f.cuadra for f in suyas):
        p.error(f"V4 no guardó ninguna frenada de «{args.tren}»")
    resumen, episodios = linea_base(args.tren, suyas)
    print(json.dumps(resumen, ensure_ascii=False, indent=1))
    if not args.ver:
        carpeta = rutas.V5 / "trenes" / args.tren
        _escribir(carpeta / "linea_base_v4.json", resumen)
        _escribir(carpeta / "tests" / "episodios_v4.json", episodios)
        print(f"Escrito en {carpeta}: {len(episodios['episodios'])} episodios")


if __name__ == "__main__":
    main()
