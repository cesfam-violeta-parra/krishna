# Comparar IAAPS completa entre dos años, corte por corte (RF16): para que el comite vea
# si lo que decidio tuvo efecto.
#
# Cada año se mira como se ve en su indice: un corte cerrado, como quedo al cerrarlo; uno
# abierto, como esta hoy. Cada cifra se calculo con la receta de su año, que RF16 pide
# conservar, y por eso se dice cuando no es la misma: si el indicador cambio de numero, si
# no existia o no se calculaba, o si cambio lo que suma. Al lado van los compromisos que
# tuvo entre un año y el otro, que son las decisiones cuyo efecto se quiere ver.

from collections import Counter

from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import compromisos as almacen_compromisos
from krishna.comun.errores import ErrorDeDominio
from krishna.dominio.catalogo import como_era
from krishna.dominio.compromisos import COMPROMISO
from krishna.servicio.catalogo import identidades
from krishna.servicio.cierres import indice_como_se_ve


class ComparacionRechazada(ErrorDeDominio):
    """Los dos años no se pueden comparar."""


def _compromisos_por_indicador(conexion, establecimiento_id, desde, hasta, identidad):
    """Cuantos compromisos tuvo cada indicador entre dos años, por estado."""
    cuantos = {}
    for compromiso in almacen_compromisos.del_establecimiento(conexion, establecimiento_id):
        if compromiso["tipo"] != COMPROMISO or not desde <= compromiso["anio"] <= hasta:
            continue
        quien = identidad.get((compromiso["anio"], compromiso["codigo"]))
        cuantos.setdefault(quien, Counter())[compromiso["estado"]] += 1
    return cuantos


def comparar(conexion, establecimiento_id, anio, con, hoy):
    """El indice de un año al lado del de otro, corte por corte e indicador por indicador."""
    if anio == con:
        raise ComparacionRechazada("Para comparar hacen falta dos años distintos.")
    recetas = {}
    for de_que_anio in (anio, con):
        recetas[de_que_anio] = {r.codigo: r for _, r in almacen_catalogo.indicadores_vigentes(conexion, de_que_anio)}
        if not recetas[de_que_anio]:
            raise ComparacionRechazada(f"El catálogo no tiene indicadores de {de_que_anio}.")

    identidad = identidades(conexion)
    codigo_entonces = {identidad.get((con, codigo)): codigo for codigo in recetas[con]}
    compromisos = _compromisos_por_indicador(
        conexion, establecimiento_id, min(anio, con), max(anio, con), identidad
    )
    este = indice_como_se_ve(conexion, establecimiento_id, anio, hoy)
    otro = indice_como_se_ve(conexion, establecimiento_id, con, hoy)

    cortes = []
    for del_anio, de_entonces in zip(este["cortes"], otro["cortes"], strict=True):
        filas_de_entonces = {fila["codigo"]: fila for fila in de_entonces["indicadores"]}
        indicadores = []
        for fila in del_anio["indicadores"]:
            quien = identidad.get((anio, fila["codigo"]))
            entonces = codigo_entonces.get(quien)
            fila_de_entonces = filas_de_entonces.get(entonces)
            por_estado = compromisos.get(quien, Counter())
            indicadores.append({
                "codigo": fila["codigo"],
                "codigo_entonces": entonces,
                "valor": fila["valor"],
                "valor_entonces": fila_de_entonces["valor"] if fila_de_entonces else None,
                "estado": fila["estado"],
                "estado_entonces": fila_de_entonces["estado"] if fila_de_entonces else None,
                # Un corte cerrado puede nombrar un indicador que despues salio del catalogo.
                "como_era": (
                    como_era(recetas[anio][fila["codigo"]], recetas[con].get(entonces))
                    if fila["codigo"] in recetas[anio]
                    else None
                ),
                "compromisos": {
                    "total": sum(por_estado.values()),
                    "cumplidos": por_estado["cumplido"],
                    "no_cumplidos": por_estado["no_cumplido"],
                    "pendientes": por_estado["pendiente"],
                },
            })
        cortes.append({
            "corte": del_anio["corte"],
            "minima": del_anio["minima"],
            "maxima": del_anio["maxima"],
            "minima_entonces": de_entonces["minima"],
            "maxima_entonces": de_entonces["maxima"],
            "cerrado": del_anio["cierre"] is not None,
            "cerrado_entonces": de_entonces["cierre"] is not None,
            "indicadores": indicadores,
        })
    return {"anio": anio, "con": con, "cortes": cortes}
