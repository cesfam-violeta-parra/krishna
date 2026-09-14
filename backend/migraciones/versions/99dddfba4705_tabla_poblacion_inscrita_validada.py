"""tabla poblacion inscrita validada

Revision ID: 99dddfba4705
Revises: 43c0a15f5e94
Create Date: 2026-09-14 04:45:39.492849

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '99dddfba4705'
down_revision: Union[str, Sequence[str], None] = '43c0a15f5e94'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# La poblacion inscrita validada por FONASA de cada CESFAM, un numero por año.
# Es el denominador de varios indicadores IAAPS y no viene en ningun REM.
# La fuente es obligatoria porque este numero sostiene cifras que se leen como
# oficiales: tiene que quedar dicho si salio de un documento o si alguien lo informo.
# El UNIQUE impide dos poblaciones distintas para el mismo CESFAM y año.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE nucleo.poblacion_inscrita_validada (
            id                 bigserial PRIMARY KEY,
            establecimiento_id bigint NOT NULL REFERENCES nucleo.establecimiento(id),
            anio               int    NOT NULL CHECK (anio BETWEEN 2000 AND 2100),
            cantidad           int    NOT NULL CHECK (cantidad > 0),
            fuente             text   NOT NULL,
            registrado_por     text   NOT NULL,
            registrado_en      timestamptz NOT NULL DEFAULT now(),
            UNIQUE (establecimiento_id, anio)
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS nucleo.poblacion_inscrita_validada")
