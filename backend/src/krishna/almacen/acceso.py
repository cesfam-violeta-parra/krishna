# El SQL de los usuarios y las sesiones. Que rol puede que, y cuando un usuario queda
# bloqueado, lo decide dominio/acceso.py; aqui solo se guarda y se lee.

from sqlalchemy import text

_COLUMNAS_DEL_USUARIO = (
    "SELECT id, usuario, nombre, rol, unidad, clave, activo, intentos_fallidos, bloqueado_hasta, creado_en"
    "  FROM nucleo.usuario"
)


def usuario(conexion, nombre_de_usuario):
    """La fila de un usuario por su nombre de usuario, o None."""
    return conexion.execute(
        text(_COLUMNAS_DEL_USUARIO + " WHERE usuario = :usuario"),
        {"usuario": nombre_de_usuario},
    ).mappings().one_or_none()


def usuarios(conexion):
    """Todos los usuarios, activos primero y despues por nombre de usuario."""
    return conexion.execute(
        text(_COLUMNAS_DEL_USUARIO + " ORDER BY NOT activo, usuario")
    ).mappings().all()


def crear(conexion, nombre_de_usuario, nombre, rol, clave):
    """Guarda un usuario nuevo y devuelve su id. clave es la ya procesada, nunca la escrita."""
    return conexion.execute(
        text(
            "INSERT INTO nucleo.usuario (usuario, nombre, rol, clave)"
            " VALUES (:usuario, :nombre, :rol, :clave) RETURNING id"
        ),
        {"usuario": nombre_de_usuario, "nombre": nombre, "rol": rol, "clave": clave},
    ).scalar()


def cambiar_unidad(conexion, usuario_id, unidad):
    """Deja al usuario en esa unidad, o sin unidad con None."""
    conexion.execute(
        text("UPDATE nucleo.usuario SET unidad = :unidad WHERE id = :id"),
        {"unidad": unidad, "id": usuario_id},
    )


def cambiar_clave(conexion, usuario_id, clave):
    """Cambia la clave procesada y desbloquea: quien la cambia vuelve a partir de cero."""
    conexion.execute(
        text(
            "UPDATE nucleo.usuario SET clave = :clave, intentos_fallidos = 0, bloqueado_hasta = NULL"
            " WHERE id = :id"
        ),
        {"id": usuario_id, "clave": clave},
    )


def anotar_intentos(conexion, usuario_id, intentos):
    conexion.execute(
        text(
            "UPDATE nucleo.usuario SET intentos_fallidos = :fallidos, bloqueado_hasta = :hasta"
            " WHERE id = :id"
        ),
        {"id": usuario_id, "fallidos": intentos.fallidos, "hasta": intentos.bloqueado_hasta},
    )


def desactivar(conexion, usuario_id, ahora):
    """Desactiva al usuario y cierra sus sesiones abiertas: no puede seguir adentro."""
    conexion.execute(text("UPDATE nucleo.usuario SET activo = false WHERE id = :id"), {"id": usuario_id})
    cerrar_sesiones_de(conexion, usuario_id, ahora)


def cerrar_sesiones_de(conexion, usuario_id, ahora):
    """Cierra todas las sesiones abiertas de un usuario."""
    conexion.execute(
        text("UPDATE nucleo.sesion SET cerrada_en = :ahora WHERE usuario_id = :id AND cerrada_en IS NULL"),
        {"id": usuario_id, "ahora": ahora},
    )


def abrir_sesion(conexion, usuario_id, huella, ahora, expira_en):
    """Anota una sesion nueva. Se guarda la huella del token, nunca el token."""
    conexion.execute(
        text(
            "INSERT INTO nucleo.sesion (usuario_id, huella, creada_en, expira_en)"
            " VALUES (:usuario, :huella, :ahora, :expira)"
        ),
        {"usuario": usuario_id, "huella": huella, "ahora": ahora, "expira": expira_en},
    )


def usuario_de_la_sesion(conexion, huella, ahora):
    """El usuario de una sesion abierta, vigente y de alguien activo; si no, None."""
    return conexion.execute(
        text(
            "SELECT u.id, u.usuario, u.nombre, u.rol, u.unidad"
            "  FROM nucleo.sesion s JOIN nucleo.usuario u ON u.id = s.usuario_id"
            " WHERE s.huella = :huella AND s.cerrada_en IS NULL"
            "   AND s.expira_en > :ahora AND u.activo"
        ),
        {"huella": huella, "ahora": ahora},
    ).mappings().one_or_none()


def borrar_sesiones_terminadas(conexion, antes_de):
    """Borra las sesiones que terminaron —vencidas o cerradas— antes de esa fecha."""
    return conexion.execute(
        text(
            "DELETE FROM nucleo.sesion"
            " WHERE expira_en < :antes OR (cerrada_en IS NOT NULL AND cerrada_en < :antes)"
        ),
        {"antes": antes_de},
    ).rowcount


def cerrar_sesion(conexion, huella, ahora):
    conexion.execute(
        text("UPDATE nucleo.sesion SET cerrada_en = :ahora WHERE huella = :huella AND cerrada_en IS NULL"),
        {"huella": huella, "ahora": ahora},
    )
