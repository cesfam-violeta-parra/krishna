# La poblacion por sexo y edad puesta desde la pantalla.
#
# FONASA valida la poblacion inscrita una vez al año y el CESFAM la recibe en un
# documento. La escribe aqui la U. de Información para la Gestión, que la recibe, con el
# documento al lado, igual que las metas: el sistema se opera sin sus desarrolladores
# (RNF04).
#
# Las mismas tres reglas que las metas: ningun documento sin decir cual es; uno nuevo
# no pisa al anterior, lo reemplaza y el anterior queda; y no se reemplaza uno que no
# se vio. Ademas, los tramos tienen que estar bien armados, que lo dice el dominio.
#
# Un tramo que no viene en el documento no se escribe. Los indicadores que lo necesiten
# quedan sin calcular y dicen por que; un cero en su lugar diria que no hay nadie.

from sqlalchemy.exc import IntegrityError

from krishna.almacen import auditoria
from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import poblacion as almacen
from krishna.almacen.errores import es_por_unicidad
from krishna.comun.errores import ErrorDeDominio
from krishna.dominio.auditoria import POBLACION_PUESTA, POBLACION_TOTAL_PUESTA
from krishna.dominio.poblacion import ANIOS_POSIBLES, problemas_de_los_tramos

class PoblacionRechazada(ErrorDeDominio):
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


def poner_poblacion(conexion, establecimiento_id, anio, tramos, fuente, en_lugar_de, *, registrado_por):
    """Guarda un documento de poblacion por sexo y edad y devuelve su id.

    en_lugar_de es el documento que quien lo puso veia como vigente, o None si veia que
    no habia ninguno; registrado_por, el usuario que lo pone. Recibe la conexion abierta
    para que las pruebas pasen por aqui.
    """
    fuente = (fuente or "").strip()
    if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
        raise NoExiste("No existe ese establecimiento.")
    if not fuente:
        raise PoblacionRechazada(
            "Falta el documento del que sale la población, por ejemplo «FONASA, corte 2025»."
        )
    if anio not in ANIOS_POSIBLES:
        raise PoblacionRechazada(
            f"El año tiene que estar entre {ANIOS_POSIBLES.start} y {ANIOS_POSIBLES.stop - 1}."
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
            guardada = almacen.guardar(
                conexion, establecimiento_id, anio, tramos, fuente, registrado_por, en_lugar_de
            )
    except IntegrityError as choque:
        if es_por_unicidad(choque):
            raise PoblacionQueCambio() from choque
        raise PoblacionRechazada("No se pudo guardar: un dato está fuera de lo que la base admite.") from choque

    auditoria.anotar(
        conexion, registrado_por, POBLACION_PUESTA, f"poblacion:{anio}",
        {
            "anio": anio,
            "establecimiento_id": establecimiento_id,
            "total": sum(tramo.cantidad for tramo in tramos),
            "tramos": len(tramos),
            "fuente": fuente,
            "en_lugar_de": en_lugar_de,
        },
    )
    return guardada


# La poblacion total: el numero que FONASA valida para el año, el que divide a IAAPS-3 y a
# los demas indicadores que no piden un tramo. Las mismas reglas que los tramos: con su
# documento, sin pisar a la anterior, y sin reemplazar una que no se vio.

# Mas que esto no es la poblacion de un CESFAM: un cero de mas tiene que notarse antes de
# que divida algo.
POBLACION_TOTAL_MAXIMA = 1_000_000


def poner_poblacion_total(conexion, establecimiento_id, anio, cantidad, fuente, en_lugar_de, *, registrado_por):
    """Guarda la poblacion total de un año y devuelve su id.

    en_lugar_de es la que quien la puso veia como vigente, o None si veia que no habia
    ninguna. Recibe la conexion abierta para que las pruebas pasen por aqui.
    """
    fuente = (fuente or "").strip()
    if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
        raise NoExiste("No existe ese establecimiento.")
    if not fuente:
        raise PoblacionRechazada(
            "Falta el documento del que sale la población, por ejemplo «FONASA, corte 2025»."
        )
    if anio not in ANIOS_POSIBLES:
        raise PoblacionRechazada(
            f"El año tiene que estar entre {ANIOS_POSIBLES.start} y {ANIOS_POSIBLES.stop - 1}."
        )
    if isinstance(cantidad, bool) or not isinstance(cantidad, int) or not 0 < cantidad <= POBLACION_TOTAL_MAXIMA:
        raise PoblacionRechazada(
            f"La población total es un número de personas entre 1 y {POBLACION_TOTAL_MAXIMA:,}.".replace(",", ".")
        )

    vigente = almacen.total_vigente(conexion, establecimiento_id, anio)
    if (vigente["id"] if vigente else None) != en_lugar_de:
        raise PoblacionQueCambio()
    if vigente is not None and vigente["cantidad"] == cantidad and vigente["fuente"] == fuente:
        raise PoblacionRechazada("Es igual a la que ya rige: no hay nada que guardar.")

    try:
        with conexion.begin_nested():
            guardada = almacen.guardar_total(
                conexion, establecimiento_id, anio, cantidad, fuente, registrado_por, en_lugar_de
            )
    except IntegrityError as choque:
        if es_por_unicidad(choque):
            raise PoblacionQueCambio() from choque
        raise PoblacionRechazada("No se pudo guardar: un dato está fuera de lo que la base admite.") from choque

    auditoria.anotar(
        conexion, registrado_por, POBLACION_TOTAL_PUESTA, f"poblacion-total:{anio}",
        {
            "anio": anio,
            "establecimiento_id": establecimiento_id,
            "cantidad": cantidad,
            "fuente": fuente,
            "en_lugar_de": en_lugar_de,
            "antes": vigente["cantidad"] if vigente else None,
        },
    )
    return guardada

