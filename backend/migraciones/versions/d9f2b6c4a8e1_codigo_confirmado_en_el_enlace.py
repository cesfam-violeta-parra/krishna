"""codigo confirmado en el enlace

Revision ID: d9f2b6c4a8e1
Revises: c3e8a5d1f7b4
Create Date: 2026-10-30 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'd9f2b6c4a8e1'
down_revision: Union[str, Sequence[str], None] = 'c3e8a5d1f7b4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# El enlace para poner la contraseña se usa en dos pantallas: primero el codigo de la app de
# autenticacion, despues la contraseña. codigo_confirmado_en dice cuando se escribio un
# codigo que coincidio, y paso_confirmado su tramo de treinta segundos. La contraseña se
# acepta durante diez minutos despues de eso sin volver a pedir el codigo, que para entonces
# ya habria cambiado.

def upgrade() -> None:
    op.execute("""
        ALTER TABLE nucleo.enlace_de_clave
            ADD COLUMN codigo_confirmado_en timestamptz,
            ADD COLUMN paso_confirmado      bigint
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE nucleo.enlace_de_clave
            DROP COLUMN IF EXISTS paso_confirmado,
            DROP COLUMN IF EXISTS codigo_confirmado_en
    """)
