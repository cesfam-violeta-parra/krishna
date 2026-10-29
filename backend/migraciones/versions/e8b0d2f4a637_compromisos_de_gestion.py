"""compromisos de gestion: lo que se acuerda hacer frente a un indicador, y su seguimiento

Revision ID: e8b0d2f4a637
Revises: d4f6a8c0e215
Create Date: 2026-10-29 21:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'e8b0d2f4a637'
down_revision: Union[str, Sequence[str], None] = 'd4f6a8c0e215'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Cuando un indicador va mal, el comite conversa que hacer, y eso no quedaba en ninguna
# parte (RF12, HU-11 y HU-12). Un compromiso dice que se va a hacer, quien lo hace y para
# cuando, en el indicador y el corte en que se acordo. Una observacion es solo un texto
# sobre la cifra (HU-28): no lleva responsable ni plazo, y la base no deja escribirle uno.
#
# Ninguno de los dos se corrige en el lugar. Lo que pasa despues —se cumplio, no se
# cumplio, se reabrio— es un seguimiento nuevo, con quien lo anoto y cuando; el estado de
# hoy es el del ultimo. Igual que los cortes cerrados, la base no deja cambiar ni borrar
# nada de esto.
#
# El indicador se nombra por su codigo y su año, sin llave a la definicion: el compromiso
# es con el indicador, no con una version de su receta.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE indicadores.compromiso (
            id                 bigserial PRIMARY KEY,
            establecimiento_id bigint NOT NULL REFERENCES nucleo.establecimiento(id),
            codigo             text   NOT NULL,
            anio               int    NOT NULL,
            corte              int    NOT NULL CHECK (corte BETWEEN 1 AND 4),
            tipo               text   NOT NULL CHECK (tipo IN ('compromiso', 'observacion')),
            descripcion        text   NOT NULL CHECK (length(btrim(descripcion)) > 0),
            responsable        text,
            plazo              date,
            anotado_por        text   NOT NULL,
            anotado_en         timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT compromiso_con_responsable_y_plazo
                CHECK (tipo <> 'compromiso' OR (responsable IS NOT NULL AND plazo IS NOT NULL)),
            CONSTRAINT observacion_sin_responsable_ni_plazo
                CHECK (tipo <> 'observacion' OR (responsable IS NULL AND plazo IS NULL))
        )
    """)
    op.execute("CREATE INDEX ix_compromiso_indicador ON indicadores.compromiso (establecimiento_id, codigo, anio)")
    op.execute("""
        CREATE TABLE indicadores.seguimiento_de_compromiso (
            id            bigserial PRIMARY KEY,
            compromiso_id bigint NOT NULL REFERENCES indicadores.compromiso(id),
            estado        text   NOT NULL CHECK (estado IN ('pendiente', 'cumplido', 'no_cumplido')),
            nota          text,
            anotado_por   text   NOT NULL,
            anotado_en    timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX ix_seguimiento_del_compromiso ON indicadores.seguimiento_de_compromiso (compromiso_id, id)"
    )
    op.execute("""
        CREATE FUNCTION indicadores.compromiso_no_se_cambia() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Un compromiso no se modifica ni se borra: se le anota un seguimiento.';
        END
        $$
    """)
    for tabla in ("compromiso", "seguimiento_de_compromiso"):
        op.execute(f"""
            CREATE TRIGGER no_se_cambia
            BEFORE UPDATE OR DELETE ON indicadores.{tabla}
            FOR EACH ROW EXECUTE FUNCTION indicadores.compromiso_no_se_cambia()
        """)
        op.execute(f"""
            CREATE TRIGGER no_se_vacia
            BEFORE TRUNCATE ON indicadores.{tabla}
            FOR EACH STATEMENT EXECUTE FUNCTION indicadores.compromiso_no_se_cambia()
        """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS indicadores.seguimiento_de_compromiso")
    op.execute("DROP TABLE IF EXISTS indicadores.compromiso")
    op.execute("DROP FUNCTION IF EXISTS indicadores.compromiso_no_se_cambia()")
