# La poblacion por sexo y edad puesta desde la pantalla.
#
# FONASA valida la poblacion inscrita una vez al año y el CESFAM la recibe en un
# documento. La escribe aqui el mismo referente que la recibe, con el documento al lado,
# igual que las metas: el sistema se opera sin sus desarrolladores (RNF04).
#
# Las mismas tres reglas que las metas: ningun documento sin decir cual es; uno nuevo
# no pisa al anterior, lo reemplaza y el anterior queda; y no se reemplaza uno que no
# se vio. Ademas, los tramos tienen que estar bien armados, que lo dice el dominio.
#
# Un tramo que no viene en el documento no se escribe. Los indicadores que lo necesiten
# quedan sin calcular y dicen por que; un cero en su lugar diria que no hay nadie.

from sqlalchemy.exc import IntegrityError

from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import poblacion as almacen
from krishna.dominio.poblacion import problemas_de_los_tramos

# Quien la registro, mientras no haya inicio de sesion.
DESDE_LA_PANTALLA = "pantalla"


class PoblacionRechazada(Exception):
    """El pedido no se puede guardar como viene."""


class NoExiste(PoblacionRechazada):
    """El establecimiento no esta en la base."""


class PoblacionQueCambio(PoblacionRechazada):
    """Mientras se editaba, alguien guardo otro documento para lo mismo."""

    def __init__(self):
        super().__init__(
            "La población cambió mientras la editabas. Ábrela de nuevo para ver la que rige ahora."
        )


def _igual(vigente, tramos, fuente):
    clave = lambda t: (t.sexo, t.desde)  # noqa: E731
    return vigente["fuente"] == fuente and sorted(vigente["tramos"], key=clave) == sorted(
        tramos, key=clave
    )


def poner_poblacion(conexion, establecimiento_id, anio, tramos, fuente, en_lugar_de):
    """Guarda un documento de poblacion por sexo y edad y devuelve su id.

    en_lugar_de es el documento que quien lo puso veia como vigente, o None si veia que
    no habia ninguno. Recibe la conexion abierta para que las pruebas pasen por aqui.
    """
    fuente = (fuente or "").strip()
    if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
        raise NoExiste("No existe ese establecimiento.")
    if not fuente:
        raise PoblacionRechazada(
            "Falta el documento del que sale la población, por ejemplo «FONASA, corte 2025»."
        )
    if not tramos:
        raise PoblacionRechazada("No hay ningún tramo escrito.")
    problemas = problemas_de_los_tramos(tramos)
    if problemas:
        raise PoblacionRechazada(" ".join(problemas))

    vigente = almacen.vigente(conexion, establecimiento_id, anio)
    if (vigente["id"] if vigente else None) != en_lugar_de:
        raise PoblacionQueCambio()
    if vigente is not None and _igual(vigente, tramos, fuente):
        raise PoblacionRechazada("Es igual a la que ya rige: no hay nada que guardar.")

    # Si otro se cuela entre leer la vigente y guardar, la base rechaza al segundo; el
    # punto de guardado deja la conexion usable para responder.
    try:
        with conexion.begin_nested():
            return almacen.guardar(
                conexion, establecimiento_id, anio, tramos, fuente, DESDE_LA_PANTALLA, en_lugar_de
            )
    except IntegrityError as choque:
        raise PoblacionQueCambio() from choque
