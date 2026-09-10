"""tabla carga

Revision ID: 44afd02929e4
Revises: 9949e81b1eb7
"""
from alembic import op

revision = "44afd02929e4"
down_revision = "9949e81b1eb7"
branch_labels = None
depends_on = None


# No guarda el Excel, guarda que llego: quien lo subio, cuando, de que periodo.
# La huella es una firma del contenido. Mismo archivo, misma huella siempre. Sirve
# para saber si alguien lo altero despues, y para detectar si suben dos veces lo mismo.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE cruda.carga (
            id                 bigserial PRIMARY KEY,
            establecimiento_id bigint NOT NULL REFERENCES nucleo.establecimiento(id),
            serie_id           bigint NOT NULL REFERENCES curada.serie_rem(id),
            periodo_id         bigint NOT NULL REFERENCES nucleo.periodo(id),
            archivo_ruta       text   NOT NULL,
            huella_sha256      char(64) NOT NULL,
            cargado_por        text   NOT NULL,
            cargado_en         timestamptz NOT NULL DEFAULT now(),
            version_esquema    text   NOT NULL,
            estado             text   NOT NULL
                CHECK (estado IN ('recibida','validada','en_cuarentena'))
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE cruda.carga")