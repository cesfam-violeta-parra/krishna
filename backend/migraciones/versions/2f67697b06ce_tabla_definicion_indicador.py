"""tabla definicion indicador

Revision ID: 2f67697b06ce
Revises: 1aa9b249f5c1
Create Date: 2026-09-10 04:47:09.724177

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2f67697b06ce'
down_revision: Union[str, Sequence[str], None] = '1aa9b249f5c1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# La receta del indicador: que mide, de que familia, con que norma.
# El UNIQUE va sobre tres campos, no uno, y eso es a proposito: permite que existan
# la version 1 y la 2 del mismo indicador para el mismo año. Cada medicion apunta a
# la version con que se calculo, asi se puede recalcular marzo de 2026 con la regla
# que regia en marzo de 2026, aunque hoy sea otra.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE indicadores.definicion_indicador (
            id                 bigserial PRIMARY KEY,
            codigo             text NOT NULL,
            familia            text NOT NULL,
            anio_normativo     int  NOT NULL,
            version            int  NOT NULL DEFAULT 1,
            enunciado          text NOT NULL,
            unidad_responsable text,
            factor             numeric NOT NULL DEFAULT 100,
            especificacion     jsonb NOT NULL,
            vigente_desde      date NOT NULL,
            vigente_hasta      date,
            UNIQUE (codigo, anio_normativo, version),
            CHECK (vigente_hasta IS NULL OR vigente_hasta >= vigente_desde)
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS indicadores.definicion_indicador")
