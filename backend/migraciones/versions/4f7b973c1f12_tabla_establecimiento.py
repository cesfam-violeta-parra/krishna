"""tabla establecimiento

Revision ID: 4f7b973c1f12
Revises: 7d8a7f5a625d
Create Date: 2026-09-10 03:44:50.920802

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4f7b973c1f12'
down_revision: Union[str, Sequence[str], None] = '7d8a7f5a625d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Es tabla aunque haya un solo CESFAM: asi se pueden sumar establecimientos sin
# cambiar el esquema.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE nucleo.establecimiento (
            id             bigserial PRIMARY KEY,
            codigo_deis    text NOT NULL UNIQUE,
            nombre         text NOT NULL,
            servicio_salud text NOT NULL,
            creado_en      timestamptz NOT NULL DEFAULT now()
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE nucleo.establecimiento")
