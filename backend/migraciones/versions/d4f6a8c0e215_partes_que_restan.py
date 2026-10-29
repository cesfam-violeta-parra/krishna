"""partes que restan: el linaje dice si cada casilla sumo o resto

Revision ID: d4f6a8c0e215
Revises: b2d4f6a8c013
Create Date: 2026-10-29 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'd4f6a8c0e215'
down_revision: Union[str, Sequence[str], None] = 'b2d4f6a8c013'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Hasta ahora cada casilla de una receta sumaba. Los indicadores que juntan la serie A con
# la P tambien restan: IAAPS-6.1.A le quita a las mujeres inscritas las embarazadas en
# control, y la poblacion en control de salud mental de IAAPS-9 pierde a los que
# egresaron. La receta ya guardaba su operador; ahora la base solo acepta suma o resta.
#
# El linaje tiene que decirlo tambien. Sin el signo, las casillas de una medicion
# sumarian una cifra que no es la que se calculo, y la pantalla que las muestra
# explicaria mal el numero. Las que ya estan sumaron todas, y quedan con 1.
#
# Y la ficha de un corte cerrado guarda de que foto de la serie P parte una cifra que se
# lleva mes a mes: la poblacion en control de salud mental de septiembre sale de la de
# junio. Las fichas ya cerradas no tenian ninguna, y quedan sin foto.

def upgrade() -> None:
    op.execute(
        "ALTER TABLE indicadores.componente_definicion"
        " ADD CONSTRAINT ck_componente_operador CHECK (operador IN ('suma', 'resta'))"
    )
    op.execute(
        "ALTER TABLE indicadores.linaje_medicion"
        " ADD COLUMN signo smallint NOT NULL DEFAULT 1 CHECK (signo IN (1, -1))"
    )
    op.execute(
        "ALTER TABLE indicadores.indicador_cerrado"
        " ADD COLUMN foto_anio int, ADD COLUMN foto_mes int CHECK (foto_mes BETWEEN 1 AND 12)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE indicadores.indicador_cerrado DROP COLUMN IF EXISTS foto_mes, DROP COLUMN IF EXISTS foto_anio")
    op.execute("ALTER TABLE indicadores.linaje_medicion DROP COLUMN IF EXISTS signo")
    op.execute("ALTER TABLE indicadores.componente_definicion DROP CONSTRAINT IF EXISTS ck_componente_operador")
