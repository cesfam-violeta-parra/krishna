"""unidad del usuario: un referente ve solo los indicadores de su unidad

Revision ID: b2d4f6a8c013
Revises: f7a1c3e5b902
Create Date: 2026-10-27 22:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'b2d4f6a8c013'
down_revision: Union[str, Sequence[str], None] = 'f7a1c3e5b902'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# El acceso por rol ya existia; faltaba el alcance por unidad que piden RF14, RNF02, RN7 y
# HU-02: un referente de programa ve los indicadores de su unidad y no los de otras. La
# unidad es la de la estructura interna del CESFAM (RE 206 de 2026), escrita igual que en
# el catalogo, donde cada indicador dice de que unidad es.
#
# Es NULL para quien no tiene una: los roles que miran al establecimiento entero no la
# necesitan, y un referente sin unidad no ve ningun indicador hasta que se la asignen.

def upgrade() -> None:
    op.execute("ALTER TABLE nucleo.usuario ADD COLUMN unidad text")


def downgrade() -> None:
    op.execute("ALTER TABLE nucleo.usuario DROP COLUMN IF EXISTS unidad")
