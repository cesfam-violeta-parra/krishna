"""guardar y procesar separados

Revision ID: 34cd14971dd5
Revises: a89dfb902cd9
Create Date: 2026-10-17 20:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = '34cd14971dd5'
down_revision: Union[str, Sequence[str], None] = 'a89dfb902cd9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Subir un libro y procesarlo pasan a ser dos cosas. Subir lo guarda y lo anota como
# recibido, en menos de un segundo; procesarlo —leer sus casillas, validarlas y
# calcular los indicadores— lo hace el servicio despues, de a uno y en orden de
# llegada, aunque quien lo subio ya haya cerrado la pestaña.
#
# Por eso una carga necesita dos estados que antes no hacian falta:
#
#   procesando   alguien la esta leyendo ahora. Si el servicio se cae a la mitad, al
#                volver a levantar la devuelve a recibida, porque su transaccion se
#                deshizo y no quedo nada a medias.
#
#   rechazada    se intento procesar y no se pudo. Antes un libro asi se borraba del
#                disco y de la base; ahora ya estaba guardado cuando fallo, y se queda
#                con su motivo: es evidencia de lo que llego y deja ver que paso. Sus
#                casillas y mediciones no quedan, porque el procesado entero se
#                deshace.
#
# nombre_archivo es el nombre con que se subio, para la lista. El de disco lleva la
# fecha y la hora adelante, para que dos libros que se llaman igual no se pisen.

def upgrade() -> None:
    op.execute("ALTER TABLE cruda.carga DROP CONSTRAINT carga_estado_check")
    op.execute(
        "ALTER TABLE cruda.carga ADD CONSTRAINT carga_estado_check CHECK"
        " (estado IN ('recibida', 'procesando', 'validada', 'en_cuarentena', 'rechazada'))"
    )
    op.execute("ALTER TABLE cruda.carga ADD COLUMN nombre_archivo text")
    op.execute("ALTER TABLE cruda.carga ADD COLUMN motivo_rechazo text")
    op.execute("ALTER TABLE cruda.carga ADD COLUMN procesada_en timestamptz")

    # Las cargas que ya existen se procesaron al subirlas, como se hacia antes.
    op.execute(
        "UPDATE cruda.carga SET procesada_en = cargado_en"
        " WHERE estado IN ('validada', 'en_cuarentena')"
    )

    # Un motivo sin rechazo, o un rechazo sin motivo, no dirian nada.
    op.execute(
        "ALTER TABLE cruda.carga ADD CONSTRAINT carga_rechazo_con_motivo CHECK"
        " ((estado = 'rechazada') = (motivo_rechazo IS NOT NULL))"
    )

    # El procesador busca siempre la recibida mas antigua.
    op.execute(
        "CREATE INDEX ix_carga_por_procesar ON cruda.carga (cargado_en)"
        " WHERE estado = 'recibida'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS cruda.ix_carga_por_procesar")
    op.execute("ALTER TABLE cruda.carga DROP CONSTRAINT carga_rechazo_con_motivo")
    op.execute("ALTER TABLE cruda.carga DROP COLUMN procesada_en")
    op.execute("ALTER TABLE cruda.carga DROP COLUMN motivo_rechazo")
    op.execute("ALTER TABLE cruda.carga DROP COLUMN nombre_archivo")
    op.execute("ALTER TABLE cruda.carga DROP CONSTRAINT carga_estado_check")
    op.execute(
        "ALTER TABLE cruda.carga ADD CONSTRAINT carga_estado_check CHECK"
        " (estado IN ('recibida', 'validada', 'en_cuarentena'))"
    )
