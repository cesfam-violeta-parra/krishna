# Anotar compromisos de gestion y observaciones, y su seguimiento (RF12).
#
# Las reglas de lo que se puede anotar estan en dominio/compromisos.py; aqui se revisa que
# el establecimiento y el indicador existan, se guarda y se deja en la bitacora. Quien
# puede anotar lo decide la ruta con el permiso: Gestión Estratégica y el administrador,
# que miran el establecimiento entero. La ruta revisa ademas el alcance por unidad, igual
# que en las plantillas, por si alguna vez anota un rol que ve solo su unidad.

from krishna.almacen import auditoria
from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import compromisos as almacen
from krishna.comun.errores import ErrorDeDominio
from krishna.dominio.auditoria import COMPROMISO_ANOTADO, COMPROMISO_SEGUIDO
from krishna.dominio.compromisos import (
    CompromisoPedido,
    esta_vencido,
    problemas_del_compromiso,
    problemas_del_seguimiento,
)
from krishna.dominio.motor import ULTIMO_MES_DEL_CORTE


class CompromisoRechazado(ErrorDeDominio):
    """Lo que se quiere anotar no se puede guardar como viene."""


class NoExiste(CompromisoRechazado):
    """El establecimiento, el indicador o el compromiso no estan en la base."""


def anotar_compromiso(conexion, establecimiento_id, codigo, anio, corte, pedido: CompromisoPedido, hoy, *, quien):
    """Guarda un compromiso o una observacion sobre un indicador en un corte. Devuelve su id."""
    if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
        raise NoExiste("No existe ese establecimiento.")
    if almacen_catalogo.indicador_vigente(conexion, codigo, anio) is None:
        raise NoExiste(f"El catálogo de {anio} no tiene un indicador {codigo}.")
    if corte not in ULTIMO_MES_DEL_CORTE:
        raise CompromisoRechazado("Los cortes son cuatro: del 1 al 4.")
    problemas = problemas_del_compromiso(pedido, hoy)
    if problemas:
        raise CompromisoRechazado(" ".join(problemas))

    responsable = (pedido.responsable or "").strip() or None
    compromiso_id = almacen.anotar(
        conexion, establecimiento_id, codigo, anio, corte, pedido.tipo, pedido.descripcion.strip(),
        responsable, pedido.plazo, quien,
    )
    auditoria.anotar(
        conexion, quien, COMPROMISO_ANOTADO, f"compromiso:{compromiso_id}",
        {
            "establecimiento_id": establecimiento_id,
            "codigo": codigo,
            "anio": anio,
            "corte": corte,
            "tipo": pedido.tipo,
            "responsable": responsable,
            "plazo": pedido.plazo.isoformat() if pedido.plazo else None,
        },
    )
    return compromiso_id


def seguir_compromiso(conexion, compromiso_id, estado, nota, *, quien):
    """Anota lo que paso con un compromiso: se cumplio, no se cumplio o vuelve a pendiente."""
    compromiso = almacen.uno(conexion, compromiso_id)
    if compromiso is None:
        raise NoExiste("No existe ese compromiso.")
    nota = (nota or "").strip() or None
    problemas = problemas_del_seguimiento(compromiso["tipo"], compromiso["estado"], estado, nota)
    if problemas:
        raise CompromisoRechazado(" ".join(problemas))

    seguimiento_id = almacen.anotar_seguimiento(conexion, compromiso_id, estado, nota, quien)
    auditoria.anotar(
        conexion, quien, COMPROMISO_SEGUIDO, f"compromiso:{compromiso_id}",
        {
            "codigo": compromiso["codigo"],
            "anio": compromiso["anio"],
            "corte": compromiso["corte"],
            "estado": estado,
            "antes": compromiso["estado"],
        },
    )
    return seguimiento_id


def compromisos_del_establecimiento(conexion, establecimiento_id, hoy, codigo=None):
    """Los compromisos y observaciones de un establecimiento, con su seguimiento y si
    estan vencidos. Con codigo, los de ese indicador."""
    filas = almacen.del_establecimiento(conexion, establecimiento_id, codigo)
    seguimiento = almacen.seguimientos(conexion, [fila["id"] for fila in filas])
    return [
        {
            **fila,
            "vencido": esta_vencido(fila["estado"], fila["plazo"], hoy),
            "seguimiento": seguimiento.get(fila["id"], []),
        }
        for fila in filas
    ]
