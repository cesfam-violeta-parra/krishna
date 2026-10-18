"""cargas sin validar

Revision ID: 7e3a9c1d4b52
Revises: 5b2d7c9e0f13
Create Date: 2026-10-18 17:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = '7e3a9c1d4b52'
down_revision: Union[str, Sequence[str], None] = '5b2d7c9e0f13'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Las cargas de antes de que existiera la validacion pasan a tener su propio estado.
#
# Entre el 12 y el 14 de septiembre de 2026 se cargaron libros con un codigo que ya
# guardaba las casillas y calculaba los indicadores, pero todavia no validaba ni
# anotaba en que quedaba la carga: la validacion llego el 14 a las 11:28. Esas cargas
# quedaron en recibida, y en ese tiempo recibida queria decir eso. La pantalla del mes
# lo mostraba asi: «sin validar, se cargo antes de que existiera la revision».
#
# Cuando guardar y procesar se separaron (34cd14971dd5), recibida paso a querer decir
# «esperando su turno», y esa migracion no se hizo cargo de las que ya estaban. Al
# arrancar, el procesador las tomo como pendientes, busco sus libros —que se habian
# cargado desde otro computador y nunca estuvieron en el servidor— y las rechazo. No se
# borro nada: rechazar no toca casillas ni mediciones.
#
# sin_validar dice lo que son: se procesaron, sus casillas y sus mediciones estan, y
# nadie reviso esas casillas. No se pueden reintentar ni volver a procesar, porque ya
# lo estan.
#
# Se reconocen sin mirar fechas. Una carga con casillas que esta recibida, procesando
# o rechazada solo puede ser de esas: el procesador de ahora guarda las casillas y
# anota el estado en la misma transaccion, y si algo falla no deja ninguna casilla.

ANTES = "('recibida', 'procesando', 'validada', 'en_cuarentena', 'rechazada')"
AHORA = "('recibida', 'procesando', 'validada', 'en_cuarentena', 'rechazada', 'sin_validar')"


def upgrade() -> None:
    op.execute("ALTER TABLE cruda.carga DROP CONSTRAINT carga_estado_check")
    op.execute(f"ALTER TABLE cruda.carga ADD CONSTRAINT carga_estado_check CHECK (estado IN {AHORA})")
    op.execute("""
        UPDATE cruda.carga c
           SET estado = 'sin_validar',
               motivo_rechazo = NULL,
               procesada_en = c.cargado_en
         WHERE c.estado IN ('recibida', 'procesando', 'rechazada')
           AND EXISTS (SELECT 1 FROM curada.celda_origen o WHERE o.carga_id = c.id)
    """)


# Bajarla las devuelve a recibida, como estaban antes de 34cd14971dd5. El procesador
# las volveria a tomar, asi que solo tiene sentido en una base de pruebas.
def downgrade() -> None:
    op.execute("""
        UPDATE cruda.carga
           SET estado = 'recibida', procesada_en = NULL
         WHERE estado = 'sin_validar'
    """)
    op.execute("ALTER TABLE cruda.carga DROP CONSTRAINT carga_estado_check")
    op.execute(f"ALTER TABLE cruda.carga ADD CONSTRAINT carga_estado_check CHECK (estado IN {ANTES})")
