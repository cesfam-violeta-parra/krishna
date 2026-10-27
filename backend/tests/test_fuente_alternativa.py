# RNF08: se puede cambiar de donde salen los datos sin modificar el nucleo.
#
# Esta prueba carga un periodo entero desde una fuente inventada que no abre ningun
# Excel. Para que funcione no cambia nada de dominio ni de servicio: la fuente solo
# cumple el puerto FuenteDeCasillas.

from decimal import Decimal

import pytest
from sqlalchemy import text

from krishna.dominio.puertos import Seccion, SeccionNoEncontrada
from krishna.servicio.cargas import (
    LibroRechazado,
    calcular_mediciones,
    guardar_casillas,
    registrar_carga,
)


class FuenteEnMemoria:
    """Una fuente de casillas que vive en la memoria, sin archivos ni openpyxl."""

    def __init__(self, casillas_por_hoja, huella="fuente-en-memoria"):
        self.casillas_por_hoja = casillas_por_hoja
        self._huella = huella

    def identidad(self):
        return {
            "codigo_deis": "123456",
            "establecimiento": "CESFAM DE PRUEBA",
            "mes": "MARZO",
            "anio": 2026,
            "version": "fuente en memoria",
            "serie": "A",
        }

    def huella(self):
        return self._huella

    def origen(self):
        return "memoria://prueba"

    def casillas_de(self, seccion: Seccion):
        if seccion.hoja not in self.casillas_por_hoja:
            raise SeccionNoEncontrada(seccion.hoja, seccion.fila_marcador)
        return self.casillas_por_hoja[seccion.hoja]


def casilla(fila, columna, valor, sexo="Hombres"):
    return {
        "fila": fila,
        "columna": columna,
        "etiqueta_fila": "Neumonía",
        "encabezado": {"grupo": "RANGO ETARIO Y SEXO", "rango_etario": "Menos de 1 año", "sexo": sexo},
        "valor": valor,
    }


def test_una_fuente_sin_excel_carga_valida_y_calcula(conexion, catalogo):
    conexion.execute(
        text(
            "INSERT INTO nucleo.poblacion_inscrita_validada"
            "   (establecimiento_id, anio, cantidad, fuente, registrado_por)"
            " VALUES (:establecimiento, 2025, 1000, 'Poblacion de prueba', 'pytest')"
        ),
        {"establecimiento": catalogo["establecimiento_id"]},
    )
    fuente = FuenteEnMemoria({"A04": [casilla(13, 5, 4), casilla(13, 6, 6, sexo="Mujeres"), casilla(14, 5, 5)]})

    carga = registrar_carga(conexion, fuente, "pytest")
    casillas = guardar_casillas(conexion, fuente, carga)
    [resultado] = calcular_mediciones(conexion, carga)

    assert casillas == 3
    assert resultado["numerador"] == 15
    assert resultado["valor"] == Decimal("0.015")
    assert resultado["linaje"] == 3

    anotada = conexion.execute(
        text("SELECT archivo_ruta, estado, version_esquema FROM cruda.carga WHERE id = :id"),
        {"id": carga["id"]},
    ).one()
    assert anotada.archivo_ruta == "memoria://prueba"
    assert anotada.estado == "validada"
    assert anotada.version_esquema == "fuente en memoria"


def test_si_la_fuente_no_tiene_la_seccion_la_carga_se_rechaza(conexion, catalogo):
    fuente = FuenteEnMemoria({}, huella="fuente-sin-secciones")
    carga = registrar_carga(conexion, fuente, "pytest")

    with pytest.raises(LibroRechazado, match="no hay una sección"):
        guardar_casillas(conexion, fuente, carga)
