# Las pruebas del nucleo no necesitan base de datos: se le pasan las casillas a mano.

from decimal import Decimal

import pytest

from krishna.dominio.motor import (
    Definicion,
    ParteDelNumerador,
    ParteSinCasillas,
    calcular,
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
