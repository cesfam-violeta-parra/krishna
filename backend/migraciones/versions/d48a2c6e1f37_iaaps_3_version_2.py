"""iaaps 3 version 2 con el numerador completo

Revision ID: d48a2c6e1f37
Revises: b3e1f0a7c952
Create Date: 2026-09-14 18:30:00.000000

"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd48a2c6e1f37'
down_revision: Union[str, Sequence[str], None] = 'b3e1f0a7c952'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# La version 1 de IAAPS-3 sumaba solo la seccion A de A04. La orientacion tecnica
# IAAPS 2026 (v1.0, meta 3 y su anexo de medios de verificacion) pide cinco partes:
#
#   A04 seccion A    celda B12        todas las filas
#   A07 seccion A.1  celdas Z121+AA121  fila Medicina Familiar
#   A08 seccion A.4  celda B41        fila Medico
#   A23 seccion D    celda B58        fila Medico/a
#   A32 seccion C    celdas B28+B29   filas Medicina General y Atencion remota
#
# Esas celdas son formulas del formato que suman casillas de edad y sexo (en A32,
# solo de edad; en A07, las dos columnas de consultas realizadas en APS). Por eso la
# receta suma esas casillas y no la celda del total.
#
# La version 1 no se modifica: las mediciones que ya se calcularon con ella siguen
# apuntando a su receta. Si la base no tiene la serie A 2026 ni la version 1 de
# IAAPS-3, como una base recien creada, no se agrega nada.

SECCIONES = [
    # hoja, codigo, nombre, fila del marcador, filas y niveles del encabezado, primera fila con datos
    ("A07", "A.1", "ATRIBUTOS DE LAS ATENCIONES DE ESPECIALIDAD",
     68, [69, 70], ["atributo", "detalle"], 71),
    ("A08", "A.4", "ATENCIONES DE URGENCIA REALIZADAS EN ESTABLECIMIENTOS ATENCION PRIMARIA NO SAPU",
     37, [38, 39, 40], ["grupo", "rango_etario", "sexo"], 41),
    ("A23", "D", "CONSULTAS DE MORBILIDAD POR ENFERMEDADES RESPIRATORIAS EN SALAS IRA, ERA Y MIXTA",
     54, [55, 56, 57], ["grupo", "rango_etario", "sexo"], 58),
    ("A32", "C", "CONSULTA MEDICA EN ATENCION PRIMARIA DE SALUD POR LLAMADA TELEFONICA O VIDEOLLAMADAS",
     25, [26, 27], ["grupo", "rango_etario"], 28),
]

# Las etiquetas se escriben tal como aparecen en el formato, con sus tildes.
COMPONENTES = [
    # hoja, codigo de la seccion, selector de columnas, filas (None = todas)
    ("A04", "A", {"grupo": "RANGO ETARIO Y SEXO"}, None),
    ("A07", "A.1", {"atributo": "Consultas realizadas en APS e informadas (contenidas en sección A)"},
     ["Medicina Familiar"]),
    ("A08", "A.4", {"grupo": "RANGO ETARIO Y SEXO"}, ["Médico"]),
    ("A23", "D", {"grupo": "RANGO ETARIO Y SEXO"}, ["Médico/a"]),
    ("A32", "C", {"grupo": "RANGO ETARIO"},
     ["Medicina General", "Atención remota de morbilidad (Plataforma Telesalud)"]),
]

MEDIO_DE_VERIFICACION = (
    "REM A04 seccion A, A07 seccion A.1, A08 seccion A.4, A23 seccion D y A32 seccion C"
    " (orientacion tecnica IAAPS 2026 v1.0, meta 3)"
)


def agregar_version_2(conexion):
    """Agrega las secciones que faltan y la version 2 de IAAPS-3 con sus cinco partes.

    Recibe la conexion para que las pruebas usen exactamente esta misma receta.
    """
    serie_id = conexion.execute(sa.text(
        "SELECT id FROM curada.serie_rem WHERE codigo = 'A' AND anio_normativo = 2026"
    )).scalar()
    version_1 = conexion.execute(sa.text(
        "SELECT id FROM indicadores.definicion_indicador"
        " WHERE codigo = 'IAAPS-3' AND anio_normativo = 2026 AND version = 1"
    )).scalar()
    if serie_id is None or version_1 is None:
        return None

    for hoja, codigo, nombre, marcador, filas_encabezado, niveles, primera_fila in SECCIONES:
        conexion.execute(
            sa.text(
                "INSERT INTO curada.seccion_rem (serie_id, hoja, codigo, nombre, fila_marcador,"
                "   filas_encabezado, niveles_encabezado, columna_etiquetas, primera_fila_dato)"
                " VALUES (:serie, :hoja, :codigo, :nombre, :marcador,"
                "   CAST(:filas_encabezado AS int[]), CAST(:niveles AS text[]), 1, :primera_fila)"
                " ON CONFLICT (serie_id, hoja, codigo) DO NOTHING"
            ),
            {"serie": serie_id, "hoja": hoja, "codigo": codigo, "nombre": nombre, "marcador": marcador,
             "filas_encabezado": filas_encabezado, "niveles": niveles, "primera_fila": primera_fila},
        )

    # La version 2 copia la 1 y le quita la advertencia de que el numerador estaba incompleto.
    version_2 = conexion.execute(
        sa.text(
            "INSERT INTO indicadores.definicion_indicador (codigo, familia, anio_normativo, version,"
            "   enunciado, unidad_responsable, factor, especificacion, vigente_desde, vigente_hasta)"
            " SELECT codigo, familia, anio_normativo, 2, enunciado, unidad_responsable, factor,"
            "        (especificacion - 'advertencia')"
            "          || jsonb_build_object('medio_de_verificacion', CAST(:medio AS text)),"
            "        vigente_desde, vigente_hasta"
            "   FROM indicadores.definicion_indicador WHERE id = :version_1"
            " RETURNING id"
        ),
        {"version_1": version_1, "medio": MEDIO_DE_VERIFICACION},
    ).scalar()

    for hoja, codigo, selector, filas in COMPONENTES:
        conexion.execute(
            sa.text(
                "INSERT INTO indicadores.componente_definicion (definicion_id, rol, seccion_id, selector, filas)"
                " SELECT :definicion, 'numerador', id, CAST(:selector AS jsonb), CAST(:filas AS text[])"
                "   FROM curada.seccion_rem WHERE serie_id = :serie AND hoja = :hoja AND codigo = :codigo"
            ),
            {"definicion": version_2, "selector": json.dumps(selector, ensure_ascii=False),
             "filas": filas, "serie": serie_id, "hoja": hoja, "codigo": codigo},
        )

    partes = conexion.execute(
        sa.text("SELECT count(*) FROM indicadores.componente_definicion WHERE definicion_id = :id"),
        {"id": version_2},
    ).scalar()
    if partes != len(COMPONENTES):
        raise RuntimeError(
            f"IAAPS-3 version 2 quedo con {partes} partes y deberian ser {len(COMPONENTES)}:"
            " falta alguna seccion en curada.seccion_rem (la A de A04 tiene que existir con codigo 'A')."
        )
    return version_2


def upgrade() -> None:
    agregar_version_2(op.get_bind())


def downgrade() -> None:
    # Si ya hay mediciones calculadas con la version 2, la base no deja borrarla.
    op.execute(
        "DELETE FROM indicadores.componente_definicion WHERE definicion_id IN"
        " (SELECT id FROM indicadores.definicion_indicador"
        "   WHERE codigo = 'IAAPS-3' AND anio_normativo = 2026 AND version = 2)"
    )
    op.execute(
        "DELETE FROM indicadores.definicion_indicador"
        " WHERE codigo = 'IAAPS-3' AND anio_normativo = 2026 AND version = 2"
    )
    op.execute(
        "DELETE FROM curada.seccion_rem s"
        " WHERE (s.hoja, s.codigo) IN (('A07', 'A.1'), ('A08', 'A.4'), ('A23', 'D'), ('A32', 'C'))"
        "   AND NOT EXISTS (SELECT 1 FROM curada.celda_origen c WHERE c.seccion_id = s.id)"
        "   AND NOT EXISTS (SELECT 1 FROM indicadores.componente_definicion k WHERE k.seccion_id = s.id)"
    )
