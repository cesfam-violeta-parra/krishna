# La nota de un corte del IAAPS, sin base de datos.

from decimal import Decimal

from krishna.dominio.catalogo import META_NO_APLICA, META_NUMERO, IndicadorDeclarado
from krishna.dominio.indice import (
    CERO_DE_CERO,
    INCOMPLETO,
    SIN_DATO,
    SIN_META,
    EnElCorte,
    cumplido,
    esperado,
    nota_del_corte,
    por_que_no_se_evalua,
    tramo_de,
)

D = Decimal


def indicador(codigo, peso, valor, meta=D(100), cumplimiento="total", sentido="hacia_arriba",
              se_evalua=True, numerador=None, denominador=None, completo=True):
    return EnElCorte(codigo, D(peso), cumplimiento, sentido, meta, se_evalua, valor,
                     numerador, denominador, completo)


def test_un_progresivo_espera_una_parte_de_la_meta_en_cada_corte():
    """IAAPS-3, una consulta por habitante al año: a julio se espera media."""
    assert esperado(D("1.0"), "progresivo", 1) == D("0.30")
    assert esperado(D("1.0"), "progresivo", 2) == D("0.50")
    assert esperado(D("1.0"), "progresivo", 4) == D("1.0")
    assert esperado(D("94.5"), "total", 1) == D("94.5")


def test_pasarse_de_lo_esperado_no_suma_mas_de_cien():
    assert cumplido(D("0.45"), D("0.50"), "hacia_arriba") == D("0.9")
    assert cumplido(D("0.80"), D("0.50"), "hacia_arriba") == D(1)


def test_hacia_abajo_cumple_el_que_se_queda_en_la_meta():
    """IAAPS-4: derivar 8 % con meta 11,2 % es cumplir; derivar 22,4 % es la mitad."""
    assert cumplido(D("8"), D("11.2"), "hacia_abajo") == D(1)
    assert cumplido(D("22.4"), D("11.2"), "hacia_abajo") == D("0.5")


def test_la_nota_suma_cumplimiento_por_peso():
    """Dos indicadores de igual peso: uno entero y otro a la mitad dan 75."""
    nota = nota_del_corte(1, [indicador("A", 5, D(100)), indicador("B", 5, D(50))])

    assert nota.logrados == D(75)
    assert nota.sin_saber == 0
    assert nota.tramo == (3, D(8))


def test_los_que_no_se_evaluan_salen_y_los_pesos_se_reparten():
    """El ejemplo de la orientacion tecnica: sin la meta 4, la 1 pasa de 5,13 a 5,73."""
    pesos = {"1": "5.13", "2": "8.80", "3": "6.10", "4": "10.50", "5": "12.00",
             "6": "14.00", "7": "6.00", "8": "15.00", "9": "12.00", "10": "10.47"}
    nota = nota_del_corte(1, [
        indicador(c, p, D(100), se_evalua=(c != "4")) for c, p in pesos.items()
    ])

    [uno] = [a for a in nota.aportes if a.codigo == "1"]
    assert round(uno.peso_del_corte, 2) == D("5.73")
    assert "4" not in {a.codigo for a in nota.aportes}
    assert nota.logrados == D(100)


def test_cero_de_cero_cuenta_como_cumplido():
    """IAAPS-12 sin ingresos prenatales en el corte: no es atribuible a la gestion."""
    nota = nota_del_corte(1, [
        indicador("IAAPS-12", 6, None, numerador=D(0), denominador=D(0)),
        indicador("B", 6, D(100)),
    ])

    assert nota.aportes[0].estado == CERO_DE_CERO
    assert nota.logrados == D(100)


def test_lo_que_no_se_sabe_deja_un_rango_y_no_un_numero():
    """Sin cifra o sin meta, sus puntos quedan sin saber, ni en cero ni en cien."""
    nota = nota_del_corte(1, [
        indicador("A", 5, D(100)),
        indicador("B", 3, None),
        indicador("C", 2, D(100), meta=None),
    ])

    assert nota.logrados == D(50)
    assert nota.sin_saber == D(50)
    assert (nota.minima, nota.maxima) == (D(50), D(100))
    assert nota.tramo is None
    assert {a.codigo: a.estado for a in nota.aportes}["B"] == SIN_DATO
    assert {a.codigo: a.estado for a in nota.aportes}["C"] == SIN_META


def test_un_corte_a_medio_cargar_no_se_mide_contra_lo_esperado():
    """Con enero a marzo, IAAPS-3 lleva la cifra de marzo: no se sabe la de mayo."""
    nota = nota_del_corte(1, [
        indicador("IAAPS-3", 6, D("0.18"), meta=D("1.0"), cumplimiento="progresivo",
                  completo=False),
        indicador("B", 4, D(100)),
    ])

    [tres] = [a for a in nota.aportes if a.codigo == "IAAPS-3"]
    assert tres.estado == INCOMPLETO
    assert tres.esperado == D("0.30")
    assert tres.puntos is None
    assert (nota.minima, nota.maxima) == (D(40), D(100))


def test_cero_de_cero_a_medio_corte_todavia_no_es_cumplido():
    """Sin ingresos prenatales de enero a marzo: abril y mayo pueden traerlos."""
    nota = nota_del_corte(1, [
        indicador("IAAPS-12", 6, None, numerador=D(0), denominador=D(0), completo=False),
    ])

    assert nota.aportes[0].estado == INCOMPLETO
    assert nota.logrados == 0


def test_el_tramo_se_dice_cuando_todo_el_rango_cae_en_uno():
    nota = nota_del_corte(1, [indicador("A", 95, D(100)), indicador("B", 2, None)])

    assert nota.minima > 90 and nota.maxima == 100
    assert nota.tramo == (1, D(0))


def test_un_borde_exacto_cae_en_el_tramo_de_abajo():
    assert tramo_de(D(90)) == (2, D(4))
    assert tramo_de(D("90.01")) == (1, D(0))
    assert tramo_de(D(70)) == (4, D(12))


def test_sin_nada_que_evaluar_no_hay_tramo():
    """Un catalogo sin pesos no es una nota cero: no es una nota."""
    nota = nota_del_corte(1, [indicador("A", 5, D(100), se_evalua=False)])

    assert nota.aportes == ()
    assert nota.tramo is None


def test_el_cuarto_corte_se_mide_pero_no_lleva_rebaja():
    """La rebaja del año se aplica en los tres primeros cortes; el tramo se dice igual."""
    assert [nota_del_corte(corte, []).con_rebaja for corte in (1, 2, 3, 4)] == [True, True, True, False]

    cuarto = nota_del_corte(4, [indicador("A", 5, D(50))])
    assert cuarto.tramo == (4, D(12))
    assert not cuarto.con_rebaja


# Que indicador entra a la nota de un corte, y por que no entra el que no.

def receta(peso="5", cortes=(1, 2, 3, 4)):
    return IndicadorDeclarado(
        codigo="IAAPS-X", familia="IAAPS", anio_normativo=2026, enunciado="Indicador de prueba",
        factor=D(1), denominador_fuente=None, partes_del_numerador=(),
        peso_en_el_indice=D(peso), cortes=cortes,
    )


def test_entra_el_que_pesa_y_se_evalua_en_el_corte_aunque_no_tenga_meta():
    """Sin meta entra igual: no queda fuera de la nota."""
    assert por_que_no_se_evalua(receta(), META_NUMERO, 1) is None
    assert por_que_no_se_evalua(receta(), None, 1) is None


def test_lo_que_no_pesa_se_mide_para_conocer_la_linea_base():
    """IAAPS-16 e IAAPS-19 pesan cero este año."""
    assert por_que_no_se_evalua(receta(peso="0"), META_NUMERO, 1) == (
        "No pesa en el índice: este año se mide para conocer la línea base."
    )


def test_una_meta_que_no_aplica_saca_al_indicador_de_la_nota():
    assert por_que_no_se_evalua(receta(), META_NO_APLICA, 1) == "La meta dice que este año no se evalúa."


def test_fuera_de_sus_cortes_no_se_evalua():
    """IAAPS-1, la autoevaluacion MAIS, solo en los cortes 3 y 4."""
    solo_al_final = receta(cortes=(3, 4))

    assert por_que_no_se_evalua(solo_al_final, META_NUMERO, 1) == "Se evalúa solo en los cortes 3, 4."
    assert por_que_no_se_evalua(solo_al_final, META_NUMERO, 3) is None


def test_si_hay_mas_de_una_razon_se_dice_la_primera():
    """Primero el peso, despues la meta, despues el corte."""
    assert "línea base" in por_que_no_se_evalua(receta(peso="0", cortes=(3,)), META_NO_APLICA, 1)
    assert por_que_no_se_evalua(receta(cortes=(3,)), META_NO_APLICA, 1) == "La meta dice que este año no se evalúa."
