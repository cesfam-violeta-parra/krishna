"""cierre de corte: la ficha fija de cada indicador en un corte, como quedo al cerrarlo

Revision ID: f7a1c3e5b902
Revises: a3d5f7b9c104
Create Date: 2026-10-27 20:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'f7a1c3e5b902'
down_revision: Union[str, Sequence[str], None] = 'a3d5f7b9c104'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Hasta ahora el veredicto de un corte —alcanza, bajo lo esperado— no se guardaba: se
# calculaba cada vez con la meta de hoy. Corregir la meta en noviembre cambiaba lo que
# decia el corte de mayo, y no quedaba como se habia visto lo que se informo.
#
# Cerrar un corte guarda una ficha por indicador con todo lo que se uso: la cifra, la
# meta y su documento, la poblacion y su documento, la version de la receta, lo esperado
# y el veredicto. Lo que cambie despues no la toca. Si hay que corregirla se cierra de
# nuevo: el cierre nuevo reemplaza al anterior, dice por que, y el anterior queda.
#
#   reemplaza_a   el cierre anterior. UNIQUE, para que los cierres queden en fila, y el
#                 indice parcial deja un solo primero por establecimiento, año y corte.
#   motivo        por que se volvio a cerrar. El primero no lo lleva y los demas si.
#
# Las fichas copian los valores y no apuntan con clave foranea a la medicion, la meta ni
# la poblacion de donde salieron: un cierre es un documento, y tiene que seguir diciendo
# lo mismo aunque despues se elimine un libro. Por lo mismo, ni los cierres ni sus fichas
# se cambian ni se borran: lo impide la base, igual que en la bitacora.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE indicadores.cierre_de_corte (
            id                 bigserial PRIMARY KEY,
            establecimiento_id bigint NOT NULL REFERENCES nucleo.establecimiento(id),
            anio               int NOT NULL CHECK (anio BETWEEN 2000 AND 2100),
            corte              smallint NOT NULL CHECK (corte BETWEEN 1 AND 4),
            cerrado_en         timestamptz NOT NULL DEFAULT now(),
            cerrado_por        text NOT NULL,
            motivo             text,
            reemplaza_a        bigint UNIQUE REFERENCES indicadores.cierre_de_corte(id),
            -- La nota del indice en ese corte, como quedo: un rango si faltaba algo.
            nota_minima        numeric NOT NULL,
            nota_maxima        numeric NOT NULL,
            tramo              smallint,
            rebaja             numeric,
            CONSTRAINT cierre_motivo CHECK ((reemplaza_a IS NULL) = (motivo IS NULL))
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX cierre_un_primero
            ON indicadores.cierre_de_corte (establecimiento_id, anio, corte)
         WHERE reemplaza_a IS NULL
    """)
    op.execute("""
        CREATE TABLE indicadores.indicador_cerrado (
            id                    bigserial PRIMARY KEY,
            cierre_id             bigint NOT NULL REFERENCES indicadores.cierre_de_corte(id),
            codigo                text NOT NULL,
            enunciado             text NOT NULL,
            familia               text NOT NULL,
            factor                numeric NOT NULL,
            sentido               text,
            de_plantilla          boolean NOT NULL,
            en_el_indice          boolean NOT NULL,
            cumplimiento          text,
            peso_en_el_indice     numeric,
            -- La cifra del corte, con su numerador y su denominador.
            valor                 numeric,
            numerador             numeric,
            denominador           numeric,
            meses                 smallint,
            meses_del_corte       smallint NOT NULL,
            a_la_fecha            smallint,
            -- El veredicto: el de la sintesis, y el del indice para los que entran.
            estado                text NOT NULL,
            estado_en_el_indice   text,
            esperado              numeric,
            cumplido              numeric,
            peso_del_corte        numeric,
            puntos                numeric,
            por_que_no_se_evalua  text,
            no_calculable_porque  text,
            -- Con que se juzgo: la meta y el documento que la fijo.
            meta_id               bigint,
            meta_clase            text,
            meta_valor            numeric,
            meta_fuente           text,
            -- De donde salio el denominador y, si es poblacion, de que documento.
            denominador_de        text,
            poblacion_documento   bigint,
            poblacion_fuente      text,
            poblacion_anio        int,
            -- La receta y la medicion mas nueva del corte.
            version_de_la_receta  int,
            ultima_medicion       bigint,
            UNIQUE (cierre_id, codigo)
        )
    """)
    op.execute("""
        CREATE VIEW indicadores.cierre_vigente AS
        SELECT c.*
          FROM indicadores.cierre_de_corte c
         WHERE NOT EXISTS (
               SELECT 1 FROM indicadores.cierre_de_corte r WHERE r.reemplaza_a = c.id)
    """)

    op.execute("""
        CREATE FUNCTION indicadores.cierre_no_se_cambia() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Un corte cerrado no se modifica ni se borra: se cierra de nuevo.';
        END
        $$
    """)
    for tabla in ("cierre_de_corte", "indicador_cerrado"):
        op.execute(f"""
            CREATE TRIGGER no_se_cambia
            BEFORE UPDATE OR DELETE ON indicadores.{tabla}
            FOR EACH ROW EXECUTE FUNCTION indicadores.cierre_no_se_cambia()
        """)
        op.execute(f"""
            CREATE TRIGGER no_se_vacia
            BEFORE TRUNCATE ON indicadores.{tabla}
            FOR EACH STATEMENT EXECUTE FUNCTION indicadores.cierre_no_se_cambia()
        """)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS indicadores.cierre_vigente")
    op.execute("DROP TABLE IF EXISTS indicadores.indicador_cerrado")
    op.execute("DROP TABLE IF EXISTS indicadores.cierre_de_corte")
    op.execute("DROP FUNCTION IF EXISTS indicadores.cierre_no_se_cambia()")
