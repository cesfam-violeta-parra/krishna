"""tabla medicion

Revision ID: 6eb28056c290
Revises: f20bd552ebca
Create Date: 2026-09-10 04:49:45.680062

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6eb28056c290'
down_revision: Union[str, Sequence[str], None] = 'f20bd552ebca'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# El resultado.
# Guarda numerador y denominador aparte porque la pantalla nunca muestra un
# porcentaje solo: muestra 43,9% con su 1.847 / 4.203 al lado.
# El CHECK del final es la regla RN5 metida en la base: si algo no se pudo calcular,
# no puede tener valor y la causa es obligatoria. Nunca un cero inventado. Aunque
# alguien programe mal el motor, la base no deja pasar el dato inconsistente.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE indicadores.medicion (
            id                  bigserial PRIMARY KEY,
            definicion_id       bigint NOT NULL REFERENCES indicadores.definicion_indicador(id),
            version_definicion  int    NOT NULL,
            establecimiento_id  bigint NOT NULL REFERENCES nucleo.establecimiento(id),
            periodo_id          bigint NOT NULL REFERENCES nucleo.periodo(id),
            corte               int    NOT NULL,
            numerador           numeric,
            denominador         numeric,
            valor               numeric,
            no_calculable       boolean NOT NULL DEFAULT false,
            causa_no_calculable text,
            calculado_en        timestamptz NOT NULL DEFAULT now(),
            CHECK ( (no_calculable AND valor IS NULL AND causa_no_calculable IS NOT NULL)
                 OR (NOT no_calculable AND causa_no_calculable IS NULL) )
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS indicadores.medicion")
