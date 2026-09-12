from pathlib import Path

import openpyxl
import pytest

from krishna.ingesta.excel import (
    buscar_secciones,
    casillas_de_seccion,
    encabezado_de_columna,
    es_casilla_de_dato,
    mapa_de_combinadas,
)


# El formato en blanco de la serie A. Esta en el repo, asi que la prueba
# funciona en cualquier computador que lo clone.
REM_SERIE_A = Path(__file__).parents[2] / "formatos-rem" / "2026" / "SA_26_V1.2(19.02.26).xlsm"


# Abrir el libro se demora. Con scope="module" se abre una sola vez y se le
# pasa a todas las pruebas que pidan "a04".
@pytest.fixture(scope="module")
def a04():
    libro = openpyxl.load_workbook(REM_SERIE_A, data_only=True)
    hoja = libro["A04"]
    return hoja, mapa_de_combinadas(hoja)


# A04 tiene 23 secciones, de la A a la U. Cada una termina justo antes de la siguiente.

def test_encuentra_las_secciones_de_a04(a04):
    hoja, mapa = a04
    secciones = buscar_secciones(hoja, mapa)

    assert len(secciones) == 23
    assert secciones[0]["fila_inicio"] == 8
    assert secciones[0]["fila_fin"] == 26
    assert secciones[1]["fila_inicio"] == 27


# Los TOTAL y las casillas que no aplican estan bloqueadas. Los datos no.

def test_distingue_las_casillas_de_dato(a04):
    hoja, mapa = a04

    assert not es_casilla_de_dato(hoja, 15, 3)   # C15: TOTAL, es formula
    assert es_casilla_de_dato(hoja, 15, 5)       # E15: Neumonia, menos de 1 año, hombres
    assert not es_casilla_de_dato(hoja, 19, 5)   # E19: obstetrica de un bebe hombre


# La seccion A tiene 442 casillas de dato y la primera es E13. La fila TOTAL
# y las columnas TOTAL se saltan solas.

def test_la_seccion_a_tiene_442_casillas(a04):
    hoja, mapa = a04
    casillas = casillas_de_seccion(hoja, mapa, 12, 26, [9, 10, 11], ["grupo", "rango_etario", "sexo"])

    assert len(casillas) == 442
    assert casillas[0]["fila"] == 13
    assert casillas[0]["columna"] == 5


# "Pueblos Originarios" ocupa los tres pisos del encabezado. Tiene que quedar
# como un solo piso, no repetido tres veces.

def test_una_celda_alta_queda_como_un_solo_piso(a04):
    hoja, mapa = a04
    encabezado = encabezado_de_columna(hoja, 41, [9, 10, 11], ["grupo", "rango_etario", "sexo"], mapa)

    assert encabezado == {"grupo": "Pueblos Originarios"}