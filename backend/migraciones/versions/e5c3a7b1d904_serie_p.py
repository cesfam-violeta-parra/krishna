"""serie p: en que meses se informa una serie y si sus cifras se suman

Revision ID: e5c3a7b1d904
Revises: d2f8b6a4c917
Create Date: 2026-10-27 17:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'e5c3a7b1d904'
down_revision: Union[str, Sequence[str], None] = 'd2f8b6a4c917'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# La serie A se informa todos los meses y cuenta lo que se hizo en cada uno: sus cifras se
# suman de enero al corte. La serie P no: cuenta cuantas personas hay en control a una
# fecha, y se informa dos veces al año, a junio y a diciembre. Sumar dos de sus libros
# contaria dos veces a las mismas personas.
#
# meses es NULL cuando la serie se informa todos los meses, que es lo que ya eran las
# series guardadas. se_suma parte en verdadero por lo mismo.

def upgrade() -> None:
    op.execute("ALTER TABLE curada.serie_rem ADD COLUMN meses smallint[]")
    op.execute("ALTER TABLE curada.serie_rem ADD COLUMN se_suma boolean NOT NULL DEFAULT true")
    op.execute(
        "ALTER TABLE curada.serie_rem ADD CONSTRAINT ck_serie_rem_meses"
        " CHECK (meses IS NULL OR (cardinality(meses) > 0 AND meses <@ ARRAY[1,2,3,4,5,6,7,8,9,10,11,12]::smallint[]))"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE curada.serie_rem DROP CONSTRAINT IF EXISTS ck_serie_rem_meses")
    op.execute("ALTER TABLE curada.serie_rem DROP COLUMN IF EXISTS se_suma")
    op.execute("ALTER TABLE curada.serie_rem DROP COLUMN IF EXISTS meses")
