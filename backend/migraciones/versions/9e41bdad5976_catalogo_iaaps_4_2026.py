"""catalogo iaaps 4 2026

Revision ID: 9e41bdad5976
Revises: 09ac2dff1a11
Create Date: 2026-10-01 01:12:36.135896

"""

import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "9e41bdad5976"
down_revision: Union[str, Sequence[str], None] = "09ac2dff1a11"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Secciones necesarias para calcular IAAPS-4 a partir de la Serie A 2026.
#
# La orientación técnica identifica celdas totales. KRISHNA no utiliza esas
# fórmulas como origen, sino las celdas editables que las componen, para
# conservar trazabilidad hasta el dato ingresado en el REM.
SECCIONES = [
    (
        "A01",
        "A",
        "CONTROLES DE SALUD",
        8,
        [9, 10],
        ["grupo", "rango_etario"],
        {"tipo_control": 1, "profesional": 2},
        11,
    ),
    (
        "A01",
        "B",
        "CONTROLES DE SALUD INFANTIL",
        33,
        [34, 35],
        ["grupo", "rango_etario"],
        {"tipo_control": 1, "profesional": 2},
        36,
    ),
    (
        "A01",
        "C",
        "OTROS CONTROLES DE SALUD",
        40,
        [41, 42, 43],
        ["grupo", "rango_etario", "sexo"],
        {"tipo_control": 1, "profesional": 2},
        44,
    ),
    (
        "A04",
        "A",
        "CONSULTAS MEDICAS",
        8,
        [9, 10, 11],
        ["grupo", "rango_etario", "sexo"],
        {"actividad": 1},
        12,
    ),
    (
        "A06",
        "A.1",
        "CONTROLES DE SALUD MENTAL",
        8,
        [9, 10, 11],
        ["grupo", "rango_etario", "sexo"],
        {"actividad": 1, "profesional": 2},
        12,
    ),
    (
        "A07",
        "A.1",
        "CONSULTAS MEDICAS DE ESPECIALIDAD",
        68,
        [69, 70],
        ["atributo", "detalle"],
        {"especialidad": 1},
        71,
    ),
    (
        "A08",
        "A.4",
        "CONSULTAS DE MORBILIDAD",
        37,
        [38, 39, 40],
        ["grupo", "rango_etario", "sexo"],
        {"profesional": 1},
        41,
    ),
    (
        "A23",
        "D",
        "CONSULTAS MEDICAS",
        54,
        [55, 56, 57],
        ["grupo", "rango_etario", "sexo"],
        {"profesional": 1},
        58,
    ),
    (
        "A23",
        "E",
        "CONSULTAS DE MORBILIDAD",
        59,
        [60, 61, 62],
        ["grupo", "rango_etario", "sexo"],
        {"profesional": 1},
        63,
    ),
    (
        "A32",
        "C",
        "CONSULTAS DE MORBILIDAD",
        25,
        [26, 27],
        ["grupo", "rango_etario"],
        {"actividad": 1},
        28,
    ),
    (
        "A32",
        "F2",
        "CONTROLES DE SALUD MENTAL A DISTANCIA",
        126,
        [127, 128, 129],
        ["grupo", "rango_etario", "sexo"],
        {"actividad": 1, "profesional": 2},
        130,
    ),
]

COMPONENTES_NUMERADOR = [
    (
        "A07",
        "A.1",
        {
            "atributo": (
                "Total Interconsultas generadas en APS "
                "para derivación Especialidad"
            )
        },
        None,
        None,
    ),
]

COMPONENTES_DENOMINADOR = [
    (
        "A01",
        "A",
        {"grupo": "RANGO ETARIO"},
        None,
        {
            "tipo_control": "Preconcepcional",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "A",
        {"grupo": "RANGO ETARIO"},
        None,
        {
            "tipo_control": "Prenatal",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "A",
        {"grupo": "RANGO ETARIO"},
        None,
        {
            "tipo_control": "Post Parto",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "A",
        {"grupo": "RANGO ETARIO"},
        None,
        {
            "tipo_control": "Post Aborto",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "A",
        {"grupo": "RANGO ETARIO"},
        None,
        {
            "tipo_control": (
                "Puérpera con recién nacido hasta 10 días de vida"
            ),
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "A",
        {"grupo": "RANGO ETARIO"},
        None,
        {
            "tipo_control": (
                "Puérpera con recién nacido entre 11 y 28 días"
            ),
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "A",
        {"grupo": "RANGO ETARIO"},
        None,
        {
            "tipo_control": "Recién nacido hasta 10 días de vida",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "A",
        {"grupo": "RANGO ETARIO"},
        None,
        {
            "tipo_control": "Recién nacido entre 11 y 28 días",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "A",
        {"grupo": "RANGO ETARIO"},
        None,
        {
            "tipo_control": "Ginecológico",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "A",
        {"grupo": "RANGO ETARIO"},
        None,
        {
            "tipo_control": "Climaterio",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "A",
        {"grupo": "RANGO ETARIO"},
        None,
        {
            "tipo_control": "Regulación de Fecundidad",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "B",
        {"grupo": "RANGO ETARIO"},
        None,
        {
            "tipo_control": "De salud",
            "profesional": "Médico/a",
        },
    ),

        # A01/C
    (
        "A01",
        "C",
        {"grupo": "RANGO ETARIO Y SEXO"},
        None,
        {
            "tipo_control": "De Salud Cardiovascular",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "C",
        {"grupo": "RANGO ETARIO Y SEXO"},
        None,
        {
            "tipo_control": "Seguimiento Autovalente con riesgo",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "C",
        {"grupo": "RANGO ETARIO Y SEXO"},
        None,
        {
            "tipo_control": "Seguimiento riesgo dependencia",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "C",
        {"grupo": "RANGO ETARIO Y SEXO"},
        None,
        {
            "tipo_control": "De Infección Transmisión Sexual",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "C",
        {"grupo": "RANGO ETARIO Y SEXO"},
        None,
        {
            "tipo_control": "Otros problemas de salud",
            "profesional": "Médico/a",
        },
    ),
    (
        "A01",
        "C",
        {"grupo": "RANGO ETARIO Y SEXO"},
        None,
        {
            "tipo_control": "Niños/as con necesidades especiales",
            "profesional": "Médico/a",
        },
    ),
    (
        # A04/A
        "A04",
        "A",
        {"grupo": "RANGO ETARIO Y SEXO"},
        None,
        None,
    ),
        # A06/A.1
    (
        "A06",
        "A.1",
        {"grupo": "RANGO ETARIO Y SEXO"},
        None,
        {
            "actividad": "Controles Salud Mental",
            "profesional": "Médico/a",
        },
    ),
        # A07/A.1
    (
        "A07",
        "A.1",
        {
            "atributo": (
                "Consultas realizadas en APS e informadas "
                "(contenidas en sección A)"
            )
        },
        ["Medicina Familiar"],
        None,
    ),
    (
        # A08/A.4
        "A08",
        "A.4",
        {"grupo": "RANGO ETARIO Y SEXO"},
        ["Médico"],
        None,
    ),
    (
         # A23/D
        "A23",
        "D",
        {"grupo": "RANGO ETARIO Y SEXO"},
        ["Médico/a"],
        None,
    ),
    (
         # A23/E
        "A23",
        "E",
        {"grupo": "RANGO ETARIO Y SEXO"},
        ["Médico/a"],
        None,
    ),
    (
        # A32/C
        "A32",
        "C",
        {"grupo": "RANGO ETARIO"},
        [
            "Medicina General",
            "Atención remota de morbilidad (Plataforma Telesalud)",
        ],
        None,
    ),
    (
         # A32/F2 - llamadas telefónicas
        "A32",
        "F2",
        {"grupo": "RANGO ETARIO Y SEXO"},
        None,
        {
            "actividad": "Controles de salud mental por llamadas telefónicas",
            "profesional": "Médico/a",
        },
    ),
    (
        # A32/F2 - videollamadas
        "A32",
        "F2",
        {"grupo": "RANGO ETARIO Y SEXO"},
        None,
        {
            "actividad": "Controles de salud mental por videollamadas",
            "profesional": "Médico/a",
        },
    ),
]

ENUNCIADO = "Porcentaje de derivación al nivel secundario"

ESPECIFICACION = {
    "numerador": "N° SIC de controles y consultas médicas generadas en APS",
    "denominador": "N° total de controles y consultas médicas realizadas en APS",
    "denominador_fuente": "rem",
    "meta": "<= 10%",
    "medio_de_verificacion": (
        "REM Serie A 2026: A01 A/B/C, A04 A, A06 A.1, A07 A.1, "
        "A08 A.4, A23 D/E y A32 C/F2"
    ),
}


def agregar_iaaps_4(conexion):
    """Agrega IAAPS-4 2026 y las secciones REM que necesita."""

    serie_id = conexion.execute(
        sa.text(
            "SELECT id FROM curada.serie_rem "
            "WHERE codigo = 'A' AND anio_normativo = 2026"
        )
    ).scalar()

    if serie_id is None:
        return None

    for (
        hoja,
        codigo,
        nombre,
        marcador,
        filas_encabezado,
        niveles,
        columnas_etiquetas,
        primera_fila,
    ) in SECCIONES:
        conexion.execute(
            sa.text(
                "INSERT INTO curada.seccion_rem "
                "(serie_id, hoja, codigo, nombre, fila_marcador, "
                " filas_encabezado, niveles_encabezado, columna_etiquetas, "
                " dimensiones_de_fila, primera_fila_dato) "
                "VALUES "
                "(:serie, :hoja, :codigo, :nombre, :marcador, "
                " CAST(:filas_encabezado AS int[]), "
                " CAST(:niveles AS text[]), 1, "
                " CAST(:columnas_etiquetas AS jsonb), :primera_fila) "
                "ON CONFLICT (serie_id, hoja, codigo) DO NOTHING"
            ),
            {
                "serie": serie_id,
                "hoja": hoja,
                "codigo": codigo,
                "nombre": nombre,
                "marcador": marcador,
                "filas_encabezado": filas_encabezado,
                "niveles": niveles,
                "columnas_etiquetas": json.dumps(columnas_etiquetas),
                "primera_fila": primera_fila,
            },
        )

    existente = conexion.execute(
        sa.text(
            "SELECT id FROM indicadores.definicion_indicador "
            "WHERE codigo = 'IAAPS-4' "
            "AND anio_normativo = 2026 "
            "AND version = 1"
        )
    ).scalar()

    if existente is not None:
        return existente

    definicion_id = conexion.execute(
        sa.text(
            "INSERT INTO indicadores.definicion_indicador "
            "(codigo, familia, anio_normativo, version, enunciado, "
            " factor, especificacion, vigente_desde) "
            "VALUES "
            "('IAAPS-4', 'IAAPS', 2026, 1, :enunciado, "
            " 100, CAST(:especificacion AS jsonb), '2026-01-01') "
            "RETURNING id"
        ),
        {
            "enunciado": ENUNCIADO,
            "especificacion": json.dumps(
                ESPECIFICACION,
                ensure_ascii=False,
            ),
        },
    ).scalar()

    for hoja, codigo, selector, filas, selector_fila in COMPONENTES_NUMERADOR:
        conexion.execute(
            sa.text(
                "INSERT INTO indicadores.componente_definicion "
                "(definicion_id, rol, seccion_id, selector, filas, selector_fila) "
                "SELECT :definicion, 'numerador', id, "
                "CAST(:selector AS jsonb), CAST(:filas AS text[]), "
                "CAST(:selector_fila AS jsonb) "
                "FROM curada.seccion_rem "
                "WHERE serie_id = :serie "
                "AND hoja = :hoja "
                "AND codigo = :codigo"
            ),
            {
                "definicion": definicion_id,
                "selector": json.dumps(
                    selector,
                    ensure_ascii=False,
                ),
                "filas": filas,
                "selector_fila": (
                    json.dumps(selector_fila, ensure_ascii=False)
                    if selector_fila is not None
                    else None
                ),
                "serie": serie_id,
                "hoja": hoja,
                "codigo": codigo,
            },
        )

    partes = conexion.execute(
        sa.text(
            "SELECT count(*) "
            "FROM indicadores.componente_definicion "
            "WHERE definicion_id = :id "
            "AND rol = 'numerador'"
        ),
        {"id": definicion_id},
    ).scalar()

    if partes != len(COMPONENTES_NUMERADOR):
        raise RuntimeError(
            "IAAPS-4 no pudo crear correctamente "
            "los componentes del numerador"
        )


    for hoja, codigo, selector, filas, selector_fila in COMPONENTES_DENOMINADOR:
        conexion.execute(
            sa.text(
                "INSERT INTO indicadores.componente_definicion "
                "(definicion_id, rol, seccion_id, selector, filas, selector_fila) "
                "SELECT :definicion, 'denominador', id, "
                "CAST(:selector AS jsonb), CAST(:filas AS text[]), "
                "CAST(:selector_fila AS jsonb) "
                "FROM curada.seccion_rem "
                "WHERE serie_id = :serie "
                "AND hoja = :hoja "
                "AND codigo = :codigo"
            ),
            {
                "definicion": definicion_id,
                "selector": json.dumps(
                    selector,
                    ensure_ascii=False,
                ),
                "filas": filas,
                "selector_fila": (
                    json.dumps(
                        selector_fila,
                        ensure_ascii=False,
                    )
                    if selector_fila is not None
                    else None
                ),
                "serie": serie_id,
                "hoja": hoja,
                "codigo": codigo,
            },
        )

    partes_denominador = conexion.execute(
        sa.text(
            "SELECT count(*) "
            "FROM indicadores.componente_definicion "
            "WHERE definicion_id = :id "
            "AND rol = 'denominador'"
        ),
        {"id": definicion_id},
    ).scalar()

    if partes_denominador != len(COMPONENTES_DENOMINADOR):
        raise RuntimeError(
            "IAAPS-4 no pudo crear correctamente "
            "los componentes del denominador"
        )

    return definicion_id


def upgrade() -> None:
    agregar_iaaps_4(op.get_bind())


def downgrade() -> None:
    op.execute(
        "DELETE FROM indicadores.componente_definicion "
        "WHERE definicion_id IN ("
        " SELECT id FROM indicadores.definicion_indicador "
        " WHERE codigo = 'IAAPS-4' "
        " AND anio_normativo = 2026 "
        " AND version = 1"
        ")"
    )

    op.execute(
        "DELETE FROM indicadores.definicion_indicador "
        "WHERE codigo = 'IAAPS-4' "
        "AND anio_normativo = 2026 "
        "AND version = 1"
    )
