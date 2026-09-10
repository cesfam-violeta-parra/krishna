"""tabla linaje medicion

Revision ID: 43c0a15f5e94
Revises: 6eb28056c290
Create Date: 2026-09-10 04:54:28.900793

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '43c0a15f5e94'
down_revision: Union[str, Sequence[str], None] = '6eb28056c290'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# La tabla que hace que la trazabilidad sea real.
# Una medicion sale de varias celdas y una celda puede alimentar varios indicadores.
# Cuando dos cosas se relacionan de muchos a muchos, hace falta una tabla en el medio.
# Esto es lo que permite responder "de donde salio este 43,9%" con una consulta, en
# vez de tener que recalcular todo para averiguarlo.
# La clave primaria son los tres campos juntos: la misma celda puede aparecer una vez
# como numerador y otra como denominador, pero no dos veces en el mismo rol.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE indicadores.linaje_medicion (
            medicion_id     bigint NOT NULL REFERENCES indicadores.medicion(id),
            celda_origen_id bigint NOT NULL REFERENCES curada.celda_origen(id),
            rol             text   NOT NULL CHECK (rol IN ('numerador','denominador')),
            PRIMARY KEY (medicion_id, celda_origen_id, rol)
        )
    """)
    op.execute("CREATE INDEX ix_linaje_celda ON indicadores.linaje_medicion (celda_origen_id)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS indicadores.linaje_medicion")
