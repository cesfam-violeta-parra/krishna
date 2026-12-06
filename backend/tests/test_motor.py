# Las pruebas del nucleo no necesitan base de datos: se le pasan las casillas a mano.

from decimal import Decimal

import pytest

from krishna.dominio.catalogo import (
    DENOMINADOR_DEL_REM,
    POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
    POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR,
)
from krishna.dominio.motor import (
    ULTIMO_MES_DEL_CORTE,
    Definicion,
    ParteDelNumerador,
    ParteSinCasillas,
    acumular,
    calcular,
    cifra_del_corte,
    corte_iaaps,
)

IAAPS_3 = Definicion(
    codigo="IAAPS-3",
    version=2,
    factor=Decimal(1),
    denominador="Poblacion inscrita validada FONASA",
)


def parte(*valores, hoja="A04", seccion="A"):
    return ParteDelNumerador(hoja, seccion, list(valores))


def test_suma_las_partes_y_divide_por_el_denominador():
    medicion = calcular(IAAPS_3, [parte(2, 3), parte(5, hoja="A08", seccion="A.4")], Decimal(100), 2025)

    assert medicion.numerador == 10
    assert medicion.valor == Decimal("0.1")
    assert medicion.no_calculable is False
    assert medicion.causa_no_calculable is None


def test_una_casilla_en_blanco_cuenta_como_cero():
    medicion = calcular(IAAPS_3, [parte(2, None, 3)], Decimal(100), 2025)

    assert medicion.numerador == 5


def test_el_factor_multiplica_el_resultado():
    porcentaje = Definicion(codigo="EJEMPLO", version=1, factor=Decimal(100), denominador="Poblacion")

    medicion = calcular(porcentaje, [parte(1)], Decimal(4), 2025)

    assert medicion.valor == Decimal(25)


# RN5: sin denominador no se inventa un cero.

def test_un_denominador_cero_no_tumba_el_calculo_ni_inventa_un_cero():
    """Antes dividia por cero y el error tumbaba el procesado del libro entero."""
    ingreso_precoz = Definicion(
        codigo="IAAPS-12",
        version=1,
        factor=Decimal(100),
        denominador="Total de mujeres embarazadas ingresadas a control",
    )

    medicion = calcular(ingreso_precoz, [parte(0)], Decimal(0), 2025)

    assert medicion.no_calculable is True
    assert medicion.valor is None
    assert medicion.denominador == 0
    assert medicion.causa_no_calculable == (
        "El denominador es cero: Total de mujeres embarazadas ingresadas a control."
    )


def test_sin_denominador_la_medicion_queda_no_calculable_con_su_causa():
    con_advertencia = Definicion(
        codigo="IAAPS-3",
        version=1,
        factor=Decimal(1),
        denominador="Poblacion inscrita validada FONASA",
        advertencia="El numerador solo incluye A04.",
    )

    medicion = calcular(con_advertencia, [parte(7)], None, 2025)

    assert medicion.no_calculable is True
    assert medicion.valor is None
    assert medicion.numerador == 7
    assert medicion.causa_no_calculable == (
        "Falta el denominador: Poblacion inscrita validada FONASA 2025."
        " El numerador solo incluye A04."
    )


def test_una_parte_sin_casillas_detiene_el_calculo():
    with pytest.raises(ParteSinCasillas) as falla:
        calcular(IAAPS_3, [parte(1), parte(hoja="A23", seccion="D")], Decimal(100), 2025)

    assert falla.value.hoja == "A23"
    assert falla.value.seccion == "D"


# Los cortes IAAPS acumulan de enero a mayo, a julio, a septiembre y a diciembre.

@pytest.mark.parametrize(
    "mes, corte",
    [(1, 1), (5, 1), (6, 2), (7, 2), (8, 3), (9, 3), (10, 4), (12, 4)],
)
def test_cada_mes_cae_en_su_corte(mes, corte):
    assert corte_iaaps(mes) == corte


def test_los_doce_meses_caen_en_el_corte_que_termina_con_ellos_o_despues():
    assert [corte_iaaps(mes) for mes in range(1, 13)] == [1, 1, 1, 1, 1, 2, 2, 3, 3, 4, 4, 4]


# ---------------------------------------------------------------------------
# El corte: lo que la norma evalua de verdad.
# ---------------------------------------------------------------------------
#
# El IAAPS no se evalua mes a mes. El Decreto Afecto N°30 define cuatro periodos que
# siempre empiezan en enero: a mayo, a julio, a septiembre y a diciembre.

def test_los_cuatro_cortes_terminan_donde_dice_el_decreto():
    assert ULTIMO_MES_DEL_CORTE == {1: 5, 2: 7, 3: 9, 4: 12}


def test_un_corte_con_todos_sus_meses_esta_completo():
    acumulado = acumular(IAAPS_3, 1, Decimal(3500), Decimal(7200), meses=5)

    assert acumulado.completo
    assert acumulado.valor == Decimal(3500) / Decimal(7200)


def test_un_corte_al_que_le_faltan_meses_lo_dice():
    """Importa decirlo: la cifra es cierta, pero esta hecha sobre menos meses."""
    acumulado = acumular(IAAPS_3, 2, Decimal(2000), Decimal(7200), meses=4)

    assert not acumulado.completo
    assert acumulado.meses == 4
    assert acumulado.meses_del_corte == 7


def test_sin_denominador_el_corte_no_tiene_valor():
    acumulado = acumular(IAAPS_3, 1, Decimal(3500), None, meses=5)

    assert acumulado.valor is None
    assert acumulado.numerador == Decimal(3500)


# El denominador del corte depende de donde sale: lo que sale del REM son acciones y se
# suma; la poblacion, o lo que cuenta personas a una fecha, vale la del ultimo mes.

def de_mayo(definicion, fuente, a_una_fecha=False):
    """El corte de mayo con sus cinco meses: 50 en el numerador, 1000 en los
    denominadores sumados y 220 en el del ultimo mes."""
    return cifra_del_corte(
        definicion,
        1,
        numerador=Decimal(50),
        meses=5,
        suma_de_denominadores=Decimal(1000),
        denominador_del_ultimo_mes=Decimal(220),
        denominador_fuente=fuente,
        denominador_a_una_fecha=a_una_fecha,
    )


def test_un_denominador_del_rem_se_suma_en_el_corte():
    """IAAPS-4: las consultas de los cinco meses son todas del corte."""
    derivacion = Definicion(
        codigo="IAAPS-4", version=1, factor=Decimal(100), denominador="Controles y consultas medicas"
    )

    acumulado = de_mayo(derivacion, DENOMINADOR_DEL_REM)

    assert acumulado.denominador == Decimal(1000)
    assert acumulado.valor == Decimal(5)
    assert (acumulado.corte, acumulado.numerador, acumulado.meses, acumulado.completo) == (1, 50, 5, True)


@pytest.mark.parametrize(
    "fuente", [POBLACION_INSCRITA_DEL_ANIO_ANTERIOR, POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR, None]
)
def test_lo_que_no_sale_del_rem_no_se_suma_y_vale_el_ultimo_mes(fuente):
    """Sumar la poblacion contaria a las mismas personas una vez por mes."""
    acumulado = de_mayo(IAAPS_3, fuente)

    assert acumulado.denominador == Decimal(220)
    assert acumulado.numerador == Decimal(50)
    assert acumulado.valor == Decimal(50) / Decimal(220)


def test_un_denominador_del_rem_que_cuenta_personas_a_una_fecha_no_se_suma():
    """IAAPS-7: los niños en control son los de la foto de la serie P que rige."""
    desarrollo = Definicion(codigo="IAAPS-7", version=1, factor=Decimal(100), denominador="Niños en control")

    acumulado = de_mayo(desarrollo, DENOMINADOR_DEL_REM, a_una_fecha=True)

    assert acumulado.denominador == Decimal(220)
