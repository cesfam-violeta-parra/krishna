"""libros archivados

Revision ID: c5e2a9b7d813
Revises: b81d4e6f2a07
Create Date: 2026-10-19 03:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c5e2a9b7d813'
down_revision: Union[str, Sequence[str], None] = 'b81d4e6f2a07'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Un libro se puede archivar, y uno archivado se puede eliminar.
#
# Archivar no borra nada: el libro queda guardado con sus casillas y sus mediciones,
# pero sale de la lista, no se procesa ni se reintenta, y sus cifras dejan de contar en
# las pantallas. Se puede sacar del archivo. archivada_en dice desde cuando.
#
# Para saber que cifras dejan de contar, cada medicion dice ahora de que carga salio.
# Antes eso solo se sabia siguiendo el linaje hasta las casillas; las que ya existen lo
# toman de ahi.
#
# medicion_a_la_vista es lo que muestran las pantallas: las vigentes —las que nadie
# reemplazo— de cargas que no estan archivadas. Archivar una carga no le devuelve la
# vigencia a la medicion que la suya habia reemplazado: esa quedo atras por un libro mas
# nuevo, y el mes queda sin cifra hasta que se suba otro.
#
# Eliminar si borra, y por eso solo se puede con un libro archivado. De lo eliminado
# queda una fila en carga_eliminada —cual era, de que mes, cuando se elimino—, para que
# el borrado mismo no se pierda.

def upgrade() -> None:
    op.execute("ALTER TABLE cruda.carga ADD COLUMN archivada_en timestamptz")

    op.execute(
        "ALTER TABLE indicadores.medicion"
        " ADD COLUMN carga_id bigint REFERENCES cruda.carga(id)"
    )
    op.execute("""
        UPDATE indicadores.medicion m
           SET carga_id = (
               SELECT min(o.carga_id)
                 FROM indicadores.linaje_medicion l
                 JOIN curada.celda_origen o ON o.id = l.celda_origen_id
                WHERE l.medicion_id = m.id)
    """)
    op.execute("CREATE INDEX ix_medicion_carga ON indicadores.medicion (carga_id)")

    op.execute("""
        CREATE VIEW indicadores.medicion_a_la_vista AS
        SELECT m.*
          FROM indicadores.medicion m
          LEFT JOIN cruda.carga c ON c.id = m.carga_id
         WHERE NOT EXISTS (
               SELECT 1 FROM indicadores.medicion r WHERE r.reemplaza_a = m.id)
           AND c.archivada_en IS NULL
    """)

    op.execute("""
        CREATE TABLE cruda.carga_eliminada (
            id                 bigserial PRIMARY KEY,
            carga_id           bigint NOT NULL,
            establecimiento_id bigint NOT NULL REFERENCES nucleo.establecimiento(id),
            anio               int    NOT NULL,
            mes                int    NOT NULL,
            nombre_archivo     text,
            huella             text   NOT NULL,
            cargada_en         timestamptz NOT NULL,
            archivada_en       timestamptz NOT NULL,
            eliminada_en       timestamptz NOT NULL DEFAULT now()
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS cruda.carga_eliminada")
    op.execute("DROP VIEW IF EXISTS indicadores.medicion_a_la_vista")
    op.execute("DROP INDEX IF EXISTS indicadores.ix_medicion_carga")
    op.execute("ALTER TABLE indicadores.medicion DROP COLUMN IF EXISTS carga_id")
    op.execute("ALTER TABLE cruda.carga DROP COLUMN IF EXISTS archivada_en")
