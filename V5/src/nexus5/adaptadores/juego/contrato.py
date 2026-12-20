"""Contrato 5.2 con el plugin `NexusV5.lua` (docs/contrato-plugin.md): textos ↔ tipos.

Solo traduce: ni abre ficheros ni decide. Los ficheros los lleva `nexus5.adaptadores.juego.enlace`.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from nexus5.adaptadores.juego.pares import ENTERO_EXACTO_LUA, leer_pares
from nexus5.nucleo.lectura import CARTELES_PEDIDOS, CartelLeido, Eco, Lectura, SenalLeida

CONTRATO = "5.2"
SIN_LIMITE = 1e9
"""Por encima, el juego dice «no hay» (3,4·10³⁸, J25)."""
COMUNES = (
    *("v", "acel", "nx", "ny", "nz", "grad", "masa", "long"),
    *("hora", "esc_t", "lim_via", "lim_senal", "ms"),
    *("vigila", "avisa"),
)
MAX_LEER, MAX_ESCRIBIR, MAX_PARADAS = 60, 6, 30
VIGILA_MIN_S, VIGILA_MAX_S = 3, 30
"""Menos de 3 s no: el plugin tarda hasta 2 en leer que ya no hace falta."""


class TextoInvalido(ValueError):
    """No es un texto completo del contrato: se descarta y se espera al siguiente."""


class VersionDistinta(TextoInvalido):
    """Otra versión MAYOR: V5 no conduce."""


def _mayor(version: str) -> str:
    return version.partition(".")[0]


def _comprobar_version(pares: Mapping[str, str]) -> None:
    version = pares.get("contrato", "")
    if not version:
        raise TextoInvalido("sin versión del contrato")
    if _mayor(version) != _mayor(CONTRATO):
        raise VersionDistinta(f"el plugin habla {version} y V5, {CONTRATO}")


def _numero(texto: str | None) -> float | None:
    """`nil`, `x`, nan, infinito y «sin límite» son `None`."""
    try:
        valor = float(texto) if texto is not None else math.nan
    except ValueError:
        return None
    return valor if math.isfinite(valor) and abs(valor) < SIN_LIMITE else None


def _entero(texto: str | None) -> int | None:
    valor = _numero(texto)
    return None if valor is None else round(valor)


def _obligatorio(pares: Mapping[str, str], clave: str) -> int:
    valor = _entero(pares.get(clave))
    if valor is None:
        raise TextoInvalido(f"{clave} ilegible: {pares.get(clave)!r}")
    return valor


# ---------------------------------------------------------------- lo que escribe el plugin


@dataclass(frozen=True, slots=True)
class Saludo:
    build: str
    sesion: str
    rv: str
    config: int
    """Última generación aceptada; 0 = ninguna."""
    rechazo: str = ""
    rechazo_gen: int = 0

    def rechaza(self, gen: int) -> str:
        """Por qué el plugin no quiere la configuración `gen`; vacío si no lo ha dicho.

        `sesion` no cuenta: Python copia la sesión del saludo, así que solo puede hablar de un
        fichero de otro día."""
        return self.rechazo if self.rechazo_gen == gen and self.rechazo != "sesion" else ""


def leer_saludo(texto: str) -> Saludo:
    pares = leer_pares(texto)
    if list(pares.items())[-1:] != [("fin", "1")]:
        raise TextoInvalido("saludo incompleto (no acaba en fin:1)")
    _comprobar_version(pares)
    if not pares.get("sesion"):
        raise TextoInvalido("saludo sin sesión")
    return Saludo(
        build=pares.get("build", ""),
        sesion=pares["sesion"],
        rv=pares.get("rv", ""),
        config=_obligatorio(pares, "config"),
        rechazo=pares.get("rechazo", ""),
        rechazo_gen=_entero(pares.get("rechazo_gen")) or 0,
    )


def leer_ciclo(texto: str) -> Lectura:
    """El texto de `NexusV5_ciclo.txt`. A medias no acaba en `simt:<número>` y se descarta."""
    ultimo = texto.rstrip().rsplit("|", 1)[-1]
    if not ultimo.startswith("simt:"):
        raise TextoInvalido("ciclo incompleto (no acaba en simt)")
    pares = leer_pares(texto)
    _comprobar_version(pares)
    simt = _numero(pares.get("simt"))
    if simt is None or not pares.get("sesion"):
        raise TextoInvalido("ciclo sin simt o sin sesión")
    return Lectura(
        sesion=pares["sesion"],
        gen=_obligatorio(pares, "gen"),
        seq=_obligatorio(pares, "seq"),
        simt=simt,
        rv=pares.get("rv", ""),
        datos={clave: _numero(pares.get(clave)) for clave in COMUNES},
        mandos={k[2:]: _numero(v) for k, v in pares.items() if k.startswith("c_")},
        carteles=_carteles(pares),
        senales=_senales(pares),
        en_paradas=tuple(int(n) for n in pares.get("en_paradas", "").split("/") if n.isdigit()),
        eco=_eco(pares),
        script_err=pares.get("script_err", ""),
        errores=_entero(pares.get("error_n")) or 0,
    )


def _carteles(pares: Mapping[str, str]) -> tuple[CartelLeido, ...]:
    lista: list[CartelLeido] = []
    while (tipo := _entero(pares.get(f"l{(i := len(lista) + 1)}_t"))) is not None:
        limite, distancia = _numero(pares.get(f"l{i}_v")), _numero(pares.get(f"l{i}_d"))
        lista.append(CartelLeido(tipo, limite, distancia))
    return tuple(lista)


def _senales(pares: Mapping[str, str]) -> tuple[SenalLeida, ...]:
    lista: list[SenalLeida] = []
    while (resultado := _entero(pares.get(f"s{(i := len(lista) + 1)}_r"))) is not None:
        basico, pro = _entero(pares.get(f"s{i}_e")), _entero(pares.get(f"s{i}_p"))
        lista.append(SenalLeida(resultado, basico, pro, _numero(pares.get(f"s{i}_d"))))
    return tuple(lista)


def _eco(pares: Mapping[str, str]) -> Eco:
    seq, rechazada = _entero(pares.get("orden_seq")), _entero(pares.get("orden_rech"))
    antes = pares.get("orden_antes", "")
    return Eco(
        seq=-1 if seq is None else seq,
        t=None if seq in (None, -1) else _numero(pares.get("orden_t")),
        antes=tuple(_numero(v) for v in antes.split("/")) if antes else (),
        rechazada=-1 if rechazada is None else rechazada,
        motivo=pares.get("orden_motivo", ""),
    )


# ---------------------------------------------------------------- lo que escribe Python


def _entre(nombre: str, valor: int, minimo: int, maximo: int) -> None:
    if not minimo <= valor <= maximo:
        raise ValueError(f"{nombre}: {valor} fuera de {minimo}–{maximo}")


def _limpio(que: str, texto: str, prohibidos: str) -> None:
    if not texto or any(c in texto for c in prohibidos):
        raise ValueError(f"{que} no válido para el contrato: {texto!r}")


def _valor(x: float) -> str:
    if not math.isfinite(x):
        raise ValueError(f"valor de mando no válido: {x}")
    return f"{round(x, 4) + 0.0:g}"


@dataclass(frozen=True, slots=True)
class Rango:
    """Hasta dónde puede mover el plugin un mando: de suelto a servicio máximo."""

    mando: str
    minimo: float
    maximo: float


@dataclass(frozen=True, slots=True)
class Config:
    sesion: str
    gen: int
    leer: tuple[str, ...]
    escribir: tuple[Rango, ...] = ()
    servicio: str = ""
    paradas: tuple[str, ...] = ()
    cada: int = 3
    """Llamadas a `getdata()` por ciclo. Hay una por fotograma: con 3 salen 10 ciclos por segundo a
    30 FPS y 20 a 60. Con 5 eran solo 6,5 (2026-12-12)."""
    carteles: int = CARTELES_PEDIDOS
    senales: int = 4
    vigila_s: int = 0
    """Si pasa este tiempo sin una orden, el plugin pone `reposo` él solo (5.1). 0 = no vigila.
    Es para quien da tracción. Uno viejo no lo entiende y no manda `vigila` en el ciclo."""
    reposo: tuple[tuple[str, float], ...] = ()
    """(mando, valor), en el orden en que se mueven."""
    avisa: tuple[str, ...] = ()
    """Los mandos que, al moverlos, hay que decírselo al script de la locomotora (5.2): si no, no
    hacen nada. El ciclo lo confirma con `avisa`; uno viejo no lo entiende y no lo manda."""

    def __post_init__(self) -> None:
        _limpio("sesión", self.sesion, "|\r\n")
        _entre("gen", self.gen, 1, ENTERO_EXACTO_LUA - 1)
        _entre("cada", self.cada, 1, 60)
        _entre("carteles", self.carteles, 0, 10)
        _entre("señales", self.senales, 0, 10)
        _entre("mandos que leer", len(self.leer), 0, MAX_LEER)
        _entre("mandos que escribir", len(self.escribir), 0, MAX_ESCRIBIR)
        _entre("paradas", len(self.paradas), 0, MAX_PARADAS)
        for mando in self.leer:
            _limpio("mando", mando, "|:\r\n")
        for r in self.escribir:
            if r.mando not in self.leer:
                raise ValueError(f"{r.mando}: para confirmar las órdenes hay que leerlo también")
            if not r.minimo <= r.maximo:
                raise ValueError(f"{r.mando}: rango al revés ({r.minimo} a {r.maximo})")
        if self.vigila_s:
            _entre("segundos de vigilancia", self.vigila_s, VIGILA_MIN_S, VIGILA_MAX_S)
        if bool(self.vigila_s) != bool(self.reposo):
            raise ValueError("vigilar necesita saber en qué dejar los mandos, y al revés")
        rangos = {r.mando: r for r in self.escribir}
        for mando, valor in self.reposo:
            r = rangos.get(mando)
            if r is None or not r.minimo <= valor <= r.maximo:
                raise ValueError(f"{mando}: el reposo {valor:g} no está en lo que se puede mover")
        for mando in self.avisa:
            if mando not in rangos:
                raise ValueError(f"{mando}: se avisa de un mando que no se puede mover")
        if self.paradas:
            _limpio("servicio", self.servicio, "|\r\n")
        for parada in self.paradas:
            _limpio("parada", parada, "|\r\n")


def texto_config(config: Config) -> str:
    lineas = [
        f"contrato:{CONTRATO}",
        f"sesion:{config.sesion}",
        f"gen:{config.gen}",
        f"cada:{config.cada}",
        f"carteles:{config.carteles}",
        f"senales:{config.senales}",
        *(f"leer:{m}" for m in config.leer),
        *(f"escribir:{_valor(r.minimo)}/{_valor(r.maximo)}/{r.mando}" for r in config.escribir),
    ]
    if config.vigila_s:
        lineas.append(f"vigila:{config.vigila_s}")
        lineas += [f"reposo:{_valor(valor)}/{mando}" for mando, valor in config.reposo]
    lineas += [f"avisa:{mando}" for mando in config.avisa]
    if config.paradas:
        lineas += [f"servicio:{config.servicio}", *(f"parada:{p}" for p in config.paradas)]
    return "\n".join([*lineas, "fin:1"]) + "\n"


@dataclass(frozen=True, slots=True)
class OrdenTexto:
    """Una orden lista para el plugin. Los mandos se mueven en el orden del diccionario."""

    sesion: str
    gen: int
    seq: int
    caduca: float
    """`simt` a partir del cual ya no se aplica."""
    mandos: Mapping[str, float]

    def __post_init__(self) -> None:
        _limpio("sesión", self.sesion, "|\r\n")
        _entre("gen", self.gen, 1, ENTERO_EXACTO_LUA - 1)
        _entre("seq", self.seq, 1, ENTERO_EXACTO_LUA - 1)
        if not self.mandos:
            raise ValueError("una orden necesita al menos un mando")
        for mando in self.mandos:
            _limpio("mando", mando, "|:\r\n")


def texto_orden(orden: OrdenTexto) -> str:
    partes = [
        f"contrato:{CONTRATO}",
        f"sesion:{orden.sesion}",
        f"gen:{orden.gen}",
        f"seq:{orden.seq}",
        f"caduca:{orden.caduca:.3f}",
        *(f"{mando}:{_valor(valor)}" for mando, valor in orden.mandos.items()),
    ]
    return "|".join([*partes, "fin:1"])
