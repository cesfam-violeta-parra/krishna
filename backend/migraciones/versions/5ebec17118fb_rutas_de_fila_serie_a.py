"""rutas de fila serie a

Revision ID: 5ebec17118fb
Revises: a7c25e10b9d4
Create Date: 2026-09-20 18:23:52.522269

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5ebec17118fb'
down_revision: Union[str, Sequence[str], None] = 'c4b8e2d1a930'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Describe que columnas del REM forman la identidad semantica de una fila.
    # Ejemplo A01:
    # {"tipo_control": 1, "profesional": 2}
    op.execute("""
        ALTER TABLE curada.seccion_rem
        ADD COLUMN columnas_etiquetas jsonb
    """)

    # Conserva el significado completo de la fila de cada casilla extraida.
    # Es el equivalente, para las filas, de ruta_encabezado para las columnas.
    op.execute("""
        ALTER TABLE curada.celda_origen
        ADD COLUMN ruta_fila jsonb
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE curada.celda_origen
        DROP COLUMN IF EXISTS ruta_fila
    """)

    op.execute("""
        ALTER TABLE curada.seccion_rem
        DROP COLUMN IF EXISTS columnas_etiquetas
    """)