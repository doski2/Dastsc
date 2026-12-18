"""Genera el paquete de un tren desde los ficheros del juego (R-03, estructura.md § 3).

    python -m nexus5.herramientas.tren "Class 323 DMS" --id class323     # escribe trenes/class323/
    python -m nexus5.herramientas.tren "Class 323 DMS" --ver             # solo lo enseña
    python -m nexus5.herramientas.tren --todas                           # comprueba las 861

Escribe tres ficheros en `V5/trenes/<id>/`, sin pisar los que haya (salvo con `--forzar`). No se
tocan a mano: lo que digan mal se corrige en `ajustes.json`, que esta herramienta no toca.

- `tren.json`: vehículos, familia, mandos de tracción y freno (neutro, emergencia…) y `por_medir`,
  la lista de lo que los ficheros del juego no dicen.
- `campos.json`: nombre genérico con unidad → de dónde sale (dato del plugin o mando del tren).
- `muescas.json`: las muescas de los mandos de conducción, con su nombre y valor.

El nombre puede coger varios vehículos (las dos cabinas de la 323, sus versiones «nd»). Van juntos
solo si sus tres ficheros saldrían iguales; si no, se enseñan los grupos para elegir uno.
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from nexus5.adaptadores.juego import rutas
from nexus5.config.errores import ErrorDeConfig
from nexus5.config.tren import ajustes_que_sobran, cargar_tren
from nexus5.herramientas import frenos
from nexus5.herramientas import mapa_teclas as mt
from nexus5.herramientas.blueprint import Mando, mandos
from nexus5.herramientas.fichas_app import FICHAS, blueprint_xml, leer_ficha
from nexus5.herramientas.funciones import Funciones, reconocer

TOLERANCIA = 1e-4
Json = dict[str, Any]

_DEL_PLUGIN = {
    "velocidad_ms": "v",
    "aceleracion_ms2": "acel",
    "gradiente": "grad",
    "masa_t": "masa",
    "longitud_m": "long",
    "tiempo_s": "simt",
    "hora_s": "hora",
}
"""Datos que el plugin da en todos los trenes (contrato 5.0)."""

_DE_MANDOS: dict[str, tuple[tuple[str, float | None], ...]] = {
    "cilindro_pa": (
        ("TrainBrakeCylinderPressureBAR", 1e5),
        ("BrakeCylinderPressureBAR", 1e5),
        ("TrainBrakeCylinderPressurePSI", 6894.757),
        ("BrakeCylinderPressurePSI", 6894.757),
        ("LocoBrakeCylinderPressureBAR", 1e5),
        ("LocoBrakeCylinderPressurePSI", 6894.757),
    ),
    "tuberia_pa": (
        ("BrakePipePressureBAR", 1e5),
        ("AirBrakePipePressureBAR", 1e5),
        ("BrakePipePressurePSI", 6894.757),
        ("AirBrakePipePressurePSI", 6894.757),
    ),
    "deposito_pa": (
        ("MainReservoirPressureBAR", 1e5),
        ("MainReservoirPressurePSI", 6894.757),
    ),
    "velocimetro_ms": (("SpeedometerMPH", 0.44704), ("SpeedometerKPH", 1 / 3.6)),
    "amperios": (("Ammeter", 1.0),),
    "esfuerzo": (("TractiveEffort", None), ("Effort", None)),
    "puertas_izquierda": (("DoorsOpenCloseLeft", 1.0),),
    "puertas_derecha": (("DoorsOpenCloseRight", 1.0),),
    "aws_rearme": (("AWSReset", 1.0),),
    "aws_aviso": (("AWSWarnCount", 1.0),),
}
"""Campo → mandos que lo pueden dar, por preferencia, y el factor a la unidad (`None`: no se sabe).
Son nombres habituales de TSC; si un tren usa otro, el campo no sale y queda en `por_medir`."""

_NECESARIOS = ("cilindro_pa",)

_MEDIR_SIEMPRE = (
    "distancia del centro del primer coche a la punta del tren (J30)",
    "frenada de cada muesca según la velocidad (R-07)",
)

_EMERGENCIA = re.compile(r"emerg|\bemg\b|notbrems|schnellbrems|urgence|^sb$", re.IGNORECASE)
_SERVICIO_MAXIMO = re.compile(r"^full\s*service|vollbrems|^vb$", re.IGNORECASE)
"""«SB» y «VB» son Schnellbremsung y Vollbremsung en las palancas alemanas."""
_NO_FRENA_NORMAL = re.compile(r"handle\s*off|neutral|hold|lap", re.IGNORECASE)
"""Posiciones que no son un grado de freno de servicio aunque estén más allá de él."""
_APLICAR = re.compile(r"^apply|^anlegen", re.IGNORECASE)
_AFLOJAR = re.compile(r"^release|^l[öo]sen", re.IGNORECASE)
_MANTENER = re.compile(r"^hold|^neutral|^lap", re.IGNORECASE)


@dataclass(frozen=True)
class Muesca:
    valor: float
    nombre: str


def muescas_de(mando: Mando) -> tuple[list[Muesca], list[str]]:
    """Las muescas por valor y sin repetir, y los avisos. Vacía si el mando es continuo.

    Sin muescas propias, `NumberOfNotches` son posiciones iguales de mínimo a máximo.
    """
    minimo, maximo = mando.minimo, mando.maximo
    if minimo is None or maximo is None:
        return [], [f"{mando.nombre}: sin rango en el blueprint"]
    if not mando.muescas:
        n = mando.numero_de_muescas or 0
        if n < 2:
            return [], []
        paso = (maximo - minimo) / (n - 1)
        return [Muesca(round(minimo + i * paso, 4), "") for i in range(n)], []
    avisos: list[str] = []
    salida: list[Muesca] = []
    for nombre, valor in mando.muescas:
        dentro = min(max(valor, minimo), maximo)
        if abs(dentro - valor) > TOLERANCIA:
            avisos.append(
                f"{mando.nombre}: la muesca «{nombre}» ({valor:g}) se sale del rango; "
                f"se pone en {dentro:g}"
            )
        muesca = Muesca(round(dentro, 4), nombre)
        if muesca not in salida:
            salida.append(muesca)
    return sorted(salida, key=lambda m: m.valor), list(dict.fromkeys(avisos))


def por_tiempo(muescas: list[Muesca]) -> bool:
    """Freno de impulsos: aplica o afloja mientras se mantiene (Release · Hold · Apply). Su posición
    no dice cuánto frena."""
    return all(
        any(patron.search(m.nombre) for m in muescas) for patron in (_APLICAR, _AFLOJAR, _MANTENER)
    )


def _con_nombres_internos(muescas: list[Muesca], interno: Mando | None) -> list[Muesca]:
    """Pone a las muescas sin nombre el del mando interno si los valores son los mismos (Acela:
    `VirtualBrake` sin nombres, `TrainBrakeControl` con «Suppression», «Emergency»…)."""
    if interno is None or any(m.nombre for m in muescas):
        return muescas
    suyas, _ = muescas_de(interno)
    if [m.valor for m in suyas] != [m.valor for m in muescas]:
        return muescas
    return suyas


def _pasa_de_suppression(muescas: list[Muesca], valor: float, sentido: int) -> bool:
    """Si la posición está más allá de «Suppression». En el Acela, ir de una a otra suelta el freno
    (R-07, J35): el valor no dice cuánto frena y hay que medirlo."""
    return any(
        m.nombre.lower() == "suppression" and valor * sentido > m.valor * sentido for m in muescas
    )


def _servicio_maximo(
    mando: Mando,
    muescas: list[Muesca],
    sentido: int,
    suelto: float | None,
    emergencia: float | None,
) -> float | None:
    """La posición que más frena sin ser emergencia, o `None` si no es seguro decirlo.

    Vale la muesca que se llama así. Si no hay, la última antes de la emergencia, pero solo si se
    conoce la emergencia y la palanca va a muescas: en una continua la muesca es el principio de
    una zona, no un punto.
    """
    nombrada = next((m.valor for m in muescas if _SERVICIO_MAXIMO.search(m.nombre)), None)
    if nombrada is not None:
        return None if _pasa_de_suppression(muescas, nombrada, sentido) else nombrada
    if emergencia is None or suelto is None or mando.en_muesca is False:
        return None
    frenan = [
        m.valor
        for m in muescas
        if suelto * sentido + TOLERANCIA < m.valor * sentido < emergencia * sentido - TOLERANCIA
        and not _NO_FRENA_NORMAL.search(m.nombre)
    ]
    if not frenan:
        return None
    maximo = max(frenan, key=lambda v: v * sentido)
    return None if _pasa_de_suppression(muescas, maximo, sentido) else maximo


def _freno(mando: Mando, muescas: list[Muesca], f: Funciones, medir: list[str]) -> Json:
    sentido = f.sentido_freno
    combinada = f.freno == f.traccion
    extremos = [v for v in (mando.minimo, mando.maximo) if v is not None]
    if combinada:
        suelto = f.neutro
        if suelto is None:
            medir.append(f"neutro de {mando.nombre}")
    else:
        suelto = min(extremos, key=lambda v: v * sentido) if extremos else None
    emergencia = next((m.valor for m in muescas if _EMERGENCIA.search(m.nombre)), None)
    if emergencia is None:
        medir.append(f"qué posición de {mando.nombre} es la emergencia")
    maximo = _servicio_maximo(mando, muescas, sentido, suelto, emergencia)
    if maximo is None and not por_tiempo(muescas):
        medir.append(f"servicio máximo de {mando.nombre}")
    salida: Json = {
        "control": mando.nombre,
        "sentido": sentido,
        "suelto": suelto,
        "servicio_maximo": maximo,
        "emergencia": emergencia,
        "combinada": combinada,
    }
    if por_tiempo(muescas):
        salida["por_tiempo"] = True
        salida["servicio_maximo"] = None
        medir.append(
            f"{mando.nombre} frena por tiempo, no por posición: el mando por curva no vale"
        )
    return salida


_FAMILIAS = {frenos.PROPORCIONAL: "curva", frenos.SUPPRESSION: "tuberia"}


def familia_de(freno: Json | None, interno: Mando | None) -> str | None:
    """Qué código frena este tren (R-07 § Familias): manda la palanca, y luego el mando interno."""
    if freno is None:
        return None
    if freno.get("por_tiempo"):
        return "por_tiempo"
    return _FAMILIAS.get(frenos.clasificar(interno.muescas).familia) if interno else None


def campos_de(nombres: dict[str, Mando], f: Funciones, medir: list[str]) -> Json:
    campos: Json = {campo: {"plugin": dato} for campo, dato in _DEL_PLUGIN.items()}
    if f.freno:
        campos["mando_freno"] = {"mando": f.freno}
    if f.traccion and f.traccion != f.freno:
        campos["mando_traccion"] = {"mando": f.traccion}
    for campo, candidatos in _DE_MANDOS.items():
        hallado = next(((n, k) for n, k in candidatos if n in nombres), None)
        if hallado is None:
            if campo in _NECESARIOS:
                medir.append(f"qué mando da {campo}")
            continue
        nombre, factor = hallado
        campos[campo] = {"mando": nombre}
        if factor is None:
            medir.append(f"unidad de {nombre} ({campo})")
        elif factor != 1:
            campos[campo]["factor"] = round(factor, 6)
    return campos


def paquete(lista: list[Mando], f: Funciones) -> dict[str, Json]:
    """Contenido de los tres ficheros, sin id ni vehículos (se añaden al escribir)."""
    nombres = {m.nombre: m for m in lista}  # repetido: vale el último, como en la app
    medir: list[str] = [*f.dudas]
    muescas: Json = {}
    de_mando: dict[str, list[Muesca]] = {}
    for nombre in dict.fromkeys((f.traccion, f.freno, f.dinamico, f.freno_loco, f.inversor)):
        if nombre is None:
            continue
        mando = nombres[nombre]
        suyas, avisos = muescas_de(mando)
        if nombre == f.freno and nombre != "TrainBrakeControl":
            suyas = _con_nombres_internos(suyas, nombres.get("TrainBrakeControl"))
        medir.extend(avisos)
        de_mando[nombre] = suyas
        muescas[nombre] = {
            "minimo": mando.minimo,
            "maximo": mando.maximo,
            "defecto": mando.defecto,
            # Con `RestInNotchedPosition` a falso la palanca se queda entre dos muescas.
            "continuo": not suyas or mando.en_muesca is False,
            "muescas": [{"valor": m.valor, "nombre": m.nombre} for m in suyas],
        }
    tren: Json = {"mapa_de_teclas": f.mapa, "mandos": {}}
    if f.freno:
        tren["mandos"]["freno"] = _freno(nombres[f.freno], de_mando[f.freno], f, medir)
    if f.traccion:
        tren["mandos"]["traccion"] = {
            "control": f.traccion,
            "sentido": f.sentido_traccion,
            "suelto": f.neutro if f.combinada else nombres[f.traccion].minimo,
        }
    for papel, nombre in (
        ("dinamico", f.dinamico),
        ("freno_loco", f.freno_loco),
        ("inversor", f.inversor),
        ("emergencia", f.emergencia),
    ):
        if nombre:
            tren["mandos"][papel] = {"control": nombre}
    familia = familia_de(tren["mandos"].get("freno"), nombres.get(frenos.MANDO))
    if familia is None:
        medir.append("familia de freno sin reconocer (R-07)")
    tren = {"familia": familia} | tren
    campos = campos_de(nombres, f, medir)
    tren["por_medir"] = list(dict.fromkeys([*medir, *_MEDIR_SIEMPRE]))
    return {
        "tren": tren,
        "campos": {"campos": campos},
        "muescas": {"mandos": muescas},
    }


@dataclass(frozen=True)
class Vehiculo:
    nombre: str
    blueprint: str
    funciones: Funciones
    ficheros: dict[str, Json]


def nombre_de(motor: ET.Element, ficha: str) -> str:
    """El nombre del blueprint, que es el que dice el juego. El de la ficha es el de un fichero y le
    faltan las barras: «Class 377/2» es ahí «Class 377 2»."""
    return (motor.findtext("Blueprint/*/Name") or "").strip() or ficha


def leer_vehiculo(fichero: Path, mapas: list[mt.Mapa]) -> Vehiculo:
    ficha = leer_ficha(fichero)
    xml = blueprint_xml(ficha)
    motor = ET.parse(xml).getroot()
    f = reconocer(motor, mapas, ficha.blueprint)
    return Vehiculo(nombre_de(motor, ficha.nombre), ficha.blueprint, f, paquete(mandos(xml), f))


def agrupar(vehiculos: list[Vehiculo]) -> list[list[Vehiculo]]:
    """Juntos los que darían los mismos tres ficheros."""
    grupos: dict[str, list[Vehiculo]] = {}
    for v in vehiculos:
        grupos.setdefault(json.dumps(v.ficheros, sort_keys=True), []).append(v)
    # Primero el nombre más corto: da el id y el nombre del paquete («nd» son variantes).
    return [sorted(g, key=lambda v: (len(v.nombre), v.nombre)) for g in grupos.values()]


def identificador(nombre: str) -> str:
    """`[CC] Class 323 DMS(A)` → `class_323_dms_a`."""
    sin_ruta = re.sub(r"^\s*\[[^\]]*\]\s*", "", nombre)
    ascii_ = unicodedata.normalize("NFKD", sin_ruta).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", ascii_.lower()).strip("_")


def completar(grupo: list[Vehiculo], id_: str) -> dict[str, Json]:
    """Los ficheros listos para escribir, con su cabecera."""
    salida: dict[str, Json] = {}
    for tipo, contenido in grupo[0].ficheros.items():
        cabecera: Json = {
            "esquema": f"nexus5-{tipo}/1",
            "_doc": "Generado con nexus5.herramientas.tren. No editar: se corrige en ajustes.json.",
        }
        if tipo == "tren":
            cabecera |= {
                "id": id_,
                "nombre": grupo[0].nombre,
                "vehiculos": [{"nombre": v.nombre, "blueprint": v.blueprint} for v in grupo],
            }
        salida[tipo] = cabecera | contenido
    return salida


def escribir(ficheros: dict[str, Json], carpeta: Path, *, forzar: bool = False) -> None:
    existentes = [t for t in ficheros if (carpeta / f"{t}.json").exists()]
    if existentes and not forzar:
        raise FileExistsError(f"ya hay {', '.join(existentes)} en {carpeta} (usa --forzar)")
    carpeta.mkdir(parents=True, exist_ok=True)
    for tipo, contenido in ficheros.items():
        texto = json.dumps(contenido, ensure_ascii=False, indent=2) + "\n"
        (carpeta / f"{tipo}.json").write_text(texto, encoding="utf-8", newline="\n")


def _todas(mapas: list[mt.Mapa]) -> None:
    total = 0
    con_freno = 0
    motivos: Counter[str] = Counter()
    ejemplos: dict[str, str] = {}
    for fichero in sorted(FICHAS.rglob("*.txt")):
        v = leer_vehiculo(fichero, mapas)
        if not v.funciones.con_cabina:
            continue
        total += 1
        tren = v.ficheros["tren"]
        freno: Json = tren["mandos"].get("freno", {})
        con_freno += None not in (freno.get("suelto"), freno.get("servicio_maximo")) and (
            freno.get("emergencia") is not None
        )
        for motivo in tren["por_medir"]:
            if motivo not in _MEDIR_SIEMPRE:
                motivos[motivo] += 1
                ejemplos.setdefault(motivo, v.nombre)
    print(f"{total} vehículos con cabina · {con_freno} con el freno completo")
    print("(suelto, servicio máximo y emergencia). Por medir, además de lo de siempre:")
    for motivo, n in motivos.most_common(25):
        print(f"{n:5}  {motivo}  (p. ej. {ejemplos[motivo]})")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("loco", nargs="?", help="nombre del vehículo, o parte")
    p.add_argument("--id", help="carpeta en trenes/ (por defecto, sale del nombre)")
    p.add_argument("--ver", action="store_true", help="enseñar sin escribir")
    p.add_argument("--forzar", action="store_true", help="pisar los ficheros que haya")
    p.add_argument("--todas", action="store_true", help="comprobar todas las fichas")
    args = p.parse_args(argv)
    if args.id and not re.fullmatch(r"[a-z0-9_]+", args.id):
        p.error("--id: solo minúsculas, números y _")
    if not args.loco and not args.todas:
        p.error("da un nombre o --todas")
    mapas = mt.todos()
    if args.todas:
        _todas(mapas)
        return
    buscado = args.loco.lower().replace("/", " ")  # las fichas no llevan barras
    fichas = [(leer_ficha(f).nombre, f) for f in sorted(FICHAS.rglob("*.txt"))]
    elegidas = [f for n, f in fichas if n.lower() == buscado] or [
        f for n, f in fichas if buscado in n.lower()
    ]
    grupos = agrupar([v for f in elegidas if (v := leer_vehiculo(f, mapas)).funciones.con_cabina])
    if not grupos:
        p.error(f"ningún vehículo con cabina con «{args.loco}»")
    if len(grupos) > 1:
        print(f"«{args.loco}» coge {len(grupos)} trenes distintos; da un nombre más concreto:")
        for grupo in grupos:
            print("- " + " · ".join(v.nombre for v in grupo))
        raise SystemExit(1)
    id_ = args.id or identificador(grupos[0][0].nombre)
    ficheros = completar(grupos[0], id_)
    if args.ver:
        for contenido in ficheros.values():
            print(json.dumps(contenido, ensure_ascii=False, indent=2))
        return
    carpeta = rutas.V5 / "trenes" / id_
    try:
        escribir(ficheros, carpeta, forzar=args.forzar)
    except FileExistsError as error:
        p.error(str(error))
    try:
        cargar_tren(id_)  # con los ajustes que ya tuviera
        for clave in ajustes_que_sobran(carpeta):
            print(f"El ajuste {clave} ya sobra: el fichero del juego dice lo mismo")
    except ErrorDeConfig as error:
        print(f"AVISO: no se puede cargar tal como está: {error}")
    print(f"Escrito {carpeta} ({len(grupos[0])} vehículos). Falta medir:")
    for motivo in ficheros["tren"]["por_medir"]:
        print(f"- {motivo}")


if __name__ == "__main__":
    main()
