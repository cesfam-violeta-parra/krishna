import zipfile
from pathlib import Path

import openpyxl
import pytest

from krishna.comun.errores import FuenteNoDisponible
from krishna.dominio.puertos import Seccion
from krishna.ingesta.fuente_excel import LibroREM
from krishna.ingesta.excel import (
    buscar_secciones,
    casillas_de_seccion,
    encabezado_de_columna,
    es_casilla_de_dato,
    mapa_de_combinadas,
    revisar_que_sea_un_libro,
    serie_del_libro,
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


# Verifica las secciones de A04 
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


# Verfica las casillas de datos de A04 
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


# Verifica los encabezados combinados 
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


# Verifica todas las hojas de la serie A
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


# Verifica la extracción de casillas de A07 a A1.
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


# verifica varias dimensiones de fila en A01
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
        dimensiones_de_fila={
            "tipo_control": 1,
            "profesional": 2,
        },
    )

    primera = casillas[0]

    assert primera["ruta_fila"] == {
        "tipo_control": "Preconcepcional",
        "profesional": "Médico/a",
    }


# Verifica que la ruta de fila se conserve al extraer casillas de A01
def test_libro_rem_conserva_ruta_fila_de_a01():
    fuente = LibroREM(REM_SERIE_A)

    seccion = Seccion(
        hoja="A01",
        fila_marcador=8,
        filas_encabezado=[9, 10],
        niveles_encabezado=["grupo", "rango_etario"],
        columna_etiquetas=1,
        primera_fila_dato=11,
        dimensiones_de_fila={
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
        dimensiones_de_fila={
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

 
    hoja["A2"] = "Actividad"
    hoja["B2"] = "Profesional"
    hoja["C2"] = "Condicion"
    hoja["D2"] = "Estado"
    hoja["E1"] = "TOTAL"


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
        dimensiones_de_fila={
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


# ---------------------------------------------------------------------------
# La lectura rapida tiene que leer exactamente lo mismo que la corriente.
# ---------------------------------------------------------------------------
#
# El libro se abre en modo de solo lectura, que es ocho veces mas rapido pero no
# entrega las celdas combinadas ni deja buscar celdas sueltas, y el lector necesita
# las dos cosas. Por eso cada hoja se lee entera a memoria y las combinadas salen del
# XML del propio archivo. Esta prueba compara, celda por celda, eso contra lo que
# devuelve openpyxl abriendo el libro de la manera corriente.
#
# Es la que hay que mirar si una version nueva de openpyxl cambia algo por dentro: la
# lectura rapida usa un atributo interno para encontrar el XML de cada hoja.

HOJAS_QUE_SE_LEEN = ["NOMBRE", "A01", "A04", "A06", "A07", "A08", "A23", "A32"]


def comparar_celda_por_celda(ruta):
    corriente = openpyxl.load_workbook(ruta, data_only=True)
    rapido = LibroREM(ruta).libro
    diferencias = []

    for nombre in HOJAS_QUE_SE_LEEN:
        esperada, leida = corriente[nombre], rapido[nombre]

        if (leida.max_row, leida.max_column) != (esperada.max_row, esperada.max_column):
            diferencias.append(f"{nombre}: tamaño distinto")

        combinadas = lambda hoja: sorted(str(r) for r in hoja.merged_cells.ranges)  # noqa: E731
        if combinadas(leida) != combinadas(esperada):
            diferencias.append(f"{nombre}: celdas combinadas distintas")

        for fila in range(1, esperada.max_row + 1):
            for columna in range(1, esperada.max_column + 1):
                antes = esperada.cell(row=fila, column=columna)
                ahora = leida.cell(row=fila, column=columna)
                if (antes.value, antes.protection.locked) != (ahora.value, ahora.protection.locked):
                    diferencias.append(f"{nombre}!{antes.coordinate}")

    return diferencias


def test_la_lectura_rapida_lee_igual_el_formato_en_blanco():
    """Sin datos, lo que importa son los rotulos, los encabezados y que esta bloqueado."""
    assert comparar_celda_por_celda(REM_SERIE_A) == []


def test_la_lectura_rapida_lee_igual_un_libro_con_datos(libro_de_prueba):
    assert comparar_celda_por_celda(libro_de_prueba("MARZO")) == []


def test_una_celda_que_no_esta_en_el_archivo_viene_vacia_y_bloqueada():
    """Es lo que responde openpyxl de una celda que nunca se escribio."""
    hoja = LibroREM(REM_SERIE_A).libro["A04"]
    lejos = hoja.cell(row=5000, column=500)

    assert lejos.value is None
    assert lejos.protection.locked


def test_la_hoja_rapida_entiende_coordenadas_como_excel():
    """La hoja NOMBRE se lee por coordenada: B6 es el mes, A9 la version del formato."""
    nombre = LibroREM(REM_SERIE_A).libro["NOMBRE"]

    assert nombre["A9"].value == "Versión 1.2: Febrero 2026"


# Antes de abrir un libro se mira que sea un ZIP y cuanto pesa por dentro: un archivo
# armado para expandirse a varios GB tumbaria el servidor al abrirlo.

def test_un_rem_de_verdad_pasa_la_revision():
    revisar_que_sea_un_libro(REM_SERIE_A)


def test_un_libro_que_por_dentro_pesa_demasiado_no_se_abre(tmp_path):
    inflado = tmp_path / "inflado.xlsm"
    with zipfile.ZipFile(inflado, "w", zipfile.ZIP_DEFLATED) as archivo:
        archivo.writestr("xl/hoja.xml", "0" * 5000)

    with pytest.raises(FuenteNoDisponible, match="descomprimido pesa"):
        revisar_que_sea_un_libro(inflado, maximo=1000)


def test_un_archivo_que_no_es_excel_lo_dice(tmp_path):
    falso = tmp_path / "falso.xlsm"
    falso.write_text("no soy un libro")

    with pytest.raises(FuenteNoDisponible, match="no es un libro de Excel"):
        LibroREM(falso)


# La serie de un libro no esta escrita en ninguna parte: se sabe por sus hojas.

def test_un_libro_de_la_serie_a_se_reconoce_por_sus_hojas():
    assert serie_del_libro(["NOMBRE", "A01", "A19a", "A30AR", "Control", "MACROS"]) == "A"


def test_un_libro_de_la_serie_p_se_reconoce_por_sus_hojas():
    assert serie_del_libro(["NOMBRE", "P1", "P2", "P13", "Control", "MACROS"]) == "P"


@pytest.mark.parametrize("hojas", [["NOMBRE", "Control"], ["NOMBRE", "A01", "P2"], []])
def test_un_libro_sin_hojas_de_una_sola_serie_no_se_reconoce(hojas):
    assert serie_del_libro(hojas) is None


def test_los_formatos_en_blanco_dicen_su_serie():
    formatos = Path(__file__).parents[2] / "formatos-rem" / "2026"
    assert LibroREM(REM_SERIE_A).identidad()["serie"] == "A"
    assert LibroREM(formatos / "SP_26_V1.2.xlsm").identidad()["serie"] == "P"

