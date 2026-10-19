"""poblacion por tramos

Revision ID: b81d4e6f2a07
Revises: 7e3a9c1d4b52
Create Date: 2026-10-19 00:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'b81d4e6f2a07'
down_revision: Union[str, Sequence[str], None] = '7e3a9c1d4b52'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# La poblacion inscrita validada de un establecimiento y un año, repartida por sexo y
# edad. La total sigue en poblacion_inscrita_validada: esta es para los indicadores que
# dividen por una parte, como los hombres de 20 a 64 años.
#
# Va en dos tablas. poblacion_por_tramos es el documento: de que establecimiento y año
# es, de donde salio y cuando se registro. tramo_de_poblacion son sus filas, un sexo y
# un rango de edad cada una, con edad_hasta vacia para el ultimo tramo abierto.
#
# Un documento no se corrige: si FONASA manda otro, se guarda entero y reemplaza al
# anterior, que queda. Igual que las metas, reemplaza_a es UNIQUE y el indice parcial
# deja una sola primera por establecimiento y año, asi que nunca hay dos vigentes.
#
# Que los tramos de un sexo no se pisen lo revisa el dominio antes de guardar
# (dominio/poblacion.py). La base asegura lo que se puede decir de una fila sola.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE nucleo.poblacion_por_tramos (
            id                 bigserial PRIMARY KEY,
            establecimiento_id bigint NOT NULL REFERENCES nucleo.establecimiento(id),
            anio               int    NOT NULL CHECK (anio BETWEEN 2000 AND 2100),
            fuente             text   NOT NULL CHECK (btrim(fuente) <> ''),
            registrado_por     text   NOT NULL,
            registrado_en      timestamptz NOT NULL DEFAULT now(),
            reemplaza_a        bigint UNIQUE REFERENCES nucleo.poblacion_por_tramos(id)
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX poblacion_por_tramos_una_primera
            ON nucleo.poblacion_por_tramos (establecimiento_id, anio)
         WHERE reemplaza_a IS NULL
    """)
    op.execute("""
        CREATE TABLE nucleo.tramo_de_poblacion (
            poblacion_id bigint NOT NULL REFERENCES nucleo.poblacion_por_tramos(id),
            sexo         text   NOT NULL CHECK (sexo IN ('hombres', 'mujeres')),
            edad_desde   int    NOT NULL CHECK (edad_desde >= 0),
            edad_hasta   int    CHECK (edad_hasta IS NULL OR edad_hasta >= edad_desde),
            cantidad     int    NOT NULL CHECK (cantidad >= 0),
            PRIMARY KEY (poblacion_id, sexo, edad_desde)
        )
    """)
    op.execute("""
        CREATE VIEW nucleo.poblacion_por_tramos_vigente AS
        SELECT p.*
          FROM nucleo.poblacion_por_tramos p
         WHERE NOT EXISTS (
               SELECT 1 FROM nucleo.poblacion_por_tramos r WHERE r.reemplaza_a = p.id)
    """)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS nucleo.poblacion_por_tramos_vigente")
    op.execute("DROP TABLE IF EXISTS nucleo.tramo_de_poblacion")
    op.execute("DROP TABLE IF EXISTS nucleo.poblacion_por_tramos")
