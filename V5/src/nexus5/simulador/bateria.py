"""Las baterías del simulador y si cumplen la A.3 (arquitectura.md § 10).

    python -m nexus5.simulador.bateria class323 [--completa] [--fallos] [--largo 80.5]

- **Andenes**: velocidad de llegada, cuesta, cuánto frena de verdad el tren y ruido.
- **Carteles, rojos y cuestas**: cadenas 90 → 75 → 25, rojos que no se abren y bajadas largas.
- **Episodios de V4**: cada frenada real de V4 con sus velocidades y su pendiente. No se guarda el
  signo de la pendiente ni dónde estaba el objetivo, así que se prueban los dos signos y se compara
  la suavidad, que es lo que tiene la línea base (R-05). Solo si el tren los tiene: los nuevos no
  pasaron por V4.

El largo es el de la primera formación medida del tren, o el de `--largo`.

La idea es la de TSW6 V3 (`simulador/bateria.py`).
"""

from __future__ import annotations

import argparse
import itertools
import statistics
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass

from nexus5.config.carga import Cargado, cargar
from nexus5.config.esquemas import RAIZ, leer_json
from nexus5.config.tren import PaqueteTren
from nexus5.montaje import montar
from nexus5.nucleo.tipos import Modo
from nexus5.simulador.bucle import Resultado, simular
from nexus5.simulador.escenario import Anden, Escenario, SenalSim, SituadorSim
from nexus5.simulador.tren import Fisica

MPH = 0.44704
PRECISION_M = 2.0
PARADAS_BIEN = 0.95
EXCESO_MS = MPH
DECEL_MAX_MS2 = 1.0


def andenes(completa: bool = False) -> Iterator[Escenario]:
    velocidades = (8, 18, 30, 50, 70, 90) if completa else (18, 50, 90)
    cuestas = (-2.0, -1.0, -0.5, 0.0, 1.0, 2.0) if completa else (-1.5, 0.0, 1.5)
    factores = (0.8, 0.9, 1.0, 1.1, 1.2) if completa else (0.85, 1.0, 1.15)
    ruidos = (0.0, 0.05) if completa else (0.05,)
    for mph, cuesta, factor, ruido in itertools.product(velocidades, cuestas, factores, ruidos):
        v, fin = mph * MPH, 2800.0 if mph > 30 else 1000.0
        yield Escenario(
            f"andén a {mph} mph, cuesta {cuesta:+g} %, freno ×{factor:g}, ruido {ruido:g}",
            v,
            ((0.0, v),),
            fin + 3000,
            (Anden("A", fin),),
            cuestas=((0.0, cuesta),),
            factor_real=factor,
            ruido_ms2=ruido,
        )
    for mph, (antes, despues) in itertools.product(
        (30, 60), ((0.0, -1.5), (0.0, 1.5), (-1.5, 1.5), (1.5, -1.5))
    ):
        yield Escenario(
            f"andén a {mph} mph, la cuesta pasa de {antes:+g} a {despues:+g} % al frenar",
            mph * MPH,
            ((0.0, mph * MPH),),
            5000.0,
            (Anden("A", 2500.0),),
            cuestas=((0.0, antes), (2300.0, despues)),
        )


def linea(completa: bool = False) -> Iterator[Escenario]:
    """Carteles, rojos y cuestas."""
    factores = (0.8, 1.0, 1.2) if completa else (0.85, 1.15)
    cadenas = {
        "90 → 75 → 25": ((0.0, 90), (3000.0, 75), (3700.0, 25), (4400.0, 60)),
        "60 → 45 → 20": ((0.0, 60), (2000.0, 45), (2300.0, 20)),
        "75 → 20 de golpe": ((0.0, 75), (2500.0, 20)),
        "50 → 40 → 50": ((0.0, 50), (1500.0, 40), (1900.0, 50)),
    }
    for (nombre, tabla), cuesta, factor in itertools.product(
        cadenas.items(), (-1.5, 0.0, 1.5), factores
    ):
        yield Escenario(
            f"carteles {nombre}, cuesta {cuesta:+g} %, freno ×{factor:g}",
            tabla[0][1] * MPH,
            tuple((x, mph * MPH) for x, mph in tabla),
            tabla[-1][0] + 800,
            cuestas=((0.0, cuesta),),
            factor_real=factor,
            ruido_ms2=0.05,
        )
    for mph, cuesta, factor in itertools.product((25, 60, 90), (-1.5, 0.0, 1.5), factores):
        yield Escenario(
            f"rojo a {mph} mph, cuesta {cuesta:+g} %, freno ×{factor:g}",
            mph * MPH,
            ((0.0, mph * MPH),),
            4000.0,
            senales=(SenalSim(3000.0),),
            cuestas=((0.0, cuesta),),
            factor_real=factor,
            ruido_ms2=0.05,
        )
    for mph, cuesta in itertools.product((30, 70), (-1.0, -2.0, -2.7)):
        yield Escenario(
            f"bajada de {-cuesta:g} % a {mph} mph",
            mph * MPH,
            ((0.0, mph * MPH),),
            6000.0,
            cuestas=((0.0, cuesta),),
            ruido_ms2=0.05,
        )
    yield Escenario(
        "rojo al final del andén",
        22.0,
        ((0.0, 22.0),),
        4000.0,
        (Anden("A", 2500.0),),
        (SenalSim(2510.0, abre_s=200.0),),
    )


def episodios(id_tren: str) -> Iterator[tuple[float, Escenario]]:
    """(deceleración media de V4, el mismo caso para V5)."""
    f = RAIZ / "trenes" / id_tren / "tests" / "episodios_v4.json"
    if not f.exists():
        return
    for e in leer_json(f, "episodios")["episodios"]:
        v0, v1 = float(e["v0_ms"]), float(e["v1_ms"])
        cuestas = {0.0, float(e["pendiente_abs_pct"]), -float(e["pendiente_abs_pct"])}
        for cuesta in sorted(cuestas if abs(min(cuestas)) >= 0.75 else {0.0}):
            x = 400.0 + v0 * v0 / 0.6
            parada = e["clase"] == "parada"
            limites = ((0.0, v0),) if parada else ((0.0, v0), (x, v1))
            yield (
                float(e["decel_ms2"]),
                Escenario(
                    f"episodio {e['id']} {e['clase']}, cuesta {cuesta:+.2f} %",
                    v0,
                    limites,
                    x + 500,
                    (Anden("A", x),) if parada else (),
                    cuestas=((0.0, cuesta),),
                ),
            )


def decel_media(r: Resultado) -> float | None:
    """Media desde que V5 empieza a frenar hasta que acaba, como en los episodios de V4."""
    frenando = [m for m in r.muestras if m.modo not in (Modo.LIBRE, Modo.PARADO) and m.v_ms > 0]
    if len(frenando) < 2:
        return None
    a, b = frenando[0], frenando[-1]
    return (a.v_ms**2 - b.v_ms**2) / (2 * (b.x_m - a.x_m)) if b.x_m > a.x_m else None


@dataclass(frozen=True, slots=True)
class Resumen:
    resultados: tuple[Resultado, ...]

    @property
    def errores_m(self) -> list[float | None]:
        return [e for r in self.resultados for _, e in r.paradas]

    def fallos(self) -> list[str]:
        """Qué incumple la A.3, escenario a escenario."""
        salida: list[str] = []
        for r in self.resultados:
            for nombre, e in r.paradas:
                if e is None:
                    salida.append(f"{r.escenario}: no para en {nombre}")
                elif abs(e) > PRECISION_M:
                    salida.append(f"{r.escenario}: para a {e:+.1f} m del punto")
            salida += [
                f"{r.escenario}: pasa un cartel a {x / MPH:+.1f} mph"
                for x in r.carteles
                if x > EXCESO_MS
            ]
            if r.exceso_max_ms > EXCESO_MS:
                salida.append(f"{r.escenario}: se pasa {r.exceso_max_ms / MPH:.1f} mph del límite")
            if r.decel_max_ms2 > DECEL_MAX_MS2:
                salida.append(f"{r.escenario}: frena a {r.decel_max_ms2:.2f} m/s²")
            if any(x < 0 for x in r.rojos) or ("rojo a" in r.escenario and not r.rojos):
                salida.append(f"{r.escenario}: se pasa el rojo")
            if "no_llega" in r.modos:
                salida.append(f"{r.escenario}: no llega")
            if r.ordenes > r.cambios:
                salida.append(f"{r.escenario}: {r.ordenes} órdenes para {r.cambios} cambios")
        return salida

    def refrenadas(self) -> list[str]:
        """Dónde suelta y vuelve a frenar en los últimos metros. No es un fallo de la A.3, pero se
        nota en la cabina (sesión 38)."""
        return [
            f"{r.escenario}: suelta y vuelve a frenar en {a}"
            for r in self.resultados
            for a in r.refrenadas
        ]

    def cumple(self) -> bool:
        errores = self.errores_m
        bien = sum(e is not None and abs(e) <= PRECISION_M for e in errores)
        otros = [f for f in self.fallos() if "m del punto" not in f]
        return not otros and (not errores or bien / len(errores) >= PARADAS_BIEN)

    def texto(self) -> str:
        errores = sorted(e for e in self.errores_m if e is not None)
        cambios = [r.cambios for r in self.resultados]
        lineas = [f"{len(self.resultados)} simulaciones · {'cumple' if self.cumple() else 'NO'}"]
        if errores:
            bien = sum(abs(e) <= PRECISION_M for e in errores)
            lineas.append(
                f"paradas: {bien} de {len(self.errores_m)} a ±{PRECISION_M:g} m · de "
                f"{errores[0]:+.1f} a {errores[-1]:+.1f} m"
                f" · mediana {statistics.median(errores):+.1f}"
            )
        carteles = [x / MPH for r in self.resultados for x in r.carteles]
        if carteles:
            lineas.append(
                f"carteles: {len(carteles)} · de {min(carteles):+.1f} a {max(carteles):+.1f} mph"
            )
        rojos = [x for r in self.resultados for x in r.rojos]
        if rojos:
            lineas.append(
                f"rojos: {len(rojos)} · para entre {min(rojos):.1f} y {max(rojos):.1f} m antes"
            )
        con_anden = sum(bool(r.paradas) for r in self.resultados)
        if con_anden:
            refrenan = sum(bool(r.refrenadas) for r in self.resultados)
            lineas.append(
                f"suelta y vuelve a frenar en los últimos 60 m: {refrenan} de {con_anden}"
            )
        apuros = sum("apurar" in r.modos for r in self.resultados)
        lineas.append(
            f"cambios de palanca: {statistics.mean(cambios):.1f} de media, {max(cambios)} máx."
            f" · decel. máxima {max(r.decel_max_ms2 for r in self.resultados):.2f} m/s²"
            f" · apura en {apuros}"
        )
        return "\n".join(lineas)


def correr(cargado: Cargado, escenarios: Iterable[Escenario]) -> Resumen:
    fisica = Fisica.de_config(cargado.config)
    margen = cargado.config.numero("frenado.margen_parada_m")
    cambios: dict[str, object] = {"coche_m": fisica.coche_m}
    if (largo := cargado.config.valor("sesion").get("longitud_m")) is not None:
        cambios["longitud_m"] = largo
    escenarios = [e.con(**cambios) for e in escenarios]
    return Resumen(
        tuple(
            simular(e, montar(cargado, SituadorSim(e)), fisica, margen, semilla=i)
            for i, e in enumerate(escenarios)
        )
    )


def largo_de(tren: PaqueteTren) -> float | None:
    """La mitad del margen de su primera formación; `None` si no tiene ninguna."""
    for f in tren.formaciones.values():
        menor, mayor = f["longitud_m"]
        return (menor + mayor) / 2
    return None


def suavidad(valores: Sequence[float]) -> str:
    orden = sorted(valores)
    p95 = orden[min(len(orden) - 1, int(0.95 * len(orden)))]
    return f"mediana {statistics.median(orden):.2f}, p95 {p95:.2f}, máx. {orden[-1]:.2f} m/s²"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("tren")
    p.add_argument("--completa", action="store_true", help="todas las combinaciones")
    p.add_argument("--fallos", action="store_true", help="qué falla y dónde")
    p.add_argument("--largo", type=float, help="metros del tren; si no, los de su formación")
    args = p.parse_args(argv)
    largo = args.largo or largo_de(cargar(args.tren).tren)
    if largo is None:
        p.error(f"«{args.tren}» no tiene formaciones medidas: di su largo con --largo")
    cargado = cargar(args.tren, sesion={"longitud_m": largo})
    print(f"{cargado.tren.id}, {largo:g} m")
    casos = list(episodios(args.tren))
    for nombre, escenarios in (
        ("Andenes", andenes(args.completa)),
        ("Carteles, rojos y cuestas", linea(args.completa)),
        ("Episodios de V4", (e for _, e in casos)),
    ):
        r = correr(cargado, escenarios)
        if not r.resultados:
            print(f"\n## {nombre}\nno tiene")
            continue
        print(f"\n## {nombre}\n{r.texto()}")
        if args.fallos:
            print("\n".join(f"- {x}" for x in (*r.fallos(), *r.refrenadas())))
        if nombre.startswith("Episodios"):
            for clase in ("parada", "reduccion"):
                pares = [
                    (v4, v5)
                    for (v4, e), x in zip(casos, r.resultados, strict=True)
                    if clase in e.nombre and (v5 := decel_media(x)) is not None
                ]
                print(f"{clase}: V4 {suavidad([a for a, _ in pares])}")
                print(f"{' ' * len(clase)}  V5 {suavidad([b for _, b in pares])}")


if __name__ == "__main__":
    main()
