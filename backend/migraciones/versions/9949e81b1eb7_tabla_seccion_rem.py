"""tabla seccion rem

Revision ID: 9949e81b1eb7
Revises: b794252c6e39
Create Date: 2026-09-10 04:13:49.708739

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9949e81b1eb7'
down_revision: Union[str, Sequence[str], None] = 'b794252c6e39'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE curada.seccion_rem (
            id                 bigserial PRIMARY KEY,
            serie_id           bigint NOT NULL REFERENCES curada.serie_rem(id),
            hoja               text   NOT NULL,    -- 'A04'
            codigo             text   NOT NULL,    -- 'A', 'A.1'
            nombre             text   NOT NULL,
            fila_marcador      int    NOT NULL,    -- 8   donde dice "SECCION A:"
            filas_encabezado   int[]  NOT NULL,    -- {10,11}
            niveles_encabezado text[] NOT NULL,    -- {rango_etario, sexo}
            columna_etiquetas  int    NOT NULL,    -- 1   la columna A
            primera_fila_dato  int    NOT NULL,    -- 12
            UNIQUE (serie_id, hoja, codigo)
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE curada.seccion_rem")
