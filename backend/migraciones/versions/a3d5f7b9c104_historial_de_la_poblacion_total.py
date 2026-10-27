"""historial de la poblacion total: un documento nuevo reemplaza al anterior sin borrarlo

Revision ID: a3d5f7b9c104
Revises: e5c3a7b1d904
Create Date: 2026-10-27 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a3d5f7b9c104'
down_revision: Union[str, Sequence[str], None] = 'e5c3a7b1d904'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# La poblacion inscrita validada era un numero por año que se escribia a mano en la base,
# y corregirlo lo pisaba: despues no se podia saber con que poblacion se calculo una cifra
# del pasado. Pasa a tener historial, igual que la poblacion por sexo y edad y las metas:
# un documento nuevo reemplaza al anterior, y el anterior queda.
#
#   reemplaza_a   el documento anterior. Es UNIQUE, para que las versiones queden en fila,
#                 y el indice parcial deja un solo primero por establecimiento y año: nunca
#                 hay dos vigentes, ni aunque dos personas guarden a la vez.
#
# poblacion_inscrita_vigente es la que nadie reemplazo todavia.

def upgrade() -> None:
    op.execute("""
        ALTER TABLE nucleo.poblacion_inscrita_validada
            DROP CONSTRAINT poblacion_inscrita_validada_establecimiento_id_anio_key,
            ADD COLUMN reemplaza_a bigint UNIQUE REFERENCES nucleo.poblacion_inscrita_validada(id)
    """)
    op.execute("""
        CREATE UNIQUE INDEX poblacion_inscrita_una_primera
            ON nucleo.poblacion_inscrita_validada (establecimiento_id, anio)
         WHERE reemplaza_a IS NULL
    """)
    op.execute("""
        CREATE VIEW nucleo.poblacion_inscrita_vigente AS
        SELECT p.*
          FROM nucleo.poblacion_inscrita_validada p
         WHERE NOT EXISTS (
               SELECT 1 FROM nucleo.poblacion_inscrita_validada r WHERE r.reemplaza_a = p.id)
    """)


# Bajarla deja solo la vigente de cada año: la tabla de antes no sabia guardar historial.
def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS nucleo.poblacion_inscrita_vigente")
    op.execute("DROP INDEX IF EXISTS nucleo.poblacion_inscrita_una_primera")
    # Sin la clave foranea primero, borrar una version reemplazada chocaria con la que la
    # reemplazo.
    op.execute(
        "ALTER TABLE nucleo.poblacion_inscrita_validada"
        " DROP CONSTRAINT poblacion_inscrita_validada_reemplaza_a_fkey"
    )
    op.execute("""
        DELETE FROM nucleo.poblacion_inscrita_validada p
         WHERE EXISTS (
               SELECT 1 FROM nucleo.poblacion_inscrita_validada r WHERE r.reemplaza_a = p.id)
    """)
    op.execute("""
        ALTER TABLE nucleo.poblacion_inscrita_validada
            DROP COLUMN reemplaza_a,
            ADD CONSTRAINT poblacion_inscrita_validada_establecimiento_id_anio_key
                UNIQUE (establecimiento_id, anio)
    """)
