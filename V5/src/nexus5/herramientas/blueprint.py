"""Valores de un blueprint de TSC (R-03): masa, potencia, fuerza, frenos…

    python -m nexus5.herramientas.blueprint <blueprint .bin o .xml> [--buscar REGEX] [--seguir]
    python -m nexus5.herramientas.blueprint <blueprint del motor> --muescas  # mandos y muescas

Si es `.bin`, lo convierte con `serz.exe` en `V5/datos/serz/blueprints/` (nunca escribe dentro
de `RailWorks`). Aplana el XML en pares `ruta → valor` (la ruta son las etiquetas desde el
blueprint, así se distinguen los varios `MaxForce`). Con `--seguir` sigue también los blueprints a
los que apunta (`BlueprintID` con «Simulation», p. ej. el del motor de la 323 → su
`Engine Simulation`). Los que están dentro de un `.ap` no se pueden seguir: se avisa.
"""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.serz import convertir

_RAIZ_IGNORADA = {"cBlueprintLoader", "Blueprint"}


@dataclass(frozen=True)
class Valor:
    ruta: str
    valor: str


@dataclass(frozen=True)
class Referencia:
    proveedor: str
    producto: str
    blueprint: str

    def fichero(self, assets: Path) -> Path | None:
        """El `.bin` (o `.xml`) en `Assets`, si existe suelto."""
        base = assets / self.proveedor / self.producto / Path(self.blueprint.replace("\\", "/"))
        for sufijo in (".bin", ".xml"):
            candidato = base.with_suffix(sufijo)
            if candidato.is_file():
                return candidato
        return None


def aplanar(xml: Path) -> list[Valor]:
    raiz = ET.parse(xml).getroot()
    valores: list[Valor] = []

    def visitar(nodo: ET.Element, camino: list[str]) -> None:
        hijos = list(nodo)
        etiqueta = nodo.tag
        nuevo = camino if etiqueta in _RAIZ_IGNORADA else [*camino, etiqueta]
        if not hijos:
            texto = (nodo.text or "").strip()
            if texto:
                valores.append(Valor("/".join(nuevo), texto))
            return
        for hijo in hijos:
            visitar(hijo, nuevo)

    visitar(raiz, [])
    return valores


def referencias(xml: Path) -> list[Referencia]:
    raiz = ET.parse(xml).getroot()
    encontradas: list[Referencia] = []
    for id_ in raiz.iter("iBlueprintLibrary-cAbsoluteBlueprintID"):
        blueprint = (id_.findtext("BlueprintID") or "").strip()
        proveedor = (id_.findtext(".//Provider") or "").strip()
        producto = (id_.findtext(".//Product") or "").strip()
        if blueprint and proveedor and "simulation" in blueprint.lower():
            encontradas.append(Referencia(proveedor, producto, blueprint))
    return encontradas


def a_xml(fichero: Path) -> Path:
    if fichero.suffix.lower() == ".xml":
        return fichero
    return convertir(fichero, rutas.datos() / "serz" / "blueprints" / fichero.parent.name)


def leer(fichero: Path, *, seguir: bool = False) -> dict[str, list[Valor]]:
    """Valores por fichero (el pedido y, con `seguir`, sus simulaciones)."""
    resultado: dict[str, list[Valor]] = {}
    pendientes = [fichero]
    vistos: set[Path] = set()
    while pendientes:
        actual = pendientes.pop(0)
        if actual in vistos:
            continue
        vistos.add(actual)
        xml = a_xml(actual)
        resultado[str(actual)] = aplanar(xml)
        if not seguir:
            continue
        for ref in referencias(xml):
            destino = ref.fichero(rutas.railworks() / "Assets")
            if destino is None:
                clave = f"(no suelto, ¿en un .ap?) {ref.proveedor}/{ref.producto}/{ref.blueprint}"
                resultado[clave] = []
            else:
                pendientes.append(destino)
    return resultado


@dataclass(frozen=True)
class Mando:
    nombre: str
    minimo: float | None
    maximo: float | None
    muescas: list[tuple[str, float]]
    """(nombre, valor) en el orden del blueprint, p. ej. («Brake 2», -0.5)."""
    defecto: float | None = None
    """`DefaultValue`: el valor al cargar el tren."""
    numero_de_muescas: int | None = None
    """`NumberOfNotches`: muescas iguales sin nombre (si no las hay con nombre)."""
    en_muesca: bool | None = None
    """`RestInNotchedPosition`: el mando se queda en una muesca (no es continuo)."""


def _flotante(texto: str | None) -> float | None:
    try:
        return float(texto) if texto is not None else None
    except ValueError:
        return None


def _entero(texto: str | None) -> int | None:
    valor = _flotante(texto)
    return round(valor) if valor is not None else None


def _si_no(texto: str | None) -> bool | None:
    if texto is None:
        return None
    return texto.strip() == "eTrue"


def mandos(xml: Path) -> list[Mando]:
    """Mandos de la cabina (`cControlValue`) con su rango y sus muescas con nombre (R-03)."""
    raiz = ET.parse(xml).getroot()
    lista: list[Mando] = []
    for control in raiz.iter("cControlContainerBlueprint-cControlValue"):
        # Sin `strip`: el nombre es tal cual (hay mandos como «Sander » con un espacio al final, y
        # así hay que pedirlos al juego).
        nombre = control.findtext("ControlName") or ""
        if not nombre.strip():
            continue
        muescas: list[tuple[str, float]] = []
        for nodo in control.iter():
            if not nodo.tag.endswith("NotchData"):
                continue
            ident = (nodo.findtext("Identifier") or "").strip()
            valor = _flotante(nodo.findtext("Value"))
            # Las muescas sin nombre también cuentan (interruptores de 3 posiciones, luces…).
            if valor is not None:
                muescas.append((ident, valor))
        lista.append(
            Mando(
                nombre,
                _flotante(control.findtext("MinimumValue")),
                _flotante(control.findtext("MaximumValue")),
                muescas,
                _flotante(control.findtext("DefaultValue")),
                _entero(control.findtext(".//NumberOfNotches")),
                _si_no(control.findtext(".//RestInNotchedPosition")),
            )
        )
    return lista


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("fichero", type=Path)
    p.add_argument("--buscar", help="regex sobre la ruta o el valor (sin distinguir mayúsculas)")
    p.add_argument("--seguir", action="store_true", help="seguir los blueprints de simulación")
    p.add_argument("--muescas", action="store_true", help="solo mandos, rangos y muescas")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)

    if args.muescas:
        lista = mandos(a_xml(args.fichero))
        if args.json:
            print(json.dumps([asdict(m) for m in lista], ensure_ascii=False, indent=1))
            return
        for m in lista:
            notas = ", ".join(f"{n}={v:g}" for n, v in m.muescas)
            print(f"{m.nombre}  [{m.minimo} .. {m.maximo}]" + (f"  {notas}" if notas else ""))
        return

    patron = re.compile(args.buscar, re.IGNORECASE) if args.buscar else None
    datos = leer(args.fichero, seguir=args.seguir)
    if patron is not None:
        datos = {
            k: [v for v in vs if patron.search(v.ruta) or patron.search(v.valor)]
            for k, vs in datos.items()
        }
    if args.json:
        planos = {k: [asdict(v) for v in vs] for k, vs in datos.items()}
        print(json.dumps(planos, ensure_ascii=False, indent=1))
        return
    for nombre, valores in datos.items():
        print(f"== {nombre}")
        for v in valores:
            print(f"  {v.ruta} = {v.valor}")


if __name__ == "__main__":
    main()
