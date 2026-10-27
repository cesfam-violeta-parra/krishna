# El estado de cada indicador en su ultimo corte, y el cuadro sintesis que lo resume.
#
# Las reglas estan en dominio/sintesis.py. El estado de los que entran al indice sale
# del indice mismo, con el mismo calculo que muestra su pantalla: si se calculara por
# separado, tarde o temprano dos pantallas dirian cosas distintas del mismo indicador.
# El de los que no entran —IAAPS-10, el GES— sale de su ultima cifra hasta ese corte.
#
# Es el unico veredicto del sistema. La lista de una familia, la ficha de un indicador y
# el cuadro sintesis lo piden aqui; la cifra de un mes no lleva veredicto, porque una
# tasa al año comparada con un mes siempre quedaria corta.

from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import consultas
from krishna.dominio import sintesis as reglas
from krishna.dominio.motor import ULTIMO_MES_DEL_CORTE
from krishna.servicio.catalogo import con_su_estado
from krishna.servicio.indice import corte_del_indice


def anio_a_mirar(conexion, hoy):
    """El año mas nuevo del catalogo que ya empezo: en enero, antes de cargar el catalogo
    nuevo, se sigue mirando el año que termino."""
    anios = {fila["anio_normativo"] for fila in consultas.identidades_del_catalogo(conexion)}
    return max((anio for anio in anios if anio <= hoy.year), default=None)


def estado_en_el_corte(conexion, establecimiento_id, hoy, anio=None):
    """Cada indicador del año con su estado en el ultimo corte cerrado, o None si el
    catalogo no tiene ningun año que mirar.

    De los que entran al indice va tambien su cifra del corte y lo que se esperaba; de
    los demas, su ultima cifra hasta ese corte.
    """
    anio = anio or anio_a_mirar(conexion, hoy)
    if anio is None:
        return None
    corte = reglas.corte_a_mirar(hoy, anio)
    hasta = ULTIMO_MES_DEL_CORTE[corte]

    del_indice = {
        fila["codigo"]: fila
        for fila in corte_del_indice(conexion, establecimiento_id, anio, corte)["indicadores"]
    }
    fuera_del_indice = {
        fila["codigo"]: con_su_estado(fila)
        for fila in consultas.ultima_cifra_del_anio(conexion, establecimiento_id, anio, hasta)
    }

    indicadores = []
    for _, receta in almacen_catalogo.indicadores_vigentes(conexion, anio):
        indicador = {
            "codigo": receta.codigo,
            "enunciado": receta.enunciado,
            "familia": receta.familia,
            "no_calculable_porque": receta.no_calculable_porque,
            "de_plantilla": receta.plantilla is not None,
            # Con factor 100 la cifra es un porcentaje, y la pantalla le pone «%».
            "factor": receta.factor,
        }
        if receta.codigo in del_indice:
            fila = del_indice[receta.codigo]
            indicador.update(
                estado=reglas.estado_desde_el_indice(fila["estado"], fila["cumplido"]),
                en_el_indice=True,
                valor=fila["valor"],
                esperado=fila["esperado"],
                cumplido=fila["cumplido"],
                sentido=fila["sentido"],
                meta=fila["meta"],
                meses=fila["meses"],
                meses_del_corte=fila["meses_del_corte"],
                a_la_fecha=fila["a_la_fecha"],
                peso_del_corte=fila["peso_del_corte"],
                por_que_no_se_evalua=fila["por_que_no_se_evalua"],
            )
        else:
            cifra = fuera_del_indice.get(receta.codigo)
            indicador.update(
                estado=reglas.estado_desde_la_medicion(cifra["estado"] if cifra else None),
                en_el_indice=False,
                valor=cifra["valor"] if cifra else None,
                esperado=None,
                cumplido=None,
                sentido=receta.sentido,
                meta=cifra["meta"] if cifra else None,
                meses=None,
                meses_del_corte=hasta,
                a_la_fecha=None,
                peso_del_corte=None,
                por_que_no_se_evalua=None,
            )
        indicadores.append(indicador)

    return {
        "anio": anio,
        "corte": corte,
        "hasta_mes": hasta,
        "cerrado": reglas.esta_cerrado(hoy, anio, corte),
        "indicadores": indicadores,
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
        "cerrado": estado["cerrado"],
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
