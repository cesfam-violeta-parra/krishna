# Preparacion compartida por las pruebas que usan base de datos.
#
# Nunca usan la base de parra: la direccion sale de KRISHNA_BD_PRUEBA_URL, y el
# nombre de la base tiene que terminar en _prueba o no se corre nada. Cada prueba
# trabaja dentro de una transaccion que se deshace al terminar, asi la base queda
# limpia para la siguiente. Si no hay base de pruebas, esas pruebas se saltan.

import os
from pathlib import Path

import openpyxl
import pytest
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from krishna.ingesta.excel import es_casilla_de_dato

BACKEND = Path(__file__).parents[1]
FORMATO_SERIE_A = BACKEND.parent / "formatos-rem" / "2026" / "SA_26_V1.2(19.02.26).xlsm"

load_dotenv(BACKEND / ".env")


@pytest.fixture(scope="session")
def motor_de_prueba():
    url = os.environ.get("KRISHNA_BD_PRUEBA_URL")
    if not url:
        pytest.skip("Falta KRISHNA_BD_PRUEBA_URL: se saltan las pruebas con base de datos")

    nombre = make_url(url).database or ""
    if not nombre.endswith("_prueba"):
        pytest.exit(f"La base de pruebas tiene que terminar en _prueba y se llama {nombre!r}. No se corre nada.")

    motor = create_engine(url)
    try:
        with motor.connect():
            pass
    except OperationalError:
        pytest.skip("La base de pruebas no responde: se saltan las pruebas con base de datos")

    # El esquema se arma con las mismas migraciones del sistema. env.py toma la
    # direccion de KRISHNA_BD_URL, asi que mientras migra apunta a la de pruebas.
    anterior = os.environ.get("KRISHNA_BD_URL")
    os.environ["KRISHNA_BD_URL"] = url
    try:
        config = Config(str(BACKEND / "alembic.ini"))
        config.set_main_option("script_location", str(BACKEND / "migraciones"))
        command.upgrade(config, "head")
    finally:
        if anterior is None:
            del os.environ["KRISHNA_BD_URL"]
        else:
            os.environ["KRISHNA_BD_URL"] = anterior

    return motor


@pytest.fixture
def conexion(motor_de_prueba):
    """Una conexion con la transaccion abierta, que se deshace al terminar la prueba."""
    with motor_de_prueba.connect() as conexion:
        transaccion = conexion.begin()
        yield conexion
        transaccion.rollback()


@pytest.fixture
def catalogo(conexion):
    """El CESFAM, la serie A 2026, la seccion A de A04 y la receta de IAAPS-3."""
    establecimiento_id = conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('123456', 'CESFAM DE PRUEBA', 'Servicio de Salud de prueba') RETURNING id"
    )).scalar()
    serie_id = conexion.execute(text(
        "INSERT INTO curada.serie_rem (codigo, nombre, anio_normativo)"
        " VALUES ('A', 'Serie A', 2026) RETURNING id"
    )).scalar()
    seccion_id = conexion.execute(text(
        "INSERT INTO curada.seccion_rem (serie_id, hoja, codigo, nombre, fila_marcador,"
        "   filas_encabezado, niveles_encabezado, columna_etiquetas, primera_fila_dato)"
        " VALUES (:serie, 'A04', 'A', 'CONSULTAS MEDICAS', 8,"
        "   ARRAY[9, 10, 11], ARRAY['grupo', 'rango_etario', 'sexo'], 1, 12) RETURNING id"
    ), {"serie": serie_id}).scalar()
    definicion_id = conexion.execute(text(
        "INSERT INTO indicadores.definicion_indicador"
        "   (codigo, familia, anio_normativo, enunciado, factor, especificacion, vigente_desde)"
        " VALUES ('IAAPS-3', 'IAAPS', 2026, 'Tasa de consultas medicas de morbilidad', 1,"
        "   CAST(:especificacion AS jsonb), '2026-01-01') RETURNING id"
    ), {"especificacion": '{"denominador": "Poblacion inscrita validada FONASA",'
                          ' "denominador_fuente": "poblacion_inscrita_validada_anio_anterior"}'}).scalar()
    conexion.execute(text(
        "INSERT INTO indicadores.componente_definicion (definicion_id, rol, seccion_id, selector)"
        " VALUES (:definicion, 'numerador', :seccion, CAST(:selector AS jsonb))"
    ), {"definicion": definicion_id, "seccion": seccion_id, "selector": '{"grupo": "RANGO ETARIO Y SEXO"}'})

    return {"establecimiento_id": establecimiento_id, "definicion_id": definicion_id}


@pytest.fixture(scope="session")
def libro_de_prueba(tmp_path_factory):
    """Arma un libro de la serie A donde todas las casillas de A04 valen 1.

    Asi los resultados se saben de antemano: la seccion A tiene 442 casillas y
    379 de ellas son de edad y sexo, el numerador de IAAPS-3.
    """
    carpeta = tmp_path_factory.mktemp("libros")
    armados = {}

    def armar(mes="MARZO"):
        if mes not in armados:
            libro = openpyxl.load_workbook(FORMATO_SERIE_A, keep_vba=True)
            hoja = libro["A04"]
            for fila in hoja.iter_rows():
                for celda in fila:
                    if es_casilla_de_dato(hoja, celda.row, celda.column):
                        celda.value = 1
            nombre = libro["NOMBRE"]
            nombre["B3"] = "CESFAM DE PRUEBA"
            nombre["B6"] = mes
            for i, digito in enumerate("123456"):
                nombre.cell(row=3, column=3 + i).value = digito
            ruta = carpeta / f"SA_2026_{mes}.xlsm"
            libro.save(ruta)
            armados[mes] = ruta
        return armados[mes]

    return armar
