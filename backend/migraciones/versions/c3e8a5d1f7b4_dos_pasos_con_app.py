"""dos pasos con app

Revision ID: c3e8a5d1f7b4
Revises: b7d4e1a9c362
Create Date: 2026-10-30 16:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c3e8a5d1f7b4'
down_revision: Union[str, Sequence[str], None] = 'b7d4e1a9c362'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# El segundo paso al entrar: el codigo de una app de autenticacion (dominio/dos_pasos.py).
#
# secreto_dos_pasos es el que comparten KRISHNA y la app del telefono. A diferencia de la
# contraseña no se puede guardar solo su huella, porque KRISHNA lo necesita para calcular
# el codigo; lo protege lo mismo que protege la base. Vacio, la persona todavia no
# configura la app y entra solo con la contraseña. ultimo_paso_dos_pasos es el tramo de
# treinta segundos del ultimo codigo que se uso: uno igual o anterior ya no sirve.
#
# En cada enlace para poner la contraseña: del_administrador dice si lo mando el
# administrador, que es la salida de quien perdio el telefono, y por eso ese enlace vuelve
# a configurar la app. secreto_propuesto es el que muestra el codigo QR mientras se usa el
# enlace, y pasa al usuario cuando la persona escribe un codigo que coincide con el.
# codigos_fallidos cuenta los codigos equivocados: al quinto, el enlace deja de servir.

def upgrade() -> None:
    op.execute("""
        ALTER TABLE nucleo.usuario
            ADD COLUMN secreto_dos_pasos text,
            ADD COLUMN ultimo_paso_dos_pasos bigint
    """)
    op.execute("""
        ALTER TABLE nucleo.enlace_de_clave
            ADD COLUMN del_administrador boolean NOT NULL DEFAULT false,
            ADD COLUMN secreto_propuesto text,
            ADD COLUMN codigos_fallidos  int NOT NULL DEFAULT 0 CHECK (codigos_fallidos >= 0)
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE nucleo.enlace_de_clave
            DROP COLUMN IF EXISTS codigos_fallidos,
            DROP COLUMN IF EXISTS secreto_propuesto,
            DROP COLUMN IF EXISTS del_administrador
    """)
    op.execute("""
        ALTER TABLE nucleo.usuario
            DROP COLUMN IF EXISTS ultimo_paso_dos_pasos,
            DROP COLUMN IF EXISTS secreto_dos_pasos
    """)
