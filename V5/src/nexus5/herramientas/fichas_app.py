"""Fichas de mandos de la app del RailDriver frente al blueprint de cada locomotora (R-03, J28).

    python -m nexus5.herramientas.fichas_app <ficha .txt>          # una locomotora, mando a mando
    python -m nexus5.herramientas.fichas_app --todas               # las 861: resumen de diferencias

La app *TSClassic Raildriver and Joystick Interface* guarda en
`FullEngineData\\<proveedor>\\<producto>\\<loco>.txt` el blueprint del motor que usa y sus mandos
(nombre, mínimo, máximo, valor por defecto, muescas y si el mando se queda en muesca). Aquí se
leen esas fichas y se comparan con lo que saca `nexus5.herramientas.blueprint` del mismo `.bin`
(convertido con `serz` en `V5/datos/serz/blueprints/<ruta del .bin>/`, nunca dentro de `RailWorks`).

Lo que se vio con las 861 (2026-12-12): la app copia el blueprint. Las únicas diferencias son que
ordena las muescas por valor y que, si un mando está repetido en el blueprint, se queda con la
última definición. Aquí se compara igual.
"""

from __future__ import annotations

import argparse
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.serz import convertir
from nexus5.herramientas.blueprint import Mando, mandos

CARPETA_APP = Path.home() / "Documents" / "TSClassic Raildriver and Joystick Interface V3.3.0.9"
FICHAS = CARPETA_APP / "FullEngineData"
_ENTRE_PARENTESIS = re.compile(r'"\((.*?)\)"')
TOLERANCIA = 1e-4
NUMERO_DE_MUESCAS = "Number of Notches"


@dataclass
class Ficha:
    blueprint: str
    """Ruta del `.bin` del motor desde `RailWorks` (`assets\\DTG\\...`)."""
    nombre: str
    script: str
    mandos: list[Mando] = field(default_factory=lambda: list[Mando]())


def _numero(texto: str) -> float | None:
    try:
        return float(texto)
    except ValueError:
        return None


def leer_ficha(fichero: Path) -> Ficha:
    cabecera: dict[str, str] = {}
    lista: list[Mando] = []
    nombre = ""
    minimo = maximo = defecto = None
    muescas: list[tuple[str, float]] = []
    numero: int | None = None
    en_muesca: bool | None = None

    def cerrar() -> None:
        if nombre:
            lista.append(Mando(nombre, minimo, maximo, muescas, defecto, numero, en_muesca))

    for linea in fichero.read_text(encoding="utf-8", errors="replace").splitlines():
        campos = _ENTRE_PARENTESIS.findall(linea)
        limpia = linea.strip()
        if limpia.startswith("CONTROL NAME") and len(campos) >= 4:
            cerrar()
            nombre = campos[0]
            minimo, maximo, defecto = (_numero(c) for c in campos[1:4])
            muescas, numero, en_muesca = [], None, None
        elif limpia.startswith("Notch Name") and len(campos) >= 2:
            valor = _numero(campos[1])
            if campos[0] == NUMERO_DE_MUESCAS:
                numero = round(valor) if valor is not None else None
            elif valor is not None:
                muescas.append((campos[0], valor))
        elif limpia.startswith("Use Notches") and campos:
            en_muesca = campos[0] == "Yes"
        elif " = " in linea and not nombre:
            clave, valor = linea.split(" = ", 1)
            cabecera[clave.strip()] = valor.strip()
    cerrar()
    return Ficha(
        cabecera.get("Engine Bin File", ""),
        cabecera.get("Engine Name", ""),
        cabecera.get("Engine Script to edit", ""),
        lista,
    )


def blueprint_xml(ficha: Ficha) -> Path:
    """Convierte (o reutiliza) el blueprint de la ficha."""
    relativa = Path(ficha.blueprint.replace("\\", "/"))
    xml = rutas.datos() / "serz" / "blueprints" / relativa.with_suffix(".xml")
    if xml.is_file():
        return xml
    return convertir(rutas.railworks() / relativa, xml.parent)


def _distinto(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is not b
    return abs(a - b) > TOLERANCIA


def _por_valor(muescas: list[tuple[str, float]]) -> list[tuple[str, float]]:
    return sorted(muescas, key=lambda m: (m[1], m[0]))


def repetidos(blueprint: list[Mando]) -> list[str]:
    """Mandos definidos más de una vez en el blueprint con valores distintos."""
    por_nombre: dict[str, list[Mando]] = {}
    for m in blueprint:
        por_nombre.setdefault(m.nombre, []).append(m)
    return sorted(n for n, lista in por_nombre.items() if len({repr(m) for m in lista}) > 1)


def diferencias(app: list[Mando], blueprint: list[Mando]) -> list[tuple[str, str]]:
    """(tipo, detalle) por cada cosa que no coincide."""
    de_app = {m.nombre: m for m in app}
    del_bp = {m.nombre: m for m in blueprint}  # repetido: vale el último, como en la app
    salida: list[tuple[str, str]] = []
    for nombre in de_app.keys() - del_bp.keys():
        salida.append(("solo en la app", nombre))
    for nombre in del_bp.keys() - de_app.keys():
        salida.append(("solo en el blueprint", nombre))
    for nombre in sorted(de_app.keys() & del_bp.keys()):
        a, b = de_app[nombre], del_bp[nombre]
        for campo in ("minimo", "maximo", "defecto"):
            va, vb = getattr(a, campo), getattr(b, campo)
            if _distinto(va, vb):
                salida.append((campo, f"{nombre}: app {va} · blueprint {vb}"))
        ma, mb = _por_valor(a.muescas), _por_valor(b.muescas)
        if len(ma) != len(mb) or any(
            na != nb or _distinto(va, vb) for (na, va), (nb, vb) in zip(ma, mb, strict=True)
        ):
            salida.append(("muescas", f"{nombre}: app {a.muescas} · blueprint {b.muescas}"))
        if a.numero_de_muescas != b.numero_de_muescas and (a.numero_de_muescas or 0) > 0:
            salida.append(
                (
                    "número de muescas",
                    f"{nombre}: app {a.numero_de_muescas} · blueprint {b.numero_de_muescas}",
                )
            )
        if a.en_muesca is not None and a.en_muesca != b.en_muesca:
            salida.append(("en muesca", f"{nombre}: app {a.en_muesca} · blueprint {b.en_muesca}"))
    return salida


def comparar(fichero: Path) -> tuple[Ficha, list[tuple[str, str]], list[str]]:
    """La ficha, sus diferencias con el blueprint y los mandos repetidos del blueprint."""
    ficha = leer_ficha(fichero)
    del_blueprint = mandos(blueprint_xml(ficha))
    return ficha, diferencias(ficha.mandos, del_blueprint), repetidos(del_blueprint)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("ficha", type=Path, nargs="?", help="una ficha .txt de FullEngineData")
    p.add_argument("--todas", action="store_true", help="todas las fichas de FullEngineData")
    p.add_argument("--ejemplos", type=int, default=3, help="ejemplos por tipo con --todas")
    args = p.parse_args(argv)
    if args.ficha:
        ficha, difs, dobles = comparar(args.ficha)
        print(f"{ficha.nombre} · {len(ficha.mandos)} mandos · {ficha.blueprint}")
        if dobles:
            print(f"  repetidos en el blueprint (vale el último): {', '.join(dobles)}")
        for tipo, detalle in difs:
            print(f"  {tipo}: {detalle}")
        if not difs:
            print("  coinciden en todo")
        return
    if not args.todas:
        p.error("da una ficha o --todas")
    fichas = sorted(FICHAS.rglob("*.txt"))
    iguales = 0
    con_repetidos = 0
    fallos: list[str] = []
    por_tipo: Counter[str] = Counter()
    locos_por_tipo: Counter[str] = Counter()
    ejemplos: dict[str, list[str]] = {}
    for i, fichero in enumerate(fichas, 1):
        try:
            ficha, difs, dobles = comparar(fichero)
        except (RuntimeError, OSError) as error:
            fallos.append(f"{fichero.relative_to(FICHAS)}: {error}")
            continue
        if not difs:
            iguales += 1
        if dobles:
            con_repetidos += 1
        for tipo in {t for t, _ in difs}:
            locos_por_tipo[tipo] += 1
        for tipo, detalle in difs:
            por_tipo[tipo] += 1
            lista = ejemplos.setdefault(tipo, [])
            if len(lista) < args.ejemplos:
                lista.append(f"{ficha.nombre} · {detalle}")
        if i % 100 == 0:
            print(f"… {i}/{len(fichas)}", flush=True)
    print(f"{len(fichas)} fichas · {iguales} coinciden en todo · {len(fallos)} sin blueprint")
    print(f"{con_repetidos} con mandos repetidos en el blueprint (la app toma el último)")
    for tipo, n in por_tipo.most_common():
        print(f"- {tipo}: {n} mandos en {locos_por_tipo[tipo]} locomotoras")
        for ejemplo in ejemplos[tipo]:
            print(f"    {ejemplo[:160]}")
    for fallo in fallos[:10]:
        print(f"! {fallo[:160]}")


if __name__ == "__main__":
    main()
