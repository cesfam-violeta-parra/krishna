"""tabla serie rem

Revision ID: b794252c6e39
Revises: 44ee926f2870
Create Date: 2026-09-10 04:10:18.372400

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b794252c6e39'
down_revision: Union[str, Sequence[str], None] = '44ee926f2870'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE curada.serie_rem (
            id             bigserial PRIMARY KEY,
            codigo         text NOT NULL,      -- 'A', 'P', 'BS', 'D'
            nombre         text NOT NULL,
            anio_normativo int  NOT NULL,
            UNIQUE (codigo, anio_normativo)
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE curada.serie_rem")
