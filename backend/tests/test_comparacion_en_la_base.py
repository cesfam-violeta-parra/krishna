# Comparar IAAPS completa entre dos años (RF16), con libros sintéticos armados sobre el
# formato del MINSAL: el mismo corte de cada año, cada cifra con la receta de su año, y
# los compromisos de entremedio.

from datetime import date
from pathlib import Path

import openpyxl
import pytest
from openpyxl.cell.cell import MergedCell
from sqlalchemy import text

from krishna.dominio.catalogo import NO_EXISTIA, OTRA_RECETA
from krishna.dominio.compromisos import COMPROMISO, CUMPLIDO, OBSERVACION, CompromisoPedido
from krishna.ingesta.excel import es_casilla_de_dato
from krishna.servicio.comparacion import ComparacionRechazada, comparar
from krishna.servicio.compromisos import anotar_compromiso, seguir_compromiso
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from test_libros import MotorPrestado, abrir, motor  # noqa: F401
from test_serie_p import cesfam, subir

HOY = date(2026, 10, 29)
FORMATO_2025 = Path(__file__).parents[2] / "formatos-rem" / "2025" / "SA_25_V1.5.xlsm"


@pytest.fixture(scope="session")
def libro_de_marzo_de_2025(tmp_path_factory):
    """Un libro de marzo de 2025 con un 1 en cada casilla de las hojas de IAAPS-3.

    El año lo dice el formato: su hoja NOMBRE ya viene con 2025.
    """
    libro = openpyxl.load_workbook(FORMATO_2025, keep_vba=True)
    for nombre_hoja in ("A04", "A07", "A08", "A23", "A32"):
        hoja = libro[nombre_hoja]
        for fila in hoja.iter_rows():
            for celda in fila:
                if es_casilla_de_dato(hoja, celda.row, celda.column) and not isinstance(celda, MergedCell):
                    celda.value = 1
    nombre = libro["NOMBRE"]
    nombre["B3"] = "CESFAM DE PRUEBA"
    nombre["B6"] = "MARZO"
    for i, digito in enumerate("123456"):
        nombre.cell(row=3, column=3 + i).value = digito
    ruta = tmp_path_factory.mktemp("libros_2025") / "SA_2025_MARZO.xlsm"
    libro.save(ruta)
    return ruta


def fila(comparacion, corte, codigo):
    return next(i for i in comparacion["cortes"][corte - 1]["indicadores"] if i["codigo"] == codigo)


def test_cada_corte_pone_un_anio_al_lado_del_otro(
    conexion, motor, libro_de_prueba, libro_de_marzo_de_2025  # noqa: F811
):
    # La poblacion de 2024 es la que divide los indicadores de 2025.
    conexion.execute(text(
        "INSERT INTO nucleo.poblacion_inscrita_validada (establecimiento_id, anio, cantidad, fuente, registrado_por)"
        " VALUES (:cesfam, 2024, 7000, 'una prueba', 'pytest')"
    ), {"cesfam": cesfam(conexion)})
    subir(motor, libro_de_marzo_de_2025)
    subir(motor, libro_de_prueba("MARZO"))

    comparacion = comparar(conexion, cesfam(conexion), 2026, 2025, HOY)

    consultas = fila(comparacion, 1, "IAAPS-3")
    assert consultas["valor"] is not None and consultas["valor_entonces"] is not None
    # Cada cifra con la receta de su año, y se dice que no es la misma.
    assert (consultas["codigo_entonces"], consultas["como_era"]) == ("IAAPS-3", OTRA_RECETA)
    assert fila(comparacion, 1, "IAAPS-17")["codigo_entonces"] == "IAAPS-16"
    hospitalizaciones = fila(comparacion, 1, "IAAPS-19")
    assert (hospitalizaciones["codigo_entonces"], hospitalizaciones["como_era"]) == (None, NO_EXISTIA)


def test_los_compromisos_de_entremedio_van_al_lado(
    conexion, motor  # noqa: F811
):
    def anotar(tipo=COMPROMISO):
        pedido = (
            CompromisoPedido(COMPROMISO, "Rescatar gestantes", "Matrona", date(2026, 11, 30))
            if tipo == COMPROMISO
            else CompromisoPedido(OBSERVACION, "La cifra parece baja")
        )
        return anotar_compromiso(conexion, cesfam(conexion), "IAAPS-12", 2026, 1, pedido, HOY, quien="gestora")

    seguir_compromiso(conexion, anotar(), CUMPLIDO, None, quien="gestora")
    anotar()
    # Una observacion no es una decision: no cuenta.
    anotar(OBSERVACION)

    comparacion = comparar(conexion, cesfam(conexion), 2026, 2025, HOY)

    assert fila(comparacion, 1, "IAAPS-12")["compromisos"] == {
        "total": 2, "cumplidos": 1, "no_cumplidos": 0, "pendientes": 1,
    }


def test_solo_se_comparan_dos_anios_con_catalogo(
    conexion, motor  # noqa: F811
):
    with pytest.raises(ComparacionRechazada, match="dos años distintos"):
        comparar(conexion, cesfam(conexion), 2026, 2026, HOY)
    with pytest.raises(ComparacionRechazada, match="no tiene indicadores de 2019"):
        comparar(conexion, cesfam(conexion), 2026, 2019, HOY)
