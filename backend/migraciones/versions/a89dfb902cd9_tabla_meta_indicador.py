"""tabla meta indicador

Revision ID: a89dfb902cd9
Revises: 9e41bdad5976
Create Date: 2026-10-17 01:15:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a89dfb902cd9'
down_revision: Union[str, Sequence[str], None] = '9e41bdad5976'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# La meta que un establecimiento tiene que cumplir en un indicador y un año.
#
# Va en su propia tabla y no dentro de la definicion por tres razones. La meta es del
# establecimiento y la receta no: el Ord. N°255 le fija metas al CESFAM Violeta Parra,
# y la receta de IAAPS-3 es la misma para toda la red. Las dos cambian por documentos
# distintos y en momentos distintos: la receta la fija la orientacion tecnica en
# diciembre, la meta llego por oficio en mayo. Y si la meta viviera dentro de la
# definicion, cada año habria una version nueva de la receta por un numero que no
# cambia ningun calculo, que es justo lo que la regla de versiones dice que no hay que
# hacer.
#
# No hay clave foranea al indicador. La meta es del indicador y no de una version de
# su receta, y no existe ninguna tabla cuya clave sea (codigo, año): las versiones
# comparten las dos. Que el indicador exista lo revisa el cargador del catalogo.
#
# Hay metas sin numero y no son un error. La meta 11 de 2026 llego como «no aplica»
# porque este año no se evalua; la 16 y la 19 como «linea base», que significa medir
# para saber de donde se parte. Guardarlas como cero seria decir que la exigencia es
# cero, y guardarlas como nulo sin decir por que seria perder el dato de que el
# documento si se pronuncio.

def upgrade() -> None:
    op.execute("""
        CREATE TABLE indicadores.meta_indicador (
            id                 bigserial PRIMARY KEY,
            codigo             text NOT NULL,
            anio_normativo     int  NOT NULL,
            establecimiento_id bigint NOT NULL REFERENCES nucleo.establecimiento(id),
            clase              text NOT NULL CHECK (clase IN ('numero', 'no_aplica', 'linea_base')),
            valor              numeric,
            fuente             text NOT NULL,
            registrado_en      timestamptz NOT NULL DEFAULT now(),
            UNIQUE (codigo, anio_normativo, establecimiento_id),
            CHECK ((clase = 'numero') = (valor IS NOT NULL))
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS indicadores.meta_indicador")
