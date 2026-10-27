# La bitacora de auditoria como la mira el administrador (HU-30): los registros con su
# frase, quienes aparecen en ella, y si la cadena de huellas sigue entera.

from krishna.almacen import auditoria as almacen
from krishna.dominio.auditoria import NOMBRE_DE_LA_ACCION, resumir

# Cuantos registros se muestran por pagina.
POR_PAGINA = 100


def bitacora(conexion, accion=None, usuario=None, desde=None, hasta=None, antes_de=None):
    """Una pagina de la bitacora, de lo mas nuevo a lo mas viejo."""
    # Se pide uno de mas para saber si hay otra pagina sin contar toda la tabla.
    filas = almacen.registros(conexion, accion, usuario, desde, hasta, antes_de, POR_PAGINA + 1)
    return {
        "registros": [
            {
                **dict(fila),
                "nombre_de_la_accion": NOMBRE_DE_LA_ACCION.get(fila["accion"], fila["accion"]),
                "resumen": resumir(fila["accion"], fila["objeto"], fila["detalle"]),
            }
            for fila in filas[:POR_PAGINA]
        ],
        "hay_mas": len(filas) > POR_PAGINA,
        "usuarios": almacen.usuarios_de_la_bitacora(conexion),
        "acciones": [{"accion": accion, "nombre": nombre} for accion, nombre in NOMBRE_DE_LA_ACCION.items()],
    }


def integridad(conexion):
    """Si la bitacora sigue como se escribio: cuantos registros y el primero alterado."""
    return almacen.revisar_la_cadena(conexion)
