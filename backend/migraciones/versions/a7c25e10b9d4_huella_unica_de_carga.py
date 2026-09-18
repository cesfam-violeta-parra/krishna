"""huella unica de carga

Revision ID: a7c25e10b9d4
Revises: f6c1a9d3b284
Create Date: 2026-09-18 05:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7c25e10b9d4'
down_revision: Union[str, Sequence[str], None] = 'f6c1a9d3b284'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# El mismo archivo no se carga dos veces. Antes eso lo cuidaba una consulta previa, que
# deja una rendija: dos cargas al mismo tiempo la pasan las dos, porque ninguna ve a la
# otra todavia. Con el indice unico lo impide la base misma.
#
# La consulta previa se mantiene igual, porque es la que explica cual fue la carga
# anterior en vez de mostrar un error tecnico.

def upgrade() -> None:
    op.execute("CREATE UNIQUE INDEX ix_carga_huella ON cruda.carga (huella_sha256)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS cruda.ix_carga_huella")
