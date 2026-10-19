"""plantillas

Revision ID: d7a3f1c9e842
Revises: c5e2a9b7d813
Create Date: 2026-10-19 05:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'd7a3f1c9e842'
down_revision: Union[str, Sequence[str], None] = 'c5e2a9b7d813'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Lo que se anota de una plantilla de estructura y proceso: IAAPS-1, 2.1 y 2.2, que no
# salen del REM sino de un documento.
#
# registro_de_plantilla es una anotacion: de que establecimiento, indicador, año y
# corte; con que version de la receta —que es la plantilla—; de que documento salio y
# de que fecha es. respuesta_de_plantilla son sus respuestas, un si o un no por punto.
#
# Una anotacion no se corrige: si llega otro documento, se anota de nuevo y reemplaza a
# la anterior, que queda. Igual que las metas, reemplaza_a es UNIQUE y el indice
# parcial deja una sola primera por establecimiento, indicador, año y corte.
#
# La medicion que sale de una anotacion dice de cual salio en registro_de_plantilla_id,
# como la de un libro dice su carga: es su linaje.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE cruda.registro_de_plantilla (
            id                 bigserial PRIMARY KEY,
            establecimiento_id bigint NOT NULL REFERENCES nucleo.establecimiento(id),
            codigo             text   NOT NULL,
            definicion_id      bigint NOT NULL REFERENCES indicadores.definicion_indicador(id),
            anio               int    NOT NULL CHECK (anio BETWEEN 2000 AND 2100),
            corte              int    NOT NULL CHECK (corte BETWEEN 1 AND 4),
            fuente             text   NOT NULL CHECK (btrim(fuente) <> ''),
            fecha_del_documento date  NOT NULL,
            registrado_por     text   NOT NULL,
            registrado_en      timestamptz NOT NULL DEFAULT now(),
            reemplaza_a        bigint UNIQUE REFERENCES cruda.registro_de_plantilla(id)
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX registro_de_plantilla_una_primera
            ON cruda.registro_de_plantilla (establecimiento_id, codigo, anio, corte)
         WHERE reemplaza_a IS NULL
    """)
    op.execute("""
        CREATE TABLE cruda.respuesta_de_plantilla (
            registro_id bigint  NOT NULL REFERENCES cruda.registro_de_plantilla(id),
            clave       text    NOT NULL,
            respuesta   boolean NOT NULL,
            PRIMARY KEY (registro_id, clave)
        )
    """)
    op.execute(
        "ALTER TABLE indicadores.medicion ADD COLUMN registro_de_plantilla_id bigint"
        " REFERENCES cruda.registro_de_plantilla(id)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE indicadores.medicion DROP COLUMN IF EXISTS registro_de_plantilla_id")
    op.execute("DROP TABLE IF EXISTS cruda.respuesta_de_plantilla")
    op.execute("DROP TABLE IF EXISTS cruda.registro_de_plantilla")
