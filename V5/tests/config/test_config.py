"""Configuración: esquemas, ajustes, ficheros que cuadran y capas (estructura.md § 3 y § 8)."""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from nexus5.config.capas import Aporte, Capa, resolver
from nexus5.config.carga import cargar, elegir_formacion
from nexus5.config.errores import ErrorDeConfig
from nexus5.config.esquemas import RAIZ, leer_json, leer_toml
from nexus5.config.tren import Nivel, ajustes_que_sobran, cargar_tren, ids, indice, reconocer

Json = dict[str, Any]
CROSS_CITY = "00000098-0000-0000-0000-000000002021"
FISICA: Json = {
    "esquema": "nexus5-fisica/1",
    "familia": "curva",
    "respuesta": {"apretar_ms3": 0.6, "soltar_ms3": 0.3},
    "resistencia": {
        "c0_ms2": 0.01,
        "c2_s2_m": 0.0,
        "pendiente_ms2_por_pct": 0.098,
        "umbral_pendiente_pct": 0.75,
        "coche_m": 24,
    },
    "curva": {
        "bandas_ms": [0, 20],
        "muescas": {"-0.25": [0.3, 0.3], "-0.5": [0.6, 0.6], "-0.75": [0.9, 1.0]},
    },
}


@pytest.fixture
def raiz(tmp_path: Path) -> Path:
    """Una copia de la 323 que cada test estropea a su manera."""
    generados = shutil.ignore_patterns("fisica.json", "formaciones.json")
    origen = RAIZ / "trenes" / "class323"
    shutil.copytree(origen, tmp_path / "trenes" / "class323", ignore=generados)
    return tmp_path


def escribir(raiz: Path, nombre: str, datos: Json) -> None:
    f = raiz / "trenes" / "class323" / nombre
    f.write_text(json.dumps(datos), encoding="utf-8")


def cambiar(raiz: Path, nombre: str, cambio: Callable[[Json], object]) -> None:
    f = raiz / "trenes" / "class323" / nombre
    datos = json.loads(f.read_text(encoding="utf-8"))
    cambio(datos)
    escribir(raiz, nombre, datos)


def ajustar(raiz: Path, **claves: object) -> None:
    lista = [
        {"clave": k.replace("__", "."), "valor": v, "motivo": "test", "fuente": "test"}
        for k, v in claves.items()
    ]
    escribir(raiz, "ajustes.json", {"esquema": "nexus5-ajustes/1", "ajustes": lista})


def falla(raiz: Path, clave: str | None, motivo: str) -> None:
    with pytest.raises(ErrorDeConfig, match=re.escape(motivo)) as e:
        cargar_tren("class323", raiz)
    assert e.value.clave == clave
    assert e.value.fichero is not None


# ---------------------------------------------------------------- lo que hay en el repositorio


def test_todos_los_trenes_del_repositorio_cargan() -> None:
    assert "class323" in set(ids())
    for id_tren in ids():
        cargar(id_tren)
    assert leer_toml(RAIZ / "config" / "usuario.toml", "usuario")


def test_la_323_tiene_lo_medido_hasta_ahora() -> None:
    p = cargar_tren("class323")
    assert p.tren["parada"]["centro_a_punta_m"] == 12.0
    assert "TrainBrakeControl" in p.mandos_que_leer()  # lo pide el ajuste de seguridad
    assert ajustes_que_sobran(p.carpeta) == []


def test_la_377_tiene_todo_para_mandar() -> None:
    p = cargar_tren("class377_2")
    assert p.falta_para_mandar(["curva"]) == []
    assert p.tren["parada"]["centro_a_punta_m"] == 10.0
    assert p.tren["seguridad"][0]["interno_normal"]["-0.5"] == 0.6


def test_la_143_manda() -> None:
    """Freno y tracción en palancas distintas: la primera así (Fase 5)."""
    p = cargar_tren("class143")
    assert p.falta_para_mandar(["curva"]) == []
    assert p.tren["parada"]["centro_a_punta_m"] == 7.5
    assert p.avisar == ("VirtualBrake",), "sin avisar, el freno no entra (J56)"
    assert p.tren["mandos"]["freno"]["combinada"] is False
    assert {"VirtualBrake", "VirtualThrottle", "TrainBrakeControl"} <= set(p.mandos_que_leer())
    assert reconocer(["RSC", "RivieraLine", "Class 143 DMS FGW"]) == "class143"


def test_el_freno_interno_normal_tiene_que_cuadrar_con_la_palanca(raiz: Path) -> None:
    def poner(**normal: float) -> None:
        marcas = {k.replace("m", "-").replace("_", "."): v for k, v in normal.items()}
        regla = {"sistema": "x", "interno_mayor_que_palanca": "Y", "interno_normal": marcas}
        ajustar(raiz, tren__seguridad=[regla])

    clave = "tren.seguridad.interno_normal"
    poner(m0_5=0.6)
    falla(raiz, clave, "falta la del servicio máximo")
    poner(m0_5=0.6, m0_75=0.5)
    falla(raiz, f"{clave}.-0.75", "tiene que marcar más que la anterior")
    poner(m0_75=0.9, **{"0_5": 0.3})
    falla(raiz, f"{clave}.0.5", "no es una posición de freno")


def test_reconoce_el_tren_por_lo_que_dice_la_dll() -> None:
    assert reconocer(["DTG", "CrossCity", "[CC] Class 323 DMS(B)"]) == "class323"
    assert reconocer(["DTG", "Otro", "[CC] Class 323 DMS(B)"]) is None
    assert reconocer([""]) is None


def test_reconoce_un_vehiculo_renombrado_por_el_escenario(raiz: Path) -> None:
    assert reconocer(["RSC", "RivieraLine", "Class 143 DMSL"]) == "class143"
    assert reconocer(["RSC", "RivieraLine", "Class 143 DMSL FGW"]) == "class143"
    assert reconocer(["RSC", "RivieraLine", "Class 143"]) is None
    f = raiz / "trenes" / "class143" / "ajustes.json"
    if not f.exists():
        shutil.copytree(RAIZ / "trenes" / "class143", f.parent)
    f.write_text(f.read_text("utf-8").replace("Class143_DMSL.bin", "Otro.bin"), "utf-8")
    with pytest.raises(ErrorDeConfig, match="no está en tren"):
        cargar_tren("class143", raiz)


def test_reconoce_el_tren_sin_el_prefijo_si_no_hay_duda(raiz: Path) -> None:
    assert reconocer(["DTG", "CrossCity", "Class 323 DMS(B)"], raiz) == "class323"
    otro = raiz / "trenes" / "otro"
    shutil.copytree(raiz / "trenes" / "class323", otro)
    f = otro / "tren.json"
    f.write_text(f.read_text(encoding="utf-8").replace("[CC]", "[ZZ]"), encoding="utf-8")
    assert reconocer(["DTG", "CrossCity", "Class 323 DMS(B)"], raiz) is None
    assert reconocer(["DTG", "CrossCity", "[ZZ] Class 323 DMS(B)"], raiz) == "otro"


# ---------------------------------------------------------------- ficheros mal hechos


def test_clave_desconocida(raiz: Path) -> None:
    cambiar(raiz, "tren.json", lambda d: d["mandos"]["freno"].update(maximo=-0.75))
    falla(raiz, "mandos.freno", "clave desconocida: «maximo»")


def test_falta_una_clave(raiz: Path) -> None:
    cambiar(raiz, "tren.json", lambda d: d.pop("familia"))
    falla(raiz, None, "falta «familia»")


def test_esquema_de_otra_version(raiz: Path) -> None:
    cambiar(raiz, "muescas.json", lambda d: d.update(esquema="nexus5-muescas/0"))
    falla(raiz, None, "no existe ese esquema")


@pytest.mark.parametrize(
    ("texto", "motivo"),
    [
        ('{"esquema": "nexus5-tren/1", "esquema": "nexus5-tren/1"}', "clave repetida"),
        ("{", "JSON mal formado"),
        ("[]", "no es un objeto"),
        ('{"esquema": "nexus5-campos/1"}', "se esperaba nexus5-tren"),
        ('{"esquema": "nexus5-tren/1", "parada": {"centro_a_punta_m": NaN}}', "no es finito"),
    ],
)
def test_json_que_no_vale(tmp_path: Path, texto: str, motivo: str) -> None:
    f = tmp_path / "tren.json"
    f.write_text(texto, encoding="utf-8")
    with pytest.raises(ErrorDeConfig, match=motivo):
        leer_json(f, "tren")


# ---------------------------------------------------------------- ajustes


def test_un_ajuste_corrige_lo_generado(raiz: Path) -> None:
    ajustar(raiz, tren__mandos__freno__servicio_maximo=-0.5)
    p = cargar_tren("class323", raiz)
    assert p.freno is not None
    assert p.freno["servicio_maximo"] == -0.5
    assert "parada.centro_a_punta_m sin medir" in p.falta_para_mandar(["curva"])


def test_avisa_de_un_ajuste_que_sobra(raiz: Path) -> None:
    ajustar(raiz, tren__mandos__freno__servicio_maximo=-0.75, tren__parada__centro_a_punta_m=12.0)
    sobran = ajustes_que_sobran(raiz / "trenes" / "class323")
    assert sobran == ["tren.mandos.freno.servicio_maximo"]


def test_un_ajuste_se_valida_y_no_cambia_que_tren_es(raiz: Path) -> None:
    ajustar(raiz, tren__parada={"centro_a_punta_m": -3})
    falla(raiz, "parada.centro_a_punta_m", "fuera de rango")
    ajustar(raiz, tren__id="otro")
    falla(raiz, "tren.id", "no se puede ajustar")
    ajustar(raiz, tren__familia__x=1)
    falla(raiz, "tren.familia.x", "pasa por un valor que no es un objeto")


# ---------------------------------------------------------------- que los ficheros cuadren


def test_el_servicio_maximo_es_una_muesca_y_nunca_la_emergencia(raiz: Path) -> None:
    ajustar(raiz, tren__mandos__freno__servicio_maximo=-0.6)
    falla(raiz, "mandos.freno.servicio_maximo", "no es una posición de ThrottleAndBrake")
    ajustar(raiz, tren__mandos__freno__servicio_maximo=-1.0)
    falla(raiz, "mandos.freno.emergencia", "tiene que frenar más que «servicio_maximo»")
    ajustar(raiz, tren__mandos__freno__servicio_maximo=0.25)
    falla(raiz, "mandos.freno.servicio_maximo", "tiene que frenar más que «suelto»")


def test_el_freno_esta_en_muescas_y_en_campos(raiz: Path) -> None:
    ajustar(raiz, campos__mando_freno={"mando": "Otro"})
    falla(raiz, "campos.mando_freno", "tiene que ser ThrottleAndBrake")
    ajustar(raiz, tren__mandos__freno__control="Otro")
    falla(raiz, "mandos.freno.control", "no está en muescas.json")


def test_para_mandar_hace_falta_fisica_y_que_exista_su_familia(raiz: Path) -> None:
    sin_fisica = cargar_tren("class323", raiz)
    assert sin_fisica.falta_para_mandar(["curva"]) == ["sin fisica.json"]
    assert sin_fisica.nivel(["curva"]) is Nivel.MIRA
    escribir(raiz, "fisica.json", FISICA)
    p = cargar_tren("class323", raiz)
    assert p.nivel(["curva"]) is Nivel.MANDA
    assert p.falta_para_mandar([]) == ["V5 todavía no sabe frenar la familia «curva»"]


@pytest.mark.parametrize(
    ("muescas", "clave", "motivo"),
    [
        ({"-0.75": [0.9]}, "-0.75", "1 valores para 2 bandas"),
        ({"-0.5": [0.6, 0.6]}, None, "falta la del servicio máximo"),
        ({"-0.5": [0.9, 0.9], "-0.75": [0.8, 1.0]}, "-0.75", "más que la muesca anterior"),
        ({"-0.6": [0.9, 0.9], "-0.75": [1.0, 1.0]}, "-0.6", "no es una posición"),
        ({"-0.75": [0.9, 0.9], "-1.0": [1.2, 1.2]}, "-1.0", "no está entre suelto y servicio"),
    ],
)
def test_fisica_que_no_cuadra(raiz: Path, muescas: Json, clave: str | None, motivo: str) -> None:
    curva = {"bandas_ms": [0, 20], "muescas": muescas}
    escribir(raiz, "fisica.json", FISICA | {"curva": curva})
    falla(raiz, "curva.muescas" + (f".{clave}" if clave else ""), motivo)


def test_el_mismo_vehiculo_en_dos_trenes_es_un_error(raiz: Path) -> None:
    shutil.copytree(raiz / "trenes" / "class323", raiz / "trenes" / "copia")
    with pytest.raises(ErrorDeConfig, match="ya está en «class323»"):
        indice(raiz)
    with pytest.raises(ErrorDeConfig, match="no es el de su carpeta"):
        cargar_tren("copia", raiz)


# ---------------------------------------------------------------- capas


def test_cada_valor_dice_de_donde_sale(raiz: Path) -> None:
    (raiz / "config").mkdir()
    # Con BOM, como lo guarda a veces el Bloc de notas, y con una sección vacía.
    usuario = '﻿esquema = "nexus5-usuario/1"\n[frenado]\nmargen_parada_m = 3\n[panel]\n'
    (raiz / "config" / "usuario.toml").write_text(usuario, encoding="utf-8")
    c = cargar("class323", raiz=raiz, sesion={"longitud_m": 144.2, "masa_t": 264.0})
    assert c.config.numero("frenado.margen_parada_m") == 3
    assert c.config.origen("frenado.margen_parada_m").capa is Capa.USUARIO
    assert c.config.origen("frenado.margen_senal_m").capa is Capa.DEFECTO
    assert c.config.origen("tren.familia").capa is Capa.TREN
    assert c.config.numero("sesion.longitud_m") == 144.2
    assert c.formacion is None
    assert c.avisos == ("formación de 144.2 m sin medir: se usa la física base",)
    with pytest.raises(TypeError):
        c.config.valores["tren"] = 1  # pyright: ignore[reportIndexIssue]
    with pytest.raises(KeyError, match="no_existe"):
        c.config.valor("frenado.no_existe")


def test_la_formacion_solo_cambia_el_factor(raiz: Path) -> None:
    escribir(raiz, "fisica.json", FISICA)
    formaciones: Json = {
        "una": {"longitud_m": [70, 75]},
        "doble": {"longitud_m": [140, 148], "fisica": {"factor_freno": 0.95}},
    }
    datos: Json = {"esquema": "nexus5-formaciones/1", "formaciones": formaciones}
    escribir(raiz, "formaciones.json", datos)
    doble = cargar("class323", raiz=raiz, sesion={"longitud_m": 144.2})
    assert (doble.formacion, doble.avisos) == ("doble", ())
    assert doble.config.numero("fisica.factor_freno") == 0.95
    assert doble.config.valor("fisica.curva.muescas")["-0.75"] == (0.9, 1.0)
    una = cargar("class323", raiz=raiz, sesion={"longitud_m": 72.0})
    assert una.formacion == "una"
    assert una.config.numero("fisica.factor_freno") == 1.0


def test_si_dos_formaciones_miden_lo_mismo_decide_la_masa() -> None:
    f = {
        "vacia": {"longitud_m": [100, 110], "masa_t": [100, 150]},
        "llena": {"longitud_m": [100, 110], "masa_t": [151, 250]},
    }
    assert elegir_formacion(f, 105, 200) == "llena"
    assert elegir_formacion(f, 105, None) is None


def test_una_preferencia_no_puede_pisar_la_fisica() -> None:
    claves = leer_json(RAIZ / "esquemas" / "claves.json", "claves")["claves"]
    pisa = Aporte(Capa.USUARIO, "usuario.toml", {"fisica": {"factor_freno": 2.0}})
    with pytest.raises(ErrorDeConfig, match="la capa «usuario» no puede definirla"):
        resolver([pisa], claves)
    with pytest.raises(ErrorDeConfig, match="sin declarar"):
        resolver([Aporte(Capa.DEFECTO, None, {"inventada": 1})], claves)


def test_una_ruta_solo_si_tiene_algo_medido(raiz: Path) -> None:
    assert cargar("class323", CROSS_CITY, raiz=raiz).config.valores.get("ruta") is None
    f = raiz / "rutas" / "cross_city" / "ruta.json"
    f.parent.mkdir(parents=True)
    datos: Json = {
        "esquema": "nexus5-ruta/1",
        "id": "cross_city",
        "carpeta": CROSS_CITY,
        "nombre": "Birmingham Cross City",
        "andenes": {"Andén 1. Norte": {"ajuste_parada_m": -3.0, "motivo": "test"}},
    }
    f.write_text(json.dumps(datos), encoding="utf-8")
    andenes = cargar("class323", CROSS_CITY, raiz=raiz).config.valor("ruta.andenes")
    assert andenes["Andén 1. Norte"]["ajuste_parada_m"] == -3.0
    assert cargar("class323", "otra", raiz=raiz).config.valores.get("ruta") is None
