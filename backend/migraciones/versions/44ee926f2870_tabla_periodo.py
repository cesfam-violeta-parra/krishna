"""tabla periodo

Revision ID: 44ee926f2870
Revises: cb40bb35e0b6
Create Date: 2026-09-10 04:02:40.281842

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '44ee926f2870'
down_revision: Union[str, Sequence[str], None] = 'cb40bb35e0b6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE nucleo.periodo (
            id     bigserial PRIMARY KEY,
            anio   int  NOT NULL CHECK (anio BETWEEN 2000 AND 2100),
            mes    int  NOT NULL CHECK (mes BETWEEN 1 AND 12),
            inicio date NOT NULL,
            fin    date NOT NULL,
            UNIQUE (anio, mes),
            CHECK (fin >= inicio)
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE nucleo.periodo")
