# El SQL de los usuarios, las sesiones y los enlaces para poner la contraseña. Que rol
# puede que, y cuando un usuario queda bloqueado, lo decide dominio/acceso.py; aqui solo
# se guarda y se lee.

from sqlalchemy import text

_COLUMNAS_DEL_USUARIO = (
    "SELECT id, usuario, nombre, rol, unidad, correo, correo_verificado_en, clave, activo,"
    "       intentos_fallidos, bloqueado_hasta, creado_en, secreto_dos_pasos, ultimo_paso_dos_pasos"
    "  FROM nucleo.usuario"
)


def usuario(conexion, nombre_de_usuario):
    """La fila de un usuario por su nombre de usuario, o None."""
    return conexion.execute(
        text(_COLUMNAS_DEL_USUARIO + " WHERE usuario = :usuario"),
        {"usuario": nombre_de_usuario},
    ).mappings().one_or_none()


def usuario_por_correo(conexion, correo):
    """La fila del usuario que tiene ese correo, o None."""
    return conexion.execute(
        text(_COLUMNAS_DEL_USUARIO + " WHERE correo = :correo"),
        {"correo": correo},
    ).mappings().one_or_none()


def usuario_con_candado(conexion, usuario_id):
    """La fila de un usuario por su id, o None si ya no existe, con un candado que dura
    hasta que termina la transaccion.

    Otra transaccion que pida el mismo candado espera aqui a que esta termine, y despues
    lee la fila como esta la dejo.
    """
    return conexion.execute(
        text(_COLUMNAS_DEL_USUARIO + " WHERE id = :id FOR UPDATE"),
        {"id": usuario_id},
    ).mappings().one_or_none()


def usuarios(conexion):
    """Todos los usuarios, activos primero y despues por nombre de usuario."""
    return conexion.execute(
        text(_COLUMNAS_DEL_USUARIO + " ORDER BY NOT activo, usuario")
    ).mappings().all()


def crear(conexion, nombre_de_usuario, nombre, rol, clave, correo=None):
    """Guarda un usuario nuevo y devuelve su id. clave es la ya procesada, nunca la escrita,
    o None si la persona va a poner la suya con un enlace."""
    return conexion.execute(
        text(
            "INSERT INTO nucleo.usuario (usuario, nombre, rol, clave, correo)"
            " VALUES (:usuario, :nombre, :rol, :clave, :correo) RETURNING id"
        ),
        {"usuario": nombre_de_usuario, "nombre": nombre, "rol": rol, "clave": clave, "correo": correo},
    ).scalar()


def cambiar_correo(conexion, usuario_id, correo):
    """Cambia el correo, que queda sin verificar: nadie ha comprobado que el nuevo sea suyo."""
    conexion.execute(
        text("UPDATE nucleo.usuario SET correo = :correo, correo_verificado_en = NULL WHERE id = :id"),
        {"correo": correo, "id": usuario_id},
    )


def marcar_correo_verificado(conexion, usuario_id, ahora):
    conexion.execute(
        text("UPDATE nucleo.usuario SET correo_verificado_en = :ahora WHERE id = :id"),
        {"ahora": ahora, "id": usuario_id},
    )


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
    """Desactiva al usuario y cierra sus sesiones y sus enlaces abiertos: no puede seguir
    adentro, ni volver a entrar poniendo una contraseña nueva."""
    conexion.execute(text("UPDATE nucleo.usuario SET activo = false WHERE id = :id"), {"id": usuario_id})
    cerrar_sesiones_de(conexion, usuario_id, ahora)
    cerrar_enlaces_de(conexion, usuario_id, ahora)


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
            "SELECT u.id, u.usuario, u.nombre, u.rol, u.unidad, u.correo"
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


def abrir_enlace(conexion, usuario_id, huella, tipo, ahora, vence_en, del_administrador=False):
    """Anota un enlace nuevo y devuelve su id. Se guarda la huella del token, nunca el token.

    Los que el usuario tenia abiertos se cierran: sirve solo el ultimo que se pidio.
    """
    cerrar_enlaces_de(conexion, usuario_id, ahora)
    return conexion.execute(
        text(
            "INSERT INTO nucleo.enlace_de_clave (usuario_id, huella, tipo, creado_en, vence_en, del_administrador)"
            " VALUES (:usuario, :huella, :tipo, :ahora, :vence, :del_administrador) RETURNING id"
        ),
        {
            "usuario": usuario_id, "huella": huella, "tipo": tipo, "ahora": ahora, "vence": vence_en,
            "del_administrador": del_administrador,
        },
    ).scalar()


def proponer_secreto(conexion, enlace_id, secreto):
    """Anota el secreto que muestra el codigo QR mientras se usa el enlace, ya cifrado. Un
    codigo confirmado antes era de otro secreto, asi que deja de valer."""
    conexion.execute(
        text(
            "UPDATE nucleo.enlace_de_clave"
            " SET secreto_propuesto = :secreto, codigo_confirmado_en = NULL, paso_confirmado = NULL"
            " WHERE id = :id"
        ),
        {"secreto": secreto, "id": enlace_id},
    )


def anotar_codigo_fallido(conexion, enlace_id):
    """Suma un codigo equivocado escrito con el enlace, y devuelve cuantos van."""
    return conexion.execute(
        text(
            "UPDATE nucleo.enlace_de_clave SET codigos_fallidos = codigos_fallidos + 1"
            " WHERE id = :id RETURNING codigos_fallidos"
        ),
        {"id": enlace_id},
    ).scalar()


def confirmar_codigo(conexion, enlace_id, ahora, paso):
    """Anota que con el enlace se escribio un codigo que coincidio, y de que tramo era."""
    conexion.execute(
        text("UPDATE nucleo.enlace_de_clave SET codigo_confirmado_en = :ahora, paso_confirmado = :paso WHERE id = :id"),
        {"ahora": ahora, "paso": paso, "id": enlace_id},
    )


def poner_dos_pasos(conexion, usuario_id, secreto, paso):
    """Deja configurada la app de autenticacion, con su secreto ya cifrado y el paso del
    codigo que lo confirmo."""
    conexion.execute(
        text("UPDATE nucleo.usuario SET secreto_dos_pasos = :secreto, ultimo_paso_dos_pasos = :paso WHERE id = :id"),
        {"secreto": secreto, "paso": paso, "id": usuario_id},
    )


def anotar_paso_usado(conexion, usuario_id, paso):
    """Anota el paso del ultimo codigo que se uso: ese y los anteriores ya no sirven. Dice si
    lo anoto.

    Revisar y anotar es una sola consulta, y la marca nunca retrocede: si otro pedido ya
    anoto ese paso o uno mas nuevo, no cambia nada y devuelve False, porque el codigo ya se
    uso. Si el otro pedido todavia no termina, la consulta espera a que termine y mira lo
    que dejo.
    """
    return conexion.execute(
        text(
            "UPDATE nucleo.usuario SET ultimo_paso_dos_pasos = :paso"
            " WHERE id = :id AND (ultimo_paso_dos_pasos IS NULL OR ultimo_paso_dos_pasos < :paso)"
            " RETURNING id"
        ),
        {"paso": paso, "id": usuario_id},
    ).first() is not None


def cerrar_enlaces_de(conexion, usuario_id, ahora):
    """Cierra todos los enlaces abiertos de un usuario."""
    conexion.execute(
        text("UPDATE nucleo.enlace_de_clave SET cerrado_en = :ahora WHERE usuario_id = :id AND cerrado_en IS NULL"),
        {"id": usuario_id, "ahora": ahora},
    )


def anotar_envio(conexion, enlace_id, correo):
    """Anota a que correo se mando un enlace."""
    conexion.execute(
        text("UPDATE nucleo.enlace_de_clave SET enviado_a = :correo WHERE id = :id"),
        {"id": enlace_id, "correo": correo},
    )


def ultimo_enlace(conexion, usuario_id):
    """Cuando se pidio el enlace mas nuevo de un usuario, o None si nunca se pidio uno."""
    return conexion.execute(
        text("SELECT max(creado_en) FROM nucleo.enlace_de_clave WHERE usuario_id = :id"),
        {"id": usuario_id},
    ).scalar()


def enlaces_pedidos_despues_de(conexion, usuario_id, desde):
    """Cuantos enlaces pidio el usuario para si despues de esa hora, abiertos o cerrados.
    Los que mando el administrador no cuentan. La hora la pone quien llama, y no la base:
    las pruebas la fijan."""
    return conexion.execute(
        text(
            "SELECT count(*) FROM nucleo.enlace_de_clave"
            " WHERE usuario_id = :id AND NOT del_administrador AND creado_en > :desde"
        ),
        {"id": usuario_id, "desde": desde},
    ).scalar()


def enlace_vigente(conexion, huella, ahora):
    """El enlace con esa huella si todavia sirve —abierto, sin vencer y de alguien activo—,
    con los datos de su usuario; si no, None."""
    return conexion.execute(
        text(
            "SELECT e.id, e.tipo, e.vence_en, e.enviado_a, e.del_administrador, e.secreto_propuesto,"
            "       e.codigo_confirmado_en, e.paso_confirmado,"
            "       u.id AS usuario_id, u.usuario, u.nombre, u.correo, u.secreto_dos_pasos, u.ultimo_paso_dos_pasos"
            "  FROM nucleo.enlace_de_clave e JOIN nucleo.usuario u ON u.id = e.usuario_id"
            " WHERE e.huella = :huella AND e.cerrado_en IS NULL AND e.vence_en > :ahora AND u.activo"
        ),
        {"huella": huella, "ahora": ahora},
    ).mappings().one_or_none()


def borrar_enlaces_terminados(conexion, antes_de):
    """Borra los enlaces que dejaron de servir —vencidos o cerrados— antes de esa fecha."""
    return conexion.execute(
        text(
            "DELETE FROM nucleo.enlace_de_clave"
            " WHERE vence_en < :antes OR (cerrado_en IS NOT NULL AND cerrado_en < :antes)"
        ),
        {"antes": antes_de},
    ).rowcount


def eliminar(conexion, usuario_id):
    """Borra al usuario con sus sesiones y sus enlaces, que no sirven sin el."""
    conexion.execute(text("DELETE FROM nucleo.sesion WHERE usuario_id = :id"), {"id": usuario_id})
    conexion.execute(text("DELETE FROM nucleo.enlace_de_clave WHERE usuario_id = :id"), {"id": usuario_id})
    conexion.execute(text("DELETE FROM nucleo.usuario WHERE id = :id"), {"id": usuario_id})


def cambiar_rol(conexion, usuario_id, rol, unidad):
    conexion.execute(
        text("UPDATE nucleo.usuario SET rol = :rol, unidad = :unidad WHERE id = :id"),
        {"rol": rol, "unidad": unidad, "id": usuario_id},
    )


def cambiar_usuario(conexion, usuario_id, nuevo):
    """Le cambia el nombre de usuario, con el que entra."""
    conexion.execute(text("UPDATE nucleo.usuario SET usuario = :nuevo WHERE id = :id"), {"nuevo": nuevo, "id": usuario_id})


def cambiar_nombre(conexion, usuario_id, nombre):
    """Le cambia el nombre de la persona, el que se muestra."""
    conexion.execute(text("UPDATE nucleo.usuario SET nombre = :nombre WHERE id = :id"), {"nombre": nombre, "id": usuario_id})
