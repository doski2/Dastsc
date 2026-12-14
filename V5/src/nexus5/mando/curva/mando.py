"""Mando por curva: deceleración → muesca (arquitectura.md § 7.1).

1. Lo que tiene que poner el freno es lo pedido menos lo que ya frenan el rodar y la cuesta.
2. Se elige la muesca más suave que llega, o la posición intermedia si la palanca se queda en ella
   (`paso_fino` en el tren). Para subir se deja pasar un poco, y para bajar hace falta
   que la de abajo sobre: así la palanca no baila cuando lo pedido cae entre dos muescas.
3. Cuánto frena de verdad cada muesca se corrige con lo medido, cuando el freno ya ha hecho todo su
   efecto. Lo aprendido vale para las frenadas siguientes.
4. En `libre`, si el freno es de V5, se suelta. Parado no se toca: lo suelta el jugador (0007, A2).
5. Nunca afloja un freno que ha puesto el jugador, y menos una emergencia.

Nunca da tracción: ninguna posición de la curva pasa de `suelto`. Parte de TSW6 V3
(`mando/curva/mando.py`), que tiene una palanca casi continua y
corrige lo pedido en vez de la curva.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from nexus5.nucleo.mundo import EstadoMundo
from nexus5.nucleo.tipos import Capacidad, Decision, Modo

TOLERANCIA = 0.01
SUBIR = 1.15
"""Se sube de muesca si hace falta más que esto por la que hay."""
BAJAR = 1.0
"""Se baja si la de abajo, por esto, ya basta."""
EMPEZAR = 1.02
SUBIR_FINO, BAJAR_FINO, EMPEZAR_FINO = 1.05, 1.0, 0.85
"""Lo mismo cuando la palanca se queda entre muescas. Se pide algo más de lo justo: entre muescas
enteras la reserva sale sola, y sin ella un freno algo más flojo de lo medido no llega a un rojo
cuesta abajo (batería, sesión 34)."""
JUSTO = 1.1
"""Si el árbitro pide empezar con lo justo (`Decision.justo`): la frenada final se empieza cuando ya
casi basta el freno más suave, y uno más fuerte haría soltar otra vez."""
ENTRE_CAMBIOS_S = 2.0
"""Tiempo mínimo entre dos cambios, salvo para apurar o soltar."""
ORDEN_S = 0.15
"""De escribir la orden a que se mueve la palanca (eco medido: 140–156 ms)."""
ORDEN_PERDIDA_S = 1.0
ESTABLE_S = 0.8
"""Con el freno ya quieto, lo que se espera antes de fiarse de lo medido."""
TAU_CORREGIR_S = 2.0
FACTOR_MIN, FACTOR_MAX = 0.7, 1.3
"""Más allá, la física está mal y no se arregla corrigiendo."""
V_CORREGIR_MS = 1.5
V_PARADO_MS = 0.1


@dataclass(frozen=True, slots=True)
class PerfilCurva:
    suelto: float
    sentido: int
    bandas_ms: tuple[float, ...]
    muescas: tuple[tuple[float, tuple[float, ...]], ...]
    """(posición, m/s² en cada banda), de menos a más freno y sin la de soltar. Puede llevar
    posiciones entre dos muescas, si la palanca se queda en ellas."""
    apretar_ms3: float
    soltar_ms3: float
    a_confort_max_ms2: float
    """Se planifica con la muesca más fuerte que no pasa de aquí."""
    enteras: frozenset[float] | None = None
    """Las muescas de verdad, para planificar solo con ellas (0007, A5); `None`, todas."""

    def frena(self, i: int, v_ms: float) -> float:
        """Lo que frena la muesca `i` a esa velocidad; −1 es suelto."""
        if i < 0:
            return 0.0
        xs, ys = self.bandas_ms, self.muescas[i][1]
        if v_ms <= xs[0]:
            return ys[0]
        for k in range(1, len(xs)):
            if v_ms <= xs[k]:
                parte = (v_ms - xs[k - 1]) / (xs[k] - xs[k - 1])
                return ys[k - 1] + parte * (ys[k] - ys[k - 1])
        return ys[-1]

    def muesca(self, palanca: float) -> int:
        """La muesca en la que está la palanca, o la anterior si está entre dos."""
        pide = (palanca - self.suelto) * self.sentido + TOLERANCIA
        return sum((x - self.suelto) * self.sentido <= pide for x, _ in self.muescas) - 1

    def posicion(self, i: int) -> float:
        return self.suelto if i < 0 else self.muescas[i][0]


@dataclass(frozen=True, slots=True)
class MemoriaCurva:
    muesca: int | None = None
    """La que ha pedido V5; `None` si la palanca no es suya."""
    cambio_s: float = -1e9
    freno_ms2: float = 0.0
    """Lo que se calcula que frena ahora, sin corregir."""
    quieto_s: float = 0.0
    """Cuánto lleva el freno sin cambiar."""
    factor: float = 1.0
    """Cuánto frena de verdad respecto a `fisica.json`."""


def seguir(mundo: EstadoMundo, m: MemoriaCurva, p: PerfilCurva) -> MemoriaCurva:
    """Por dónde va el freno, y el factor si ya se puede medir."""
    if mundo.palanca is None:
        return m
    v, dt, i = mundo.v_ms or 0.0, mundo.dt_s, p.muesca(mundo.palanca)
    hasta = p.frena(i, v)
    if dt is None:
        return replace(m, freno_ms2=hasta, quieto_s=0.0)
    if hasta > m.freno_ms2:
        freno = min(hasta, m.freno_ms2 + p.apretar_ms3 * dt)
    else:
        freno = max(hasta, m.freno_ms2 - p.soltar_ms3 * dt)
    quieto = m.quieto_s + dt if abs(freno - m.freno_ms2) < 1e-3 and freno == hasta else 0.0
    factor, medida = m.factor, mundo.decel_ms2
    sirve = i >= 0 and quieto >= ESTABLE_S and v >= V_CORREGIR_MS and medida is not None
    if sirve and medida is not None and not mundo.frena_el_tren:
        visto = (medida - mundo.resistencia_ms2) / freno
        visto = min(max(visto, FACTOR_MIN), FACTOR_MAX)
        factor += min(dt / TAU_CORREGIR_S, 1.0) * (visto - factor)
    return replace(m, freno_ms2=freno, quieto_s=quieto, factor=factor)


@dataclass(frozen=True, slots=True)
class MandoCurva:
    """La familia tal como la usa `nucleo.paso`."""

    perfil: PerfilCurva

    def al_empezar(self) -> MemoriaCurva:
        return MemoriaCurva()

    def _confort(self, v_ms: float) -> int:
        p = self.perfil
        valen = [
            i
            for i, (x, _) in enumerate(p.muescas)
            if (p.enteras is None or x in p.enteras) and p.frena(i, v_ms) <= p.a_confort_max_ms2
        ]
        return max(valen, default=0)

    def _aprieta_mas(self, palanca: float | None, posicion: float) -> bool:
        """¿Frena más la palanca, tal como está, que esa posición? Cuenta también la emergencia."""
        return palanca is not None and (palanca - posicion) * self.perfil.sentido > TOLERANCIA

    def capacidad(self, mundo: EstadoMundo, memoria: MemoriaCurva) -> Capacidad:
        p, v, libre = self.perfil, mundo.v_ms or 0.0, mundo.resistencia_ms2
        m = seguir(mundo, memoria, p)
        confort = p.frena(self._confort(v), v)
        puesta = p.muesca(mundo.palanca) if mundo.palanca is not None else -1
        # Durante la mitad de lo que tarda en cambiar, el tren sigue como está: quita la misma
        # velocidad que la rampa entera.
        hasta = p.frena(m.muesca, v) if m.muesca is not None and m.muesca >= 0 else confort
        ritmo = p.apretar_ms3 if hasta >= m.freno_ms2 else p.soltar_ms3
        retardo = abs(hasta - m.freno_ms2) / (2 * ritmo)
        if m.muesca != puesta:
            retardo += ORDEN_S
        # La frenada final va con el freno más suave: el retardo hasta él es más corto, y con el
        # de la frenada normal empezaba antes de tiempo y soltaba enseguida (sesión 40).
        suave = p.frena(0, v)
        ritmo_suave = p.apretar_ms3 if suave >= m.freno_ms2 else p.soltar_ms3
        retardo_suave = abs(suave - m.freno_ms2) / (2 * ritmo_suave)
        if not m.muesca == puesta == 0:
            retardo_suave += ORDEN_S
        medida = mundo.decel_ms2 if mundo.decel_ms2 is not None else libre
        return Capacidad(
            a_minima_ms2=p.frena(0, v) * m.factor + libre,
            a_confort_ms2=confort * m.factor + libre,
            a_max_ms2=p.frena(len(p.muescas) - 1, v) * m.factor + libre,
            retardo_s=retardo,
            retardo_minima_s=retardo_suave,
            a_ahora_ms2=m.freno_ms2 * m.factor + libre if m.freno_ms2 > 0 else medida,
            frena_otro=m.muesca is None and puesta >= 0,
            cuesta_adelante_ms2=mundo.cuesta_adelante_ms2,
        )

    def mandar(
        self, decision: Decision, mundo: EstadoMundo, memoria: MemoriaCurva
    ) -> tuple[float | None, MemoriaCurva]:
        p = self.perfil
        m = seguir(mundo, memoria, p)
        if decision.modo is Modo.CEDER:
            # Si frena el tren, se recuerda dónde dejó V5 la palanca para quitar después su freno.
            mas = m.muesca is not None and self._aprieta_mas(mundo.palanca, p.posicion(m.muesca))
            if mundo.frena_el_tren and not (mas and mundo.t_s - m.cambio_s > ORDEN_PERDIDA_S):
                return None, m
            return None, replace(m, muesca=None)
        if decision.modo is Modo.SIN_DATOS or decision.a_ms2 is None:
            return (None if m.muesca is None else p.posicion(m.muesca)), m
        puesta = p.muesca(mundo.palanca) if mundo.palanca is not None else -1
        if decision.modo is Modo.LIBRE:
            parado = (mundo.v_ms or 0.0) < V_PARADO_MS
            if m.muesca is None or parado or (m.muesca == -1 and puesta == -1):
                return None, replace(m, muesca=None)
            if m.muesca == -1:
                return p.suelto, m
            if m.muesca != puesta and mundo.t_s - m.cambio_s > ORDEN_PERDIDA_S:
                # No está donde la dejó V5: la ha movido el jugador mientras V5 no mandaba.
                return None, replace(m, muesca=None)
            return p.suelto, replace(m, muesca=-1, cambio_s=mundo.t_s)
        if decision.modo is Modo.PARADO:
            return (None if m.muesca is None else p.posicion(m.muesca)), m
        i = self._elegir(decision, mundo, m, puesta)
        if m.muesca is None and self._aprieta_mas(mundo.palanca, p.posicion(i)):
            return None, m  # el jugador ya frena más: V5 no le afloja el freno
        if i != m.muesca:
            m = replace(m, muesca=i, cambio_s=mundo.t_s)
        return p.posicion(i), m

    def _elegir(self, decision: Decision, mundo: EstadoMundo, m: MemoriaCurva, puesta: int) -> int:
        p, v = self.perfil, mundo.v_ms or 0.0
        assert decision.a_ms2 is not None
        pedido = (decision.a_ms2 - mundo.resistencia_ms2) / m.factor
        apura = decision.modo in (Modo.APURAR, Modo.NO_LLEGA)
        tope = len(p.muescas) - 1 if apura or decision.fuerte else self._confort(v)

        def la_que_llega(holgura: float) -> int:
            for i in range(tope + 1):
                if p.frena(i, v) * holgura >= pedido:
                    return i
            return tope

        ahora = m.muesca if m.muesca is not None else puesta
        fino = p.enteras is not None and len(p.muescas) > len(p.enteras)
        if ahora < 0:
            return la_que_llega(JUSTO if decision.justo else EMPEZAR_FINO if fino else EMPEZAR)
        sube = la_que_llega(SUBIR_FINO if fino else SUBIR)
        baja = la_que_llega(BAJAR_FINO if fino else BAJAR)
        i = sube if sube > ahora else min(baja, ahora)
        reciente = mundo.t_s - m.cambio_s < ENTRE_CAMBIOS_S
        return ahora if reciente and not (apura and i > ahora) else i
