"""tabla celda origen

Revision ID: 1aa9b249f5c1
Revises: 44afd02929e4
Create Date: 2026-09-10 04:29:32.419058

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1aa9b249f5c1'
down_revision: Union[str, Sequence[str], None] = '44afd02929e4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
