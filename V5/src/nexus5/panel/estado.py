"""Lo que enseña el panel: una foto de cómo va V5, lista para JSON.

El hilo del agente la cambia en cada ciclo y el del servidor la lee, los dos con el candado puesto.
Al navegador llega todo en las unidades del HUD (mph y metros) y ya decidido: la página no calcula
nada de la conducción. Aquí solo se mira: nada de esto vuelve al agente.

Adaptado de TSW6 V3 (`panel/estado.py`).
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from nexus5.nucleo.mundo import Calidad, EstadoMundo, es_rojo
from nexus5.nucleo.paso import Traza
from nexus5.nucleo.tipos import MODOS_FRENANDO, Evaluado, Modo

MPH = 0.44704
MAX_EVENTOS, MAX_PARADAS = 60, 30
MAX_PUNTOS = 600
"""De la frenada, uno cada `CADA_S`."""
CADA_S = 0.5
FRENANDO = MODOS_FRENANDO - {Modo.PARADO}
CERCA_M = 2.0
"""Parar a menos de esto del punto es parar en su sitio (A.3)."""


def _n(x: float | None, cifras: int = 1) -> float | None:
    """JSON no tiene infinito."""
    return None if x is None or not math.isfinite(x) else round(x, cifras)


def _mph(v_ms: float | None, cifras: int = 1) -> float | None:
    return None if v_ms is None else _n(v_ms / MPH, cifras)


@dataclass(frozen=True, slots=True)
class Palanca:
    """De qué a qué va la barra de la palanca."""

    suelto: float
    servicio: float

    def parte(self, x: float | None) -> float | None:
        """0 suelta, 1 servicio máximo; más de 1, emergencia; menos de 0, tracción."""
        if x is None or self.servicio == self.suelto:
            return None
        return _n((x - self.suelto) / (self.servicio - self.suelto), 3)


def falta_para_frenar(v_ms: float | None, e: Evaluado | None, a_ms2: float) -> float | None:
    """Metros hasta donde V5 empezaría a frenar para ese objetivo; `None` si no viene al caso."""
    if v_ms is None or e is None or a_ms2 <= 0:
        return None
    o = e.objetivo
    if o.a_ms2 is not None or o.mantener or v_ms <= o.v_ms:
        return None
    necesita = (v_ms**2 - o.v_ms**2) / (2 * a_ms2) + o.margen_m
    return max(0.0, o.distancia_m - necesita)


def _carteles(m: EstadoMundo) -> list[dict[str, Any]]:
    """Los que cambian el límite; el juego repite el mismo como vía y como cartel."""
    salida: list[dict[str, Any]] = []
    antes = _mph(m.limite_ms, 0)
    for c in m.medidas.carteles:
        limite = _mph(c.limite, 0)
        if limite == antes or c.distancia is None or c.distancia < 0:
            continue
        salida.append({"mph": limite, "m": _n(c.distancia, 0)})
        antes = limite
    return salida


def _senal(m: EstadoMundo) -> dict[str, Any] | None:
    """La próxima, y si está en rojo."""
    cerca = [s for s in m.medidas.senales if s.distancia is not None and s.distancia >= 0]
    s = min(cerca, key=lambda s: s.distancia or 0.0, default=None)
    if s is None:
        return None
    return {"m": _n(s.distancia, 0), "estado": s.basico, "rojo": es_rojo(s)}


@dataclass
class EstadoPanel:
    reloj: Callable[[], float] = time.monotonic
    _candado: threading.Lock = field(default_factory=threading.Lock, init=False)
    _sesion: dict[str, Any] = field(default_factory=lambda: dict[str, Any](), init=False)
    _palanca: Palanca | None = field(default=None, init=False)
    _quien: str = field(default="", init=False)
    _ahora: dict[str, Any] | None = field(default=None, init=False)
    _visto: float | None = field(default=None, init=False)
    _eventos: deque[dict[str, Any]] = field(
        default_factory=lambda: deque[dict[str, Any]](maxlen=MAX_EVENTOS), init=False
    )
    _paradas: deque[dict[str, Any]] = field(
        default_factory=lambda: deque[dict[str, Any]](maxlen=MAX_PARADAS), init=False
    )
    _frenada: dict[str, Any] | None = field(default=None, init=False)
    _punto_s: float = field(default=-math.inf, init=False)
    _anden: tuple[str, float] | None = field(default=None, init=False)
    """(nombre, margen) del último andén en el que V5 quería parar."""

    # ------------------------------------------------------------ desde el agente

    def sesion(self, datos: Mapping[str, Any], palanca: Palanca | None, nueva: bool) -> None:
        """Lo que se va sabiendo: el tren, el servicio… `nueva`: se olvida la de antes."""
        with self._candado:
            if nueva:
                self._ahora = self._frenada = self._anden = self._visto = None
                self._eventos.clear()
                self._paradas.clear()
            self._sesion = dict(datos)
            self._palanca = palanca

    def quien(self, quien: str) -> None:
        """`manda`, `mira` o `no_manda`."""
        with self._candado:
            self._quien = quien

    def evento(self, t_s: float, tipo: str, texto: str, datos: Mapping[str, Any]) -> None:
        with self._candado:
            self._eventos.appendleft({"t": _n(t_s, 0), "tipo": tipo, "texto": texto})
            parada = None if self._ahora is None else self._ahora["parada"]
            quedo = datos.get("a_fin_anden_m")
            if tipo != "parado" or parada is None or quedo is None:
                return
            nombre, margen = parada["nombre"], None
            if self._anden is not None and self._anden[0] == nombre:
                margen = self._anden[1]
            self._paradas.appendleft(
                {
                    "nombre": nombre,
                    "quedo_m": quedo,
                    "objetivo_m": _n(margen),
                    "bien": margen is not None and abs(quedo - margen) <= CERCA_M,
                    "quien": self._quien,
                }
            )

    def ciclo(self, z: Traza, a_inicio_ms2: float) -> None:
        with self._candado:
            self._visto = self.reloj()
            self._ahora = self._foto(z, a_inicio_ms2)
            self._seguir_frenada(z, a_inicio_ms2)

    # ------------------------------------------------------------ la foto

    def _foto(self, z: Traza, a_inicio_ms2: float) -> dict[str, Any]:
        m, d = z.mundo, z.decision
        p = m.situacion.parada
        g = d.ganador
        for e in d.evaluados:
            if e.objetivo.politica == "anden":
                o = e.objetivo
                self._anden = (o.clave, o.margen_m)
        coches = m.situacion.por_coche_pct

        def parte(x: float | None) -> float | None:
            return None if self._palanca is None else self._palanca.parte(x)

        objetivo = None
        if g is not None:
            o = g.objetivo
            objetivo = {
                "politica": o.politica,
                "motivo": o.motivo,
                "mph": _mph(o.v_ms, 0),
                "m": None if o.a_ms2 is not None else _n(o.distancia_m, 0),
            }
        parada = None
        if p is not None:
            parada = {
                "nombre": p.nombre,
                "m": _n(p.distancia_fin_m),
                "buena": p.calidad is Calidad.BUENA,
                "de_paso": p.de_paso,
            }
        return {
            "t": _n(z.t_s, 1),
            "v_mph": _mph(m.v_ms),
            "limite_mph": _mph(m.limite_ms, 0),
            "decel": _n(m.decel_ms2, 2),
            "pendiente": _n(sum(coches) / len(coches), 1) if coches else None,
            "modo": d.modo.value,
            "motivo": d.motivo,
            "pide": _n(d.a_ms2, 2) if d.modo in FRENANDO else None,
            "objetivo": objetivo,
            "empieza_m": _n(falta_para_frenar(m.v_ms, g, a_inicio_ms2), 0)
            if d.modo is Modo.LIBRE
            else None,
            "palanca": _n(m.palanca, 3),
            "palanca_parte": parte(m.palanca),
            "v5": _n(z.posicion, 3),
            "v5_parte": parte(z.posicion),
            "frena_el_tren": list(m.frena_el_tren),
            "parada": parada,
            "carteles": _carteles(m),
            "senal": _senal(m),
            "rojo_m": _n(m.rojo_m, 0),
            "avisos": list(z.avisos),
            "envio": z.envio.value,
            "horario": None
            if z.horario is None or z.horario.retraso_s is None
            else {
                "nivel": z.horario.nivel.value,
                "retraso_s": _n(z.horario.retraso_s, 0),
                "b3": z.horario.fuerte,
            },
        }

    def _seguir_frenada(self, z: Traza, a_inicio_ms2: float) -> None:
        """Velocidad frente a los metros que faltan, desde que V5 empieza a frenar hasta que deja
        de hacerlo. Se queda la última hasta que empieza otra."""
        m, g, f = z.mundo, z.decision.ganador, self._frenada
        sirve = z.decision.modo in FRENANDO and g is not None and g.objetivo.a_ms2 is None
        if not sirve or g is None or m.v_ms is None:
            if f is not None and f["activa"]:
                f["activa"] = False
            return
        o = g.objetivo
        clave = [o.politica, o.clave]
        if f is None or not f["activa"] or f["clave"] != clave:
            f = self._frenada = {
                "activa": True,
                "clave": clave,
                "titulo": o.clave if o.politica == "anden" else o.motivo.split(" a ")[0],
                "mph": _mph(o.v_ms, 0),
                "margen_m": _n(o.margen_m),
                "plan": self._plan(m.v_ms, o.v_ms, o.margen_m, a_inicio_ms2),
                "puntos": [],
            }
            self._punto_s = -math.inf
        puntos: list[list[float | None]] = f["puntos"]
        if 0 <= z.t_s - self._punto_s < CADA_S or len(puntos) >= MAX_PUNTOS:
            return
        self._punto_s = z.t_s
        puntos.append([_n(o.distancia_m), _mph(m.v_ms, 2)])

    @staticmethod
    def _plan(v_ms: float, v_obj_ms: float, margen_m: float, a: float) -> list[list[float | None]]:
        """La frenada para la que V5 empieza: la misma deceleración de principio a fin."""
        if a <= 0 or v_ms <= v_obj_ms:
            return []
        salida: list[list[float | None]] = []
        for i in range(41):
            v = v_obj_ms + (v_ms - v_obj_ms) * (1 - i / 40)
            metros = margen_m + (v * v - v_obj_ms**2) / (2 * a)
            salida.append([_n(metros), _mph(v, 2)])
        return salida

    # ------------------------------------------------------------ desde el servidor

    def foto(self) -> dict[str, Any]:
        with self._candado:
            frenada = self._frenada
            if frenada is not None:
                frenada = {**frenada, "puntos": list(frenada["puntos"])}
            return {
                "sesion": dict(self._sesion),
                "quien": self._quien,
                "edad_s": None if self._visto is None else _n(self.reloj() - self._visto),
                "ahora": self._ahora,
                "frenada": frenada,
                "paradas": list(self._paradas),
                "eventos": list(self._eventos),
            }
