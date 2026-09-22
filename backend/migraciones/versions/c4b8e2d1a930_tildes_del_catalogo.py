"""tildes del catalogo

Revision ID: c4b8e2d1a930
Revises: a7c25e10b9d4
Create Date: 2026-09-19 22:40:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c4b8e2d1a930'
down_revision: Union[str, Sequence[str], None] = 'a7c25e10b9d4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Los textos del catalogo se escribieron sin tildes y la pantalla los muestra tal cual:
# el enunciado de IAAPS-3 aparecia como «por habitante ano», que en espanol dice otra
# cosa. Aqui no cambia ninguna cifra ni ninguna regla, solo como estan escritos.
#
# Van las dos versiones de la definicion: la 1 sigue en el catalogo con las mediciones
# que produjo, y su enunciado se lee igual en el historial.

ENUNCIADO = "Tasa de consultas médicas de morbilidad por habitante año"
NUMERADOR = "N° de consultas de morbilidad realizadas por profesional médico"
DENOMINADOR = "Población inscrita validada FONASA"

SIN_TILDES = {
    "enunciado": "Tasa de consultas medicas de morbilidad por habitante ano",
    "numerador": "N° de consultas de morbilidad realizadas por profesional medico",
    "denominador": "Poblacion inscrita validada FONASA",
}


def escribir(enunciado: str, numerador: str, denominador: str) -> None:
    op.execute(
        """
        UPDATE indicadores.definicion_indicador
           SET enunciado = '%s',
               especificacion = especificacion
                 || jsonb_build_object('numerador', '%s', 'denominador', '%s')
         WHERE codigo = 'IAAPS-3'
        """
        % (enunciado.replace("'", "''"), numerador.replace("'", "''"), denominador.replace("'", "''"))
    )


def upgrade() -> None:
    escribir(ENUNCIADO, NUMERADOR, DENOMINADOR)


def downgrade() -> None:
    escribir(SIN_TILDES["enunciado"], SIN_TILDES["numerador"], SIN_TILDES["denominador"])
