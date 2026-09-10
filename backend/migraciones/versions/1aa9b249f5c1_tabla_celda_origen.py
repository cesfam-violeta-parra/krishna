"""tabla celda origen

Revision ID: 1aa9b249f5c1
Revises: 44afd02929e4
Create Date: 2026-09-10 04:29:32.419058

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1aa9b249f5c1'
down_revision: Union[str, Sequence[str], None] = '44afd02929e4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Una fila por cada casilla del Excel. Un solo libro puede generar decenas de miles.
# Lo importante: guarda donde estaba Y que significaba.
# La posicion (fila, columna) sirve para mostrarle al referente de donde salio el
# numero. El significado (etiqueta_fila, ruta_encabezado) sirve para que la definicion
# no se rompa cuando cambie el formato. Sin las dos, pierdes una.
# El encabezado va en jsonb porque no todas las secciones tienen los mismos niveles.
# El indice es porque esta tabla crece mucho y buscar 'la fila Neumonia' sin el
# obliga a Postgres a revisarlas todas.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE curada.celda_origen (
            id              bigserial PRIMARY KEY,
            carga_id        bigint NOT NULL REFERENCES cruda.carga(id),
            seccion_id      bigint NOT NULL REFERENCES curada.seccion_rem(id),
            fila            int    NOT NULL,
            columna         int    NOT NULL,
            etiqueta_fila   text   NOT NULL,
            ruta_encabezado jsonb  NOT NULL,
            valor           numeric,
            UNIQUE (carga_id, seccion_id, fila, columna)
        )
    """)
    op.execute("CREATE INDEX ix_celda_seccion ON curada.celda_origen (seccion_id, etiqueta_fila)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS curada.celda_origen")
