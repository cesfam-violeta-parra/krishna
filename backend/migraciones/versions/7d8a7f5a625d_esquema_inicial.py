"""esquema inicial

Revision ID: 7d8a7f5a625d
Revises: 
Create Date: 2026-09-10 03:38:07.690432

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7d8a7f5a625d'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Las cuatro carpetas de la base. Cada una es una etapa del recorrido del dato:
# llega el archivo, se descompone en casillas, se calcula, y queda listo para mostrar.
# El downgrade las borra al reves porque indicadores apunta a nucleo: si borras
# nucleo primero, Postgres se niega.

def upgrade() -> None:
    op.execute("CREATE SCHEMA nucleo")       # maestros: usuarios, unidades, periodos
    op.execute("CREATE SCHEMA cruda")        # el archivo tal como llego
    op.execute("CREATE SCHEMA curada")       # cada casilla del Excel, una por fila
    op.execute("CREATE SCHEMA indicadores")  # el resultado y su linaje


def downgrade() -> None:
    for esquema in ("indicadores", "curada", "cruda", "nucleo"):
        op.execute(f"DROP SCHEMA {esquema} CASCADE")
