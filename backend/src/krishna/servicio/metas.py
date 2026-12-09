# Las metas puestas a mano, desde la pantalla.
#
# El Servicio de Salud fija las metas de cada establecimiento por oficio, y llegan
# cuando llegan: el Ord. N°255 llego en mayo. Si solo se pudieran escribir en
# catalogo/, cada oficio esperaria a que alguien del equipo editara un archivo y
# desplegara. Asi las pone Gestión Estratégica el mismo dia que llega el documento, y
# el sistema se opera sin sus desarrolladores (RNF04).
#
# Ademas de las reglas de forma, que las dice dominio, hay tres:
#
#   ninguna meta sin el documento que la fija;
#
#   una meta no se pisa: la nueva reemplaza a la anterior, y la anterior queda en el
#   historial;
#
#   no se reemplaza una meta que no se vio. El pedido dice cual cree que rige, y si
#   mientras tanto otro guardo una, se rechaza en vez de pisarla a ciegas.
#
# Y queda quien la puso, cuando y con que documento.

from sqlalchemy.exc import IntegrityError

from krishna.almacen import auditoria
from krishna.almacen import catalogo as almacen
from krishna.almacen.errores import es_por_unicidad
from krishna.comun.errores import ErrorDeDominio
from krishna.dominio.auditoria import META_PUESTA
from krishna.dominio.catalogo import META_PUESTA_A_MANO, MetaDeclarada, problema_de_la_meta


class MetaRechazada(ErrorDeDominio):
    """El pedido no se puede guardar como viene."""


class NoExiste(MetaRechazada):
    """El establecimiento o el indicador de la meta no estan en la base."""


class MetaQueCambio(MetaRechazada):
    """Mientras se editaba, alguien guardo otra meta para lo mismo."""

    def __init__(self):
        super().__init__(
            "La meta cambió mientras la editabas. Ábrela de nuevo para ver la que rige ahora."
        )


def poner_meta(conexion, establecimiento_id, codigo, anio_normativo, clase, valor, fuente,
               en_lugar_de, *, registrado_por):
    """Guarda una meta puesta a mano y devuelve su id.

    en_lugar_de es el id de la meta que quien la puso veia como vigente, o None si veia
    que no habia ninguna. Recibe la conexion abierta para que las pruebas pasen por
    aqui mismo.
    """
    fuente = (fuente or "").strip()
    meta = MetaDeclarada(
        codigo=codigo,
        anio_normativo=anio_normativo,
        deis="",
        clase=clase,
        valor=valor,
        fuente=fuente,
    )

    if not almacen.establecimiento_existe(conexion, establecimiento_id):
        raise NoExiste("No existe ese establecimiento.")
    indicador = almacen.indicador_de_la_meta(conexion, codigo, anio_normativo)
    if indicador is None:
        raise NoExiste(f"El catálogo no tiene un indicador {codigo} para {anio_normativo}.")

    problema = problema_de_la_meta(meta, indicador["sentido"], indicador["factor"])
    if problema:
        raise MetaRechazada(problema)

    vigente = almacen.metas_guardadas(conexion, establecimiento_id, anio_normativo).get(codigo)
    if (vigente["id"] if vigente else None) != en_lugar_de:
        raise MetaQueCambio()
    if (
        vigente is not None
        and vigente["clase"] == meta.clase
        and vigente["valor"] == meta.valor
        and vigente["fuente"] == meta.fuente
    ):
        raise MetaRechazada("Es igual a la que ya rige: no hay nada que guardar.")

    # Entre leer la vigente y guardar puede colarse otro. Si pasa, las dos dicen
    # reemplazar a la misma y la base rechaza la segunda; el punto de guardado deja la
    # conexion usable para responder.
    try:
        with conexion.begin_nested():
            guardada = almacen.guardar_meta(
                conexion, meta, establecimiento_id, META_PUESTA_A_MANO, en_lugar_de,
                registrado_por=registrado_por,
            )
    except IntegrityError as choque:
        if es_por_unicidad(choque):
            raise MetaQueCambio() from choque
        raise MetaRechazada("No se pudo guardar: un dato está fuera de lo que la base admite.") from choque

    auditoria.anotar(
        conexion, registrado_por, META_PUESTA, f"meta:{codigo}/{anio_normativo}",
        {
            "codigo": codigo,
            "anio_normativo": anio_normativo,
            "establecimiento_id": establecimiento_id,
            "clase": meta.clase,
            "valor": meta.valor,
            "fuente": meta.fuente,
            "en_lugar_de": en_lugar_de,
        },
    )
    return guardada


def como_se_responde(fila):
    """Un indicador con su meta vigente, como lo responde el servicio."""
    datos = dict(fila)
    meta = {
        "id": datos.pop("meta_id"),
        "clase": datos.pop("meta_clase"),
        "valor": datos.pop("meta_valor"),
        "fuente": datos.pop("meta_fuente"),
        "origen": datos.pop("meta_origen"),
        "registrada_en": datos.pop("meta_registrada_en"),
        "registrada_por": datos.pop("meta_registrada_por"),
    }
    datos["meta"] = meta if meta["id"] is not None else None
    return datos
