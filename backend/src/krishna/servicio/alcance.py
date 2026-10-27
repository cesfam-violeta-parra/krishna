# El alcance por unidad (RN7, HU-02): de lo que una persona ya puede ver por su rol, que
# indicadores le tocan.
#
# El rol decide que se puede hacer; la unidad, sobre que indicadores. Un referente de
# programa ve los de su unidad: la lista, las cifras, las casillas de origen, las metas y
# las plantillas de otra unidad no le llegan. Los demas roles miran al establecimiento
# entero. La regla esta en dominio/acceso.py; aqui se aplica a lo que responde cada ruta.

from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import consultas
from krishna.dominio.acceso import ve_el_indicador, ve_solo_su_unidad

# Lo que se responde cuando alguien pide un indicador de otra unidad.
DE_OTRA_UNIDAD = "Ese indicador es de otra unidad: no está en tu alcance."


def ve_todo(usuario):
    return not ve_solo_su_unidad(usuario.rol)


def puede_ver(usuario, unidad_del_indicador):
    return ve_el_indicador(usuario.rol, usuario.unidad, unidad_del_indicador)


def los_suyos(usuario, filas, unidad=lambda fila: fila["unidad"]):
    """De una lista, solo lo que esa persona puede ver."""
    if ve_todo(usuario):
        return list(filas)
    return [fila for fila in filas if puede_ver(usuario, unidad(fila))]


def unidad_de_cada_indicador(conexion, anio_normativo):
    """De cada indicador de un año, la unidad que dice el catalogo."""
    return {
        receta.codigo: receta.unidad_responsable
        for _, receta in almacen_catalogo.indicadores_vigentes(conexion, anio_normativo)
    }


def puede_ver_la_medicion(conexion, usuario, medicion_id):
    """None si la medicion no existe; si existe, si esa persona puede verla."""
    if ve_todo(usuario):
        return True if consultas.unidad_de_la_medicion(conexion, medicion_id) is not None else None
    encontrada = consultas.unidad_de_la_medicion(conexion, medicion_id)
    if encontrada is None:
        return None
    return puede_ver(usuario, encontrada["unidad"])
