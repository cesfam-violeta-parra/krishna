"""selector de fila semantico para componentes

Revision ID: 09ac2dff1a11
Revises: 5ebec17118fb
Create Date: 2026-09-30 23:39:42.221691

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '09ac2dff1a11'
down_revision: Union[str, Sequence[str], None] = '5ebec17118fb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Agrega un selector semantico para las dimensiones de la fila."""
    op.add_column(
        "componente_definicion",
        sa.Column(
        "selector_fila",
        postgresql.JSONB(),
        nullable=True,
),
        schema="indicadores",
    )


def downgrade() -> None:
    """Elimina el selector semantico de fila."""
    op.drop_column(
        "componente_definicion",
        "selector_fila",
        schema="indicadores",
    )