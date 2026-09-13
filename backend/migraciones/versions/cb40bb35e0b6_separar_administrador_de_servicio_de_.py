"""separar administrador de servicio de salud

Revision ID: cb40bb35e0b6
Revises: 4f7b973c1f12
Create Date: 2026-09-10 03:51:06.762669

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'cb40bb35e0b6'
down_revision: Union[str, Sequence[str], None] = '4f7b973c1f12'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Quien administra el CESFAM (municipalidad, corporacion o el Servicio) y que Servicio
# de Salud lo supervisa son cosas distintas. En un solo campo no se podia representar
# un CESFAM municipal.
# Los DEFAULT son obligatorios: agregar una columna NOT NULL a una tabla con filas
# exige decir que valor ponerles.

def upgrade() -> None:
    op.execute("""
        ALTER TABLE nucleo.establecimiento
            ADD COLUMN tipo_dependencia text NOT NULL DEFAULT 'servicio_salud',
            ADD COLUMN administrador    text NOT NULL DEFAULT 'Servicio de Salud Nuble'
    """)
    op.execute("""
        ALTER TABLE nucleo.establecimiento
            ADD CONSTRAINT establecimiento_tipo_dependencia_check
            CHECK (tipo_dependencia IN ('municipal','corporacion','servicio_salud'))
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE nucleo.establecimiento
            DROP CONSTRAINT establecimiento_tipo_dependencia_check,
            DROP COLUMN administrador,
            DROP COLUMN tipo_dependencia
    """)
