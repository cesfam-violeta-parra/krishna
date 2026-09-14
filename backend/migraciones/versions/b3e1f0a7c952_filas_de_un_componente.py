"""filas de un componente

Revision ID: b3e1f0a7c952
Revises: 2c0c9aa1b228
Create Date: 2026-09-14 18:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b3e1f0a7c952'
down_revision: Union[str, Sequence[str], None] = '2c0c9aa1b228'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Algunas partes de un numerador no ocupan toda la seccion, sino solo algunas de sus
# filas: en la seccion A.4 de A08 cuenta la fila del medico y no la de enfermeria.
# Las filas se nombran por su etiqueta, igual que las columnas por su encabezado, y
# nunca por su numero. Si la lista queda vacia, cuentan todas las filas.

def upgrade() -> None:
    op.execute("ALTER TABLE indicadores.componente_definicion ADD COLUMN filas text[]")


def downgrade() -> None:
    op.execute("ALTER TABLE indicadores.componente_definicion DROP COLUMN filas")
