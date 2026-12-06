# Anotar una plantilla de estructura y proceso, y calcular la medicion de su corte.
#
# IAAPS-1, 2.1 y 2.2 no salen del REM: Gestión Estratégica mira un documento —la
# plataforma MAIS, el formulario de la visita de supervision— y anota lo que dice, una
# vez por corte. Aqui se revisa la anotacion y se calcula su medicion, que queda en el ultimo
# mes del corte: mayo, julio, septiembre o diciembre.
#
# Las mismas reglas que las metas: ninguna anotacion sin su documento y su fecha; una
# nueva no pisa a la anterior, la reemplaza; y no se reemplaza una que no se vio. Ademas,
# todo punto que cuenta tiene que estar respondido: un punto sin respuesta no es un no,
# es no saber, y entonces no hay cifra (RN5).

from decimal import Decimal

from sqlalchemy.exc import IntegrityError

from krishna.almacen import auditoria
from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import consultas as almacen_consultas
from krishna.almacen import plantilla as almacen
from krishna.almacen import repositorios
from krishna.almacen.errores import es_por_unicidad
from krishna.comun.errores import ErrorDeDominio
from krishna.comun.tiempo import hoy_en_chile
from krishna.dominio.auditoria import PLANTILLA_ANOTADA
from krishna.dominio.motor import ULTIMO_MES_DEL_CORTE, Definicion, ParteDelNumerador, calcular
from krishna.dominio.plantilla import ajenas, contar, sin_responder

class PlantillaRechazada(ErrorDeDominio):
    """La anotacion no se puede guardar como viene."""


class NoExiste(PlantillaRechazada):
    """El establecimiento o el indicador no estan en la base."""


class PlantillaQueCambio(PlantillaRechazada):
    """Mientras se anotaba, alguien guardo otra para lo mismo."""

    def __init__(self):
        super().__init__(
            "La anotación cambió mientras la editabas. Ábrela de nuevo para ver la que rige ahora."
        )


def receta_con_plantilla(conexion, codigo, anio):
    """El id y la receta vigente de un indicador que se anota en una plantilla."""
    encontrada = almacen_catalogo.indicador_vigente(conexion, codigo, anio)
    if encontrada is None:
        raise NoExiste(f"El catálogo no tiene un indicador {codigo} para {anio}.")
    definicion_id, receta = encontrada
    if receta.plantilla is None:
        raise PlantillaRechazada(f"{codigo} no se anota en una plantilla: sale del REM.")
    return definicion_id, receta


def _igual(vigente, respuestas, fuente, fecha):
    return (
        vigente["respuestas"] == respuestas
        and vigente["fuente"] == fuente
        and vigente["fecha_del_documento"] == fecha
    )


def anotar(conexion, establecimiento_id, codigo, anio, corte, respuestas, fuente,
           fecha_del_documento, en_lugar_de, *, registrado_por, hoy=None):
    """Guarda una anotacion, calcula la medicion de su corte y devuelve los dos ids.

    en_lugar_de es la anotacion que quien anota veia como vigente, o None si veia que no
    habia ninguna; registrado_por, el usuario que anota. Recibe la conexion abierta para
    que las pruebas pasen por aqui.
    """
    fuente = (fuente or "").strip()
    hoy = hoy or hoy_en_chile()

    if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
        raise NoExiste("No existe ese establecimiento.")
    definicion_id, receta = receta_con_plantilla(conexion, codigo, anio)
    if corte not in receta.cortes:
        raise PlantillaRechazada(f"{codigo} no se evalúa en el corte {corte}.")
    if not fuente:
        raise PlantillaRechazada(
            "Falta el documento del que sale, por ejemplo «Formulario de visita de supervisión»."
        )
    if fecha_del_documento is None:
        raise PlantillaRechazada("Falta la fecha del documento.")
    if fecha_del_documento > hoy:
        raise PlantillaRechazada("La fecha del documento no puede ser posterior a hoy.")
    sobran = ajenas(receta.plantilla, respuestas)
    if sobran:
        raise PlantillaRechazada(f"Hay respuestas que la plantilla no tiene: {', '.join(sobran)}.")
    faltan = sin_responder(receta.plantilla, respuestas)
    if faltan:
        raise PlantillaRechazada(f"Falta responder: {', '.join(faltan)}.")

    vigente = almacen.vigente(conexion, establecimiento_id, codigo, anio, corte)
    if (vigente["id"] if vigente else None) != en_lugar_de:
        raise PlantillaQueCambio()
    if vigente is not None and _igual(vigente, respuestas, fuente, fecha_del_documento):
        raise PlantillaRechazada("Es igual a la que ya rige: no hay nada que guardar.")

    try:
        with conexion.begin_nested():
            registro_id = almacen.guardar(
                conexion, establecimiento_id, codigo, definicion_id, anio, corte, fuente,
                fecha_del_documento, registrado_por, respuestas, en_lugar_de,
            )
    except IntegrityError as choque:
        if es_por_unicidad(choque):
            raise PlantillaQueCambio() from choque
        raise PlantillaRechazada("No se pudo guardar: un dato está fuera de lo que la base admite.") from choque

    medicion_id = _medir(conexion, establecimiento_id, definicion_id, receta, anio, corte,
                         respuestas, registro_id, fuente)
    auditoria.anotar(
        conexion, registrado_por, PLANTILLA_ANOTADA, f"plantilla:{codigo}/{anio}/{corte}",
        {
            "codigo": codigo,
            "anio": anio,
            "corte": corte,
            "establecimiento_id": establecimiento_id,
            "fuente": fuente,
            "fecha_del_documento": fecha_del_documento,
            "registro": registro_id,
            "medicion": medicion_id,
        },
    )
    return {"registro": registro_id, "medicion": medicion_id}


def _medir(conexion, establecimiento_id, definicion_id, receta, anio, corte, respuestas,
           registro_id, fuente):
    """La medicion del corte, que reemplaza a la que hubiera para ese mismo corte."""
    numerador, denominador = contar(receta.plantilla, respuestas)
    calculada = calcular(
        Definicion(
            codigo=receta.codigo,
            version=receta.version,
            factor=receta.factor,
            denominador=receta.denominador_dicho or "",
        ),
        [ParteDelNumerador("plantilla", receta.codigo, [Decimal(numerador)])],
        Decimal(denominador),
        anio,
    )
    periodo_id = repositorios.periodo(conexion, anio, ULTIMO_MES_DEL_CORTE[corte])
    anterior = repositorios.medicion_vigente(
        conexion, receta.codigo, receta.anio_normativo, establecimiento_id, periodo_id
    )
    return repositorios.anotar_medicion(conexion, {
        "registro_de_plantilla": registro_id,
        "definicion": definicion_id,
        "version": receta.version,
        "establecimiento": establecimiento_id,
        "periodo": periodo_id,
        "corte": corte,
        "numerador": calculada.numerador,
        "denominador": calculada.denominador,
        "valor": calculada.valor,
        "no_calculable": calculada.no_calculable,
        "causa": calculada.causa_no_calculable,
        "reemplaza_a": anterior,
        "motivo_reemplazo": f"Nueva anotación del corte {corte}: {fuente}" if anterior else None,
    })


def plantillas_del_anio(conexion, establecimiento_id, anio):
    """Cada indicador de plantilla del año, con lo que se anoto en cada uno de sus cortes.

    De cada anotacion va tambien su resultado, contado con la misma regla que la
    medicion, para que la pantalla no tenga que saber contar.
    """
    anotadas = {}
    for registro in almacen.vigentes_del_anio(conexion, establecimiento_id, anio):
        anotadas.setdefault(registro["codigo"], {})[registro["corte"]] = registro

    indicadores = []
    for fila in almacen_consultas.indicadores_con_plantilla(conexion, anio):
        _, receta = receta_con_plantilla(conexion, fila["codigo"], anio)
        por_corte = {}
        for corte, registro in anotadas.get(fila["codigo"], {}).items():
            numerador, denominador = contar(receta.plantilla, registro["respuestas"])
            por_corte[corte] = {
                **registro,
                "numerador": numerador,
                "denominador": denominador,
                "valor": Decimal(numerador) * receta.factor / denominador,
            }
        indicadores.append({
            "codigo": receta.codigo,
            "enunciado": receta.enunciado,
            "cortes": list(receta.cortes),
            "meta_nacional": receta.meta_nacional,
            "plantilla": {
                "tipo": receta.plantilla.tipo,
                "pregunta": receta.plantilla.pregunta,
                "puntos": [
                    {"clave": p.clave, "nombre": p.nombre, "grupo": p.grupo, "cuenta": p.cuenta}
                    for p in receta.plantilla.los_puntos()
                ],
            },
            "anotaciones": por_corte,
        })
    return indicadores
