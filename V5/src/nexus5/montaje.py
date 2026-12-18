"""Une núcleo, políticas y familia de mando para un tren (estructura.md § 7).

cargado = cargar("class323", sesion={"longitud_m": 144.2})
piezas = montar(cargado, situador_via(cargado, red, etapas))
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import pairwise
from typing import Any

from nexus5.config.capas import ConfigResuelta
from nexus5.config.carga import Cargado
from nexus5.config.tren import PaqueteTren
from nexus5.mando.curva import MandoCurva, PerfilCurva
from nexus5.nucleo.arbitro import PerfilArbitro
from nexus5.nucleo.envio import PerfilEnvio
from nexus5.nucleo.horario import PerfilHorario
from nexus5.nucleo.medidas import Campo
from nexus5.nucleo.mundo import FrenoInterno, PerfilMundo
from nexus5.nucleo.paso import FamiliaMando, Piezas, Situador
from nexus5.politicas.anden import Anden
from nexus5.politicas.avisos import Avisos
from nexus5.politicas.cartel import Cartel
from nexus5.politicas.limite import Limite
from nexus5.politicas.senal import Senal
from nexus5.situador import PerfilSituador, SituadorVia
from nexus5.via.itinerario import Etapa
from nexus5.via.red import Red


def afinar(
    muescas: Sequence[tuple[float, tuple[float, ...]]], paso: float
) -> list[tuple[float, tuple[float, ...]]]:
    """Posiciones cada `paso` entre las muescas, con el freno en proporción. Antes de la primera
    no: no se ha medido que ahí el freno siga a la palanca (J48)."""
    salida = list(muescas[:1])
    for (x0, a0), (x1, a1) in pairwise(muescas):
        trozos = max(1, round(abs(x1 - x0) / paso))
        for i in range(1, trozos):
            decels = tuple(a + (b - a) * i / trozos for a, b in zip(a0, a1, strict=True))
            salida.append((round(x0 + (x1 - x0) * i / trozos, 4), decels))
        salida.append((x1, a1))
    return salida


def _curva(c: ConfigResuelta) -> MandoCurva:
    sentido, suelto = (
        int(c.numero("tren.mandos.freno.sentido")),
        c.numero("tren.mandos.freno.suelto"),
    )
    factor = c.numero("fisica.factor_freno")
    tabla: Mapping[str, Any] = c.valor("fisica.curva.muescas")
    muescas = sorted(
        ((float(x), tuple(float(a) * factor for a in decels)) for x, decels in tabla.items()),
        key=lambda m: m[0] * sentido,
    )
    paso = c.valor("tren.mandos.freno").get("paso_fino")
    return MandoCurva(
        PerfilCurva(
            suelto=suelto,
            sentido=sentido,
            bandas_ms=tuple(float(b) for b in c.valor("fisica.curva.bandas_ms")),
            muescas=tuple(muescas if paso is None else afinar(muescas, paso)),
            enteras=frozenset(x for x, _ in muescas),
            apretar_ms3=c.numero("fisica.respuesta.apretar_ms3"),
            soltar_ms3=c.numero("fisica.respuesta.soltar_ms3"),
            a_confort_max_ms2=c.numero("frenado.decel_max_ms2"),
        )
    )


FAMILIAS = {"curva": _curva}
"""Las que V5 sabe frenar."""


def _campos(datos: Mapping[str, Any]) -> dict[str, Campo]:
    return {
        nombre: Campo(str(c.get("mando") or c["plugin"]), "mando" in c, float(c.get("factor", 1)))
        for nombre, c in datos.items()
    }


def _envio(c: ConfigResuelta) -> PerfilEnvio:
    mandos: Mapping[str, Any] = c.valor("tren.mandos")
    freno, traccion = mandos["freno"], mandos.get("traccion")
    aparte = None
    if traccion is not None and not freno["combinada"] and traccion.get("suelto") is not None:
        aparte = (str(traccion["control"]), float(traccion["suelto"]))
    return PerfilEnvio(str(freno["control"]), aparte)


def situador_via(cargado: Cargado, red: Red, etapas: Sequence[Etapa]) -> SituadorVia:
    """El que sitúa este tren en una ruta de verdad."""
    c = cargado.config
    perfil = PerfilSituador(
        c.numero("tren.parada.centro_a_punta_m"), c.numero("fisica.resistencia.coche_m")
    )
    return SituadorVia(red, etapas, perfil)


def frenos_internos(p: PaqueteTren) -> tuple[FrenoInterno, ...]:
    """Cómo se nota en este tren que frena él solo."""
    freno = p.freno
    if freno is None or freno["suelto"] is None:
        return ()
    suelto, sentido = freno["suelto"], freno["sentido"]
    return tuple(
        FrenoInterno(
            str(s["sistema"]),
            str(s["interno_mayor_que_palanca"]),
            tuple(
                sorted(
                    ((float(x) - suelto) * sentido, float(y))
                    for x, y in s.get("interno_normal", {}).items()
                )
            ),
        )
        for s in p.tren.get("seguridad", [])
    )


def montar(cargado: Cargado, situador: Situador) -> Piezas:
    """Lanza `ValueError` si falta algo para que V5 mande en ese tren."""
    if falta := cargado.tren.falta_para_mandar(FAMILIAS):
        raise ValueError(f"V5 no puede mandar en «{cargado.tren.id}»: {'; '.join(falta)}")
    c = cargado.config
    mando: FamiliaMando = FAMILIAS[str(c.valor("tren.familia"))](c)
    exceso = c.numero("frenado.exceso_limite_ms")
    return Piezas(
        campos=_campos(c.valor("campos")),
        situador=situador,
        perfil_mundo=PerfilMundo(
            c0_ms2=c.numero("fisica.resistencia.c0_ms2"),
            c2_s2_m=c.numero("fisica.resistencia.c2_s2_m"),
            pendiente_ms2_por_pct=c.numero("fisica.resistencia.pendiente_ms2_por_pct"),
            umbral_pendiente_pct=c.numero("fisica.resistencia.umbral_pendiente_pct"),
            suelto=c.numero("tren.mandos.freno.suelto"),
            sentido=int(c.numero("tren.mandos.freno.sentido")),
            seguridad=frenos_internos(cargado.tren),
        ),
        politicas=(
            Cartel(c.numero("frenado.margen_cartel_m"), exceso),
            Limite(exceso),
            Senal(c.numero("frenado.margen_senal_m")),
            Anden(c.numero("frenado.margen_parada_m")),
            Avisos(),
        ),
        perfil_arbitro=PerfilArbitro(c.numero("frenado.decel_inicio_ms2")),
        mando=mando,
        perfil_envio=_envio(c),
        perfil_horario=_horario(c),
    )


def _horario(c: ConfigResuelta) -> PerfilHorario | None:
    if c.valor("frenado.horario.activo") is not True:
        return None
    return PerfilHorario(
        tarde_s=c.numero("frenado.horario.tarde_s"),
        muy_tarde_s=c.numero("frenado.horario.muy_tarde_s"),
        histeresis_s=c.numero("frenado.horario.histeresis_s"),
        a_inicio_ms2=c.numero("frenado.decel_inicio_ms2"),
        a_inicio_tarde_ms2=c.numero("frenado.horario.decel_inicio_tarde_ms2"),
        a_inicio_muy_tarde_ms2=c.numero("frenado.horario.decel_inicio_muy_tarde_ms2"),
    )
