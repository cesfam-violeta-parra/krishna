"""indice de observaciones

Revision ID: b9d1f5a3c720
Revises: a6c4e8f2d153
Create Date: 2026-10-22 13:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'b9d1f5a3c720'
down_revision: Union[str, Sequence[str], None] = 'a6c4e8f2d153'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Las observaciones de validacion se buscan por seccion —que secciones de un libro
# tienen observaciones bloqueantes— y seccion_id es una clave foranea sin indice. Sin
# el, cada busqueda recorre la tabla entera, que crece con cada libro.

def upgrade() -> None:
    op.execute(
        "CREATE INDEX ix_observacion_seccion ON cruda.observacion_validacion (seccion_id)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS cruda.ix_observacion_seccion")
