"""observaciones de validacion

Revision ID: f6c1a9d3b284
Revises: d48a2c6e1f37
Create Date: 2026-09-14 20:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f6c1a9d3b284'
down_revision: Union[str, Sequence[str], None] = 'd48a2c6e1f37'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Una observacion de validacion dice que casilla de que carga no cumple cual regla.
# Si alguna es bloqueante, la carga queda en cuarentena y no se calculan los
# indicadores que usan esa seccion. Las advertencias se registran y se muestran.
#
# valor_encontrado guarda lo que traia el libro tal cual, como texto, porque una
# casilla con texto no cabe en la columna numerica de celda_origen.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE cruda.observacion_validacion (
            id               bigserial PRIMARY KEY,
            carga_id         bigint NOT NULL REFERENCES cruda.carga(id),
            seccion_id       bigint NOT NULL REFERENCES curada.seccion_rem(id),
            fila             int    NOT NULL,
            columna          int    NOT NULL,
            etiqueta_fila    text   NOT NULL,
            regla            text   NOT NULL,
            severidad        text   NOT NULL CHECK (severidad IN ('bloqueante', 'advertencia')),
            mensaje          text   NOT NULL,
            valor_encontrado text
        )
    """)
    op.execute("CREATE INDEX ix_observacion_carga ON cruda.observacion_validacion (carga_id, severidad)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS cruda.observacion_validacion")
