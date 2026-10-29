# Como esta cada indicador en un corte, calculado ahora con lo que rige hoy: los libros,
# las metas y la poblacion. Es lo que se ve de un corte que nadie ha cerrado, y lo que se
# guarda al cerrarlo.
#
# El estado de los que entran al indice sale del indice mismo, con el mismo calculo que
# muestra su pantalla: si se calculara por separado, tarde o temprano dos pantallas dirian
# cosas distintas del mismo indicador. El de los que no entran —IAAPS-10, el GES— sale de
# su ultima cifra hasta ese corte.

from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import consultas
from krishna.dominio import sintesis as reglas
from krishna.dominio.motor import ULTIMO_MES_DEL_CORTE
from krishna.servicio.catalogo import con_su_estado
from krishna.servicio.indice import corte_del_indice


def en_vivo(conexion, establecimiento_id, anio, corte):
    """La nota del indice en el corte, y cada indicador del año con su estado en el.

    Devuelve las dos cosas: la nota con lo que aporto cada indicador, como la arma el
    indice, y la lista de todos los indicadores con su veredicto, como la lee la sintesis.
    De cada uno va tambien su medicion mas nueva del corte, que es la que dice con que
    receta y que poblacion se armo su cifra.
    """
    hasta = ULTIMO_MES_DEL_CORTE[corte]
    nota = corte_del_indice(conexion, establecimiento_id, anio, corte)
    del_indice = {fila["codigo"]: fila for fila in nota["indicadores"]}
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
            "cumplimiento": receta.cumplimiento,
            "peso_en_el_indice": receta.peso_en_el_indice,
        }
        if receta.codigo in del_indice:
            fila = del_indice[receta.codigo]
            indicador.update(
                estado=reglas.estado_desde_el_indice(fila["estado"], fila["cumplido"]),
                en_el_indice=True,
                valor=fila["valor"],
                numerador=fila["numerador"],
                denominador=fila["denominador"],
                esperado=fila["esperado"],
                cumplido=fila["cumplido"],
                sentido=fila["sentido"],
                meta=fila["meta"],
                meses=fila["meses"],
                meses_del_corte=fila["meses_del_corte"],
                a_la_fecha=fila["a_la_fecha"],
                desde_la_foto=fila["desde_la_foto"],
                peso_del_corte=fila["peso_del_corte"],
                puntos=fila["puntos"],
                estado_en_el_indice=fila["estado"],
                por_que_no_se_evalua=fila["por_que_no_se_evalua"],
                ultima_medicion=fila["ultima_medicion"],
            )
        else:
            cifra = fuera_del_indice.get(receta.codigo)
            meta = cifra["meta"] if cifra else None
            indicador.update(
                estado=reglas.estado_desde_la_medicion(cifra["estado"] if cifra else None),
                en_el_indice=False,
                valor=cifra["valor"] if cifra else None,
                numerador=cifra["numerador"] if cifra else None,
                denominador=cifra["denominador"] if cifra else None,
                esperado=None,
                cumplido=None,
                sentido=receta.sentido,
                meta=None if meta is None else {**meta, "id": cifra["meta_id"]},
                meses=None,
                meses_del_corte=hasta,
                a_la_fecha=None,
                desde_la_foto=None,
                peso_del_corte=None,
                puntos=None,
                estado_en_el_indice=None,
                por_que_no_se_evalua=None,
                ultima_medicion=cifra["medicion"] if cifra else None,
            )
        indicadores.append(indicador)

    return nota, indicadores
