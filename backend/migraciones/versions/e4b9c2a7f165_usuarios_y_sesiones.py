"""usuarios y sesiones

Revision ID: e4b9c2a7f165
Revises: d7a3f1c9e842
Create Date: 2026-10-19 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'e4b9c2a7f165'
down_revision: Union[str, Sequence[str], None] = 'd7a3f1c9e842'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Quien entra al sistema y con que rol (RF14, RNF02).
#
# usuario guarda la contraseña ya procesada con argon2id, nunca la contraseña: si la base
# se filtra, lo que sale no sirve para entrar. Un usuario no se borra, se desactiva: su
# nombre queda en las cargas, las metas y las anotaciones que hizo, y tiene que seguir
# diciendo quien fue. Los intentos fallidos y el bloqueo viven en la misma fila porque
# son de ese usuario y se cambian junto con el.
#
# sesion es una entrada abierta. La cookie lleva un token al azar y aqui se guarda solo su
# huella sha256: quien lea la tabla no puede usar las sesiones de otros. Cerrar sesion
# llena cerrada_en; la fila queda, para saber despues quien entro y cuando.
#
# Los roles posibles los fija el dominio (dominio/acceso.py); el CHECK repite la lista
# para que nada fuera de ella llegue a la base por otro camino.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE nucleo.usuario (
            id                bigserial PRIMARY KEY,
            usuario           text NOT NULL UNIQUE CHECK (usuario = lower(btrim(usuario))),
            nombre            text NOT NULL CHECK (btrim(nombre) <> ''),
            rol               text NOT NULL CHECK (rol IN ('direccion', 'referente',
                                  'informacion_para_la_gestion', 'gestion_estrategica',
                                  'administrador')),
            clave             text NOT NULL,
            activo            boolean NOT NULL DEFAULT true,
            intentos_fallidos int  NOT NULL DEFAULT 0 CHECK (intentos_fallidos >= 0),
            bloqueado_hasta   timestamptz,
            creado_en         timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE nucleo.sesion (
            id          bigserial PRIMARY KEY,
            usuario_id  bigint NOT NULL REFERENCES nucleo.usuario(id),
            huella      text   NOT NULL UNIQUE,
            creada_en   timestamptz NOT NULL DEFAULT now(),
            expira_en   timestamptz NOT NULL,
            cerrada_en  timestamptz,
            CHECK (expira_en > creada_en)
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS nucleo.sesion")
    op.execute("DROP TABLE IF EXISTS nucleo.usuario")
