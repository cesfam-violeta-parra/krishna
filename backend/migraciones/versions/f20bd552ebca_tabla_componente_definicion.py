"""tabla componente definicion

Revision ID: f20bd552ebca
Revises: 2f67697b06ce
Create Date: 2026-09-10 04:48:34.908623

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f20bd552ebca'
down_revision: Union[str, Sequence[str], None] = '2f67697b06ce'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# El numerador y el denominador de una definicion, uno por fila.
# El selector dice que buscar en semantica: 'las filas IRA Alta y Neumonia, en las
# columnas de menores de 1 año'. Nunca dice fila 15 columna E. Esa traduccion la
# hace el lector usando seccion_rem.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE indicadores.componente_definicion (
            id            bigserial PRIMARY KEY,
            definicion_id bigint NOT NULL REFERENCES indicadores.definicion_indicador(id),
            rol           text   NOT NULL CHECK (rol IN ('numerador','denominador')),
            seccion_id    bigint NOT NULL REFERENCES curada.seccion_rem(id),
            selector      jsonb  NOT NULL,
            operador      text   NOT NULL DEFAULT 'suma'
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS indicadores.componente_definicion")
