"""una medicion vigente

Revision ID: a6c4e8f2d153
Revises: f3a8d2c6b917
Create Date: 2026-10-22 13:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a6c4e8f2d153'
down_revision: Union[str, Sequence[str], None] = 'f3a8d2c6b917'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Que la base no deje dos mediciones vigentes del mismo indicador, establecimiento y mes.
#
# Las mediciones de un mismo indicador y mes forman una cadena: cada una reemplaza a la
# anterior con reemplaza_a, que ya es UNIQUE, asi que la cadena no se puede bifurcar.
# Lo que faltaba es que haya una sola primera —la que no reemplaza a nadie—: con dos,
# habria dos cadenas y dos cifras vigentes. Hoy lo evita el candado del procesador; esto
# lo pone en la base, como ya estaba para las metas, la poblacion y las plantillas.
#
# Para decir «del mismo indicador» la medicion necesita el codigo y el año, que hasta
# ahora sabia solo a traves de su definicion: la cadena cruza versiones de la receta. Se
# copian a la medicion, y una clave foranea de tres columnas asegura que digan lo mismo
# que su definicion.
#
# Es una restriccion y no un indice parcial porque tiene que poder diferirse: eliminar
# un libro archivado deja por un momento dos primeras en una cadena, mientras la
# reengancha, y la que sobra desaparece antes de confirmar. Esa transaccion la difiere
# hasta el final; todas las demas la revisan en el momento. es_primera vale true en la
# primera y nada en las demas, y como dos vacios no chocan en un UNIQUE, solo se cuentan
# las primeras.

def upgrade() -> None:
    op.execute("""
        ALTER TABLE indicadores.medicion
            ADD COLUMN codigo text,
            ADD COLUMN anio_normativo int
    """)
    op.execute("""
        UPDATE indicadores.medicion m
           SET codigo = d.codigo, anio_normativo = d.anio_normativo
          FROM indicadores.definicion_indicador d
         WHERE d.id = m.definicion_id
    """)
    op.execute("""
        ALTER TABLE indicadores.medicion
            ALTER COLUMN codigo SET NOT NULL,
            ALTER COLUMN anio_normativo SET NOT NULL
    """)
    op.execute("""
        ALTER TABLE indicadores.definicion_indicador
            ADD CONSTRAINT definicion_indicador_id_codigo_anio_key UNIQUE (id, codigo, anio_normativo)
    """)
    op.execute("""
        ALTER TABLE indicadores.medicion
            ADD CONSTRAINT medicion_dice_lo_mismo_que_su_definicion
            FOREIGN KEY (definicion_id, codigo, anio_normativo)
            REFERENCES indicadores.definicion_indicador (id, codigo, anio_normativo)
    """)
    op.execute("""
        ALTER TABLE indicadores.medicion
            ADD COLUMN es_primera boolean
            GENERATED ALWAYS AS (CASE WHEN reemplaza_a IS NULL THEN true END) STORED
    """)

    # Si ya hubiera dos cadenas, la restriccion no se podria crear. Se dice cuales, para
    # resolverlo a mano, en vez de fallar con el mensaje generico de la base.
    op.execute("""
        DO $$
        DECLARE repetidas text;
        BEGIN
            SELECT string_agg(codigo || ' ' || anio_normativo || ' establecimiento '
                              || establecimiento_id || ' periodo ' || periodo_id, '; ')
              INTO repetidas
              FROM (SELECT codigo, anio_normativo, establecimiento_id, periodo_id
                      FROM indicadores.medicion
                     WHERE reemplaza_a IS NULL
                     GROUP BY 1, 2, 3, 4
                    HAVING count(*) > 1) dobles;
            IF repetidas IS NOT NULL THEN
                RAISE EXCEPTION 'Hay indicadores con dos mediciones vigentes en el mismo mes: %', repetidas;
            END IF;
        END $$
    """)
    op.execute("""
        ALTER TABLE indicadores.medicion
            ADD CONSTRAINT medicion_una_primera
            UNIQUE (codigo, anio_normativo, establecimiento_id, periodo_id, es_primera)
            DEFERRABLE INITIALLY IMMEDIATE
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE indicadores.medicion DROP CONSTRAINT IF EXISTS medicion_una_primera")
    op.execute("ALTER TABLE indicadores.medicion DROP COLUMN IF EXISTS es_primera")
    op.execute(
        "ALTER TABLE indicadores.medicion DROP CONSTRAINT IF EXISTS medicion_dice_lo_mismo_que_su_definicion"
    )
    op.execute(
        "ALTER TABLE indicadores.definicion_indicador"
        " DROP CONSTRAINT IF EXISTS definicion_indicador_id_codigo_anio_key"
    )
    op.execute("ALTER TABLE indicadores.medicion DROP COLUMN IF EXISTS codigo, DROP COLUMN IF EXISTS anio_normativo")
