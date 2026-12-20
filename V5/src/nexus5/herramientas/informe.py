"""Informe de una sesión: cómo paraste tú y cómo habría parado V5 (Fase 4, paso 2).

    python -m nexus5.herramientas.informe                          # la última sesión
    python -m nexus5.herramientas.informe datos/sesiones/<sesión>  # esa

Se guarda en `informe.md`, en la carpeta de la sesión. Tiene dos partes:

- **Lo que pasó:** se repite la sesión por el núcleo, sin mandar, y se miden las paradas, los
  carteles que bajan el límite y los ratos por encima de él.
- **Lo que habría hecho V5:** desde el momento en que habría tomado la palanca, el tren es el del
  simulador y lo conduce el núcleo. La vía, las cuestas, los límites y las señales son los que se
  grabaron en cada metro.

Lo segundo es un cálculo. Para saber cuánto fiarse, cada parada se repite también con la palanca que
llevaste tú: lo que se separe de donde paraste es el error del tren simulado. Las señales se ven
como estaban cuando pasaste tú, y no antes. La configuración es la de ahora, no la de aquel día.

También dice cuánto frenó de verdad cada posición de la palanca, frente a `fisica.json`, y, si el
freno lo llevaba V5, cómo lo usó.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from nexus5.adaptadores.ficheros.sesion import SESION, leer_tecnico
from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.contrato import TextoInvalido, leer_ciclo
from nexus5.adaptadores.juego.reconocer import Huella
from nexus5.agente.preparar import por_carpeta
from nexus5.config.carga import cargar
from nexus5.herramientas.repaso import (
    HUECO_S,
    TOLERANCIA,
    VENTANA_S,
    Frenada,
    ParadaReal,
    ViaGrabada,
    Viajado,
    con_tu_palanca,
    con_v5,
    repasar,
)
from nexus5.montaje import montar, situador_via
from nexus5.nucleo.arbitro import FINAL_DESDE_M
from nexus5.nucleo.envio import EstadoEnvio
from nexus5.nucleo.lectura import Lectura
from nexus5.nucleo.paso import Piezas
from nexus5.nucleo.tipos import Modo
from nexus5.simulador.tren import Fisica

MPH = 0.44704
INFORME = "informe.md"
CARTEL_M = 40.0
"""Un objetivo de cartel y un límite que baja a menos de esto son el mismo."""
REPOSO_S = 4.0
"""Con la palanca quieta, lo que se espera antes de medir cuánto frena."""
TRAMO_MIN_S = 2.0
V_MEDIR_MS = 2.0
FINAL_M = FINAL_DESDE_M
"""Los últimos metros antes del andén: ahí V5 suelta una vez, si acaso, y frena hasta parar. Un
freno que puso ahí no debería soltarlo (sesión 40: en el juego soltó entre 73 y 99 m)."""
DE_MAS_M = 60.0
PRECISION_M = 2.0
"""Lo que puede separarse una parada de su punto (0003, A.3)."""


# ---------------------------------------------------------------- el informe


@dataclass(frozen=True, slots=True)
class Llegada:
    parada: ParadaReal
    tuya: Frenada | None
    """Desde la última vez que se dio tracción y se puso el freno."""
    v5: Frenada | None
    """`None` si V5 no habría hecho nada."""
    motivo: str
    error_simulador_m: float | None
    """Cuánto más allá que el de verdad para el simulado, con la misma palanca."""


@dataclass(frozen=True, slots=True)
class Paso:
    """Un cartel que baja el límite."""

    x_m: float
    limite_ms: float
    v_ms: float
    v5_ms: float | None


@dataclass(frozen=True, slots=True)
class Analisis:
    llegadas: tuple[Llegada, ...]
    pasos: tuple[Paso, ...]
    pasadas: tuple[str, ...]
    exceso_s: float
    """Rato a más de 1 mph por encima del límite."""
    exceso_max_ms: float
    metros: float
    segundos: float
    posiciones: tuple[Medida, ...] = ()


@dataclass(frozen=True, slots=True)
class Medida:
    """Lo que frenó una posición de la palanca, sin contar el rodar ni la cuesta."""

    palanca: float
    segundos: float
    real_ms2: float
    fisica_ms2: float
    """Lo que dice `fisica.json` a esas mismas velocidades."""


def medir_freno(r: Viajado, fisica: Fisica) -> tuple[Medida, ...]:
    """De los ratos con la palanca quieta y el tren andando, de menos a más freno."""
    sumas: defaultdict[float, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])

    def tramo(desde: int, hasta: int) -> None:
        palanca = r.puntos[desde].palanca
        if palanca is None or (palanca - fisica.suelto) * fisica.sentido <= TOLERANCIA:
            return
        empieza = r.puntos[desde].t_s + REPOSO_S
        ks = [k for k in range(desde, hasta) if r.puntos[k].t_s >= empieza]
        ks = [k for k in ks if r.puntos[k].v_ms >= V_MEDIR_MS]
        if not ks or (dura := r.puntos[ks[-1]].t_s - r.puntos[ks[0]].t_s) < TRAMO_MIN_S:
            return
        vs = [r.puntos[k].v_ms for k in ks]
        libre = sum(
            fisica.resistencia(v, r.por_coche[k]) for v, k in zip(vs, ks, strict=True)
        ) / len(ks)
        suma = sumas[round(palanca, 2)]
        suma[0] += dura
        suma[1] += vs[0] - vs[-1] - libre * dura
        suma[2] += sum(fisica.freno(palanca, v) for v in vs) / len(vs) * dura

    desde = 0
    for k, p in enumerate(r.puntos):
        a, b = r.puntos[desde], r.puntos[max(k - 1, 0)]
        quieta = (
            k not in r.frena_el_tren
            and p.palanca is not None
            and a.palanca is not None
            and abs(p.palanca - a.palanca) <= TOLERANCIA
            and 0 <= p.t_s - b.t_s <= VENTANA_S
        )
        if not quieta:
            tramo(desde, k)
            desde = k
    tramo(desde, len(r.puntos))
    medidas = [Medida(x, s, v / s, f / s) for x, (s, v, f) in sumas.items()]
    return tuple(sorted(medidas, key=lambda m: (m.palanca - fisica.suelto) * fisica.sentido))


@dataclass(frozen=True, slots=True)
class Uso:
    """Cómo llevó V5 el freno, según lo que apuntó el agente."""

    ordenes: int
    cesiones: tuple[str, ...]
    """Qué venía cuando el jugador le tomó la palanca."""
    frena_el_tren: int
    sueltas: tuple[str, ...]
    """Andenes en los que soltó en los últimos metros un freno que había puesto ahí."""
    perdidas: int
    """Veces que la palanca no le respondió."""


def usar_freno(apuntes: Iterable[Mapping[str, Any]], suelto: float) -> Uso:
    """De los apuntes del técnico, solo los ciclos en los que V5 tenía permiso para mandar."""
    ordenes = tren = perdidas = 0
    cesiones, sueltas = list[str](), list[str]()
    frenaba_cerca: set[str] = set()
    antes: tuple[bool, bool, bool] = (False, False, False)
    for x in apuntes:
        v5: Mapping[str, Any] | None = x.get("v5")
        if v5 is None or not x.get("manda"):
            continue
        motivo = str(v5.get("motivo", ""))
        cede = v5.get("modo") == Modo.CEDER.value
        ahora = (
            cede and motivo.startswith("lleva la palanca"),
            cede and motivo.startswith("frena ") and (v5.get("v_mph") or 0) > 1,
            x.get("envio") == EstadoEnvio.PERDIDA.value,
        )
        empieza = [b and not a for a, b in zip(antes, ahora, strict=True)]
        parada, falta = v5.get("parada"), v5.get("a_fin_anden_m")
        if empieza[0]:
            donde = "" if parada is None or falta is None else f", a {falta:.0f} m de {parada}"
            cesiones.append(f"a {v5.get('v_mph') or 0:.0f} mph{donde}")
        tren, perdidas, antes = tren + empieza[1], perdidas + empieza[2], ahora
        if (orden := x.get("orden")) is None:
            continue
        ordenes += 1
        valor = orden[-1][1]
        cerca = parada is not None and falta is not None and 0 <= falta <= FINAL_M
        if not cerca:
            continue
        if abs(valor - suelto) > TOLERANCIA:
            frenaba_cerca.add(str(parada))
        elif str(parada) in frenaba_cerca and (v5.get("v_mph") or 0) > 0:
            sueltas.append(str(parada))
    return Uso(ordenes, tuple(cesiones), tren, tuple(sueltas), perdidas)


def _escribir_uso(u: Uso) -> list[str]:
    def veces(n: int) -> str:
        return "1 vez" if n == 1 else f"{n} veces"

    lineas = ["", "## Cómo llevó V5 el freno", "", f"- Movió la palanca {veces(u.ordenes)}."]
    if u.cesiones:
        lineas.append(f"- Se la tomaste {veces(len(u.cesiones))}: {' · '.join(u.cesiones)}.")
    if u.frena_el_tren:
        lineas.append(f"- El propio tren frenó {veces(u.frena_el_tren)} (AWS u hombre muerto).")
    if u.perdidas:
        lineas.append(f"- **La palanca no le respondió {veces(u.perdidas)}.**")
    if u.sueltas:
        donde = ", ".join(dict.fromkeys(u.sueltas))
        lineas.append(
            f"- **Soltó y volvió a frenar a menos de {FINAL_M:.0f} m del andén:** {donde}."
        )
    else:
        lineas.append(
            f"- No soltó y volvió a frenar en los últimos {FINAL_M:.0f} m de ninguna parada."
        )
    return lineas


def _escribir_posiciones(posiciones: Sequence[Medida]) -> list[str]:
    if not posiciones:
        return []
    return [
        "",
        "## Cuánto frena cada posición",
        "",
        "Con la palanca quieta y descontando el rodar y la cuesta.",
        "",
        "| Palanca | Medido | `fisica.json` | Segundos |",
        "|---|---|---|---|",
        *(
            f"| {_n(m.palanca, 2)} | {_n(m.real_ms2, 2)} m/s² | {_n(m.fisica_ms2, 2)} m/s² "
            f"| {_n(m.segundos, 0)} |"
            for m in posiciones
        ),
    ]


def _tu_frenada(
    r: Viajado, hasta: int, principio: int, fisica: Fisica, aparte: tuple[str, float] | None
) -> int | None:
    """Dónde empieza el freno con el que se paró: después de la última tracción. `aparte`: la
    palanca de tracción y dónde no tira, si no es la del freno."""
    desde: int | None = None
    for i in range(hasta, principio, -1):
        palanca = r.puntos[i].palanca
        if palanca is None:
            break
        pide = (palanca - fisica.suelto) * fisica.sentido
        if pide < -TOLERANCIA:
            break
        if aparte is not None:
            tira = r.lecturas[i].mandos.get(aparte[0])
            if tira is not None and abs(tira - aparte[1]) > TOLERANCIA:
                break
        if pide > TOLERANCIA:
            desde = i
    return desde


def analizar(lecturas: Iterable[Lectura], piezas: Piezas, fisica: Fisica) -> Analisis:
    r = repasar(lecturas, piezas)
    via = ViaGrabada(r)
    llegadas: list[Llegada] = []
    principio = 0
    for parada in r.paradas:
        tuya = v5 = None
        error: float | None = None
        motivo = ""
        desde = _tu_frenada(r, parada.i, principio, fisica, piezas.perfil_envio.traccion)
        if desde is not None:
            tuya = Frenada(tuple(r.puntos[desde : parada.i + 1]))
            repetida = con_tu_palanca(r, via, fisica, desde, parada.i)
            if repetida is not None and repetida.parado:
                error = repetida.final.x_m - r.puntos[parada.i].x_m
        for n in r.intervenciones:
            if principio <= n.i <= parada.i and parada.nombre in n.andenes:
                v5 = con_v5(r, via, piezas, fisica, n, parada.fin_m + DE_MAS_M)
                motivo = n.motivo
                break
        llegadas.append(Llegada(parada, tuya, v5, motivo, error))
        principio = parada.i

    pasos: list[Paso] = []
    for b in r.bajadas:
        p = r.puntos[b.i]
        suya = next(
            (
                n
                for n in r.intervenciones
                if n.i < b.i
                and any(
                    abs(x - p.x_m) < CARTEL_M and abs(v - b.limite_ms) < TOLERANCIA
                    for x, v in n.carteles
                )
            ),
            None,
        )
        v5_ms = None
        if suya is not None:
            v5_ms = con_v5(r, via, piezas, fisica, suya, p.x_m + 1.0).v_en(p.x_m)
        pasos.append(Paso(p.x_m, b.limite_ms, p.v_ms, v5_ms))

    exceso_s = exceso = 0.0
    for a, b in pairwise(r.puntos):
        if b.limite_ms is not None:
            exceso = max(exceso, b.v_ms - b.limite_ms)
            if b.v_ms - b.limite_ms > MPH and 0 <= b.t_s - a.t_s <= HUECO_S:
                exceso_s += b.t_s - a.t_s
    metros = r.puntos[-1].x_m if r.puntos else 0.0
    segundos = r.puntos[-1].t_s - r.puntos[0].t_s if r.puntos else 0.0
    return Analisis(
        tuple(llegadas),
        tuple(pasos),
        tuple(r.pasadas),
        exceso_s,
        exceso,
        metros,
        segundos,
        medir_freno(r, fisica),
    )


def _n(x: float, cifras: int = 1) -> str:
    """Con coma, como se escribe en español."""
    return f"{x:.{cifras}f}".replace(".", ",")


def _error(f: Frenada, p: ParadaReal) -> float | None:
    """Metros que se quedó corto (negativo: se pasó) respecto a su punto, no al final del andén.

    En un andén justo el punto está a menos de 5 m del final: contando desde 5 parecía pasarse
    (sesión 44)."""
    return None if p.punto_m is None or not f.parado else p.fin_m - f.final.x_m - p.punto_m


def _fila(nombre: str, quien: str, f: Frenada, p: ParadaReal) -> str:
    a, fin_m = f.puntos[0], p.fin_m
    if f.parado:
        donde = f"{_n(fin_m - f.final.x_m)} m"
        if (e := _error(f, p)) is not None and p.punto_m is not None:
            donde += f" (punto a {_n(p.punto_m)}: {_n(abs(e))} {'antes' if e >= 0 else 'pasado'})"
    else:
        donde = f"no para (pasa a {_n(f.final.v_ms / MPH, 0)} mph)"
    return (
        f"| {nombre} | {quien} | {_n(fin_m - a.x_m, 0)} m, a {_n(a.v_ms / MPH, 0)} mph | {donde} "
        f"| {_n(f.decel_max_ms2, 2)} m/s² | {_n(f.segundos, 0)} s |"
    )


def escribir(a: Analisis, titulo: str, uso: Uso | None = None) -> str:
    """El informe en Markdown. Con `uso`, el freno lo llevaba V5, así que lo real no es «tú»."""
    real, calculado = ("Tú", "V5") if uso is None else ("En el juego", "Simulador")
    lineas = [
        f"# {titulo}",
        "",
        f"{_n(a.metros / 1000)} km en {_n(a.segundos / 60, 0)} minutos, {len(a.llegadas)} "
        f"{'parada' if len(a.llegadas) == 1 else 'paradas'}.",
        "",
        "## Paradas",
        "",
    ]
    if a.llegadas:
        lineas += [
            f"Las filas «{calculado}» son un cálculo con el tren simulado. La distancia es "
            "de la punta del tren al final del andén.",
            "",
            "| Andén | Quién | Empieza a frenar | Para a | Freno máximo | Dura |",
            "|---|---|---|---|---|---|",
        ]
    for x in a.llegadas:
        nombre = x.parada.nombre
        if (r := x.parada.retraso_s) is not None:
            r = round(r)
            nombre += f" ({r} s tarde)" if r > 0 else f" ({-r} s antes)" if r < 0 else " (en hora)"
        if x.tuya is not None:
            lineas.append(_fila(nombre, real, x.tuya, x.parada))
        else:
            lineas.append(f"| {nombre} | {real} | sin datos del freno | | | |")
        if x.v5 is not None:
            lineas.append(_fila("", calculado, x.v5, x.parada))
        else:
            lineas.append(f"| | {calculado} | no habría hecho falta | | | |")
    notas: list[str] = []
    medidos = [e for x in a.llegadas if x.tuya and (e := _error(x.tuya, x.parada)) is not None]
    if medidos:
        bien = sum(abs(e) <= PRECISION_M for e in medidos)
        notas.append(
            f"- **A ±{_n(PRECISION_M, 0)} m de su punto: {bien} de {len(medidos)}.** Cuentan "
            "todas las que tienen punto, también si la palanca la llevabas tú."
        )
    for x in a.llegadas:
        if x.v5 is not None and Modo.NO_LLEGA in x.v5.modos:
            notas.append(f"- **{x.parada.nombre}:** V5 avisaría de que no llega.")
        elif x.v5 is not None and Modo.APURAR in x.v5.modos:
            notas.append(f"- {x.parada.nombre}: V5 tendría que frenar más de lo normal.")
        if x.motivo and x.parada.nombre not in x.motivo:
            notas.append(f"- {x.parada.nombre}: V5 ya venía frenando por otra cosa ({x.motivo}).")
    errores = [
        f"{'+' if x.error_simulador_m >= 0 else '−'}{_n(abs(x.error_simulador_m))} m en "
        f"{_n(x.tuya.final.x_m - x.tuya.puntos[0].x_m, 0)}"
        for x in a.llegadas
        if x.error_simulador_m is not None and x.tuya is not None
    ]
    if errores:
        notas.append(
            "- Error del tren simulado, repitiendo las frenadas con la misma palanca (+ = para más "
            f"allá que el de verdad): {' · '.join(errores)}. En las largas se acumula."
        )
    notas += [f"- {n}: se dejó atrás sin parar." for n in a.pasadas]
    if notas:
        lineas += ["", *notas]
    lineas += ["", "## Límites", ""]
    if a.pasos:
        lineas += [
            "Velocidad al pasar cada cartel que baja el límite. «—»: V5 no habría hecho nada.",
            "",
            f"| Kilómetro | Límite nuevo | {real} | {calculado} |",
            "|---|---|---|---|",
        ]
        for p in a.pasos:
            v5 = "—" if p.v5_ms is None else f"{_n(p.v5_ms / MPH)} mph"
            lineas.append(
                f"| {_n(p.x_m / 1000)} | {_n(p.limite_ms / MPH, 0)} mph | {_n(p.v_ms / MPH)} mph "
                f"| {v5} |"
            )
        lineas.append("")
    if a.exceso_s > 0:
        lineas.append(
            f"Más de 1 mph por encima del límite durante {_n(a.exceso_s, 0)} s; lo máximo, "
            f"{_n(a.exceso_max_ms / MPH)} mph."
        )
    else:
        lineas.append("Nunca se pasó del límite en más de 1 mph.")
    if uso is not None:
        lineas += _escribir_uso(uso)
    lineas += _escribir_posiciones(a.posiciones)
    return "\n".join(lineas) + "\n"


def lecturas_de(carpeta: Path) -> list[Lectura]:
    """Los ciclos con la configuración ya aceptada: antes no hay palanca."""
    salida: list[Lectura] = []
    for apunte in leer_tecnico(carpeta):
        try:
            lectura = leer_ciclo(str(apunte["linea"]))
        except TextoInvalido:
            continue
        if lectura.gen > 0:
            salida.append(lectura)
    return salida


def preparar(carpeta: Path, datos: Mapping[str, Any]) -> tuple[list[Lectura], Piezas, Fisica]:
    """Los ciclos de la sesión y con qué repetirlos. `ValueError` si no se puede."""
    if "tren" not in datos or "escenario" not in datos:
        raise ValueError(f"{carpeta.name}: en esta sesión no se supo qué tren o escenario era")
    lecturas = lecturas_de(carpeta)
    largo = next((x for s in lecturas if (x := s.datos.get("long")) is not None), None)
    if largo is None:
        raise ValueError(f"{carpeta.name}: no hay ciclos que sirvan")
    ruta = rutas.railworks() / "Content" / "Routes" / datos["ruta"]
    viaje = por_carpeta(ruta / "Scenarios" / datos["escenario"])(Huella(math.nan, ""))
    cargado = cargar(datos["tren"], datos["ruta"], {"longitud_m": largo})
    piezas = montar(cargado, situador_via(cargado, viaje.red, viaje.etapas))
    return lecturas, piezas, Fisica.de_config(cargado.config)


def informe_de(carpeta: Path) -> str:
    """Lee la sesión y la ruta del juego. `ValueError` si no se puede."""
    datos: dict[str, Any] = json.loads((carpeta / SESION).read_text("utf-8"))
    lecturas, piezas, fisica = preparar(carpeta, datos)
    analisis = analizar(lecturas, piezas, fisica)
    uso = None
    titulo = f"{datos['servicio']}, {datos['empezada'].replace('T', ' ')}"
    if datos.get("modo") == "mandar":
        uso = usar_freno(leer_tecnico(carpeta), fisica.suelto)
        titulo += " (V5 llevaba el freno)"
    return escribir(analisis, titulo, uso)


def salida_utf8() -> None:
    """La consola de Windows usa cp1252, donde no caben «−» ni «²»: sin esto, `print` corta el
    informe."""
    reconfigurar = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigurar):
        reconfigurar(encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    salida_utf8()
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("sesiones", nargs="*", type=Path, help="carpetas; sin ninguna, la última")
    args = p.parse_args(argv)
    carpetas: list[Path] = args.sesiones
    if not carpetas:
        carpetas = sorted((rutas.datos() / "sesiones").glob(f"*/{SESION}"))[-1:]
        carpetas = [c.parent for c in carpetas]
    if not carpetas:
        p.error("no hay ninguna sesión guardada")
    for carpeta in carpetas:
        try:
            texto = informe_de(carpeta)
        except ValueError as e:
            print(e)
            return 1
        (carpeta / INFORME).write_text(texto, encoding="utf-8", newline="\n")
        print(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
