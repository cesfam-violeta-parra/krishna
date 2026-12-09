from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from krishna.almacen import consultas, repositorios
from krishna.ingesta.fuente_excel import LibroREM
from krishna.servicio.cargas import (
    LibroRechazado,
    calcular_mediciones,
    guardar_casillas,
    recalcular_carga,
    registrar_carga,
)

FORMATO_SERIE_A = Path(__file__).parents[2] / "formatos-rem" / "2026" / "SA_26_V1.2(19.02.26).xlsm"


class MotorPrestado:
    """Hace pasar la conexion de la prueba por donde el servicio espera un motor.

    recalcular_carga abre su propia transaccion, y si fuera la de verdad lo que escriba
    quedaria guardado y la prueba siguiente lo encontraria. Aqui begin() solo presta la
    conexion: la transaccion la sigue mandando la prueba, que la deshace al terminar.
    """

    def __init__(self, conexion):
        self.conexion = conexion

    def begin(self):
        @contextmanager
        def prestar():
            yield self.conexion

        return prestar()


def cargar(conexion, ruta):
    fuente = LibroREM(ruta)
    carga = registrar_carga(conexion, fuente, "pytest")
    casillas = guardar_casillas(conexion, fuente, carga)
    return carga, casillas


# En el libro de prueba todas las casillas valen 1: la seccion A de A04 tiene 442
# casillas y 379 son de edad y sexo, asi que el numerador de IAAPS-3 es 379.

def test_sin_poblacion_la_medicion_queda_no_calculable(conexion, catalogo, libro_de_prueba):
    carga, casillas = cargar(conexion, libro_de_prueba("MARZO"))
    [resultado] = calcular_mediciones(conexion, carga)

    assert casillas == 442
    assert resultado["numerador"] == 379
    assert resultado["valor"] is None
    assert resultado["linaje"] == 379

    causa = conexion.execute(
        text("SELECT causa_no_calculable FROM indicadores.medicion WHERE id = :id"),
        {"id": resultado["medicion"]},
    ).scalar()
    assert causa.startswith("Falta el denominador")


def test_el_mismo_libro_no_se_carga_dos_veces(conexion, catalogo, libro_de_prueba):
    ruta = libro_de_prueba("MARZO")
    cargar(conexion, ruta)

    with pytest.raises(LibroRechazado, match="ya se cargó"):
        cargar(conexion, ruta)


def test_un_libro_sin_mes_se_rechaza(conexion, catalogo):
    with pytest.raises(LibroRechazado, match="mes válido"):
        cargar(conexion, FORMATO_SERIE_A)


def test_con_poblacion_se_calcula_el_valor(conexion, catalogo, libro_de_prueba):
    conexion.execute(
        text(
            "INSERT INTO nucleo.poblacion_inscrita_validada"
            "   (establecimiento_id, anio, cantidad, fuente, registrado_por)"
            " VALUES (:establecimiento, 2025, 1000, 'Poblacion de prueba', 'pytest')"
        ),
        {"establecimiento": catalogo["establecimiento_id"]},
    )
    carga, _ = cargar(conexion, libro_de_prueba("ABRIL"))
    [resultado] = calcular_mediciones(conexion, carga)

    assert resultado["denominador"] == 1000
    assert resultado["valor"] == Decimal("0.379")

def test_un_indicador_puede_calcular_el_denominador_desde_el_rem(
    conexion, catalogo, libro_de_prueba
):
    seccion_id = conexion.execute(
        text(
            "SELECT seccion_id"
            " FROM indicadores.componente_definicion"
            " WHERE definicion_id = :definicion AND rol = 'numerador'"
        ),
        {"definicion": catalogo["definicion_id"]},
    ).scalar_one()

    conexion.execute(
        text(
            "INSERT INTO indicadores.componente_definicion"
            "   (definicion_id, rol, seccion_id, selector)"
            " VALUES (:definicion, 'denominador', :seccion,"
            "         CAST(:selector AS jsonb))"
        ),
        {
            "definicion": catalogo["definicion_id"],
            "seccion": seccion_id,
            "selector": '{"grupo": "RANGO ETARIO Y SEXO"}',
        },
    )

    conexion.execute(
        text(
            "UPDATE indicadores.definicion_indicador"
            " SET especificacion = CAST(:especificacion AS jsonb)"
            " WHERE id = :definicion"
        ),
        {
            "definicion": catalogo["definicion_id"],
            "especificacion": (
                '{"denominador": "Casillas REM",'
                ' "denominador_fuente": "rem"}'
            ),
        },
    )

    carga, _ = cargar(
        conexion,
        libro_de_prueba("ABRIL", variante="denominador-rem"),
    )
    [resultado] = calcular_mediciones(conexion, carga)

    assert resultado["numerador"] == 379
    assert resultado["denominador"] == 379
    assert resultado["valor"] == Decimal(1)

    linaje_por_rol = conexion.execute(
        text(
            "SELECT rol, count(*)"
            " FROM indicadores.linaje_medicion"
            " WHERE medicion_id = :medicion"
            " GROUP BY rol"
        ),
        {"medicion": resultado["medicion"]},
    ).all()

    assert dict(linaje_por_rol) == {
        "numerador": 379,
        "denominador": 379,
    }

    assert resultado["linaje"] == 758


# RN3: recalcular crea una medicion nueva que reemplaza a la vigente, nunca a
# una que ya fue reemplazada, y guarda el motivo. El historial (RF06) trae todas
# las versiones desde cualquiera de ellas, de la mas nueva a la mas antigua, y
# dice cual rige.

def test_recalcular_reemplaza_a_la_vigente_con_su_motivo(conexion, catalogo, libro_de_prueba):
    carga, _ = cargar(conexion, libro_de_prueba("MAYO"))

    [primera] = calcular_mediciones(conexion, carga)
    [segunda] = calcular_mediciones(conexion, carga, "motivo uno")
    [tercera] = calcular_mediciones(conexion, carga, "motivo dos")

    assert primera["reemplaza_a"] is None
    assert segunda["reemplaza_a"] == primera["medicion"]
    assert tercera["reemplaza_a"] == segunda["medicion"]

    motivo = conexion.execute(
        text("SELECT motivo_reemplazo FROM indicadores.medicion WHERE id = :id"),
        {"id": tercera["medicion"]},
    ).scalar()
    assert motivo == "motivo dos"

    # Pedido desde la del medio, el historial sale entero.
    versiones = consultas.versiones_de_medicion(conexion, segunda["medicion"])
    assert [v["id"] for v in versiones] == [tercera["medicion"], segunda["medicion"], primera["medicion"]]
    assert [v["vigente"] for v in versiones] == [True, False, False]
    assert [v["motivo_reemplazo"] for v in versiones] == ["motivo dos", "motivo uno", None]


def test_recalcular_una_carga_entera_reemplaza_con_su_motivo(conexion, catalogo, libro_de_prueba):
    carga, _ = cargar(conexion, libro_de_prueba("JUNIO"))
    [primera] = calcular_mediciones(conexion, carga)

    [nueva] = recalcular_carga(MotorPrestado(conexion), carga["id"], "llego el denominador", quien="prueba")

    assert nueva["reemplaza_a"] == primera["medicion"]
    motivo = conexion.execute(
        text("SELECT motivo_reemplazo FROM indicadores.medicion WHERE id = :id"),
        {"id": nueva["medicion"]},
    ).scalar_one()
    assert motivo == "llego el denominador"


def test_recalcular_una_carga_que_no_existe_se_rechaza(conexion, catalogo):
    with pytest.raises(LibroRechazado, match="No existe la carga"):
        recalcular_carga(MotorPrestado(conexion), 9999, "da lo mismo", quien="prueba")


def test_la_base_no_deja_reemplazar_sin_motivo(conexion, catalogo, libro_de_prueba):
    carga, _ = cargar(conexion, libro_de_prueba("MARZO"))
    [medicion] = calcular_mediciones(conexion, carga)

    # La fila va completa menos el motivo: asi la rechaza la falta de motivo y no otra
    # columna vacia.
    with pytest.raises(IntegrityError, match="medicion_reemplazo_con_motivo"):
        with conexion.begin_nested():
            conexion.execute(
                text(
                    "INSERT INTO indicadores.medicion"
                    "   (definicion_id, version_definicion, codigo, anio_normativo, establecimiento_id,"
                    "    periodo_id, corte, no_calculable, causa_no_calculable, reemplaza_a)"
                    " SELECT definicion_id, version_definicion, codigo, anio_normativo, establecimiento_id,"
                    "        periodo_id, corte, true, 'prueba', id"
                    "   FROM indicadores.medicion WHERE id = :id"
                ),
                {"id": medicion["medicion"]},
            )


# IAAPS-3 version 2 suma las cinco partes de la orientacion tecnica. Con todas las
# casillas en 1, el numerador es 379 + 2 + 34 + 36 + 34 = 485.

def test_la_version_2_suma_las_cinco_partes(conexion, agregar_version_2, libro_de_prueba):
    agregar_version_2()
    carga, casillas = cargar(conexion, libro_de_prueba("JUNIO"))
    [resultado] = calcular_mediciones(conexion, carga)

    assert casillas == 442 + 1650 + 222 + 37 + 46
    assert resultado["numerador"] == 485
    assert resultado["linaje"] == 485

    version = conexion.execute(
        text("SELECT version_definicion FROM indicadores.medicion WHERE id = :id"),
        {"id": resultado["medicion"]},
    ).scalar()
    assert version == 2


def test_la_version_2_reemplaza_a_la_medicion_de_la_version_1(conexion, agregar_version_2, libro_de_prueba):
    primera, _ = cargar(conexion, libro_de_prueba("JULIO"))
    [anterior] = calcular_mediciones(conexion, primera)
    agregar_version_2()

    # La primera carga no guardo las secciones nuevas: recalcularla no puede
    # completar el numerador con ceros.
    with pytest.raises(LibroRechazado, match="no tiene casillas de A07"):
        calcular_mediciones(conexion, primera, "Numerador completo")

    segunda, _ = cargar(conexion, libro_de_prueba("JULIO", variante="b"))
    [nueva] = calcular_mediciones(conexion, segunda)

    assert anterior["numerador"] == 379
    assert nueva["numerador"] == 485
    assert nueva["reemplaza_a"] == anterior["medicion"]


def test_la_base_no_deja_dos_cargas_del_mismo_archivo(
    conexion, catalogo, libro_de_prueba
):
    """El aviso amable lo da la consulta previa; que no pase, lo garantiza la base."""
    fuente = LibroREM(libro_de_prueba("MARZO"))
    carga, _ = cargar(conexion, libro_de_prueba("MARZO"))

    with pytest.raises(IntegrityError, match="ix_carga_huella"):
        with conexion.begin_nested():
            repositorios.anotar_carga(
                conexion,
                establecimiento_id=catalogo["establecimiento_id"],
                serie_id=carga["serie_id"],
                periodo_id=carga["periodo_id"],
                ruta="otra/ruta.xlsm",
                huella=fuente.huella(),
                usuario="pytest",
                version="prueba",
            )


def test_a01_guarda_ruta_fila_en_la_base(
    conexion, catalogo, libro_de_prueba
):
    conexion.execute(
        text(
            "INSERT INTO curada.seccion_rem"
            "   (serie_id, hoja, codigo, nombre, fila_marcador,"
            "    filas_encabezado, niveles_encabezado, columna_etiquetas,"
            "    primera_fila_dato, dimensiones_de_fila)"
            " VALUES (:serie, 'A01', 'A',"
            "    'CONTROLES DE SALUD SEXUAL Y REPRODUCTIVA',"
            "    8, ARRAY[9, 10], ARRAY['grupo', 'rango_etario'],"
            "    1, 11,"
            "    CAST(:dimensiones_de_fila AS jsonb))"
        ),
        {
            "serie": catalogo["serie_id"],
            "dimensiones_de_fila": (
                '{"tipo_control": 1, "profesional": 2}'
            ),
        },
    )

    carga, _ = cargar(
        conexion,
        libro_de_prueba("SEPTIEMBRE", variante="ruta-fila"),
    )

    ruta_fila = conexion.execute(
        text(
            "SELECT ruta_fila"
            "  FROM curada.celda_origen c"
            "  JOIN curada.seccion_rem s ON s.id = c.seccion_id"
            " WHERE c.carga_id = :carga"
            "   AND s.hoja = 'A01'"
            "   AND c.fila = 11"
            " ORDER BY c.columna"
            " LIMIT 1"
        ),
        {"carga": carga["id"]},
    ).scalar_one()

    assert ruta_fila == {
        "tipo_control": "Preconcepcional",
        "profesional": "Médico/a",
    }
