# La bitacora y las planillas, sin base de datos.

import csv
import io
from decimal import Decimal

from openpyxl import load_workbook

from krishna.dominio.auditoria import (
    CORTE_CERRADO,
    EXPORTACION,
    LIBRO_PROCESADO,
    LIBRO_SUBIDO,
    META_PUESTA,
    NOMBRE_DE_LA_ACCION,
    POBLACION_TOTAL_PUESTA,
    SESION_RECHAZADA,
    resumir,
)
from krishna.salida.planilla import Hoja, Tabla, csv_, xlsx


def test_cada_accion_tiene_su_nombre():
    assert all(NOMBRE_DE_LA_ACCION.values())


def test_la_frase_de_un_libro_dice_su_mes():
    assert resumir(LIBRO_SUBIDO, "carga:3", {"anio": 2026, "mes": 3, "archivo": "marzo.xlsm"}) == (
        "Libro de marzo 2026 (marzo.xlsm)"
    )
    assert resumir(LIBRO_PROCESADO, "carga:3", {"anio": 2026, "mes": 3, "publicadas": [{}, {}]}) == (
        "Libro de marzo 2026: 2 cifras publicadas"
    )


def test_la_frase_de_un_cierre_dice_que_corte_y_si_fue_de_nuevo():
    assert resumir(CORTE_CERRADO, "corte:1/2026/2", {"anio": 2026, "corte": 2, "indicadores": 24}) == (
        "Corte 2 de 2026: 24 indicadores"
    )
    de_nuevo = {"anio": 2026, "corte": 2, "indicadores": 24, "motivo": "Llegó el libro de julio"}
    assert resumir(CORTE_CERRADO, "corte:1/2026/2", de_nuevo) == "Corte 2 de 2026, de nuevo: Llegó el libro de julio"


def test_la_frase_de_la_poblacion_total_dice_cuanta_y_de_donde():
    detalle = {"anio": 2025, "cantidad": 7350, "fuente": "FONASA, corte 2025"}
    assert resumir(POBLACION_TOTAL_PUESTA, "poblacion-total:2025", detalle) == (
        "Población total 2025: 7350 personas (FONASA, corte 2025)"
    )


def test_la_frase_de_un_libro_p_dice_su_serie():
    """El libro P de junio es otro que el A de junio: la frase tiene que distinguirlos."""
    assert resumir(LIBRO_SUBIDO, "carga:4", {"anio": 2026, "mes": 6, "serie": "P"}) == "Libro de junio 2026, serie P"
    assert resumir(LIBRO_SUBIDO, "carga:5", {"anio": 2026, "mes": 6, "serie": "A"}) == "Libro de junio 2026"


def test_la_frase_de_una_meta_dice_cifra_y_documento():
    detalle = {"codigo": "IAAPS-3", "anio_normativo": 2026, "valor": "1.3", "fuente": "Ord. N°255"}

    assert resumir(META_PUESTA, "meta:IAAPS-3/2026", detalle) == "IAAPS-3 2026: 1.3 (Ord. N°255)"


def test_la_frase_de_una_exportacion():
    detalle = {"que": "sintesis", "formato": "xlsx", "filas": 24}

    assert resumir(EXPORTACION, "sintesis:1/2026/3", detalle) == "Cuadro síntesis en Excel, 24 filas"


def test_una_accion_sin_detalle_no_falla():
    assert resumir(SESION_RECHAZADA, "usuario:ana", None) == ""


def test_el_excel_lleva_encabezado_columnas_y_cifras():
    hoja = Hoja("Prueba", ["KRISHNA — Prueba", "Exportado por ana"], [Tabla(["Código", "Cifra"], [["IAAPS-3", Decimal("1.25")]])])

    libro = load_workbook(io.BytesIO(xlsx([hoja])))
    celdas = [[celda.value for celda in fila] for fila in libro["Prueba"].iter_rows()]

    assert celdas[0][0] == "KRISHNA — Prueba"
    assert ["Código", "Cifra"] in celdas
    assert ["IAAPS-3", 1.25] in celdas


def test_un_texto_que_parece_formula_no_es_formula():
    """Una meta escrita a mano como «=HYPERLINK(...)» no se ejecuta al abrir la planilla."""
    peligroso = '=HYPERLINK("http://ejemplo.invalido","clic")'
    tabla = Tabla(["Fuente"], [[peligroso], ["-1+1"], ["@SUMA(A1)"]])

    hoja = load_workbook(io.BytesIO(xlsx([Hoja("Prueba", [], [tabla])])))["Prueba"]
    celdas = [fila[0] for fila in hoja.iter_rows(min_row=3)]
    assert [celda.data_type for celda in celdas] == ["s", "s", "s"]
    assert celdas[0].value == peligroso

    filas = list(csv.reader(io.StringIO(csv_(tabla).decode("utf-8-sig"))))
    assert filas[1:] == [["'" + peligroso], ["'-1+1"], ["'@SUMA(A1)"]]


def test_el_csv_va_en_utf8_con_su_marca():
    contenido = csv_(Tabla(["indicador"], [["Cobertura de vacunación"]]))

    assert contenido.startswith("﻿".encode("utf-8"))
    assert "vacunación" in contenido.decode("utf-8-sig")
