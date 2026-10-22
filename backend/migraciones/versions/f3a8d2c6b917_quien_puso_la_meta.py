"""quien puso la meta

Revision ID: f3a8d2c6b917
Revises: e4b9c2a7f165
Create Date: 2026-10-22 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'f3a8d2c6b917'
down_revision: Union[str, Sequence[str], None] = 'e4b9c2a7f165'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Quien puso cada meta. La poblacion y las plantillas ya lo guardaban en registrado_por;
# la meta no, porque nacio antes del inicio de sesion.
#
# Las que ya estan quedan vacias, y es lo cierto: no se sabe quien las puso. Las que
# vienen del catalogo tambien quedan vacias, porque las puso el oficio y no una persona;
# eso ya lo dice la columna origen.

def upgrade() -> None:
    op.execute("ALTER TABLE indicadores.meta_indicador ADD COLUMN registrado_por text")
    # La vista meta_vigente se arma con mt.*, y una vista guarda sus columnas al crearse:
    # hay que volver a crearla para que traiga la nueva.
    op.execute("""
        CREATE OR REPLACE VIEW indicadores.meta_vigente AS
        SELECT mt.*
          FROM indicadores.meta_indicador mt
         WHERE NOT EXISTS (
               SELECT 1 FROM indicadores.meta_indicador r WHERE r.reemplaza_a = mt.id)
    """)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS indicadores.meta_vigente")
    op.execute("ALTER TABLE indicadores.meta_indicador DROP COLUMN registrado_por")
    op.execute("""
        CREATE VIEW indicadores.meta_vigente AS
        SELECT mt.*
          FROM indicadores.meta_indicador mt
         WHERE NOT EXISTS (
               SELECT 1 FROM indicadores.meta_indicador r WHERE r.reemplaza_a = mt.id)
    """)
