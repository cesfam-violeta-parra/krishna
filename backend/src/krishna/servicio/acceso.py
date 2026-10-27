# Entrar al sistema, saber quien esta adentro y salir.
#
# La contraseña se guarda procesada con argon2id, que esta hecho para ser lento: probar
# millones de contraseñas contra una base filtrada cuesta demasiado. Al entrar se compara
# la escrita con la guardada, y si esta se proceso con parametros mas viejos se vuelve a
# procesar con los de hoy.
#
# La sesion es un token al azar que viaja en una cookie que el navegador no deja leer a la
# pagina. En la base queda solo su huella sha256: quien lea la tabla no puede hacerse pasar
# por nadie. Cerrar sesion o desactivar al usuario la corta al instante, cosa que un token
# firmado y autosuficiente no permitiria.
#
# A quien escribe mal el usuario o la contraseña se le dice lo mismo en los dos casos, y
# los dos tardan lo mismo: si no, se podria averiguar que usuarios existen probando.

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from krishna.almacen import acceso as almacen
from krishna.almacen import auditoria
from krishna.almacen import catalogo as almacen_catalogo
from krishna.dominio import auditoria as acciones
from krishna.dominio.acceso import (
    DURACION_DE_LA_SESION,
    RETENCION_DE_SESIONES,
    NOMBRE_DEL_ROL,
    PERMISOS_DEL_ROL,
    ROLES,
    Intentos,
    donde_entra,
    problemas_de_la_clave,
    problemas_del_usuario,
    usuario_escrito,
    ve_solo_su_unidad,
)

ENTRADA_RECHAZADA = "Usuario o contraseña incorrectos."
BLOQUEADO = "Demasiados intentos fallidos. Vuelve a intentarlo en 15 minutos."

_procesador = PasswordHasher()
# Contra esta se compara cuando el usuario no existe, para que tarde lo mismo que una
# contraseña equivocada.
_CLAVE_DE_NADIE = _procesador.hash(secrets.token_urlsafe(16))


class UsuarioRechazado(Exception):
    """Lo pedido para un usuario no se puede guardar; el mensaje dice por que."""


@dataclass(frozen=True)
class Usuario:
    id: int
    usuario: str
    nombre: str
    rol: str
    # La unidad de la estructura interna, para quien ve solo lo de la suya.
    unidad: str | None = None

    def como_se_responde(self):
        return {
            "usuario": self.usuario,
            "nombre": self.nombre,
            "rol": self.rol,
            "unidad": self.unidad,
            "ve_solo_su_unidad": ve_solo_su_unidad(self.rol),
            "nombre_del_rol": NOMBRE_DEL_ROL[self.rol],
            "permisos": sorted(PERMISOS_DEL_ROL[self.rol]),
            "entra_en": donde_entra(self.rol),
        }


@dataclass(frozen=True)
class Entrada:
    """Lo que resulta de intentar entrar: la sesion abierta, o por que no se abrio."""

    token: str | None = None
    usuario: Usuario | None = None
    rechazo: str | None = None


def _ahora():
    return datetime.now(UTC)


def huella(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _clave_coincide(guardada, escrita):
    try:
        return _procesador.verify(guardada, escrita)
    except (VerificationError, InvalidHashError):
        return False


def crear_usuario(conexion, usuario, nombre, rol, clave, *, quien):
    """Guarda un usuario nuevo y devuelve su id. quien es el que lo crea."""
    usuario = usuario_escrito(usuario)
    problemas = problemas_del_usuario(usuario) + problemas_de_la_clave(clave, usuario)
    if rol not in ROLES:
        problemas.append(f"No existe el rol {rol!r}. Los roles son: {', '.join(sorted(ROLES))}.")
    if not nombre.strip():
        problemas.append("Falta el nombre de la persona.")
    if almacen.usuario(conexion, usuario) is not None:
        problemas.append(f"Ya existe el usuario {usuario}.")
    if problemas:
        raise UsuarioRechazado(" ".join(problemas))
    usuario_id = almacen.crear(conexion, usuario, nombre.strip(), rol, _procesador.hash(clave))
    auditoria.anotar(
        conexion, quien, acciones.USUARIO_CREADO, f"usuario:{usuario}", {"nombre": nombre.strip(), "rol": rol}
    )
    return usuario_id


def _usuario_existente(conexion, usuario):
    fila = almacen.usuario(conexion, usuario_escrito(usuario))
    if fila is None:
        raise UsuarioRechazado(f"No existe el usuario {usuario_escrito(usuario)}.")
    return fila


def cambiar_clave(conexion, usuario, clave, ahora=None, *, quien):
    """Cambia la contraseña y cierra las sesiones abiertas.

    Se cambia una contraseña, muchas veces, porque alguien mas la supo. Si esa persona
    ya tenia una sesion abierta, cambiarla no serviria de nada si la sesion siguiera.
    """
    fila = _usuario_existente(conexion, usuario)
    problemas = problemas_de_la_clave(clave, fila["usuario"])
    if problemas:
        raise UsuarioRechazado(" ".join(problemas))
    almacen.cambiar_clave(conexion, fila["id"], _procesador.hash(clave))
    almacen.cerrar_sesiones_de(conexion, fila["id"], ahora or _ahora())
    auditoria.anotar(conexion, quien, acciones.CLAVE_CAMBIADA, f"usuario:{fila['usuario']}")


def asignar_unidad(conexion, usuario, unidad, *, quien):
    """Deja a una persona en una unidad, o sin unidad con None.

    La unidad tiene que ser una de las que el catalogo le atribuye algun indicador,
    escrita igual: una con un error de tipeo no mostraria nada, sin que nadie supiera
    por que.
    """
    fila = _usuario_existente(conexion, usuario)
    unidad = (unidad or "").strip() or None
    if unidad is not None:
        conocidas = almacen_catalogo.unidades_con_indicadores(conexion)
        if unidad not in conocidas:
            raise UsuarioRechazado(
                f"No hay indicadores de la unidad «{unidad}». Las que tienen son: {', '.join(conocidas) or 'ninguna'}."
            )
    almacen.cambiar_unidad(conexion, fila["id"], unidad)
    auditoria.anotar(
        conexion, quien, acciones.UNIDAD_ASIGNADA, f"usuario:{fila['usuario']}",
        {"unidad": unidad, "antes": fila["unidad"]},
    )


def desactivar(conexion, usuario, ahora=None, *, quien):
    fila = _usuario_existente(conexion, usuario)
    almacen.desactivar(conexion, fila["id"], ahora or _ahora())
    auditoria.anotar(conexion, quien, acciones.USUARIO_DESACTIVADO, f"usuario:{fila['usuario']}")


def iniciar_sesion(conexion, usuario, clave, ahora=None):
    """Abre una sesion si el usuario y la contraseña coinciden.

    No lanza excepcion al rechazar: devuelve el motivo. Asi quien llama puede confirmar la
    transaccion igual, y el intento fallido queda anotado aunque no se haya entrado.

    Cada intento queda en la bitacora de auditoria. El de un usuario que no existe se
    anota como desconocido y sin lo escrito: a veces lo que se escribe en «usuario» es la
    contraseña, y no puede quedar guardada en ninguna parte.
    """
    ahora = ahora or _ahora()
    fila = almacen.usuario(conexion, usuario_escrito(usuario))
    if fila is None or not fila["activo"]:
        _clave_coincide(_CLAVE_DE_NADIE, clave)
        _rechazada(conexion, fila["usuario"] if fila else acciones.DESCONOCIDO,
                   "usuario inactivo" if fila else "usuario que no existe")
        return Entrada(rechazo=ENTRADA_RECHAZADA)

    intentos = Intentos(fila["intentos_fallidos"], fila["bloqueado_hasta"])
    if intentos.bloqueado(ahora):
        _rechazada(conexion, fila["usuario"], "cuenta bloqueada por intentos fallidos")
        return Entrada(rechazo=BLOQUEADO)

    if not _clave_coincide(fila["clave"], clave):
        despues = intentos.tras_un_fallo(ahora)
        almacen.anotar_intentos(conexion, fila["id"], despues)
        bloqueada = despues.bloqueado(ahora)
        _rechazada(conexion, fila["usuario"], "contraseña incorrecta" + ("; la cuenta se bloqueó" if bloqueada else ""))
        return Entrada(rechazo=BLOQUEADO if bloqueada else ENTRADA_RECHAZADA)

    if intentos.fallidos or intentos.bloqueado_hasta:
        almacen.anotar_intentos(conexion, fila["id"], Intentos(0, None))
    if _procesador.check_needs_rehash(fila["clave"]):
        almacen.cambiar_clave(conexion, fila["id"], _procesador.hash(clave))

    token = secrets.token_urlsafe(32)
    almacen.abrir_sesion(conexion, fila["id"], huella(token), ahora, ahora + DURACION_DE_LA_SESION)
    # Cada entrada aprovecha de borrar las sesiones que terminaron hace mucho: asi la
    # tabla no crece para siempre sin necesitar una tarea programada.
    almacen.borrar_sesiones_terminadas(conexion, ahora - RETENCION_DE_SESIONES)
    auditoria.anotar(conexion, fila["usuario"], acciones.SESION_INICIADA, f"usuario:{fila['usuario']}")
    return Entrada(
        token=token, usuario=Usuario(fila["id"], fila["usuario"], fila["nombre"], fila["rol"], fila["unidad"])
    )


def _rechazada(conexion, usuario, motivo):
    auditoria.anotar(conexion, usuario, acciones.SESION_RECHAZADA, f"usuario:{usuario}", {"motivo": motivo})


def usuario_de_la_sesion(conexion, token, ahora=None):
    """Quien tiene abierta esa sesion, o None si no hay, vencio, se cerro o lo desactivaron."""
    if not token:
        return None
    fila = almacen.usuario_de_la_sesion(conexion, huella(token), ahora or _ahora())
    return None if fila is None else Usuario(fila["id"], fila["usuario"], fila["nombre"], fila["rol"], fila["unidad"])


def cerrar_sesion(conexion, token, ahora=None):
    if not token:
        return
    ahora = ahora or _ahora()
    fila = almacen.usuario_de_la_sesion(conexion, huella(token), ahora)
    almacen.cerrar_sesion(conexion, huella(token), ahora)
    # Una sesion que ya habia vencido o se habia cerrado no se cierra de nuevo: no se anota.
    if fila is not None:
        auditoria.anotar(conexion, fila["usuario"], acciones.SESION_CERRADA, f"usuario:{fila['usuario']}")
