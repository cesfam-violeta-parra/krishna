"""reemplazo de mediciones

Revision ID: 2c0c9aa1b228
Revises: 99dddfba4705
Create Date: 2026-09-14 05:06:14.316594

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2c0c9aa1b228'
down_revision: Union[str, Sequence[str], None] = '99dddfba4705'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Una medicion publicada no se cambia (RN3). Si hay que corregirla, se calcula una
# nueva que la reemplaza y dice por que, y la anterior se conserva.
# reemplaza_a es UNIQUE: cada medicion se reemplaza una sola vez, asi las versiones
# quedan en fila y nunca hay dos vigentes para lo mismo.
# El CHECK obliga a que el reemplazo y su motivo vayan siempre juntos.

def upgrade() -> None:
    op.execute("""
        ALTER TABLE indicadores.medicion
            ADD COLUMN reemplaza_a      bigint UNIQUE REFERENCES indicadores.medicion(id),
            ADD COLUMN motivo_reemplazo text,
            ADD CONSTRAINT medicion_reemplazo_con_motivo
                CHECK ((reemplaza_a IS NULL) = (motivo_reemplazo IS NULL))
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE indicadores.medicion
            DROP CONSTRAINT IF EXISTS medicion_reemplazo_con_motivo,
            DROP COLUMN IF EXISTS motivo_reemplazo,
            DROP COLUMN IF EXISTS reemplaza_a
    """)
