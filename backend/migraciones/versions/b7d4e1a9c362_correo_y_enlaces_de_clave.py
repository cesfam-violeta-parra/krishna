"""correo y enlaces de clave

Revision ID: b7d4e1a9c362
Revises: e8b0d2f4a637
Create Date: 2026-10-30 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'b7d4e1a9c362'
down_revision: Union[str, Sequence[str], None] = 'e8b0d2f4a637'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# El correo de cada usuario, y los enlaces con que cada uno pone su contraseña.
#
# Quien crea un usuario no le inventa una contraseña: le registra el correo, y al correo
# llega un enlace para que la persona ponga la suya. Asi nadie mas la conoce, y lo que la
# bitacora anota a su nombre lo hizo ella. Por eso clave puede quedar vacia: es alguien
# que todavia no usa su enlace, y no puede entrar.
#
# correo_verificado_en dice cuando se comprobo que el correo es de esa persona: cuando uso
# un enlace que le llego ahi. Cambiar el correo lo deja sin verificar.
#
# enlace_de_clave guarda, como las sesiones, solo la huella sha256 del enlace: quien lea la
# tabla no puede usar los enlaces de otros. Un enlace sirve una vez y vence; cerrado_en
# dice cuando dejo de servir, porque se uso o porque se pidio otro. enviado_a es el correo
# al que se mando, si se mando: un enlace que se paso por otro medio no verifica nada.

def upgrade() -> None:
    op.execute("ALTER TABLE nucleo.usuario ALTER COLUMN clave DROP NOT NULL")
    op.execute("""
        ALTER TABLE nucleo.usuario
            ADD COLUMN correo text UNIQUE CHECK (correo = lower(btrim(correo)) AND correo LIKE '%_@_%'),
            ADD COLUMN correo_verificado_en timestamptz
    """)
    op.execute("""
        CREATE TABLE nucleo.enlace_de_clave (
            id          bigserial PRIMARY KEY,
            usuario_id  bigint NOT NULL REFERENCES nucleo.usuario(id),
            huella      text   NOT NULL UNIQUE,
            tipo        text   NOT NULL CHECK (tipo IN ('activacion', 'recuperacion')),
            creado_en   timestamptz NOT NULL DEFAULT now(),
            vence_en    timestamptz NOT NULL,
            enviado_a   text,
            cerrado_en  timestamptz,
            CHECK (vence_en > creado_en)
        )
    """)
    op.execute("CREATE INDEX ix_enlace_de_clave_usuario ON nucleo.enlace_de_clave (usuario_id)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS nucleo.enlace_de_clave")
    op.execute("ALTER TABLE nucleo.usuario DROP COLUMN IF EXISTS correo_verificado_en")
    op.execute("ALTER TABLE nucleo.usuario DROP COLUMN IF EXISTS correo")
    # Quien todavia no ponia su contraseña queda con una que no coincide con ninguna: no
    # puede entrar, igual que antes de bajar.
    op.execute("UPDATE nucleo.usuario SET clave = '!' WHERE clave IS NULL")
    op.execute("ALTER TABLE nucleo.usuario ALTER COLUMN clave SET NOT NULL")
