# Cerrar un corte, y ver un corte como quedo al cerrarlo.
#
# Las reglas estan en dominio/cierre.py. Aqui se arma lo que se guarda —la ficha de cada
# indicador, con la meta y la poblacion de donde salio su cifra— y lo que se muestra: de
# un corte cerrado, lo cerrado y lo que cambio desde entonces; de uno sin cerrar, lo de
# hoy.
#
# El cierre queda en la bitacora de auditoria, en la misma transaccion (RF15).

from sqlalchemy.exc import IntegrityError

from krishna.almacen import auditoria
from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import cierres as almacen
from krishna.almacen import consultas
from krishna.almacen.errores import es_por_unicidad
from krishna.comun.errores import ErrorDeDominio
from krishna.dominio.auditoria import CORTE_CERRADO
from krishna.dominio.cierre import cambios_desde_el_cierre, por_que_no_se_puede_cerrar
from krishna.dominio.motor import ULTIMO_MES_DEL_CORTE
from krishna.dominio.poblacion import ANIOS_POSIBLES
from krishna.dominio.sintesis import termino
from krishna.servicio.en_el_corte import en_vivo


class CierreRechazado(ErrorDeDominio):
    """El corte no se puede cerrar como se pidio."""


class NoExiste(CierreRechazado):
    """El establecimiento no esta en la base."""


class CierreQueCambio(CierreRechazado):
    """Mientras se miraba, alguien cerro el mismo corte."""

    def __init__(self):
        super().__init__("Alguien cerró este corte mientras lo mirabas. Ábrelo de nuevo para ver cómo quedó.")


def _para_comparar(indicador):
    """Lo que se compara de un indicador, venga de una ficha cerrada o de hoy."""
    meta = indicador.get("meta")
    if "meta_clase" in indicador:
        clase, valor = indicador["meta_clase"], indicador["meta_valor"]
    else:
        clase, valor = (meta["clase"], meta["valor"]) if meta else (None, None)
    return {
        "codigo": indicador["codigo"],
        "valor": indicador["valor"],
        "estado": indicador["estado"],
        "meta_clase": clase,
        "meta_valor": valor,
    }


def _cambios(fichas, de_hoy):
    return cambios_desde_el_cierre([_para_comparar(f) for f in fichas], [_para_comparar(i) for i in de_hoy])


def _ficha(conexion, indicador):
    """Lo que se guarda de un indicador al cerrar: lo de hoy, mas de donde salio su cifra."""
    meta = indicador["meta"] or {}
    medicion = (
        consultas.ficha_de_medicion(conexion, indicador["ultima_medicion"])
        if indicador["ultima_medicion"] is not None
        else None
    )
    return {
        **indicador,
        "meta_id": meta.get("id"),
        "meta_clase": meta.get("clase"),
        "meta_valor": meta.get("valor"),
        "meta_fuente": meta.get("fuente"),
        "denominador_de": medicion["denominador_fuente"] if medicion else None,
        "poblacion_documento": medicion["documento_de_poblacion"] if medicion else None,
        "poblacion_fuente": medicion["fuente_denominador"] if medicion else None,
        "poblacion_anio": medicion["anio_poblacion"] if medicion else None,
        "version_de_la_receta": medicion["version_definicion"] if medicion else None,
        "foto_anio": indicador["desde_la_foto"]["anio"] if indicador.get("desde_la_foto") else None,
        "foto_mes": indicador["desde_la_foto"]["mes"] if indicador.get("desde_la_foto") else None,
    }


def _desde_la_foto(ficha):
    return None if ficha["foto_mes"] is None else {"anio": ficha["foto_anio"], "mes": ficha["foto_mes"]}


def cerrar_corte(conexion, establecimiento_id, anio, corte, hoy, *, quien, motivo=None, en_lugar_de=None):
    """Cierra un corte, o lo cierra de nuevo, y devuelve el id del cierre.

    en_lugar_de es el cierre que quien cierra veia como vigente, o None si veia que nadie
    lo habia cerrado. motivo es por que se cierra de nuevo; el primer cierre no lo lleva.
    Recibe la conexion abierta para que las pruebas pasen por aqui.
    """
    if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
        raise NoExiste("No existe ese establecimiento.")
    if corte not in ULTIMO_MES_DEL_CORTE:
        raise CierreRechazado("Los cortes son cuatro: del 1 al 4.")
    if anio not in ANIOS_POSIBLES:
        raise CierreRechazado(f"El año tiene que estar entre {ANIOS_POSIBLES.start} y {ANIOS_POSIBLES.stop - 1}.")

    vigente = almacen.vigente(conexion, establecimiento_id, anio, corte)
    if (vigente["id"] if vigente else None) != en_lugar_de:
        raise CierreQueCambio()

    nota, de_hoy = en_vivo(conexion, establecimiento_id, anio, corte)
    cambios = _cambios(almacen.fichas(conexion, vigente["id"]), de_hoy) if vigente else []
    motivo = (motivo or "").strip() or None
    razon = por_que_no_se_puede_cerrar(hoy, anio, corte, vigente is not None, motivo, cambios)
    if razon:
        raise CierreRechazado(razon)

    fichas = [_ficha(conexion, indicador) for indicador in de_hoy]
    try:
        with conexion.begin_nested():
            cierre_id = almacen.guardar(
                conexion, establecimiento_id, anio, corte, nota, fichas, quien,
                motivo if vigente else None, en_lugar_de,
            )
    except IntegrityError as choque:
        if es_por_unicidad(choque):
            raise CierreQueCambio() from choque
        raise

    auditoria.anotar(
        conexion, quien, CORTE_CERRADO, f"corte:{establecimiento_id}/{anio}/{corte}",
        {
            "establecimiento_id": establecimiento_id,
            "anio": anio,
            "corte": corte,
            "indicadores": len(fichas),
            "nota_minima": nota["minima"],
            "nota_maxima": nota["maxima"],
            "motivo": motivo if vigente else None,
            "en_lugar_de": en_lugar_de,
            "cambios": len(cambios),
        },
    )
    return cierre_id


# ---------------------------------------------------------------------------
# Como se ve un corte: lo cerrado, si alguien lo cerro; si no, lo de hoy.
# ---------------------------------------------------------------------------

def _como_en_la_sintesis(ficha, hoy):
    """Una ficha cerrada con las claves de un indicador de hoy, y lo que hoy es distinto."""
    return {
        "codigo": ficha["codigo"],
        "enunciado": ficha["enunciado"],
        "familia": ficha["familia"],
        "no_calculable_porque": ficha["no_calculable_porque"],
        "de_plantilla": ficha["de_plantilla"],
        "factor": ficha["factor"],
        "estado": ficha["estado"],
        "en_el_indice": ficha["en_el_indice"],
        "valor": ficha["valor"],
        "esperado": ficha["esperado"],
        "cumplido": ficha["cumplido"],
        "sentido": ficha["sentido"],
        "meta": None if ficha["meta_clase"] is None else {
            "clase": ficha["meta_clase"], "valor": ficha["meta_valor"], "fuente": ficha["meta_fuente"],
        },
        "meses": ficha["meses"],
        "meses_del_corte": ficha["meses_del_corte"],
        "a_la_fecha": ficha["a_la_fecha"],
        "desde_la_foto": _desde_la_foto(ficha),
        "peso_del_corte": ficha["peso_del_corte"],
        "por_que_no_se_evalua": ficha["por_que_no_se_evalua"],
        # Lo de hoy, si es otra cosa que lo cerrado: su cifra, su estado, su meta y que
        # de eso cambio.
        "hoy": hoy,
    }


def _como_en_el_indice(ficha):
    """Una ficha cerrada con las claves de un indicador del indice."""
    return {
        "codigo": ficha["codigo"],
        "enunciado": ficha["enunciado"],
        "cumplimiento": ficha["cumplimiento"],
        "sentido": ficha["sentido"],
        "peso": ficha["peso_en_el_indice"],
        "de_plantilla": ficha["de_plantilla"],
        "meta": None if ficha["meta_clase"] is None else {
            "clase": ficha["meta_clase"], "valor": ficha["meta_valor"],
            "fuente": ficha["meta_fuente"], "id": ficha["meta_id"],
        },
        "valor": ficha["valor"],
        "numerador": ficha["numerador"],
        "denominador": ficha["denominador"],
        "meses": ficha["meses"],
        "meses_del_corte": ficha["meses_del_corte"],
        "a_la_fecha": ficha["a_la_fecha"],
        "desde_la_foto": _desde_la_foto(ficha),
        "ultima_medicion": ficha["ultima_medicion"],
        "no_calculable_porque": ficha["no_calculable_porque"],
        "estado": ficha["estado_en_el_indice"],
        "por_que_no_se_evalua": ficha["por_que_no_se_evalua"],
        "peso_del_corte": ficha["peso_del_corte"],
        "esperado": ficha["esperado"],
        "cumplido": ficha["cumplido"],
        "puntos": ficha["puntos"],
    }


def _del_cierre(cierre, cambios):
    return {
        "id": cierre["id"],
        "cerrado_en": cierre["cerrado_en"],
        "cerrado_por": cierre["cerrado_por"],
        "motivo": cierre["motivo"],
        # Cuantas veces se cerro: mas de una, y hay historial que mirar.
        "cierres": cierre["cierres"],
        "cambios": [
            {"codigo": c.codigo, "que": c.que, "al_cerrar": c.al_cerrar, "hoy": c.hoy} for c in cambios
        ],
    }


def como_se_ve(conexion, establecimiento_id, anio, corte):
    """Un corte como se muestra: la nota del indice, cada indicador y su cierre.

    Si alguien lo cerro, lo cerrado, con lo que cambio desde entonces; si no, lo de hoy y
    el cierre en None.
    """
    nota, de_hoy = en_vivo(conexion, establecimiento_id, anio, corte)
    cierre = almacen.vigente(conexion, establecimiento_id, anio, corte)
    if cierre is None:
        return {"nota": nota, "indicadores": de_hoy, "cierre": None}

    fichas = almacen.fichas(conexion, cierre["id"])
    cambios = _cambios(fichas, de_hoy)
    hoy_por_codigo = {i["codigo"]: i for i in de_hoy}
    que_cambio = {}
    for cambio in cambios:
        if cambio.que in ("cifra", "estado", "meta"):
            que_cambio.setdefault(cambio.codigo, []).append(cambio.que)

    def hoy(codigo):
        if codigo not in que_cambio:
            return None
        de_ahora = hoy_por_codigo[codigo]
        return {
            "valor": de_ahora["valor"],
            "estado": de_ahora["estado"],
            "meta": (de_ahora["meta"] or {}).get("valor"),
            "que_cambio": que_cambio[codigo],
        }

    indicadores = [_como_en_la_sintesis(ficha, hoy(ficha["codigo"])) for ficha in fichas]
    nota_cerrada = {
        **nota,
        "minima": cierre["nota_minima"],
        "maxima": cierre["nota_maxima"],
        "tramo": cierre["tramo"],
        "rebaja": cierre["rebaja"],
        "indicadores": [_como_en_el_indice(ficha) for ficha in fichas if ficha["en_el_indice"]],
    }
    return {"nota": nota_cerrada, "indicadores": indicadores, "cierre": _del_cierre(cierre, cambios)}


def indice_como_se_ve(conexion, establecimiento_id, anio, hoy):
    """Los cuatro cortes del indice de un año, cada uno cerrado o de hoy, y si ya termino."""
    cortes = []
    for corte in ULTIMO_MES_DEL_CORTE:
        visto = como_se_ve(conexion, establecimiento_id, anio, corte)
        cortes.append({**visto["nota"], "terminado": termino(hoy, anio, corte), "cierre": visto["cierre"]})
    return {"anio": anio, "cortes": cortes}


def historial_de_cierres(conexion, establecimiento_id, anio, corte):
    """Los cierres de un corte, del vigente al primero."""
    return [dict(fila) for fila in almacen.historial(conexion, establecimiento_id, anio, corte)]
