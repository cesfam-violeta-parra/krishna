# La proyeccion de cada indicador del año que corre, con lo que hay cargado hoy.
#
# Las reglas estan en dominio/proyeccion.py. Aqui se junta lo que necesitan: lo que cada
# indicador lleva desde enero hasta su ultimo mes con libro, de que clase es —si se
# acumula hacia la meta, si es una proporcion o una foto de la serie P— y su meta del año.
#
# No es un veredicto: el unico es el del ultimo corte terminado (servicio/sintesis.py). Es
# una estimacion de hacia donde va el año, y se pide aparte para que nunca se confunda con
# una cifra medida.

from decimal import Decimal

from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import consultas
from krishna.dominio.catalogo import (
    DENOMINADOR_DEL_REM,
    META_NUMERO,
    POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
    POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR,
)
from krishna.dominio.motor import Definicion
from krishna.dominio.proyeccion import ACUMULA, FOTO, PROPORCION, proyectar
from krishna.servicio.catalogo import cifra_del_corte
from krishna.servicio.sintesis import anio_a_mirar

# La cifra acumulada se arma como la del corte de diciembre, el que va de enero al año
# entero: aqui se mira todo lo que hay cargado.
CORTE_DE_DICIEMBRE = 4


def _clase(receta, fotos, fotos_abajo):
    """Como se proyecta un indicador, o None si no se proyecta.

    Una plantilla se anota por corte y un indicador sin receta no tiene cifra: ninguno
    de los dos tiene un ritmo que seguir. Lo que se divide por una foto de la serie P
    —las evaluaciones del año contra los niños en control— crece con el año igual que lo
    que se divide por la poblacion.
    """
    if receta.plantilla is not None or not receta.partes_del_numerador:
        return None
    if receta.codigo in fotos:
        return FOTO
    if receta.denominador_fuente in (POBLACION_INSCRITA_DEL_ANIO_ANTERIOR, POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR):
        return ACUMULA
    if receta.denominador_fuente == DENOMINADOR_DEL_REM:
        return ACUMULA if receta.codigo in fotos_abajo else PROPORCION
    return None


def _cifra(conexion, establecimiento_id, anio, receta, desde, hasta, fotos_abajo):
    """Lo que un indicador lleva entre dos meses del año, y en cuantos meses."""
    sumado = consultas.acumulado_del_corte(
        conexion, anio, establecimiento_id, anio, hasta, desde_mes=desde, codigo=receta.codigo
    )
    if not sumado:
        return None, 0
    cifra = cifra_del_corte(
        sumado[0], CORTE_DE_DICIEMBRE, Definicion(receta.codigo, receta.version, receta.factor, ""),
        receta.denominador_fuente, receta.codigo in fotos_abajo,
    )
    return cifra.valor, sumado[0]["meses"]


def proyeccion_del_anio(conexion, establecimiento_id, hoy):
    """La proyeccion de cada indicador del año que corre, o None si el catalogo no tiene
    ningun año que mirar.

    De un año que ya termino no se proyecta nada: su cierre ya esta medido.
    """
    anio = anio_a_mirar(conexion, hoy)
    if anio is None:
        return None
    if anio < hoy.year:
        return {"anio": anio, "termino": True, "hasta_mes": None, "indicadores": []}

    fotos = almacen_catalogo.meses_de_las_fotos(conexion, anio)
    fotos_abajo = almacen_catalogo.denominadores_a_una_fecha(conexion, anio)
    metas = {
        fila["codigo"]: fila
        for fila in consultas.metas_del_establecimiento(conexion, establecimiento_id)
        if fila["anio_normativo"] == anio
    }
    del_anio = {
        fila["codigo"]: fila
        for fila in consultas.acumulado_del_corte(conexion, anio, establecimiento_id, anio, 12)
    }

    indicadores = []
    for _, receta in almacen_catalogo.indicadores_vigentes(conexion, anio):
        clase = _clase(receta, fotos, fotos_abajo)
        if clase is None:
            continue
        ultimo_mes = del_anio[receta.codigo]["ultimo_mes"] if receta.codigo in del_anio else None
        if ultimo_mes is None:
            valor, meses = None, 0
        elif clase == FOTO:
            # De una foto vale la mas reciente: la de junio ya no dice cuantos hay hoy.
            valor, meses = _cifra(conexion, establecimiento_id, anio, receta, ultimo_mes, ultimo_mes, fotos_abajo)
            meses = ultimo_mes
        else:
            valor, meses = _cifra(conexion, establecimiento_id, anio, receta, 1, 12, fotos_abajo)

        meta = metas.get(receta.codigo)
        con_numero = meta is not None and meta["meta_clase"] == META_NUMERO
        proyeccion = proyectar(
            clase, valor, meses, Decimal(meta["meta_valor"]) if con_numero else None, receta.sentido
        )
        indicadores.append({
            "codigo": receta.codigo,
            "clase": proyeccion.clase,
            "valor_hoy": proyeccion.valor_hoy,
            "meses": proyeccion.meses,
            "ultimo_mes": ultimo_mes,
            "al_cierre": proyeccion.al_cierre,
            "meta": proyeccion.meta,
            "brecha": proyeccion.brecha,
            "estado": proyeccion.estado,
        })

    return {
        "anio": anio,
        "termino": False,
        # Hasta que mes hay algo cargado: la proyeccion es «con lo que hay hasta octubre».
        "hasta_mes": max((i["ultimo_mes"] for i in indicadores if i["ultimo_mes"]), default=None),
        "indicadores": indicadores,
    }
