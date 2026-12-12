"""Una orden por cambio, y la palanca para el jugador si la toca (§§ 6 y 7.3)."""

from __future__ import annotations

from nexus5.nucleo.cesion import MemoriaCesion, ceder, movida
from nexus5.nucleo.envio import EstadoEnvio, MemoriaEnvio, PerfilEnvio, enviar
from nexus5.nucleo.lectura import Eco
from nexus5.nucleo.tipos import Decision, Evaluado, Modo, Objetivo

P = PerfilEnvio("Freno")


def test_una_orden_y_se_confirma_con_el_eco() -> None:
    orden, estado, m = enviar(-0.5, 0.0, Eco(), 10.0, MemoriaEnvio(), P)
    assert orden is not None
    assert (orden.seq, orden.caduca_s, orden.mandos) == (1, 11.0, (("Freno", -0.5),))
    assert estado is EstadoEnvio.NUEVA
    orden, estado, m = enviar(-0.5, 0.0, Eco(), 10.1, m, P)
    assert (orden, estado) == (None, EstadoEnvio.ESPERA)
    orden, estado, m = enviar(-0.5, -0.5, Eco(1, 10.1, (0.0,)), 10.2, m, P)
    assert (orden, estado) == (None, EstadoEnvio.CONFIRMADA)
    # Confirmada, no se vuelve a mandar nunca.
    assert enviar(-0.5, -0.5, Eco(1), 60.0, m, P)[0] is None


def test_sin_confirmar_se_repite_tres_veces_y_se_rinde() -> None:
    m, ordenes, t, estado = MemoriaEnvio(), 0, 0.0, EstadoEnvio.NADA
    for _ in range(100):
        orden, estado, m = enviar(-0.5, 0.0, Eco(), t, m, P)
        ordenes += orden is not None
        t += 0.1
    assert (ordenes, estado) == (4, EstadoEnvio.PERDIDA)


def test_un_rechazo_se_repite_sin_esperar() -> None:
    m = MemoriaEnvio(seq=5, posicion=-0.5, t_s=10.0)
    orden, estado, _ = enviar(-0.5, 0.0, Eco(rechazada=5, motivo="caducada"), 10.1, m, P)
    assert orden is not None
    assert (orden.seq, estado) == (6, EstadoEnvio.REPETIDA)


def test_el_numero_sigue_al_del_plugin_si_v5_arranca_a_medias() -> None:
    orden, _, _ = enviar(-0.5, 0.0, Eco(seq=41, rechazada=43), 0.0, MemoriaEnvio(), P)
    assert orden is not None
    assert orden.seq == 44


def test_si_la_palanca_ya_esta_ahi_no_hace_falta_orden() -> None:
    orden, estado, m = enviar(-0.5, -0.5, Eco(), 0.0, MemoriaEnvio(), P)
    assert (orden, estado, m.posicion) == (None, EstadoEnvio.CONFIRMADA, -0.5)


def test_con_dos_palancas_corta_la_traccion_solo_al_empezar() -> None:
    p = PerfilEnvio("Freno", ("Gas", 0.0))
    orden, _, m = enviar(0.2, 0.0, Eco(), 0.0, MemoriaEnvio(), p)
    assert orden is not None
    assert orden.mandos == (("Gas", 0.0), ("Freno", 0.2))
    orden, _, _ = enviar(0.4, 0.2, Eco(1), 5.0, m, p)
    assert orden is not None
    assert orden.mandos == (("Freno", 0.4),)


# ---------------------------------------------------------------- el jugador

LLEVA = MemoriaEnvio(seq=3, posicion=-0.5, confirmada=True)
ANDEN = Objetivo("anden", "Duddeston", "Duddeston", distancia_m=300.0)


def frenar(o: Objetivo = ANDEN, a: float = 0.5) -> Decision:
    return Decision(Modo.FRENAR, a, o.motivo, (Evaluado(o, a, a),))


def test_movida_por_el_jugador() -> None:
    m = MemoriaCesion(palanca=-0.5, eco_seq=3)
    assert movida(-0.25, Eco(3), LLEVA, m)
    assert not movida(-0.5, Eco(3), LLEVA, m)
    assert not movida(-0.25, Eco(3), MemoriaEnvio(), m)  # no la llevaba V5


def test_la_palanca_camino_de_lo_pedido_no_es_el_jugador() -> None:
    pedida = MemoriaEnvio(seq=4, posicion=-0.5)
    m = MemoriaCesion(palanca=0.0, eco_seq=3)
    assert not movida(-0.3, Eco(3), pedida, m)
    assert movida(0.25, Eco(3), pedida, m)  # al lado contrario: está dando tracción
    assert movida(-0.75, Eco(3), pedida, m)  # se pasa


def test_movida_justo_antes_de_aplicar_la_orden() -> None:
    """El eco dice lo que había antes; después ya está donde la puso V5."""
    pedida = MemoriaEnvio(seq=4, posicion=-0.5)
    m = MemoriaCesion(palanca=0.0, eco_seq=3)
    assert movida(-0.5, Eco(4, antes=(0.5,)), pedida, m)
    assert not movida(-0.5, Eco(4, antes=(0.0,)), pedida, m)


def test_cede_esa_frenada_y_vuelve_con_el_anden_siguiente() -> None:
    d, m, texto = ceder(frenar(), 15.0, -0.25, Eco(3), LLEVA, MemoriaCesion(-0.5, 3))
    assert (d.modo, texto) == (Modo.CEDER, "el jugador toma la palanca")
    cerca = Objetivo("anden", "Duddeston", "Duddeston", distancia_m=50.0)
    d, m, texto = ceder(frenar(cerca), 15.0, -0.25, Eco(3), MemoriaEnvio(), m)
    assert (d.modo, texto) == (Modo.CEDER, "")
    otro = Objetivo("anden", "Aston", "Aston", distancia_m=1500.0)
    d, m, texto = ceder(frenar(otro), 15.0, 0.0, Eco(3), MemoriaEnvio(), m)
    assert (d.modo, m.cedida, texto) == (Modo.FRENAR, False, "V5 vuelve a mandar")


def test_un_cartel_igual_mas_lejos_es_otro() -> None:
    def cartel(d: float) -> Decision:
        return frenar(Objetivo("cartel", "20", "cartel", 9.0, d))

    _, m, _ = ceder(cartel(100), 15.0, -0.25, Eco(3), LLEVA, MemoriaCesion(-0.5, 3))
    assert ceder(cartel(90), 15.0, -0.25, Eco(3), MemoriaEnvio(), m)[0].modo is Modo.CEDER
    assert ceder(cartel(900), 15.0, -0.25, Eco(3), MemoriaEnvio(), m)[0].modo is Modo.FRENAR


def test_si_v5_ya_soltaba_no_hay_frenada_que_ceder() -> None:
    libre = Decision(Modo.LIBRE, 0.0, "")
    d, m, _ = ceder(libre, 15.0, 0.5, Eco(3), LLEVA, MemoriaCesion(-0.5, 3))
    assert (d.modo, m.cedida) == (Modo.CEDER, False)


def test_tomada_en_marcha_acaba_si_el_tren_para_y_vuelve_a_andar() -> None:
    _, m, _ = ceder(frenar(), 15.0, -0.75, Eco(3), LLEVA, MemoriaCesion(-0.5, 3))
    d, m, _ = ceder(frenar(), 0.0, -0.75, Eco(3), MemoriaEnvio(), m)
    assert d.modo is Modo.CEDER
    assert ceder(frenar(), 1.0, 0.0, Eco(3), MemoriaEnvio(), m)[0].modo is Modo.FRENAR


def test_tomada_parado_es_salir_y_no_vuelve_a_frenar_para_lo_mismo() -> None:
    _, m, _ = ceder(frenar(), 0.0, 0.0, Eco(3), LLEVA, MemoriaCesion(-0.5, 3))
    _, m, _ = ceder(frenar(), 0.0, 0.0, Eco(3), MemoriaEnvio(), m)
    assert ceder(frenar(), 1.0, 0.0, Eco(3), MemoriaEnvio(), m)[0].modo is Modo.CEDER
