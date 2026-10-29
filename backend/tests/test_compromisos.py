# Los compromisos de gestion en sus reglas (RF12): que hace falta para anotar uno, que
# estados tiene y cuando esta vencido. Sin base de datos.

from datetime import date

import pytest

from krishna.dominio.auditoria import COMPROMISO_ANOTADO, COMPROMISO_SEGUIDO, resumir
from krishna.dominio.compromisos import (
    COMPROMISO,
    CUMPLIDO,
    NO_CUMPLIDO,
    OBSERVACION,
    PENDIENTE,
    CompromisoPedido,
    esta_vencido,
    problemas_del_compromiso,
    problemas_del_seguimiento,
)

HOY = date(2026, 10, 29)


def test_un_compromiso_dice_que_quien_y_para_cuando():
    completo = CompromisoPedido(COMPROMISO, "Rescatar a las gestantes que no llegaron", "Matrona de sector", date(2026, 11, 30))
    assert problemas_del_compromiso(completo, HOY) == []

    vacio = CompromisoPedido(COMPROMISO, "  ", None, None)
    assert problemas_del_compromiso(vacio, HOY) == [
        "Falta decir qué se va a hacer.", "Falta quién se hace cargo.", "Falta para cuándo.",
    ]


def test_el_plazo_no_puede_haber_pasado():
    ayer = CompromisoPedido(COMPROMISO, "Revisar la agenda", "Jefa de SOME", date(2026, 10, 28))
    hoy = CompromisoPedido(COMPROMISO, "Revisar la agenda", "Jefa de SOME", HOY)

    assert problemas_del_compromiso(ayer, HOY) == [
        "El plazo ya pasó: un compromiso se anota para algo que todavía se puede hacer."
    ]
    assert problemas_del_compromiso(hoy, HOY) == []


def test_una_observacion_es_solo_un_texto():
    assert problemas_del_compromiso(CompromisoPedido(OBSERVACION, "La cifra de julio parece baja"), HOY) == []

    con_plazo = CompromisoPedido(OBSERVACION, "La cifra de julio parece baja", "alguien", date(2026, 12, 1))
    assert problemas_del_compromiso(con_plazo, HOY) == [
        "Una observación no lleva responsable ni plazo: eso es un compromiso."
    ]
    assert problemas_del_compromiso(CompromisoPedido(OBSERVACION, ""), HOY) == ["Falta escribir la observación."]


def test_lo_que_no_es_ni_compromiso_ni_observacion_se_rechaza():
    assert problemas_del_compromiso(CompromisoPedido("tarea", "algo"), HOY) == [
        "Lo que se anota es un compromiso o una observación."
    ]


def test_un_texto_demasiado_largo_se_rechaza():
    largo = CompromisoPedido(COMPROMISO, "x" * 2001, "y" * 201, date(2026, 12, 1))

    assert problemas_del_compromiso(largo, HOY) == [
        "El texto tiene más de 2000 caracteres.", "El responsable tiene más de 200 caracteres.",
    ]


def test_un_compromiso_se_cumple_no_se_cumple_o_vuelve_a_pendiente():
    assert problemas_del_seguimiento(COMPROMISO, PENDIENTE, CUMPLIDO, None) == []
    assert problemas_del_seguimiento(COMPROMISO, PENDIENTE, NO_CUMPLIDO, "No hubo horas de matrona") == []
    # Se creyo cumplido y no lo estaba.
    assert problemas_del_seguimiento(COMPROMISO, CUMPLIDO, PENDIENTE, "Faltaba un sector") == []


def test_un_seguimiento_que_no_dice_nada_nuevo_se_rechaza():
    assert problemas_del_seguimiento(COMPROMISO, CUMPLIDO, CUMPLIDO, None) == ["El compromiso ya está así."]
    assert problemas_del_seguimiento(COMPROMISO, PENDIENTE, "a medias", None) == [
        "El estado de un compromiso es pendiente, cumplido o no cumplido."
    ]


def test_una_observacion_no_tiene_seguimiento():
    assert problemas_del_seguimiento(OBSERVACION, None, CUMPLIDO, None) == [
        "Una observación no tiene seguimiento: solo un compromiso se cumple o no."
    ]


@pytest.mark.parametrize("estado, plazo, vencido", [
    (PENDIENTE, date(2026, 10, 28), True),
    (PENDIENTE, HOY, False),
    (CUMPLIDO, date(2026, 10, 28), False),
    (None, None, False),
])
def test_vencido_es_pendiente_despues_del_plazo(estado, plazo, vencido):
    assert esta_vencido(estado, plazo, HOY) is vencido


def test_la_bitacora_dice_que_se_anoto_y_como_termino():
    anotado = {"codigo": "IAAPS-12", "anio": 2026, "corte": 3, "tipo": "compromiso"}
    assert resumir(COMPROMISO_ANOTADO, "compromiso:1", anotado) == "Compromiso sobre IAAPS-12, corte 3 de 2026"
    assert resumir(COMPROMISO_ANOTADO, "compromiso:2", {**anotado, "tipo": "observacion"}) == (
        "Observación sobre IAAPS-12, corte 3 de 2026"
    )
    seguido = {"codigo": "IAAPS-12", "estado": "no_cumplido"}
    assert resumir(COMPROMISO_SEGUIDO, "compromiso:1", seguido) == "Compromiso sobre IAAPS-12: no cumplido"
