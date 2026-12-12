"""Qué mando es la tracción y cuál el freno de servicio de cada tren (R-03, punto 3).

    python -m nexus5.herramientas.funciones "Class 323 DMS(A)"   # por nombre (o parte)
    python -m nexus5.herramientas.funciones --todas              # resumen de las 861

No mira nombres de mandos de cabina; usa lo que el juego dice en sus datos:

1. El mapa de teclas del motor (`mapa_teclas`) da los mandos candidatos y su sentido.
2. Se quitan los que solo existen en el modo simple (`DifficultyType` = `StopGoOnly`).
3. Se prefieren las palancas de la cabina a los mandos internos: un mando interno tiene vacíos
   `PickTransformName` y `AnimationName` (no hay pieza que coger ni que animar).
4. Una palanca `cInteriorMultiRefLever` declara qué mandos del juego mueve y en qué tramo, y de ahí
   sale el neutro y si frena. Las demás son combinadas si su mínimo es negativo.
5. El freno de servicio es la palanca del freno de tren; si no hay, la combinada.

Lo que no se puede decidir así sale en `dudas`, nunca adivinado en silencio.
"""

from __future__ import annotations

import argparse
import json
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from nexus5.herramientas import mapa_teclas as mt
from nexus5.herramientas.fichas_app import FICHAS, blueprint_xml, leer_ficha

_MULTIPLE = "cInteriorMultiRefLever"
_FRENOS_DEL_JUEGO = ("TrainBrakeControl", "DynamicBrake", "EngineBrakeControl")
"""Nombres fijos de la simulación de TSC, iguales en todos los trenes."""


@dataclass(frozen=True)
class Tramo:
    """Parte del recorrido de una palanca múltiple que mueve un mando del juego."""

    mando: str
    desde: float
    hasta: float


@dataclass(frozen=True)
class Palanca:
    nombre: str
    minimo: float
    maximo: float
    de_cabina: bool
    """Tiene una palanca que se coge o se mueve en la cabina."""
    solo_simple: bool
    """Solo existe en el modo simple (`StopGoOnly`)."""
    tramos: tuple[Tramo, ...] = ()
    neutro_con_nombre: float | None = None
    """Valor de la muesca llamada Off, Neutral, Coast…"""


@dataclass
class Funciones:
    traccion: str | None = None
    sentido_traccion: int = 1
    freno: str | None = None
    """Freno de servicio."""
    sentido_freno: int = 1
    """+1: subir el valor frena más; −1: bajarlo frena más (palanca combinada)."""
    combinada: bool = False
    """La palanca de tracción también frena."""
    freno_de_la_combinada: list[str] = field(default_factory=lambda: list[str]())
    """Qué frenos del juego mueve la combinada, si lo declara."""
    neutro: float | None = None
    """Neutro de la combinada."""
    dinamico: str | None = None
    freno_loco: str | None = None
    inversor: str | None = None
    emergencia: str | None = None
    mapa: str | None = None
    con_cabina: bool = True
    """`False` en los coches intermedios y remolques: no se conducen desde ellos."""
    dudas: list[str] = field(default_factory=lambda: list[str]())


_NEUTRAS = {"off", "neutral", "coast", "coasting", "idle", "0", "n"}


def _numero(nodo: ET.Element, etiqueta: str) -> float:
    try:
        return float(nodo.findtext(etiqueta) or 0)
    except ValueError:
        return 0.0


def _tramos(elemento: ET.Element) -> list[Tramo]:
    return [
        Tramo(
            nodo.findtext("ReferenceName") or "",
            _numero(nodo, "MinimumValue"),
            _numero(nodo, "MaximumValue"),
        )
        for nodo in elemento.iter()
        if nodo.find("ReferenceName") is not None
    ]


def palancas(raiz: ET.Element) -> dict[str, Palanca]:
    """Los mandos del motor por nombre. Con uno repetido vale el último (como en la app)."""
    salida: dict[str, Palanca] = {}
    for control in raiz.iter("cControlContainerBlueprint-cControlValue"):
        nombre = control.findtext("ControlName") or ""
        if not nombre.strip():
            continue
        contenedor = control.find("InterfaceElements")
        # Solo lo que se puede mover: los indicadores (luces, textos, agujas) no cuentan.
        elementos: list[ET.Element] = list(contenedor) if contenedor is not None else []
        movibles = [e for e in elementos if e.tag.endswith("Lever")]
        simples = [e.findtext("DifficultyType") == "StopGoOnly" for e in movibles]
        tramos: list[Tramo] = []
        neutro: float | None = None
        for e in movibles:
            if e.tag.endswith(_MULTIPLE):
                tramos = _tramos(e)
            for muesca in e.iter():
                if muesca.tag.endswith("NotchData"):
                    ident = (muesca.findtext("Identifier") or "").strip().lower()
                    if neutro is None and ident in _NEUTRAS:
                        neutro = _numero(muesca, "Value")
        salida[nombre] = Palanca(
            nombre,
            _numero(control, "MinimumValue"),
            _numero(control, "MaximumValue"),
            any(
                (e.findtext("PickTransformName") or "").strip()
                or (e.findtext("AnimationName") or "").strip()
                for e in movibles
            ),
            bool(simples) and all(simples),
            tuple(tramos),
            neutro,
        )
    return salida


def tiene_cabina(raiz: ET.Element) -> bool:
    """El motor tiene geometría de cabina (`InteriorGeometryID`)."""
    return any((n.text or "").strip() for n in raiz.iter("InteriorGeometryID"))


def _elegir(
    funcion: str, mapa: mt.Mapa, mandos: dict[str, Palanca], dudas: list[str]
) -> tuple[Palanca, int] | None:
    posibles = [
        (mandos[a.mando], a.sentido)
        for a in mapa.asignaciones
        if a.funcion == funcion and a.mando in mandos and not mandos[a.mando].solo_simple
    ]
    if not posibles:
        return None
    de_cabina = [p for p in posibles if p[0].de_cabina]
    finales = de_cabina or posibles
    if len(finales) > 1:
        multiples = [p for p in finales if p[0].tramos]
        if len(multiples) == 1:
            return multiples[0]
        if funcion in (mt.TRACCION, mt.FRENO_TREN):
            nombres = ", ".join(p[0].nombre for p in finales)
            dudas.append(f"{funcion}: varios mandos posibles ({nombres})")
    return finales[0]


def _neutro(palanca: Palanca) -> float | None:
    frena = [t for t in palanca.tramos if t.mando in _FRENOS_DEL_JUEGO]
    tira = [t for t in palanca.tramos if t.mando == "Regulator"]
    if frena and tira:
        return tira[0].desde if tira[0].desde >= frena[0].hasta else tira[0].hasta
    if palanca.neutro_con_nombre is not None:
        return palanca.neutro_con_nombre
    return 0.0 if palanca.minimo < 0 < palanca.maximo else None


def reconocer(raiz: ET.Element, mapas: list[mt.Mapa], blueprint: str) -> Funciones:
    """Las funciones de un motor a partir de su blueprint y los mapas de teclas."""
    salida = Funciones(con_cabina=tiene_cabina(raiz))
    nombre = (raiz.findtext(".//ExpertRemapper") or "").strip()
    mandos = palancas(raiz)
    mapa, avisos = mt.elegir(mapas, nombre, blueprint, mandos)
    salida.dudas.extend(avisos)
    if mapa is None:
        return salida
    salida.mapa = mapa.nombre

    traccion = _elegir(mt.TRACCION, mapa, mandos, salida.dudas)
    freno = _elegir(mt.FRENO_TREN, mapa, mandos, salida.dudas)
    if traccion is None:
        salida.dudas.append("sin mando de tracción")
    else:
        palanca, sentido = traccion
        salida.traccion, salida.sentido_traccion = palanca.nombre, sentido
        salida.freno_de_la_combinada = [
            t.mando for t in palanca.tramos if t.mando in _FRENOS_DEL_JUEGO
        ]
        # Si la única palanca de la cabina es la de tracción y el freno del mapa es un mando interno
        # del juego (o no hay), la palanca tiene que frenar también (Class 166, 375 y 377: 0..1).
        unica = palanca.de_cabina and (
            freno is None or (not freno[0].de_cabina and freno[0].nombre in _FRENOS_DEL_JUEGO)
        )
        salida.combinada = bool(salida.freno_de_la_combinada) or palanca.minimo < 0 or unica
        if salida.combinada:
            salida.neutro = _neutro(palanca)
            if salida.neutro is None:
                salida.dudas.append("combinada sin neutro conocido")
        if not palanca.de_cabina:
            salida.dudas.append(f"tracción sin palanca en la cabina ({palanca.nombre})")

    if freno is not None and freno[0].de_cabina:
        salida.freno, salida.sentido_freno = freno[0].nombre, freno[1]
    elif traccion is not None and salida.combinada:
        # Aunque el mapa dé un freno de tren, si es interno lo mueve la combinada por dentro.
        salida.freno, salida.sentido_freno = traccion[0].nombre, -traccion[1]
    elif freno is not None:
        salida.freno, salida.sentido_freno = freno[0].nombre, freno[1]
        salida.dudas.append(f"freno sin palanca en la cabina ({freno[0].nombre})")
    else:
        salida.dudas.append("sin freno de servicio")

    for funcion, campo in (
        (mt.FRENO_DINAMICO, "dinamico"),
        (mt.FRENO_LOCO, "freno_loco"),
        (mt.INVERSOR, "inversor"),
        (mt.EMERGENCIA, "emergencia"),
    ):
        hallado = _elegir(funcion, mapa, mandos, salida.dudas)
        if hallado is not None:
            setattr(salida, campo, hallado[0].nombre)
    return salida


def de_ficha(fichero: Path, mapas: list[mt.Mapa]) -> tuple[str, Funciones]:
    """Nombre y funciones de una locomotora de `FullEngineData`."""
    ficha = leer_ficha(fichero)
    raiz = ET.parse(blueprint_xml(ficha)).getroot()
    return ficha.nombre, reconocer(raiz, mapas, ficha.blueprint)


def _resumen(f: Funciones) -> str:
    if not f.con_cabina:
        return "sin cabina"
    tipo = "combinada" if f.combinada else "separada"
    if f.combinada and f.freno != f.traccion:
        tipo = "combinada + freno de tren"
    return f"{tipo}: tracción {f.traccion}, freno {f.freno}"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("loco", nargs="?", help="nombre de la locomotora, o parte")
    p.add_argument("--todas", action="store_true", help="resumen de todas las fichas")
    args = p.parse_args(argv)
    if not args.loco and not args.todas:
        p.error("da un nombre o --todas")
    mapas = mt.todos()
    grupos: Counter[str] = Counter()
    dudas: dict[str, list[str]] = {}
    sin_dudas = con_cabina = total = 0
    for fichero in sorted(FICHAS.rglob("*.txt")):
        if args.loco and args.loco.lower() not in leer_ficha(fichero).nombre.lower():
            continue
        nombre, f = de_ficha(fichero, mapas)
        total += 1
        con_cabina += f.con_cabina
        sin_dudas += f.con_cabina and not f.dudas
        if args.loco:
            print(f"{nombre}\n{json.dumps(asdict(f), ensure_ascii=False, indent=1)}")
            continue
        grupos[_resumen(f)] += 1
        for duda in f.dudas if f.con_cabina else []:
            dudas.setdefault(duda, []).append(nombre)
    if not total:
        p.error(f"ninguna locomotora con «{args.loco}»")
    if args.todas:
        print(f"{total} vehículos · {con_cabina} con cabina · {sin_dudas} de ellos sin dudas")
        for grupo, n in grupos.most_common():
            print(f"{n:5}  {grupo}")
        print("Dudas:")
        for duda, locos in sorted(dudas.items(), key=lambda d: -len(d[1])):
            print(f"{len(locos):5}  {duda}  (p. ej. {locos[0]})")


if __name__ == "__main__":
    main()
