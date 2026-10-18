"""historial de metas

Revision ID: 5b2d7c9e0f13
Revises: 34cd14971dd5
Create Date: 2026-10-18 02:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = '5b2d7c9e0f13'
down_revision: Union[str, Sequence[str], None] = '34cd14971dd5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Las metas pasan a poder ponerse desde la pantalla, y por eso necesitan historial.
#
# Hasta ahora solo las escribia el catalogo, y guardar una nueva pisaba la anterior. Si
# el referente IAAPS puede cambiarlas, pisar ya no sirve: la meta decide si un mes se ve
# en rango o bajo lo esperado, y despues de cambiarla tiene que poder saberse cual habia
# antes, desde cuando y con que documento. Asi que una meta no se cambia: se guarda otra
# que la reemplaza, igual que las mediciones (RN3).
#
#   reemplaza_a   la meta anterior. Es UNIQUE: cada una se reemplaza una sola vez, asi
#                 las versiones quedan en fila. Y el indice parcial deja una sola
#                 primera por indicador, año y establecimiento. Con las dos reglas nunca
#                 hay dos vigentes para lo mismo, ni aunque dos personas guarden a la
#                 vez: la segunda choca con la primera.
#
#   origen        quien la escribio, el catalogo o la pantalla. El catalogo llena lo que
#                 esta vacio y corrige lo que el mismo puso, pero lo que se puso a mano
#                 no lo pisa. Las que ya habia las escribio el catalogo.
#
# Que el reemplazo sea del mismo indicador, año y establecimiento lo asegura almacen,
# que no acepta como anterior una de otro.
#
# meta_vigente es la que nadie reemplazo todavia. Es una vista para que las consultas
# que pegan la meta a una medicion no repitan cada una la regla.

def upgrade() -> None:
    op.execute("""
        ALTER TABLE indicadores.meta_indicador
            DROP CONSTRAINT meta_indicador_codigo_anio_normativo_establecimiento_id_key,
            ADD COLUMN reemplaza_a bigint UNIQUE REFERENCES indicadores.meta_indicador(id),
            ADD COLUMN origen      text NOT NULL DEFAULT 'catalogo',
            ADD CONSTRAINT meta_origen CHECK (origen IN ('catalogo', 'pantalla'))
    """)
    # El valor por omision solo sirvio para las que ya estaban. Desde aqui, cada meta
    # dice de donde vino.
    op.execute("ALTER TABLE indicadores.meta_indicador ALTER COLUMN origen DROP DEFAULT")
    op.execute("""
        CREATE UNIQUE INDEX meta_una_primera
            ON indicadores.meta_indicador (codigo, anio_normativo, establecimiento_id)
         WHERE reemplaza_a IS NULL
    """)
    op.execute("""
        CREATE VIEW indicadores.meta_vigente AS
        SELECT mt.*
          FROM indicadores.meta_indicador mt
         WHERE NOT EXISTS (
               SELECT 1 FROM indicadores.meta_indicador r WHERE r.reemplaza_a = mt.id)
    """)


# Bajarla deja solo la vigente de cada meta: la tabla de antes no sabia guardar
# historial.
def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS indicadores.meta_vigente")
    op.execute("DROP INDEX IF EXISTS indicadores.meta_una_primera")
    op.execute("ALTER TABLE indicadores.meta_indicador DROP CONSTRAINT meta_indicador_reemplaza_a_fkey")
    op.execute("""
        DELETE FROM indicadores.meta_indicador mt
         WHERE EXISTS (
               SELECT 1 FROM indicadores.meta_indicador r WHERE r.reemplaza_a = mt.id)
    """)
    op.execute("""
        ALTER TABLE indicadores.meta_indicador
            DROP CONSTRAINT meta_origen,
            DROP COLUMN origen,
            DROP COLUMN reemplaza_a,
            ADD CONSTRAINT meta_indicador_codigo_anio_normativo_establecimiento_id_key
                UNIQUE (codigo, anio_normativo, establecimiento_id)
    """)
