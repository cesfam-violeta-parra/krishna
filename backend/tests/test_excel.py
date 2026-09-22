from pathlib import Path

import openpyxl
import pytest

from krishna.dominio.puertos import Seccion
from krishna.ingesta.fuente_excel import LibroREM
from krishna.ingesta.excel import (
    buscar_secciones,
    casillas_de_seccion,
    encabezado_de_columna,
    es_casilla_de_dato,
    mapa_de_combinadas,
)


# El formato en blanco de la serie A. Esta en el repo, asi que la prueba
# funciona en cualquier computador que lo clone.
REM_SERIE_A = (
    Path(__file__).parents[2]
    / "formatos-rem"
    / "2026"
    / "SA_26_V1.2(19.02.26).xlsm"
)


# Abrir el libro se demora. Con scope="module" se abre una sola vez y se le
# pasa a todas las pruebas que pidan "a04".
@pytest.fixture(scope="module")
def a04():
    libro = openpyxl.load_workbook(REM_SERIE_A, data_only=True)
    hoja = libro["A04"]
    return hoja, mapa_de_combinadas(hoja)


# A04 tiene 23 secciones, de la A a la U.
# Cada una termina justo antes de la siguiente.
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

    assert not es_casilla_de_dato(hoja, 15, 3)
    assert es_casilla_de_dato(hoja, 15, 5)
    assert not es_casilla_de_dato(hoja, 19, 5)


# La seccion A tiene 442 casillas de dato y la primera es E13.
# La fila TOTAL y las columnas TOTAL se saltan solas.
def test_la_seccion_a_tiene_442_casillas(a04):
    hoja, mapa = a04

    casillas = casillas_de_seccion(
        hoja,
        mapa,
        12,
        26,
        [9, 10, 11],
        ["grupo", "rango_etario", "sexo"],
    )

    assert len(casillas) == 442
    assert casillas[0]["fila"] == 13
    assert casillas[0]["columna"] == 5


# "Pueblos Originarios" ocupa los tres pisos del encabezado.
# Tiene que quedar como un solo piso, no repetido tres veces.
def test_una_celda_alta_queda_como_un_solo_piso(a04):
    hoja, mapa = a04

    encabezado = encabezado_de_columna(
        hoja,
        41,
        [9, 10, 11],
        ["grupo", "rango_etario", "sexo"],
        mapa,
    )

    assert encabezado == {"grupo": "Pueblos Originarios"}


# El lector completo de Serie A debe ser capaz de descubrir secciones
# en todas las hojas REM de la serie, no solamente en A04.
def test_encuentra_secciones_en_todas_las_hojas_serie_a():
    libro = openpyxl.load_workbook(REM_SERIE_A, data_only=True)

    hojas_sin_secciones = []

    for nombre_hoja in libro.sheetnames:
        if not nombre_hoja.startswith("A"):
            continue

        hoja = libro[nombre_hoja]
        mapa = mapa_de_combinadas(hoja)
        secciones = buscar_secciones(hoja, mapa)

        if not secciones:
            hojas_sin_secciones.append(nombre_hoja)

    assert hojas_sin_secciones == []


# Comprueba que el lector puede extraer una estructura distinta de A04.
def test_extrae_casillas_de_a07_a1():
    libro = openpyxl.load_workbook(REM_SERIE_A, data_only=True)
    hoja = libro["A07"]
    mapa = mapa_de_combinadas(hoja)

    casillas = casillas_de_seccion(
        hoja,
        mapa,
        71,
        120,
        [69, 70],
        ["atributo", "detalle"],
    )

    assert len(casillas) == 1500

    primera = casillas[0]

    assert primera["fila"] == 71
    assert primera["columna"] == 3
    assert primera["etiqueta_fila"] == "Pediatría"
    assert primera["encabezado"] == {
        "atributo": "Interconsultas pertinentes según Criterio Clínico",
        "detalle": "APS",
    }


# A01 tiene mas de una dimension para describir una fila:
# tipo de control y profesional.
#
# Este test representa una capacidad nueva de A8.
def test_a01_conserva_tipo_de_control_y_profesional():
    libro = openpyxl.load_workbook(REM_SERIE_A, data_only=True)
    hoja = libro["A01"]
    mapa = mapa_de_combinadas(hoja)

    casillas = casillas_de_seccion(
        hoja,
        mapa,
        11,
        32,
        [9, 10],
        ["grupo", "rango_etario"],
        columnas_etiquetas={
            "tipo_control": 1,
            "profesional": 2,
        },
    )

    primera = casillas[0]

    assert primera["ruta_fila"] == {
        "tipo_control": "Preconcepcional",
        "profesional": "Médico/a",
    }


# Comprueba que la configuracion de varias dimensiones de fila
# tambien funciona pasando por el adaptador real LibroREM.
def test_libro_rem_conserva_ruta_fila_de_a01():
    fuente = LibroREM(REM_SERIE_A)

    seccion = Seccion(
        hoja="A01",
        fila_marcador=8,
        filas_encabezado=[9, 10],
        niveles_encabezado=["grupo", "rango_etario"],
        columna_etiquetas=1,
        primera_fila_dato=11,
        columnas_etiquetas={
            "tipo_control": 1,
            "profesional": 2,
        },
    )

    casillas = fuente.casillas_de(seccion)

    primera = casillas[0]

    assert primera["ruta_fila"] == {
        "tipo_control": "Preconcepcional",
        "profesional": "Médico/a",
    }

def test_a25_conserva_tres_dimensiones_de_fila():
    libro = openpyxl.load_workbook(REM_SERIE_A, data_only=True)
    hoja = libro["A25"]
    mapa = mapa_de_combinadas(hoja)

    casillas = casillas_de_seccion(
        hoja,
        mapa,
        12,
        17,
        [10, 11],
        ["grupo", "detalle"],
        columnas_etiquetas={
            "donante": 1,
            "tipo": 2,
            "estado": 3,
        },
    )

    primera = casillas[0]

    assert primera["ruta_fila"] == {
        "donante": "Altruistas",
        "tipo": "Nuevos",
        "estado": "Aceptados",
    }

def test_ruta_fila_admite_cantidad_variable_de_dimensiones():
    libro = openpyxl.Workbook()
    hoja = libro.active

    # Cuatro columnas que describen la fila.
    hoja["A2"] = "Actividad"
    hoja["B2"] = "Profesional"
    hoja["C2"] = "Condicion"
    hoja["D2"] = "Estado"

    # Una columna donde estará el valor.
    hoja["E1"] = "TOTAL"

    # Una fila de datos ficticia.
    hoja["A3"] = "Control"
    hoja["B3"] = "Médico/a"
    hoja["C3"] = "Nuevo"
    hoja["D3"] = "Aceptado"
    hoja["E3"] = 15

    # En los REM, el lector reconoce como dato las celdas desbloqueadas.
    hoja["E3"].protection = openpyxl.styles.Protection(locked=False)

    mapa = mapa_de_combinadas(hoja)

    casillas = casillas_de_seccion(
        hoja,
        mapa,
        3,
        3,
        [1],
        ["grupo"],
        columnas_etiquetas={
            "actividad": 1,
            "profesional": 2,
            "condicion": 3,
            "estado": 4,
        },
    )

    assert len(casillas) == 1

    assert casillas[0]["ruta_fila"] == {
        "actividad": "Control",
        "profesional": "Médico/a",
        "condicion": "Nuevo",
        "estado": "Aceptado",
    }

    assert casillas[0]["valor"] == 15
