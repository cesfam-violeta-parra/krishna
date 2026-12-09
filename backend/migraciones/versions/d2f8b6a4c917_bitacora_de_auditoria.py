"""bitacora de auditoria

Revision ID: d2f8b6a4c917
Revises: b9d1f5a3c720
Create Date: 2026-10-27 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'd2f8b6a4c917'
down_revision: Union[str, Sequence[str], None] = 'b9d1f5a3c720'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# La bitacora de auditoria: quien hizo que, cuando y sobre que (RF15). Anota las cargas,
# los cambios del catalogo, las cifras que se publican, las metas, la poblacion, las
# plantillas, las entradas al sistema y las exportaciones (RN9).
#
# Se protege de dos maneras (RNF09). La primera impide alterarla: la base no deja cambiar
# ni borrar un registro, ni vaciar la tabla. La segunda permite notar una alteracion:
# cada registro guarda una huella hecha con su contenido y con la huella del anterior,
# como los eslabones de una cadena. Cambiar un registro viejo cambia su huella y rompe la
# cadena desde ahi, y la revision lo encuentra.
#
# La cadena no alcanza a quien es dueño de la base. La huella no lleva una clave secreta:
# el dueño puede apagar los disparadores, cambiar un registro y rehacer las huellas que
# lo siguen, o borrar los ultimos, y la revision no lo nota.
#
# posicion ordena la cadena. No es el id: dos registros que se escriben a la vez sacan su
# id en un orden y pueden terminar en otro, y la cadena necesita uno solo. Se asigna
# dentro del candado, uno despues del otro.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE nucleo.registro_auditoria (
            id              bigserial   PRIMARY KEY,
            posicion        bigint      NOT NULL UNIQUE,
            ocurrido_en     timestamptz NOT NULL DEFAULT now(),
            usuario         text        NOT NULL,
            accion          text        NOT NULL,
            objeto          text,
            detalle         jsonb       NOT NULL DEFAULT '{}'::jsonb,
            huella_anterior bytea,
            huella          bytea       NOT NULL
        )
    """)
    op.execute("CREATE INDEX ix_auditoria_ocurrido ON nucleo.registro_auditoria (ocurrido_en)")
    op.execute("CREATE INDEX ix_auditoria_accion ON nucleo.registro_auditoria (accion)")
    op.execute("CREATE INDEX ix_auditoria_usuario ON nucleo.registro_auditoria (usuario)")

    # La huella de un registro: la del anterior y todo lo suyo, separados por un caracter
    # que no aparece en ningun texto. La hora va en microsegundos desde 1970 y no como
    # texto, porque el texto de una hora depende de la zona horaria de quien la lee, y la
    # revision daria alterado lo que no lo esta. jsonb::text siempre escribe igual el
    # mismo detalle.
    op.execute("""
        CREATE FUNCTION nucleo.huella_de_auditoria(
            anterior bytea, posicion bigint, ocurrido_en timestamptz, usuario text,
            accion text, objeto text, detalle jsonb
        ) RETURNS bytea LANGUAGE sql STABLE AS $$
            SELECT sha256(convert_to(concat_ws(chr(31),
                encode(coalesce(anterior, ''::bytea), 'hex'),
                posicion::text,
                (extract(epoch FROM ocurrido_en) * 1000000)::bigint::text,
                usuario,
                accion,
                coalesce(objeto, ''),
                detalle::text
            ), 'UTF8'))
        $$
    """)

    # Cada registro nuevo se cuelga del ultimo. El candado hace que dos registros que
    # llegan a la vez se escriban uno despues del otro: sin el, los dos colgarian del
    # mismo anterior y la cadena se partiria en dos. Se suelta al terminar la transaccion,
    # por eso el registro de auditoria va siempre al final de la suya.
    op.execute("""
        CREATE FUNCTION nucleo.encadenar_auditoria() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            ultimo record;
        BEGIN
            PERFORM pg_advisory_xact_lock(hashtext('nucleo.registro_auditoria'));
            SELECT posicion, huella INTO ultimo
              FROM nucleo.registro_auditoria
             ORDER BY posicion DESC
             LIMIT 1;
            NEW.posicion := coalesce(ultimo.posicion, 0) + 1;
            NEW.huella_anterior := ultimo.huella;
            NEW.huella := nucleo.huella_de_auditoria(
                NEW.huella_anterior, NEW.posicion, NEW.ocurrido_en, NEW.usuario,
                NEW.accion, NEW.objeto, NEW.detalle
            );
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER encadenar
        BEFORE INSERT ON nucleo.registro_auditoria
        FOR EACH ROW EXECUTE FUNCTION nucleo.encadenar_auditoria()
    """)

    op.execute("""
        CREATE FUNCTION nucleo.auditoria_no_se_cambia() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'La bitácora de auditoría no se modifica ni se borra.';
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER no_se_cambia
        BEFORE UPDATE OR DELETE ON nucleo.registro_auditoria
        FOR EACH ROW EXECUTE FUNCTION nucleo.auditoria_no_se_cambia()
    """)
    op.execute("""
        CREATE TRIGGER no_se_vacia
        BEFORE TRUNCATE ON nucleo.registro_auditoria
        FOR EACH STATEMENT EXECUTE FUNCTION nucleo.auditoria_no_se_cambia()
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS nucleo.registro_auditoria")
    op.execute("DROP FUNCTION IF EXISTS nucleo.auditoria_no_se_cambia()")
    op.execute("DROP FUNCTION IF EXISTS nucleo.encadenar_auditoria()")
    op.execute("DROP FUNCTION IF EXISTS nucleo.huella_de_auditoria(bytea, bigint, timestamptz, text, text, text, jsonb)")
