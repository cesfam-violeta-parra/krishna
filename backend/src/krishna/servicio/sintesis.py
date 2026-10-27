# El estado de cada indicador en su ultimo corte, y el cuadro sintesis que lo resume.
#
# Las reglas estan en dominio/sintesis.py, y como se arma el estado de cada indicador en
# un corte, en servicio/en_el_corte.py. Aqui se elige que corte mirar y se lo pide como se
# ve: cerrado, si alguien lo cerro, o con lo de hoy.
#
# Es el unico veredicto del sistema. La lista de una familia, la ficha de un indicador y
# el cuadro sintesis lo piden aqui; la cifra de un mes no lleva veredicto, porque una
# tasa al año comparada con un mes siempre quedaria corta.

from krishna.almacen import consultas
from krishna.dominio import sintesis as reglas
from krishna.dominio.motor import ULTIMO_MES_DEL_CORTE
from krishna.servicio.cierres import como_se_ve


def anio_a_mirar(conexion, hoy):
    """El año mas nuevo del catalogo que ya empezo: en enero, antes de cargar el catalogo
    nuevo, se sigue mirando el año que termino."""
    anios = {fila["anio_normativo"] for fila in consultas.identidades_del_catalogo(conexion)}
    return max((anio for anio in anios if anio <= hoy.year), default=None)


def estado_en_el_corte(conexion, establecimiento_id, hoy, anio=None):
    """Cada indicador del año con su estado en el ultimo corte terminado, o None si el
    catalogo no tiene ningun año que mirar.

    De los que entran al indice va tambien su cifra del corte y lo que se esperaba; de
    los demas, su ultima cifra hasta ese corte. Si el corte esta cerrado, todo es como
    quedo al cerrarlo, y cierre dice cuando, quien y que cambio desde entonces.
    """
    anio = anio or anio_a_mirar(conexion, hoy)
    if anio is None:
        return None
    corte = reglas.corte_a_mirar(hoy, anio)
    visto = como_se_ve(conexion, establecimiento_id, anio, corte)
    return {
        "anio": anio,
        "corte": corte,
        "hasta_mes": ULTIMO_MES_DEL_CORTE[corte],
        "terminado": reglas.termino(hoy, anio, corte),
        "cierre": visto["cierre"],
        "indicadores": visto["indicadores"],
    }


def sintesis(conexion, establecimiento_id, hoy, anio=None):
    """El cuadro sintesis de un año, o None si el catalogo no tiene ningun año que mirar."""
    estado = estado_en_el_corte(conexion, establecimiento_id, hoy, anio)
    if estado is None:
        return None
    indicadores = estado["indicadores"]
    por_codigo = {i["codigo"]: i for i in indicadores}

    proximo = reglas.proximo_corte(hoy) if estado["anio"] == hoy.year else None
    return {
        "anio": estado["anio"],
        "corte": estado["corte"],
        "hasta_mes": estado["hasta_mes"],
        "terminado": estado["terminado"],
        "cierre": estado["cierre"],
        "proximo_corte": None if proximo is None else {
            "corte": proximo.corte,
            "cierra_el": proximo.cierra_el,
            "faltan_dias": proximo.faltan_dias,
        },
        "ultimo_calculo": consultas.ultimo_calculo(conexion, establecimiento_id),
        "familias": [
            {
                "familia": familia,
                "estados": reglas.cuantos_por_estado(i["estado"] for i in indicadores if i["familia"] == familia),
            }
            for familia in sorted({i["familia"] for i in indicadores})
        ],
        "indicadores": [
            {"codigo": i["codigo"], "enunciado": i["enunciado"], "familia": i["familia"], "estado": i["estado"]}
            for i in indicadores
        ],
        "brechas": [
            {
                "codigo": brecha.codigo,
                "enunciado": por_codigo[brecha.codigo]["enunciado"],
                "cumplido": brecha.cumplido,
                "puntos_que_faltan": brecha.puntos_que_faltan,
                "peso_del_corte": por_codigo[brecha.codigo]["peso_del_corte"],
                "valor": por_codigo[brecha.codigo]["valor"],
                "esperado": por_codigo[brecha.codigo]["esperado"],
                "sentido": por_codigo[brecha.codigo]["sentido"],
                "meta": por_codigo[brecha.codigo]["meta"],
            }
            for brecha in reglas.brechas_mayores(indicadores)
        ],
    }
