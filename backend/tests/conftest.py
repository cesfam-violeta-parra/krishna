# Preparacion compartida por las pruebas que usan base de datos.
#
# Nunca usan la base de parra: la direccion sale de KRISHNA_BD_PRUEBA_URL, y el
# nombre de la base tiene que terminar en _prueba o no se corre nada. Cada prueba
# trabaja dentro de una transaccion que se deshace al terminar, asi la base queda
# limpia para la siguiente.
#
# Si falta la base de pruebas o no responde, fuera del CI las pruebas que la usan se
# saltan. En el CI, donde GitHub pone GITHUB_ACTIONS=true, la corrida termina con error:
# ahi la base tiene que estar, y con esas pruebas saltadas el CI quedaria en verde sin
# haberlas corrido.
#
# La suite corre de a una por servidor de PostgreSQL. Dentro de una base, el procesador
# de libros sale sin procesar nada si otra sesion tiene su candado; y en todo el
# servidor, test_inyeccion_sql le cambia la clave al rol krishna_servicio, asi que dos
# corridas chocan aunque cada una use su propia base.

import importlib.util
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
FORMATO_SERIE_P = BACKEND.parent / "formatos-rem" / "2026" / "SP_26_V1.2.xlsm"

load_dotenv(BACKEND / ".env")

# La clave que cifra el secreto de la app (servicio/cifrado.py). La de las pruebas es fija y
# no sirve para nada mas; tiene que estar antes de migrar, porque una migracion cifra los
# secretos que encuentre. Si el .env trae otra, se usa esa.
CLAVE_DE_LOS_SECRETOS_DE_PRUEBA = "0123456789abcdef" * 4
os.environ.setdefault("KRISHNA_CLAVE_DOS_PASOS", CLAVE_DE_LOS_SECRETOS_DE_PRUEBA)


def sin_base_de_pruebas(motivo):
    """Salta las pruebas que usan la base, o en el CI termina la corrida con error."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        pytest.exit(f"{motivo}. En el CI las pruebas con base de datos no se saltan.", returncode=1)
    pytest.skip(f"{motivo}: se saltan las pruebas con base de datos")


@pytest.fixture(scope="session")
def motor_de_prueba():
    url = os.environ.get("KRISHNA_BD_PRUEBA_URL")
    if not url:
        sin_base_de_pruebas("Falta KRISHNA_BD_PRUEBA_URL")

    nombre = make_url(url).database or ""
    if not nombre.endswith("_prueba"):
        pytest.exit(f"La base de pruebas tiene que terminar en _prueba y se llama {nombre!r}. No se corre nada.")

    motor = create_engine(url)
    try:
        with motor.connect():
            pass
    except OperationalError:
        sin_base_de_pruebas("La base de pruebas no responde")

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

    return {"establecimiento_id": establecimiento_id, "serie_id": serie_id, "definicion_id": definicion_id}


@pytest.fixture(scope="session")
def libro_de_prueba(tmp_path_factory):
    """Arma un libro de la serie A donde valen 1 las casillas de las hojas usadas por los indicadores en prueba.

    Asi los resultados se saben de antemano. La seccion A de A04 tiene 442 casillas y
    379 son de edad y sexo: el numerador de la version 1. La version 2 suma ademas 2
    casillas de A07, 34 de A08, 36 de A23 y 34 de A32, en total 485.

    Dos libros del mismo mes con distinta variante tienen distinta huella, y sirven
    para probar una segunda carga del mismo periodo. cambios escribe valores en casillas
    puntuales, por ejemplo {"A04!E13": "12a"}, para probar la validacion.
    """
    carpeta = tmp_path_factory.mktemp("libros")
    armados = {}

    def armar(mes="MARZO", variante="", cambios=None):
        clave = (mes, variante, tuple(sorted((cambios or {}).items())))

        if clave not in armados:
            libro = openpyxl.load_workbook(
                FORMATO_SERIE_A,
                keep_vba=True,
            )

            for nombre_hoja in [
                "A01",
                "A02",
                "A04",
                "A05",
                "A06",
                "A07",
                "A08",
                "A09",
                "A23",
                "A26",
                "A32",
                "A33",
            ]:
                hoja = libro[nombre_hoja]

                for fila in hoja.iter_rows():
                    for celda in fila:
                        if es_casilla_de_dato(
                            hoja,
                            celda.row,
                            celda.column,
                        ):
                            celda.value = 1

            for referencia, valor in (cambios or {}).items():
                nombre_hoja, coordenada = referencia.split("!")
                libro[nombre_hoja][coordenada] = valor

            nombre = libro["NOMBRE"]
            nombre["B3"] = f"CESFAM DE PRUEBA {variante}".strip()
            nombre["B6"] = mes

            for i, digito in enumerate("123456"):
                nombre.cell(row=3, column=3 + i).value = digito

            # Cada variante con su propio archivo: con el mismo nombre, el libro con
            # cambios pisaba al de siempre, y la prueba siguiente recibia el cambiado.
            ruta = carpeta / f"SA_2026_{mes}{variante}_{len(armados)}.xlsm"
            libro.save(ruta)
            armados[clave] = ruta

        return armados[clave]

    return armar


@pytest.fixture(scope="session")
def libro_p_de_prueba(tmp_path_factory):
    """Arma un libro de la serie P con cifras sabidas en la seccion A de P2.

    total es lo que vale cada casilla de la fila de niños en control, y normal cada una de
    la fila «Normal». IAAPS-18 suma 18 casillas de cada una —de 1 a 23 meses, hombres y
    mujeres—, asi que con normal=1 y total=2 da 50 %. Las demas casillas de P2 quedan en
    blanco. cambios escribe casillas puntuales de cualquier hoja, como en la serie A.
    """
    carpeta = tmp_path_factory.mktemp("libros_p")
    armados = {}

    def armar(mes="JUNIO", normal=1, total=2, variante="", cambios=None):
        clave = (mes, normal, total, variante, tuple(sorted((cambios or {}).items())))
        if clave not in armados:
            libro = openpyxl.load_workbook(FORMATO_SERIE_P, keep_vba=True)
            hoja = libro["P2"]
            for columna in range(1, hoja.max_column + 1):
                if es_casilla_de_dato(hoja, 12, columna):
                    hoja.cell(12, columna).value = total
                if es_casilla_de_dato(hoja, 36, columna):
                    hoja.cell(36, columna).value = normal
            for referencia, valor in (cambios or {}).items():
                nombre_hoja, coordenada = referencia.split("!")
                libro[nombre_hoja][coordenada] = valor

            nombre = libro["NOMBRE"]
            nombre["B3"] = f"CESFAM DE PRUEBA {variante}".strip()
            nombre["B6"] = mes
            for i, digito in enumerate("123456"):
                nombre.cell(row=3, column=3 + i).value = digito

            ruta = carpeta / f"SP_2026_{mes}_{normal}_{total}{variante}_{len(armados)}.xlsm"
            libro.save(ruta)
            armados[clave] = ruta
        return armados[clave]

    return armar


@pytest.fixture
def agregar_version_2(conexion, catalogo):
    """Devuelve una funcion que agrega IAAPS-3 version 2 con la receta de su migracion.

    Se usa la funcion de la migracion y no una copia, para que las pruebas verifiquen
    las mismas etiquetas que van a llegar a la base.
    """
    ruta = next((BACKEND / "migraciones" / "versions").glob("*_iaaps_3_version_2.py"))
    especificacion = importlib.util.spec_from_file_location("migracion_iaaps_3_version_2", ruta)
    migracion = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(migracion)
    return lambda: migracion.agregar_version_2(conexion)

@pytest.fixture
def agregar_iaaps_4(conexion, catalogo):
    """Devuelve una funcion que agrega IAAPS-4 usando su migracion."""

    ruta = next(
        (BACKEND / "migraciones" / "versions").glob(
            "*_catalogo_iaaps_4_2026.py"
        )
    )

    especificacion = importlib.util.spec_from_file_location(
        "migracion_catalogo_iaaps_4",
        ruta,
    )

    migracion = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(migracion)

    return lambda: migracion.agregar_iaaps_4(conexion)
