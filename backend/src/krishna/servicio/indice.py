# El indice IAAPS de un establecimiento en un año, corte por corte.
#
# Las reglas estan en dominio/indice.py —que indicador entra a la nota de un corte y por
# que no entra el que no, cuanto aporta cada uno y si el corte lleva rebaja—, y la cifra
# del corte la arma dominio/motor.py. Aqui se junta lo que esas reglas necesitan de cada
# indicador —su receta, su meta y su cifra del corte— y se entrega la nota de cada corte
# con el detalle de lo que aporto cada indicador, o de por que no aporto.
#
# IAAPS-10, el cumplimiento de las garantias GES, no tiene peso en el catalogo: la
# orientacion tecnica lo evalua aparte, con su propia rebaja, y aqui no entra.

from dataclasses import dataclass
from decimal import Decimal

from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import consultas
from krishna.dominio.catalogo import META_NUMERO
from krishna.dominio.indice import EnElCorte, nota_del_corte, por_que_no_se_evalua
from krishna.dominio.motor import ULTIMO_MES_DEL_CORTE, Definicion, foto_del_mes, mes_de_la_foto
from krishna.servicio.catalogo import cifra_de_lo_sumado

# El estado de los que no entran a la nota de un corte.
NO_SE_EVALUA = "no_se_evalua"


@dataclass(frozen=True)
class _Fotos:
    """Lo que cuenta personas a una fecha, que en un corte no se suma.

    meses: de cada indicador cuyo numerador es una foto, los meses en que tiene cifra.
    abajo: los que dividen por una foto. llevadas: los que llevan una foto mes a mes, con
    los meses de su foto.
    """

    meses: dict
    abajo: set
    llevadas: dict


def _recetas_y_metas(conexion, establecimiento_id, anio):
    recetas = [
        receta
        for _, receta in almacen_catalogo.indicadores_vigentes(conexion, anio)
        if receta.peso_en_el_indice is not None
    ]
    metas = {
        fila["codigo"]: fila
        for fila in consultas.metas_del_establecimiento(conexion, establecimiento_id)
        if fila["anio_normativo"] == anio and fila["meta_clase"] is not None
    }
    fotos = _Fotos(
        almacen_catalogo.meses_de_las_fotos(conexion, anio),
        almacen_catalogo.denominadores_a_una_fecha(conexion, anio),
        almacen_catalogo.fotos_que_se_llevan(conexion, anio),
    )
    return recetas, metas, fotos


def indice_del_anio(conexion, establecimiento_id, anio):
    """La nota de cada corte del año, con lo que aporto cada indicador.

    Lo usan las pruebas. La ruta del indice usa cierres.indice_como_se_ve, que arma cada
    corte con corte_del_indice y, si alguien lo cerro, lo muestra como quedo al cerrarlo.
    """
    recetas, metas, fotos = _recetas_y_metas(conexion, establecimiento_id, anio)
    return {
        "anio": anio,
        "cortes": [
            _corte(conexion, establecimiento_id, anio, corte, recetas, metas, fotos) for corte in (1, 2, 3, 4)
        ],
    }


def corte_del_indice(conexion, establecimiento_id, anio, corte):
    """Un solo corte del indice, igual que en indice_del_anio. El cuadro sintesis mira uno."""
    recetas, metas, fotos = _recetas_y_metas(conexion, establecimiento_id, anio)
    return _corte(conexion, establecimiento_id, anio, corte, recetas, metas, fotos)


def _sumas(conexion, establecimiento_id, anio, desde, hasta):
    filas = consultas.acumulado_del_corte(conexion, anio, establecimiento_id, anio, hasta, desde_mes=desde)
    return {fila["codigo"]: fila for fila in filas}


def _corte(conexion, establecimiento_id, anio, corte, recetas, metas, fotos):
    hasta = ULTIMO_MES_DEL_CORTE[corte]
    # Lo del REM se acumula desde enero; una plantilla se anota en el ultimo mes del
    # corte y su cifra ya es la del corte; una foto de la serie P no se suma, y el corte
    # mira la del mes que le toca.
    del_rem = _sumas(conexion, establecimiento_id, anio, 1, hasta)
    de_plantilla = _sumas(conexion, establecimiento_id, anio, hasta, hasta)
    de_la_foto = {}

    en_el_corte, filas = [], {}
    for receta in recetas:
        meta = metas.get(receta.codigo)
        a_la_fecha = desde_la_foto = None
        if receta.codigo in fotos.meses:
            a_la_fecha = mes_de_la_foto(fotos.meses[receta.codigo], corte)
            if a_la_fecha is not None and receta.codigo in fotos.llevadas:
                desde_la_foto = foto_del_mes(fotos.llevadas[receta.codigo], anio, a_la_fecha)
            if a_la_fecha is not None and a_la_fecha not in de_la_foto:
                de_la_foto[a_la_fecha] = _sumas(conexion, establecimiento_id, anio, a_la_fecha, a_la_fecha)
            sumado = de_la_foto.get(a_la_fecha, {}).get(receta.codigo)
        else:
            sumado = (de_plantilla if receta.plantilla else del_rem).get(receta.codigo)
        cifra = None
        if sumado is not None:
            cifra = cifra_de_lo_sumado(
                sumado,
                corte,
                Definicion(receta.codigo, receta.version, receta.factor, ""),
                receta.denominador_fuente,
                receta.codigo in fotos.abajo,
            )
        por_que_no = por_que_no_se_evalua(receta, meta["meta_clase"] if meta is not None else None, corte)

        en_el_corte.append(EnElCorte(
            codigo=receta.codigo,
            peso=receta.peso_en_el_indice,
            cumplimiento=receta.cumplimiento,
            sentido=receta.sentido,
            meta=Decimal(meta["meta_valor"]) if meta and meta["meta_clase"] == META_NUMERO else None,
            se_evalua=por_que_no is None,
            valor=cifra.valor if cifra else None,
            numerador=cifra.numerador if cifra else None,
            denominador=cifra.denominador if cifra else None,
            # Una plantilla anotada es el corte entero, y una foto tambien; lo del REM, si
            # estan todos sus meses.
            completo=cifra is not None and (
                receta.plantilla is not None or a_la_fecha is not None or cifra.completo
            ),
        ))
        filas[receta.codigo] = {
            "codigo": receta.codigo,
            "enunciado": receta.enunciado,
            "cumplimiento": receta.cumplimiento,
            "sentido": receta.sentido,
            "peso": receta.peso_en_el_indice,
            "de_plantilla": receta.plantilla is not None,
            "meta": None if meta is None else {
                "clase": meta["meta_clase"], "valor": meta["meta_valor"],
                "fuente": meta["meta_fuente"], "id": meta["meta_id"],
            },
            "valor": cifra.valor if cifra else None,
            "numerador": cifra.numerador if cifra else None,
            "denominador": cifra.denominador if cifra else None,
            "meses": None if cifra is None or receta.plantilla or a_la_fecha else cifra.meses,
            "meses_del_corte": hasta,
            # De una foto, el mes de su libro: la cifra del corte de julio es la de junio.
            "a_la_fecha": a_la_fecha,
            # De una foto que se lleva mes a mes, la foto de la que parte: la poblacion en
            # control de septiembre sale de la de junio.
            "desde_la_foto": None if desde_la_foto is None else {"anio": desde_la_foto[0], "mes": desde_la_foto[1]},
            "ultima_medicion": sumado["ultima_medicion"] if sumado else None,
            "no_calculable_porque": receta.no_calculable_porque,
            "estado": NO_SE_EVALUA,
            "por_que_no_se_evalua": por_que_no,
            "peso_del_corte": None,
            "esperado": None,
            "cumplido": None,
            "puntos": None,
        }

    nota = nota_del_corte(corte, en_el_corte)
    for aporte in nota.aportes:
        filas[aporte.codigo].update(
            estado=aporte.estado,
            peso_del_corte=aporte.peso_del_corte,
            esperado=aporte.esperado,
            cumplido=aporte.cumplimiento,
            puntos=aporte.puntos,
        )

    tramo = nota.tramo
    return {
        "corte": corte,
        "hasta_mes": hasta,
        "minima": nota.minima,
        "maxima": nota.maxima,
        "tramo": None if tramo is None else tramo[0],
        "rebaja": None if tramo is None else tramo[1],
        "con_rebaja": nota.con_rebaja,
        "indicadores": [filas[r.codigo] for r in recetas],
    }
