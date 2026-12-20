"""El paquete de un tren: `trenes/<id>/` leído, corregido y comprobado (estructura.md § 3).

Lo generado se valida, se le aplica `ajustes.json` encima y se vuelve a validar. Después se
comprueba lo que un esquema no ve: que los ficheros cuadran entre sí.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Collection, Iterator, Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise
from pathlib import Path
from typing import cast

from nexus5.config.errores import ErrorDeConfig
from nexus5.config.esquemas import RAIZ, Json, leer_json, validar

GENERADOS = ("tren", "campos", "muescas")
NO_SE_AJUSTAN = ("tren.id", "tren.esquema", "campos.esquema", "muescas.esquema")
TOLERANCIA = 0.001


class Nivel(StrEnum):
    DESCONOCIDO = "desconocido"
    """No hay carpeta: V5 enseña los datos y registra."""
    MIRA = "mira"
    """Calcula y registra, pero no manda."""
    MANDA = "manda"
    """Frena y suelta."""


@dataclass(frozen=True, slots=True)
class PaqueteTren:
    id: str
    carpeta: Path
    tren: Json
    campos: Json
    muescas: Json
    fisica: Json | None
    formaciones: Json

    @property
    def freno(self) -> Json | None:
        return self.tren["mandos"].get("freno")

    @property
    def avisar(self) -> tuple[str, ...]:
        """Las palancas que, al moverlas, hay que decírselo al script: si no, no hacen nada."""
        freno = self.freno
        return (freno["control"],) if freno is not None and freno.get("avisar") else ()

    def mandos_que_leer(self) -> tuple[str, ...]:
        """Lo que hay que pedir al plugin: los mandos de los campos y los de seguridad."""
        de_campos = [c["mando"] for c in self.campos.values() if "mando" in c]
        de_seguridad = [s["interno_mayor_que_palanca"] for s in self.tren.get("seguridad", [])]
        return tuple(dict.fromkeys([*de_campos, *de_seguridad]))

    def falta_para_mandar(self, familias: Collection[str]) -> list[str]:
        """Por qué V5 no puede mandar en este tren; vacía si puede. `familias`: las que existen."""
        falta: list[str] = []
        freno = self.freno
        if freno is None:
            falta.append("no se sabe cuál es la palanca de freno")
        else:
            for clave in ("suelto", "servicio_maximo"):
                if freno[clave] is None:
                    falta.append(f"mandos.freno.{clave} sin saber")
        if "parada" not in self.tren:
            falta.append("parada.centro_a_punta_m sin medir")
        if self.tren["familia"] is None:
            falta.append("familia de freno sin reconocer")
        elif self.tren["familia"] not in familias:
            falta.append(f"V5 todavía no sabe frenar la familia «{self.tren['familia']}»")
        if self.fisica is None:
            falta.append("sin fisica.json")
        return falta

    def nivel(self, familias: Collection[str]) -> Nivel:
        return Nivel.MIRA if self.falta_para_mandar(familias) else Nivel.MANDA


# ---------------------------------------------------------------- ajustes


def _sitio(datos: dict[str, Json], clave: str, *, crear: bool) -> tuple[Json, str] | None:
    """Dónde va una clave: el objeto que la contiene y su nombre."""
    raiz, *medio, ultima = clave.split(".")
    nodo = datos[raiz]
    if raiz != "tren":
        nodo = cast("Json", nodo["campos" if raiz == "campos" else "mandos"])
    for parte in medio:
        hijo = nodo.setdefault(parte, {}) if crear else nodo.get(parte)
        if not isinstance(hijo, dict):
            return None
        nodo = cast("Json", hijo)
    return nodo, ultima


def _ajustes(carpeta: Path) -> list[Json]:
    f = carpeta / "ajustes.json"
    return leer_json(f, "ajustes")["ajustes"] if f.exists() else []


def aplicar_ajustes(
    datos: dict[str, Json], ajustes: Sequence[Json], fichero: Path
) -> dict[str, Json]:
    salida = copy.deepcopy(datos)
    vistos: set[str] = set()
    for a in ajustes:
        clave = str(a["clave"])
        if clave in NO_SE_AJUSTAN or clave.startswith("tren.vehiculos"):
            raise ErrorDeConfig(fichero, clave, "eso no se puede ajustar")
        if clave in vistos:
            raise ErrorDeConfig(fichero, clave, "ajustada dos veces")
        vistos.add(clave)
        sitio = _sitio(salida, clave, crear=True)
        if sitio is None:
            raise ErrorDeConfig(fichero, clave, "pasa por un valor que no es un objeto")
        sitio[0][sitio[1]] = copy.deepcopy(a["valor"])
    for tipo, contenido in salida.items():
        validar(contenido, f"{fichero} aplicado a {tipo}.json", tipo)
    return salida


def ajustes_que_sobran(carpeta: Path) -> list[str]:
    """Ajustes que ya dicen lo mismo que el fichero generado: se pueden quitar."""
    datos = {t: leer_json(carpeta / f"{t}.json", t) for t in GENERADOS}
    sobran: list[str] = []
    for a in _ajustes(carpeta):
        sitio = _sitio(datos, a["clave"], crear=False)
        if sitio is not None and sitio[1] in sitio[0] and sitio[0][sitio[1]] == a["valor"]:
            sobran.append(str(a["clave"]))
    return sobran


# ---------------------------------------------------------------- comprobaciones


def _es_posicion(palanca: Json, x: float) -> bool:
    if palanca["continuo"]:
        minimo, maximo = palanca["minimo"], palanca["maximo"]
        return (minimo is None or x >= minimo - TOLERANCIA) and (
            maximo is None or x <= maximo + TOLERANCIA
        )
    return any(abs(m["valor"] - x) <= TOLERANCIA for m in palanca["muescas"])


def _comprobar_freno(p: PaqueteTren) -> None:
    f = p.carpeta / "tren.json"
    freno = p.freno
    if freno is None:
        return
    control = freno["control"]
    palanca = p.muescas.get(control)
    if palanca is None:
        raise ErrorDeConfig(f, "mandos.freno.control", f"{control} no está en muescas.json")
    if p.campos.get("mando_freno", {}).get("mando") != control:
        f_campos = p.carpeta / "campos.json"
        raise ErrorDeConfig(f_campos, "campos.mando_freno", f"tiene que ser {control}")
    # De soltar a emergencia, siempre hacia más freno: el servicio nunca puede ser la emergencia.
    previa: tuple[str, float] | None = None
    for nombre in ("suelto", "servicio_maximo", "emergencia"):
        x = freno[nombre]
        if x is None:
            continue
        clave = f"mandos.freno.{nombre}"
        if not _es_posicion(palanca, x):
            raise ErrorDeConfig(f, clave, f"{x:g} no es una posición de {control} (muescas.json)")
        if previa is not None and x * freno["sentido"] <= previa[1]:
            raise ErrorDeConfig(f, clave, f"tiene que frenar más que «{previa[0]}»")
        previa = (nombre, x * freno["sentido"])


def _comprobar_seguridad(p: PaqueteTren) -> None:
    f, freno = p.carpeta / "ajustes.json", p.freno
    for s in p.tren.get("seguridad", []):
        normal = cast("dict[str, float]", s.get("interno_normal", {}))
        if not normal:
            continue
        clave = "tren.seguridad.interno_normal"
        if freno is None or freno["suelto"] is None or freno["servicio_maximo"] is None:
            raise ErrorDeConfig(f, clave, "hace falta saber el freno suelto y el servicio máximo")
        sentido = freno["sentido"]
        previo = 0.0
        for nombre, marca in sorted(normal.items(), key=lambda m: float(m[0]) * sentido):
            x = float(nombre)
            if x * sentido <= freno["suelto"] * sentido:
                raise ErrorDeConfig(f, f"{clave}.{nombre}", "no es una posición de freno")
            if not _es_posicion(p.muescas[freno["control"]], x):
                raise ErrorDeConfig(f, f"{clave}.{nombre}", f"no es de {freno['control']}")
            if marca <= previo:
                raise ErrorDeConfig(f, f"{clave}.{nombre}", "tiene que marcar más que la anterior")
            previo = marca
        if not any(abs(float(x) - freno["servicio_maximo"]) <= TOLERANCIA for x in normal):
            raise ErrorDeConfig(f, clave, "falta la del servicio máximo")


def _comprobar_fisica(p: PaqueteTren) -> None:
    if p.fisica is None:
        return
    f = p.carpeta / "fisica.json"
    if p.fisica["familia"] != p.tren["familia"]:
        motivo = f"es «{p.fisica['familia']}» y tren.json dice «{p.tren['familia']}»"
        raise ErrorDeConfig(f, "familia", motivo)
    freno = p.freno
    if freno is None or freno["suelto"] is None or freno["servicio_maximo"] is None:
        raise ErrorDeConfig(f, None, "hace falta saber el freno suelto y el servicio máximo")
    sentido, suelto, maximo = freno["sentido"], freno["suelto"], freno["servicio_maximo"]
    bandas: list[float] = p.fisica["curva"]["bandas_ms"]
    if any(b <= a for a, b in pairwise(bandas)):
        raise ErrorDeConfig(f, "curva.bandas_ms", "tienen que ir de menos a más")
    tabla = cast("dict[str, list[float]]", p.fisica["curva"]["muescas"])
    previas = [0.0] * len(bandas)
    for nombre, decels in sorted(tabla.items(), key=lambda m: float(m[0]) * sentido):
        x, clave = float(nombre), f"curva.muescas.{nombre}"
        if len(decels) != len(bandas):
            raise ErrorDeConfig(f, clave, f"{len(decels)} valores para {len(bandas)} bandas")
        if not suelto * sentido < x * sentido <= maximo * sentido + TOLERANCIA:
            raise ErrorDeConfig(f, clave, "no está entre suelto y servicio máximo")
        if not _es_posicion(p.muescas[freno["control"]], x):
            raise ErrorDeConfig(f, clave, f"no es una posición de {freno['control']}")
        if any(d <= a for a, d in zip(previas, decels, strict=True)):
            raise ErrorDeConfig(f, clave, "tiene que frenar más que la muesca anterior")
        previas = decels
    if not any(abs(float(x) - maximo) <= TOLERANCIA for x in tabla):
        raise ErrorDeConfig(f, "curva.muescas", "falta la del servicio máximo")


def cargar_tren(id_tren: str, raiz: Path = RAIZ) -> PaqueteTren:
    """El paquete de un tren. Cualquier dato que no vale lanza `ErrorDeConfig`."""
    carpeta = raiz / "trenes" / id_tren
    if not carpeta.is_dir():
        raise ErrorDeConfig(carpeta, None, "no hay carpeta para ese tren")
    datos = {t: leer_json(carpeta / f"{t}.json", t) for t in GENERADOS}
    datos = aplicar_ajustes(datos, _ajustes(carpeta), carpeta / "ajustes.json")
    f_fisica, f_form = carpeta / "fisica.json", carpeta / "formaciones.json"
    p = PaqueteTren(
        id=id_tren,
        carpeta=carpeta,
        tren=datos["tren"],
        campos={k: v for k, v in datos["campos"]["campos"].items() if not k.startswith("_")},
        muescas=datos["muescas"]["mandos"],
        fisica=leer_json(f_fisica, "fisica") if f_fisica.exists() else None,
        formaciones=leer_json(f_form, "formaciones")["formaciones"] if f_form.exists() else {},
    )
    if p.tren["id"] != id_tren:
        motivo = f"«{p.tren['id']}» no es el de su carpeta ({id_tren})"
        raise ErrorDeConfig(carpeta / "tren.json", "id", motivo)
    suyos = {v["blueprint"] for v in p.tren["vehiculos"]}
    for v in p.tren.get("otros_nombres", []):
        if v["blueprint"] not in suyos:
            motivo = f"«{v['nombre']}» es de un vehículo que no está en tren.json"
            raise ErrorDeConfig(carpeta / "ajustes.json", "tren.otros_nombres", motivo)
    _comprobar_freno(p)
    _comprobar_seguridad(p)
    _comprobar_fisica(p)
    return p


# ---------------------------------------------------------------- qué tren es


def ids(raiz: Path = RAIZ) -> Iterator[str]:
    for f in sorted((raiz / "trenes").glob("*/tren.json")):
        yield f.parent.name


Nombre = tuple[str, str, str]


def indice(raiz: Path = RAIZ) -> dict[Nombre, str]:
    """(proveedor, producto, nombre) → id. Los dos primeros salen del blueprint (§ 3.1).

    Cuentan también los `otros_nombres` de `ajustes.json`: un escenario puede renombrarlo."""
    salida: dict[Nombre, str] = {}
    for id_tren in ids(raiz):
        f = raiz / "trenes" / id_tren / "tren.json"
        vehiculos = list(leer_json(f, "tren")["vehiculos"])
        for a in _ajustes(f.parent):
            vehiculos += a["valor"] if a["clave"] == "tren.otros_nombres" else []
        for i, v in enumerate(vehiculos):
            partes = str(v["blueprint"]).replace("/", "\\").split("\\")
            if partes[0].lower() == "assets":
                partes = partes[1:]
            if len(partes) < 3:
                raise ErrorDeConfig(f, f"vehiculos.{i}", "el blueprint no lleva proveedor")
            clave = (partes[0].lower(), partes[1].lower(), str(v["nombre"]).strip().lower())
            otro = salida.setdefault(clave, id_tren)
            if otro != id_tren:
                raise ErrorDeConfig(f, f"vehiculos.{i}", f"«{v['nombre']}» ya está en «{otro}»")
    return salida


def _sin_prefijo(nombre: str) -> str:
    return re.sub(r"^\[[^\]]*\]\s*", "", nombre)


def reconocer(loco: Sequence[str], raiz: Path = RAIZ) -> str | None:
    """El id del tren que dice `GetLocoName()` (proveedor, producto, nombre), o `None`.

    Si no está tal cual, se compara sin el prefijo entre corchetes: el blueprint de la 377/2 lleva
    «[WCML-S]» y el juego dijo el nombre sin él (2026-08-14). Con dos trenes posibles, ninguno."""
    if len(loco) != 3:
        return None
    proveedor, producto, nombre = (x.strip().lower() for x in loco)
    trenes = indice(raiz)
    if (exacto := trenes.get((proveedor, producto, nombre))) is not None:
        return exacto
    parecidos = {
        id_tren
        for (prov, prod, suyo), id_tren in trenes.items()
        if (prov, prod, _sin_prefijo(suyo)) == (proveedor, producto, _sin_prefijo(nombre))
    }
    return parecidos.pop() if len(parecidos) == 1 else None
