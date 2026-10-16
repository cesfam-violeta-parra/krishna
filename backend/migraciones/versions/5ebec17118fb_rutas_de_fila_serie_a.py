"""rutas de fila serie a

Revision ID: 5ebec17118fb
Revises: c4b8e2d1a930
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
    # Que columnas de la hoja forman la identidad de una fila. En A01 una fila no se
    # identifica con un solo nombre: es el tipo de control y el profesional juntos.
    # Ejemplo: {"tipo_control": 1, "profesional": 2}
    op.execute("""
        ALTER TABLE curada.seccion_rem
        ADD COLUMN dimensiones_de_fila jsonb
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
        DROP COLUMN IF EXISTS dimensiones_de_fila
    """)
