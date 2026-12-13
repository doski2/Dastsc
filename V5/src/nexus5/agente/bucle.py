"""El proceso en vivo: lee cada ciclo, decide y lo apunta. Solo mueve el freno si se le pide.

**Mirando** (lo normal) no puede mover nada, y no solo porque este programa no quiera: la
configuración que recibe el plugin no lleva ningún mando en `escribir`, así que rechazaría cualquier
orden (contrato § 5).

**Mandando** (`Entorno.manda`), el plugin acepta la palanca de freno de suelto a servicio máximo:
nunca la emergencia ni la tracción. V5 deja de mandar, y la palanca se queda donde está:

- con la tecla, y otra pulsación se la devuelve;
- con el fichero `PARAR`, o si V5 falla: ya no vuelve a mandar, y se quita el permiso al plugin.

Cada sesión del plugin (un escenario, una cabina) empieza de cero:

1. los primeros ciclos dicen qué vehículo es, su longitud y a qué hora empezó el escenario;
2. con el tren ya hay configuración, y V5 mira carteles, límites y señales;
3. cuando se sabe el escenario y está leída la ruta, también los andenes.
"""

from __future__ import annotations

import contextlib
import math
import time
import traceback
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from nexus5.adaptadores.ficheros.sesion import Registro
from nexus5.adaptadores.juego.contrato import CONTRATO, Config, OrdenTexto, Rango, Saludo
from nexus5.adaptadores.juego.reconocer import Huella, SinEscenario
from nexus5.agente.narrador import Evento, Narrador, redondo, resumen
from nexus5.agente.parar import Peticion
from nexus5.agente.preparar import Viaje
from nexus5.config.capas import ConfigResuelta
from nexus5.config.carga import Cargado, cargar
from nexus5.config.errores import ErrorDeConfig
from nexus5.config.tren import reconocer
from nexus5.montaje import FAMILIAS, montar, situador_via
from nexus5.nucleo.envio import EstadoEnvio
from nexus5.nucleo.lectura import Lectura
from nexus5.nucleo.paso import Memoria, Piezas, Traza, paso, retomar, sin_mandar
from nexus5.nucleo.tipos import Modo, Orden
from nexus5.panel.estado import Palanca
from nexus5.situador import SinSituar
from nexus5.via.itinerario import Etapa

MIRAR_SALUDO_S = 1.0
OTRA_VEZ_LOCO_S = 2.0
INTENTOS_LOCO = 10
ESPERA_CICLOS = 2000
"""Sin saber el tren después de tantos ciclos, la carpeta se llama «desconocido»."""

ANDANDO_MS = 0.5
MAX_OTRAS = 5
"""Si otro programa insiste más, no se pelea con él."""
MIN_CICLOS = 50
"""Unos 3 s. Al cambiar de cabina el juego pasa un instante por otros vehículos: no se guardan."""


class Fuente(Protocol):
    """De dónde salen los ciclos: `Enlace`, o una captura."""

    crudo: str

    def saludo(self) -> Saludo | None: ...

    def ciclo(self) -> Lectura | None: ...

    def configurar(self, config: Config) -> None: ...

    def ordenar(self, orden: OrdenTexto) -> None: ...


class Lanzador(Protocol):
    def __call__[T](self, trabajo: Callable[[], T], /) -> Future[T]: ...


@dataclass(frozen=True, slots=True)
class Entorno:
    """Lo de fuera que necesita el agente; en los tests, de mentira."""

    fuente: Fuente
    loco: Callable[[], Sequence[str]]
    """Proveedor, producto y nombre del vehículo; vacío si aún no hay."""
    viaje: Callable[[Huella], Viaje]
    """`SinEscenario` si no se sabe cuál es."""
    lanzar: Lanzador
    sesiones: Path
    decir: Callable[[str], None] = print
    tren: str | None = None
    """El id del tren, si lo ha dicho el usuario."""
    con_huella: bool = True
    """`False` si el usuario ha dicho el escenario: no hay que esperar a saber la hora."""
    manda: bool = False
    """V5 mueve el freno. Solo si el usuario lo ha pedido al arrancar."""
    parar: Callable[[], Peticion | None] = lambda: None
    """Lo que pide el usuario sobre la palanca; se mira en cada vuelta."""
    pitar: Callable[[], None] = lambda: None
    """Para lo que hay que saber sin mirar la consola."""
    panel: Pantalla | None = None


class Pantalla(Protocol):
    """El panel: solo mira. Si falla, se apaga y V5 sigue."""

    def sesion(self, datos: Mapping[str, Any], palanca: Palanca | None, nueva: bool) -> None: ...

    def quien(self, quien: str) -> None: ...

    def evento(self, t_s: float, tipo: str, texto: str, datos: Mapping[str, Any]) -> None: ...

    def ciclo(self, z: Traza, a_inicio_ms2: float) -> None: ...


Apunte = tuple[str, dict[str, Any], float]


@dataclass
class Sesion:
    """Todo lo de una sesión del plugin."""

    id: str
    empezada: datetime
    narrador: Narrador = field(default_factory=Narrador)
    # Qué tren es
    loco: Future[Sequence[str]] | None = None
    loco_desde: float = 0.0
    intentos_loco: int = 0
    cargado: Cargado | None = None
    sin_tren: bool = False
    """Ya se sabe que V5 no conoce este tren: solo graba."""
    # Qué escenario
    buscando: Future[Viaje] | None = None
    viaje: Viaje | None = None
    sin_viaje: bool = False
    # Decidir
    piezas: Piezas | None = None
    memoria: Memoria | None = None
    fallo: bool = False
    frena: bool = False
    """En el último ciclo la palanca la llevaba V5."""
    alarma: bool = False
    # El plugin
    config: Config | None = None
    """La última enviada."""
    resuelta: int = 0
    """Última generación aceptada, o rechazada sin remedio."""
    otras_configs: int = 0
    """Veces que otro programa ha configurado el plugin."""
    mirado: float = 0.0
    """`simt` de la última vez que se miró el saludo."""
    # Apuntar
    registro: Registro | None = None
    pendientes: list[Apunte] = field(default_factory=lambda: list[Apunte]())
    """Lo leído antes de saber cómo se llama la carpeta."""
    apuntado: int | None = None
    """Último segundo que tiene su línea en el log de conducción."""
    t_s: float = 0.0
    seq: int = -1
    ciclos: int = 0


def _config_json(config: ConfigResuelta) -> dict[str, Any]:
    """Cada valor con la capa de la que sale. Las claves van como listas: algunas llevan puntos."""
    valores: dict[str, Any] = {}
    for clave, origen in sorted(config.origenes.items()):
        x: Any = config.valores
        for parte in clave:
            x = x[parte]
        valores["/".join(clave)] = [x, origen.capa.value]
    return valores


def _etapa_json(e: Etapa) -> dict[str, Any]:
    return {
        "nombre": e.parada.nombre,
        "paso": e.parada.paso,
        "anden_m": None if e.anden is None else redondo(e.anden.longitud, 1),
    }


class Agente:
    def __init__(self, entorno: Entorno) -> None:
        self.e = entorno
        self.s: Sesion | None = None
        self.permiso = entorno.manda
        """Se pierde para siempre con el fichero `PARAR` o con un fallo."""
        self.en_pausa = False
        """La tecla: V5 no manda hasta que se vuelva a pulsar."""
        self.panel = entorno.panel
        self._al_panel(lambda _: None)

    @property
    def manda(self) -> bool:
        return self.permiso and not self.en_pausa

    # ------------------------------------------------------------ un ciclo

    def vuelta(self) -> bool:
        """Atiende lo que pida el usuario y el ciclo nuevo, si lo hay."""
        if (peticion := self.e.parar()) is not None:
            self._pedido(peticion)
        lectura = self.e.fuente.ciclo()
        if lectura is None:
            return False
        antes = time.perf_counter()
        s = self._sesion_de(lectura)
        s.t_s, s.seq, s.ciclos = lectura.simt, lectura.seq, s.ciclos + 1
        if s.cargado is None and not s.sin_tren:
            self._tren(s, lectura)
        self._escenario(s, lectura)
        self._confirmar_config(s, lectura)
        traza = self._decidir(s, lectura)
        datos: dict[str, Any] = {"linea": self.e.fuente.crudo}
        if traza is not None:
            datos["v5"] = resumen(traza)
            if self.permiso:
                datos["manda"], datos["envio"] = self.manda, traza.envio.value
                if self.manda and traza.orden is not None:
                    datos["orden"] = [traza.orden.seq, *map(list, traza.orden.mandos)]
            s.narrador.manda = self.manda
            for evento in s.narrador.contar(traza):
                self._evento(s, evento)
            self._alarma(s, traza)
            assert s.piezas is not None
            a_inicio = s.piezas.perfil_arbitro.a_inicio_ms2
            self._al_panel(lambda p: p.ciclo(traza, a_inicio))
            if (segundo := int(traza.t_s)) != s.apuntado:
                s.apuntado = segundo
                self._apuntar(s, "conduccion", datos["v5"])
        datos["ms"] = round((time.perf_counter() - antes) * 1000, 2)
        self._apuntar(s, "tecnico", datos)
        return True

    def cerrar(self) -> None:
        """Acaba la sesión y deja los logs completos."""
        s, self.s = self.s, None
        if s is None:
            return
        self._contar(s, "fin", f"fin de la sesión: {s.ciclos} ciclos")
        if self.permiso and s.frena:
            self.e.decir("          ¡Ojo! V5 estaba frenando: la palanca se queda donde está.")
        if s.ciclos >= MIN_CICLOS:
            self._abrir_registro(s).cerrar()

    def _sesion_de(self, lectura: Lectura) -> Sesion:
        s = self.s
        if s is not None and s.id == lectura.sesion:
            if lectura.simt >= s.t_s and lectura.seq > s.seq:
                return s
            # El mismo nombre y el tiempo hacia atrás: no es la misma partida (contrato § 9).
            self._contar(s, "vuelta_atras", "el tiempo del juego ha ido hacia atrás")
        self.cerrar()
        self.s = s = Sesion(lectura.sesion, datetime.now(), t_s=lectura.simt)
        saludo = self.e.fuente.saludo()
        if saludo is not None and saludo.sesion == lectura.sesion:
            s.resuelta = saludo.config
        self._presentar(s, nueva=True)
        self._contar(s, "inicio", f"sesión nueva, vehículo {lectura.rv}")
        return s

    def _decidir(self, s: Sesion, lectura: Lectura) -> Traza | None:
        # Sin configuración aceptada faltan los mandos y los carteles.
        if s.piezas is None or s.memoria is None or s.fallo or lectura.gen == 0:
            return None
        try:
            memoria, orden, traza = paso(s.memoria, lectura, s.piezas)
            if orden is not None and self.manda:
                self._ordenar(s, lectura, orden)
        except Exception as e:
            s.fallo = True
            texto = f"V5 ha fallado y deja de decidir; sigue grabando: {e!r}"
            self._contar(s, "fallo", texto, detalle=traceback.format_exc())
            self._sin_permiso()
            return None
        s.memoria = memoria if self.manda else sin_mandar(memoria)
        s.frena = self.manda and traza.posicion is not None
        return traza

    # ------------------------------------------------------------ la palanca

    def _ordenar(self, s: Sesion, lectura: Lectura, orden: Orden) -> None:
        """Con la configuración que el plugin tiene ahora: si está cambiando, la rechaza y el núcleo
        la repite."""
        texto = OrdenTexto(s.id, lectura.gen, orden.seq, orden.caduca_s, dict(orden.mandos))
        # Si el plugin tiene el fichero abierto demasiado rato, Windows no deja escribir. El núcleo
        # ve que la orden no llega y la repite.
        with contextlib.suppress(OSError):
            self.e.fuente.ordenar(texto)

    def _pedido(self, peticion: Peticion) -> None:
        if not self.permiso:
            return
        if not peticion.alterna:
            self._avisar("para", f"V5 ya no manda ({peticion.motivo}). La palanca es tuya.")
            self._sin_permiso()
            return
        self.en_pausa = not self.en_pausa
        if self.en_pausa:
            self._avisar("pausa", f"V5 suelta la palanca ({peticion.motivo}): es tuya.")
            return
        if self.s is not None and self.s.memoria is not None and self.s.piezas is not None:
            self.s.memoria = retomar(self.s.memoria, self.s.piezas)
        self._avisar("vuelve", f"V5 vuelve a mandar ({peticion.motivo}).")

    def _avisar(self, tipo: str, texto: str) -> None:
        self.e.pitar()
        if self.s is None:
            self.e.decir(f"          {texto}")
        else:
            self._contar(self.s, tipo, texto)

    def _sin_permiso(self) -> None:
        """Para siempre. También se le quita al plugin, por si acaso."""
        if not self.permiso:
            return
        self.permiso = False
        self.e.pitar()
        s = self.s
        if s is None:
            return
        self._contar(s, "sin_mando", "¡V5 no manda! El freno se queda como está: llévalo tú.")
        s.frena = False
        if s.config is not None:
            c = s.config
            self._configurar(s, c.leer, c.servicio, c.paradas)

    def _alarma(self, s: Sesion, traza: Traza) -> None:
        """Pita una vez cuando V5 manda y no puede con la frenada, la palanca no le responde o frena
        el propio tren. Parado no: con las puertas abiertas se retiene solo (R-08)."""
        andando = (traza.mundo.v_ms or 0.0) > ANDANDO_MS
        mal = self.manda and (
            traza.decision.modo is Modo.NO_LLEGA
            or traza.envio is EstadoEnvio.PERDIDA
            or (andando and bool(traza.mundo.frena_el_tren))
        )
        if mal and not s.alarma:
            self.e.pitar()
        s.alarma = mal

    def _rangos(self) -> tuple[Rango, ...]:
        """Lo que el plugin deja mover: el freno hasta el servicio máximo y, si va en otra palanca,
        la tracción solo a 0 (C3)."""
        s = self.s
        if not self.permiso or s is None or s.piezas is None or s.cargado is None:
            return ()
        freno = s.cargado.tren.freno
        assert freno is not None  # `piezas` solo existe si se sabe frenar
        rangos = [Rango(freno["control"], *sorted((freno["suelto"], freno["servicio_maximo"])))]
        if (traccion := s.piezas.perfil_envio.traccion) is not None:
            rangos.append(Rango(traccion[0], traccion[1], traccion[1]))
        return tuple(rangos)

    # ------------------------------------------------------------ qué tren es

    def _tren(self, s: Sesion, lectura: Lectura) -> None:
        longitud, masa = lectura.datos.get("long"), lectura.datos.get("masa")
        id_tren = self.e.tren or self._preguntar_loco(s)
        if id_tren is None or longitud is None:
            return
        sesion: dict[str, object] = {"longitud_m": longitud}
        if masa is not None:
            sesion["masa_t"] = masa
        try:
            s.cargado = cargar(id_tren, sesion=sesion)
        except ErrorDeConfig as e:
            s.sin_tren = True
            self._contar(s, "fallo", f"configuración de {id_tren}: {e}")
            return
        nombre = s.cargado.tren.tren["nombre"]
        self._contar(s, "tren", f"tren: {nombre}, {longitud:.0f} m", tren=id_tren)
        self._presentar(s)
        for aviso in s.cargado.avisos:
            self._contar(s, "aviso", aviso)
        if falta := s.cargado.tren.falta_para_mandar(FAMILIAS):
            self._contar(s, "aviso", f"V5 no sabe frenar este tren: {'; '.join(falta)}")
        else:
            s.piezas = montar(s.cargado, SinSituar())
            s.memoria = Memoria.al_empezar(s.piezas)
        self._configurar(s, s.cargado.tren.mandos_que_leer())
        self._escribir_sesion(s)

    def _preguntar_loco(self, s: Sesion) -> str | None:
        """El id del tren según la DLL; `None` mientras no se sepa."""
        if s.loco is None:
            if s.intentos_loco and 0 <= s.t_s - s.loco_desde < OTRA_VEZ_LOCO_S:
                return None
            s.loco, s.loco_desde = self.e.lanzar(self.e.loco), s.t_s
            s.intentos_loco += 1
        if not s.loco.done():
            return None
        error = s.loco.exception()
        nombre = () if error is not None else tuple(s.loco.result())
        if (id_tren := reconocer(nombre)) is not None:
            return id_tren
        s.loco = None
        if len(nombre) == 3 or s.intentos_loco >= INTENTOS_LOCO:
            s.sin_tren = True
            que = " / ".join(nombre) or (repr(error) if error else "la DLL no dice cuál es")
            self._contar(s, "sin_tren", f"V5 no conoce este tren, solo graba: {que}")
        return None  # la DLL puede tardar un poco en saberlo: se le vuelve a preguntar

    # ------------------------------------------------------------ qué escenario es

    def _escenario(self, s: Sesion, lectura: Lectura) -> None:
        if s.viaje is not None or s.sin_viaje:
            return
        d = lectura.datos
        hora, esc_t = d.get("hora"), d.get("esc_t")
        if s.buscando is None:
            if hora is not None and esc_t is not None:
                huella = Huella.de(hora, esc_t, lectura.rv, d.get("nx"), d.get("nz"))
            elif not self.e.con_huella:
                huella = Huella(math.nan, lectura.rv)
            else:
                return
            s.buscando = self.e.lanzar(lambda: self.e.viaje(huella))
        if not s.buscando.done() or s.cargado is None:
            return
        error = s.buscando.exception()
        if error is None:
            self._poner_viaje(s, s.cargado, s.buscando.result())
            return
        s.sin_viaje = True
        que = str(error) if isinstance(error, SinEscenario) else repr(error)
        self._contar(s, "sin_escenario", f"V5 no sabe qué escenario es, así que sin andenes: {que}")

    def _poner_viaje(self, s: Sesion, cargado: Cargado, viaje: Viaje) -> None:
        s.viaje = viaje
        s.cargado = cargar(cargado.tren.id, viaje.ruta, dict(cargado.config.valor("sesion")))
        n = sum(not e.parada.paso for e in viaje.etapas)
        texto = f"servicio: {viaje.nombre}, {n} paradas"
        self._contar(s, "escenario", texto, carpeta=viaje.escenario.name)
        self._presentar(s)
        for nombre in viaje.sin_marcador():
            texto = f"{nombre}: la ruta no dice dónde está el andén; la parada es tuya"
            self._contar(s, "aviso", texto)
        if s.memoria is not None:
            situador = situador_via(s.cargado, viaje.red, viaje.etapas)
            s.piezas = montar(s.cargado, situador)
            s.memoria = replace(s.memoria, situador=situador.al_empezar())
        paradas = viaje.para_el_plugin()
        if s.config is not None and paradas and viaje.nombre and not set(viaje.nombre) & set("|\n"):
            self._configurar(s, s.config.leer, viaje.nombre, paradas)
        self._escribir_sesion(s)

    # ------------------------------------------------------------ la configuración del plugin

    def _configurar(
        self, s: Sesion, leer: Sequence[str], servicio: str = "", paradas: tuple[str, ...] = ()
    ) -> None:
        """Sin permiso para mandar no lleva `escribir`: el plugin rechazaría cualquier orden."""
        gen = (s.resuelta if s.config is None else s.config.gen) + 1
        rangos = tuple(r for r in self._rangos() if r.mando in leer)
        s.config = Config(s.id, gen, tuple(leer), rangos, servicio, paradas)
        self.e.fuente.configurar(s.config)

    def _confirmar_config(self, s: Sesion, lectura: Lectura) -> None:
        """Si el plugin la rechaza porque le falta un mando, se le quita y se manda otra vez."""
        c = s.config
        if c is not None and lectura.gen > c.gen and s.otras_configs < MAX_OTRAS:
            self._recuperar(s, lectura.gen, c)
            return
        if c is None or s.resuelta >= c.gen:
            return
        if lectura.gen == c.gen:
            s.resuelta = c.gen
            return
        if 0 <= lectura.simt - s.mirado < MIRAR_SALUDO_S:
            return
        s.mirado = lectura.simt
        saludo = self.e.fuente.saludo()
        if saludo is None or saludo.sesion != s.id or not (motivo := saludo.rechaza(c.gen)):
            return
        que, _, mando = motivo.partition(":")
        if que == "no_existe" and mando in c.leer:
            self._contar(s, "aviso", f"este vehículo no tiene {mando}: se sigue sin él")
            self._configurar(s, [m for m in c.leer if m != mando], c.servicio, c.paradas)
            return
        s.resuelta = c.gen
        self._contar(s, "fallo", f"el plugin rechaza la configuración: {motivo}")

    def _recuperar(self, s: Sesion, gen: int, c: Config) -> None:
        """Otro programa ha configurado el plugin: se vuelve a poner lo de V5. Sin esto, el plugin
        rechaza las órdenes y V5 acaba dejando de mandar (2026-12-13)."""
        s.otras_configs += 1
        s.resuelta = gen
        s.config = replace(c, gen=gen)
        self._contar(s, "aviso", "otro programa ha cambiado el plugin: V5 vuelve a configurarlo")
        self._configurar(s, c.leer, c.servicio, c.paradas)
        if s.memoria is not None and s.piezas is not None and s.memoria.envio.perdida:
            s.memoria = retomar(s.memoria, s.piezas)

    # ------------------------------------------------------------ el panel

    def _al_panel(self, que: Callable[[Pantalla], None]) -> None:
        if self.panel is None:
            return
        try:
            self.panel.quien(self._quien())
            que(self.panel)
        except Exception as e:
            self.panel = None
            self.e.decir(f"          El panel ha fallado y se apaga; V5 sigue: {e!r}")

    def _quien(self) -> str:
        if not self.e.manda:
            return "mira"
        if not self.permiso:
            return "no_manda"
        return "pausa" if self.en_pausa else "manda"

    def _presentar(self, s: Sesion, nueva: bool = False) -> None:
        datos: dict[str, Any] = {}
        palanca: Palanca | None = None
        if s.cargado is not None:
            datos["tren"] = s.cargado.tren.tren["nombre"]
            freno = s.cargado.tren.freno
            if freno is not None and None not in (freno["suelto"], freno["servicio_maximo"]):
                palanca = Palanca(freno["suelto"], freno["servicio_maximo"])
        if s.viaje is not None:
            datos["servicio"] = s.viaje.nombre
        self._al_panel(lambda p: p.sesion(datos, palanca, nueva))

    # ------------------------------------------------------------ apuntar

    def _contar(self, s: Sesion, tipo: str, texto: str, **datos: Any) -> None:
        self._evento(s, Evento(s.t_s, tipo, texto, datos))

    def _evento(self, s: Sesion, evento: Evento) -> None:
        self._apuntar(s, "conduccion", evento.a_json())
        self.e.decir(f"{evento.t_s:8.1f}  {evento.texto}")
        self._al_panel(lambda p: p.evento(evento.t_s, evento.tipo, evento.texto, evento.datos))

    def _apuntar(self, s: Sesion, donde: str, datos: dict[str, Any]) -> None:
        s.pendientes.append((donde, datos, s.t_s))
        se_sabe = s.cargado is not None or s.sin_tren or len(s.pendientes) > ESPERA_CICLOS
        if s.registro is None and not (se_sabe and s.ciclos >= MIN_CICLOS):
            return
        registro = self._abrir_registro(s)
        for a, d, t in s.pendientes:
            if a == "tecnico":
                registro.tecnico(d, t)
            else:
                registro.conduccion(d)
        s.pendientes.clear()

    def _abrir_registro(self, s: Sesion) -> Registro:
        if s.registro is None:
            tren = "desconocido" if s.cargado is None else s.cargado.tren.id
            base = f"{s.empezada:%Y%m%dT%H%M%S}_{tren}"
            carpeta, n = self.e.sesiones / base, 1
            while carpeta.exists():
                n += 1
                carpeta = self.e.sesiones / f"{base}_{n}"
            s.registro = Registro(carpeta)
            self._escribir_sesion(s)
        return s.registro

    def _escribir_sesion(self, s: Sesion) -> None:
        if s.registro is None:
            return
        datos: dict[str, Any] = {
            "esquema": "nexus5-sesion/1",
            "modo": "mandar" if self.e.manda else "mirar",
            "contrato": CONTRATO,
            "sesion": s.id,
            "empezada": s.empezada.isoformat(timespec="seconds"),
        }
        if s.cargado is not None:
            datos["tren"], datos["formacion"] = s.cargado.tren.id, s.cargado.formacion
        if s.viaje is not None:
            datos["ruta"], datos["escenario"] = s.viaje.ruta, s.viaje.escenario.name
            datos["servicio"] = s.viaje.nombre
            datos["paradas"] = [_etapa_json(e) for e in s.viaje.etapas]
        if s.cargado is not None:
            datos["config"] = _config_json(s.cargado.config)
        s.registro.sesion(datos)
