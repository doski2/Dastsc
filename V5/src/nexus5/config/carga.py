"""La configuración de una sesión (estructura.md § 8).

sesión → formación → tren → ruta → usuario → valores por defecto

cargado = cargar("class323", sesion={"longitud_m": 144.2, "masa_t": 264.0})
cargado.config.numero("frenado.margen_parada_m"), cargado.avisos
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from nexus5.config.capas import Aporte, Capa, ConfigResuelta, resolver
from nexus5.config.defecto import DEFECTO
from nexus5.config.errores import ErrorDeConfig
from nexus5.config.esquemas import RAIZ, Json, leer_json, leer_toml
from nexus5.config.tren import PaqueteTren, cargar_tren


@dataclass(frozen=True, slots=True)
class Cargado:
    config: ConfigResuelta
    tren: PaqueteTren
    formacion: str | None
    avisos: tuple[str, ...]
    """Lo que no impide seguir, pero hay que enseñar en el panel y el log."""


def elegir_formacion(formaciones: Json, longitud_m: float, masa_t: float | None) -> str | None:
    """La formación con esa longitud; si empatan, la de esa masa. `None` si no está clara."""

    def dentro(rango: list[float] | None, x: float | None) -> bool:
        return rango is not None and x is not None and rango[0] <= x <= rango[1]

    candidatas = [n for n, f in formaciones.items() if dentro(f["longitud_m"], longitud_m)]
    if len(candidatas) > 1:
        candidatas = [n for n in candidatas if dentro(formaciones[n].get("masa_t"), masa_t)]
    return candidatas[0] if len(candidatas) == 1 else None


def buscar_ruta(carpeta_del_juego: str, raiz: Path = RAIZ) -> tuple[Path, Json] | None:
    """El `ruta.json` de una ruta del juego, si tiene: solo existe para corregir algo medido."""
    halladas: list[tuple[Path, Json]] = []
    for f in sorted((raiz / "rutas").glob("*/ruta.json")):
        datos = leer_json(f, "ruta")
        if datos["id"] != f.parent.name:
            raise ErrorDeConfig(f, "id", f"«{datos['id']}» no es el de su carpeta")
        if datos["carpeta"] == carpeta_del_juego.lower():
            halladas.append((f, datos))
    if len(halladas) > 1:
        raise ErrorDeConfig(halladas[1][0], "carpeta", f"ya está en {halladas[0][0]}")
    return halladas[0] if halladas else None


def preferencia(clave: str, raiz: Path = RAIZ) -> float:
    """Un número que no depende del tren: el de `usuario.toml` o el de por defecto."""
    claves = leer_json(RAIZ / "esquemas" / "claves.json", "claves")["claves"]
    aportes = [Aporte(Capa.DEFECTO, None, DEFECTO)]
    f = raiz / "config" / "usuario.toml"
    if f.exists():
        datos = {k: v for k, v in leer_toml(f, "usuario").items() if k != "esquema"}
        aportes.append(Aporte(Capa.USUARIO, str(f), datos))
    return resolver(aportes, claves).numero(clave)


def cargar(
    tren: str,
    ruta: str | None = None,
    sesion: Mapping[str, object] | None = None,
    raiz: Path = RAIZ,
) -> Cargado:
    """La configuración de una sesión. `ruta`: el identificador de la ruta en el juego."""
    claves = leer_json(RAIZ / "esquemas" / "claves.json", "claves")["claves"]
    aportes = [Aporte(Capa.DEFECTO, None, DEFECTO)]
    avisos: list[str] = []

    def aportar(capa: Capa, fichero: Path | None, datos: Mapping[str, object]) -> None:
        limpio = {k: v for k, v in datos.items() if k != "esquema"}
        aportes.append(Aporte(capa, None if fichero is None else str(fichero), limpio))

    f_usuario = raiz / "config" / "usuario.toml"
    if f_usuario.exists():
        aportar(Capa.USUARIO, f_usuario, leer_toml(f_usuario, "usuario"))
    if ruta is not None and (hallada := buscar_ruta(ruta, raiz)) is not None:
        aportar(Capa.RUTA, hallada[0], {"ruta": hallada[1]})

    p = cargar_tren(tren, raiz)
    aportar(Capa.TREN, p.carpeta, {"tren": p.tren, "campos": p.campos, "muescas": p.muescas})
    if p.fisica is not None:
        aportar(Capa.TREN, p.carpeta / "fisica.json", {"fisica": p.fisica})

    formacion: str | None = None
    datos_sesion = dict(sesion or {})
    longitud, masa = datos_sesion.get("longitud_m"), datos_sesion.get("masa_t")
    if isinstance(longitud, int | float):
        masa_t = float(masa) if isinstance(masa, int | float) else None
        formacion = elegir_formacion(p.formaciones, float(longitud), masa_t)
        if formacion is None:
            avisos.append(f"formación de {longitud:g} m sin medir: se usa la física base")
        else:
            cambios = p.formaciones[formacion].get("fisica", {})
            aportar(Capa.FORMACION, p.carpeta / "formaciones.json", {"fisica": cambios})
    if datos_sesion:
        aportar(Capa.SESION, None, {"sesion": datos_sesion})
    return Cargado(resolver(aportes, claves), p, formacion, tuple(avisos))
