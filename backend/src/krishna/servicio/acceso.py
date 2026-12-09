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
# A quien escribe mal el usuario o la contraseña se le dice lo mismo en los dos casos,
# tambien si la cuenta esta bloqueada: si no, se podria averiguar que usuarios existen
# probando. Todos los intentos pasan por argon2, que es casi todo lo que tarda la respuesta;
# el de un usuario que no existe, contra una contraseña de nadie. Una cuenta bloqueada hace
# las mismas consultas que una que no existe. Una sin bloquear, con la contraseña
# equivocada, hace dos mas: relee su fila con candado y anota el fallo. Eso se puede medir
# solo hasta que la cuenta se bloquea: el quinto fallo seguido la bloquea por 15 minutos y
# deja el contador en cero. Vencido el bloqueo, se puede medir otras cinco veces. Tambien
# despues de entrar a la cuenta o de cambiarle la contraseña, que dejan el contador en cero.
#
# La contraseña la pone cada persona, y nadie mas la conoce. Quien crea un usuario le
# registra el correo, y al correo le llega un enlace para poner la suya; con otro enlace
# la cambia si la olvido o si quiere. El enlace es como la sesion: un token al azar que
# sirve una vez y vence, del que en la base queda solo la huella.
#
# Con el enlace la persona configura tambien una app de autenticacion, y desde ahi entra
# en dos pasos: la contraseña, y el codigo de seis digitos que muestra la app
# (dominio/dos_pasos.py). Un enlace que pidio ella misma le pide ese codigo; uno que mando
# el administrador vuelve a configurar la app, porque es la salida de quien perdio el
# telefono. Sin la app no se entra: a quien todavia no la configuro, porque su cuenta es
# de antes de los dos pasos o su contraseña se puso a mano, se le dice que pida un enlace,
# y ese enlace se la configura. En el enlace va primero el codigo (confirmar_codigo) y
# despues, en otra pantalla, la contraseña (poner_clave_con_enlace).

import hashlib
import os
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from krishna.almacen import acceso as almacen
from krishna.almacen import auditoria, repositorios
from krishna.almacen import catalogo as almacen_catalogo
from krishna.comun.errores import ErrorDeDominio
from krishna.comun.tiempo import fecha_y_hora_en_chile
from krishna.dominio import auditoria as acciones
from krishna.dominio.acceso import (
    ACTIVACION,
    CODIGOS_FALLIDOS_POR_ENLACE,
    DURACION_DE_LA_SESION,
    ENLACES_PEDIDOS_POR_DIA,
    ESPERA_ENTRE_ENLACES,
    RECUPERACION,
    RETENCION_DE_SESIONES,
    NOMBRE_DEL_ROL,
    PERMISOS_DEL_ROL,
    PLAZO_DEL_TOPE_DE_ENLACES,
    ROLES,
    VIGENCIA_DEL_ENLACE_DEL_ADMINISTRADOR,
    VIGENCIA_DEL_CODIGO_CONFIRMADO,
    VIGENCIA_DEL_ENLACE_PEDIDO,
    Intentos,
    correo_escrito,
    donde_entra,
    problemas_de_la_clave,
    problemas_del_correo,
    problemas_del_usuario,
    usuario_escrito,
    ve_solo_su_unidad,
)
from krishna.dominio.dos_pasos import (
    direccion_para_la_app,
    paso_del_codigo,
    secreto_nuevo,
    secreto_para_leer,
)
from krishna.dominio.puertos import Mensaje
from krishna.salida.codigo_qr import imagen_del_qr
from krishna.servicio import cifrado

# Lo que lee quien no entra con su contraseña, sea por lo que sea: el usuario no existe, la
# contraseña no coincide o la cuenta esta bloqueada. Si la bloqueada dijera otra cosa,
# cinco intentos bastarian para saber que una cuenta existe, porque la que no existe nunca
# se bloquea. Por eso el mensaje dice la regla: la entiende quien de verdad quedo
# bloqueado, y nadie mas sabe si lo esta.
ENTRADA_RECHAZADA = "Usuario o contraseña incorrectos. Tras cinco intentos, espera 15 minutos."
# Solo para quien ya escribio bien la contraseña y se equivoco con el codigo de la app:
# avisarle a esa persona no le cuenta nada que no sepa.
BLOQUEADO = "Demasiados intentos fallidos. Vuelve a intentarlo en 15 minutos."
ENLACE_QUE_NO_SIRVE = (
    "Este enlace ya no sirve: venció, ya se usó o se pidió uno más nuevo. "
    "Pide otro con «¿Olvidaste tu contraseña?»."
)
# Para quien escribio bien la contraseña pero tiene un secreto guardado que ya no se puede
# leer: cambio la clave que los cifra, o alguien lo toco en la base. No se entra solo con
# la contraseña. La salida es un enlace del administrador, que configura la app de nuevo.
APP_ILEGIBLE = "Tu app de autenticación tiene que configurarse de nuevo. Pídele un enlace al administrador."
# Para quien escribio bien la contraseña y todavia no configura su app: tampoco entra solo con
# ella. El enlace que pida ella misma le configura la app, porque no hay una que le pida el
# codigo; si su cuenta no tiene correo, el enlace se lo da el administrador.
APP_SIN_CONFIGURAR = (
    "Antes de entrar tienes que configurar tu app de autenticación: "
    "pide un enlace con «¿Olvidaste tu contraseña?» o al administrador."
)
CODIGO_RECHAZADO = "El código no coincide."
CODIGO_YA_USADO = "Ese código ya se usó. Espera el siguiente."
DEMASIADOS_CODIGOS = "Se equivocó el código demasiadas veces y el enlace dejó de servir. Pide otro."
CODIGO_SIN_CONFIRMAR = "Primero escribe el código de la app."
# Para quien esta adentro y pide un enlace pasado el tope del dia. Al que lo pide desde
# «¿Olvidaste tu contraseña?» no se le dice: sabria que la cuenta existe.
TOPE_DE_ENLACES = "Se llegó al tope de cinco enlaces en 24 horas. Pídele uno al administrador del sistema."
# El sistema completo, como se nombra la primera vez en un correo.
NOMBRE_DEL_SISTEMA = "KRISHNA — Plataforma de Gobernanza de Indicadores para la APS"

_procesador = PasswordHasher()
# Contra esta se compara cuando el usuario no existe, para que tarde lo mismo que una
# contraseña equivocada.
_CLAVE_DE_NADIE = _procesador.hash(secrets.token_urlsafe(16))


class UsuarioRechazado(ErrorDeDominio):
    """Lo pedido para un usuario no se puede guardar; el mensaje dice por que."""


class EnlaceQueNoSirve(ErrorDeDominio):
    """El enlace no existe, vencio, ya se uso o se pidio otro despues."""


class CodigoSinConfirmar(ErrorDeDominio):
    """Se quiso poner la contraseña sin haber confirmado antes el codigo de la app, o hace
    mas de diez minutos."""


@dataclass(frozen=True)
class Usuario:
    id: int
    usuario: str
    nombre: str
    rol: str
    # La unidad de la estructura interna, para quien ve solo lo de la suya.
    unidad: str | None = None
    # A donde le llegan los enlaces para cambiar la contraseña.
    correo: str | None = None

    def como_se_responde(self):
        return {
            "usuario": self.usuario,
            "nombre": self.nombre,
            "rol": self.rol,
            "unidad": self.unidad,
            "correo": self.correo,
            "ve_solo_su_unidad": ve_solo_su_unidad(self.rol),
            "nombre_del_rol": NOMBRE_DEL_ROL[self.rol],
            "permisos": sorted(PERMISOS_DEL_ROL[self.rol]),
            "entra_en": donde_entra(self.rol),
        }


@dataclass(frozen=True)
class Entrada:
    """Lo que resulta de intentar entrar: la sesion abierta, o por que no se abrio.

    falta_codigo es el primer paso cumplido: la contraseña coincide, y para abrir la
    sesion falta el codigo de la app.
    """

    token: str | None = None
    usuario: Usuario | None = None
    rechazo: str | None = None
    falta_codigo: bool = False


def _ahora():
    return datetime.now(UTC)


def huella(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _clave_coincide(guardada, escrita):
    try:
        return _procesador.verify(guardada, escrita)
    except (VerificationError, InvalidHashError):
        return False


def crear_usuario(conexion, usuario, nombre, rol, clave, *, quien, correo=None):
    """Guarda un usuario nuevo y devuelve su id. quien es el que lo crea.

    Lo de siempre es crearlo con su correo y sin clave: la persona pone la suya con el
    enlace que se le manda (enlace_del_administrador), y hasta entonces no puede entrar.
    """
    usuario = usuario_escrito(usuario)
    problemas = problemas_del_usuario(usuario)
    if clave is not None:
        problemas += problemas_de_la_clave(clave, usuario)
    if correo is not None:
        correo = correo_escrito(correo)
        problemas += _problemas_del_correo_nuevo(conexion, correo)
    elif clave is None:
        problemas.append("Falta el correo, para mandarle el enlace con que pone su contraseña.")
    if rol not in ROLES:
        problemas.append(f"No existe el rol {rol!r}. Los roles son: {', '.join(sorted(ROLES))}.")
    if not nombre.strip():
        problemas.append("Falta el nombre de la persona.")
    if almacen.usuario(conexion, usuario) is not None:
        problemas.append(f"Ya existe el usuario {usuario}.")
    if problemas:
        raise UsuarioRechazado(" ".join(problemas))
    procesada = None if clave is None else _procesador.hash(clave)
    usuario_id = almacen.crear(conexion, usuario, nombre.strip(), rol, procesada, correo)
    detalle = {"nombre": nombre.strip(), "rol": rol} | ({"correo": correo} if correo else {})
    auditoria.anotar(conexion, quien, acciones.USUARIO_CREADO, f"usuario:{usuario}", detalle)
    return usuario_id


def _problemas_del_correo_nuevo(conexion, correo, de=None):
    """Que el correo sea uno, y que no sea de otro usuario: cada persona tiene el suyo."""
    problemas = problemas_del_correo(correo)
    otro = None if problemas else almacen.usuario_por_correo(conexion, correo)
    if otro is not None and otro["usuario"] != de:
        problemas.append(f"El correo {correo} ya es del usuario {otro['usuario']}.")
    return problemas


def _usuario_existente(conexion, usuario):
    fila = almacen.usuario(conexion, usuario_escrito(usuario))
    if fila is None:
        raise UsuarioRechazado(f"No existe el usuario {usuario_escrito(usuario)}.")
    return fila


def exigir_la_app(conexion, usuario):
    """La fila del usuario, si ya configuro su app de autenticacion; si no, UsuarioRechazado.

    Una contraseña puesta a mano no le sirve a quien no tiene la app, porque sin ella no
    entra: lo que le sirve es un enlace, que le deja poner su contraseña y configurar la app.
    """
    fila = _usuario_existente(conexion, usuario)
    if fila["secreto_dos_pasos"] is None:
        raise UsuarioRechazado(
            f"{fila['usuario']} todavía no configura su app de autenticación, y sin ella no entra. "
            "Mándale un enlace: con él pone su contraseña y configura la app."
        )
    return fila


def cambiar_clave(conexion, usuario, clave, ahora=None, *, quien):
    """Cambia la contraseña y cierra las sesiones y los enlaces abiertos.

    Se cambia una contraseña, muchas veces, porque alguien mas la supo. Si esa persona
    ya tenia una sesion abierta, cambiarla no serviria de nada si la sesion siguiera.

    Solo a quien ya configuro su app (exigir_la_app).
    """
    ahora = ahora or _ahora()
    fila = exigir_la_app(conexion, usuario)
    problemas = problemas_de_la_clave(clave, fila["usuario"])
    if problemas:
        raise UsuarioRechazado(" ".join(problemas))
    almacen.cambiar_clave(conexion, fila["id"], _procesador.hash(clave))
    almacen.cerrar_sesiones_de(conexion, fila["id"], ahora)
    almacen.cerrar_enlaces_de(conexion, fila["id"], ahora)
    auditoria.anotar(conexion, quien, acciones.CLAVE_CAMBIADA, f"usuario:{fila['usuario']}")


def poner_correo(conexion, usuario, correo, ahora=None, *, quien):
    """Le registra o le cambia el correo a un usuario. El nuevo queda sin verificar.

    Los enlaces que tenia abiertos iban al correo anterior, y dejan de servir.
    """
    fila = _usuario_existente(conexion, usuario)
    correo = correo_escrito(correo)
    if correo == fila["correo"]:
        return
    problemas = _problemas_del_correo_nuevo(conexion, correo, de=fila["usuario"])
    if problemas:
        raise UsuarioRechazado(" ".join(problemas))
    almacen.cambiar_correo(conexion, fila["id"], correo)
    almacen.cerrar_enlaces_de(conexion, fila["id"], ahora or _ahora())
    auditoria.anotar(
        conexion, quien, acciones.CORREO_PUESTO, f"usuario:{fila['usuario']}",
        {"correo": correo, "antes": fila["correo"]},
    )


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


def que_se_puede_eliminar(conexion, usuario):
    """La fila del usuario, si se puede eliminar; si no, UsuarioRechazado con el motivo.

    Se elimina solo a quien nunca registro nada en KRISHNA: lo creado por error o para
    probar. Quien registro algo queda en lo que hizo, con su nombre, y a ese se lo desactiva.
    """
    fila = _usuario_existente(conexion, usuario)
    hechas = auditoria.acciones_de(conexion, fila["usuario"], salvo=acciones.ACCIONES_DE_LA_CUENTA)
    if hechas:
        raise UsuarioRechazado(
            f"{fila['usuario']} ya registró cosas en KRISHNA y su nombre tiene que quedar en ellas. "
            "Desactívalo en vez de eliminarlo."
        )
    return fila


def eliminar_usuario(conexion, usuario, *, quien):
    """Borra a alguien que nunca registro nada: su cuenta, sus sesiones y sus enlaces. La
    bitacora anota quien era, porque sus entradas al sistema quedan ahi con su nombre."""
    fila = que_se_puede_eliminar(conexion, usuario)
    almacen.eliminar(conexion, fila["id"])
    auditoria.anotar(
        conexion, quien, acciones.USUARIO_ELIMINADO, f"usuario:{fila['usuario']}",
        {"nombre": fila["nombre"], "rol": fila["rol"], "correo": fila["correo"]},
    )


def cambiar_rol(conexion, usuario, rol, ahora=None, *, quien):
    """Le cambia el rol a un usuario y cierra sus sesiones: vuelve a entrar con el nuevo.

    La unidad la usa solo el referente, y con otro rol se le quita. Quien pasa a referente
    queda sin unidad hasta que se la asignen, y sin ella no ve ningun indicador.
    """
    fila = _usuario_existente(conexion, usuario)
    if rol not in ROLES:
        raise UsuarioRechazado(f"No existe el rol {rol!r}. Los roles son: {', '.join(sorted(ROLES))}.")
    if rol == fila["rol"]:
        return
    unidad = fila["unidad"] if ve_solo_su_unidad(rol) else None
    almacen.cambiar_rol(conexion, fila["id"], rol, unidad)
    almacen.cerrar_sesiones_de(conexion, fila["id"], ahora or _ahora())
    auditoria.anotar(
        conexion, quien, acciones.ROL_CAMBIADO, f"usuario:{fila['usuario']}", {"rol": rol, "antes": fila["rol"]}
    )


def renombrar_usuario(conexion, usuario, nuevo, *, quien):
    """Le cambia el nombre de usuario a alguien, con el que entra. Lo demas sigue igual: su
    correo, su contraseña, su app y su rol.

    Lo que registro antes queda con el nombre de antes, que no se reescribe; la bitacora
    anota el cambio, para seguirle la pista de un nombre al otro.
    """
    fila = _usuario_existente(conexion, usuario)
    nuevo = usuario_escrito(nuevo)
    if nuevo == fila["usuario"]:
        return
    problemas = problemas_del_usuario(nuevo)
    if almacen.usuario(conexion, nuevo) is not None:
        problemas.append(f"Ya existe el usuario {nuevo}.")
    if problemas:
        raise UsuarioRechazado(" ".join(problemas))
    almacen.cambiar_usuario(conexion, fila["id"], nuevo)
    auditoria.anotar(conexion, quien, acciones.USUARIO_RENOMBRADO, f"usuario:{nuevo}", {"antes": fila["usuario"]})


def cambiar_nombre(conexion, usuario, nombre, *, quien):
    """Le cambia el nombre de la persona, el que se muestra en el panel y en la bitacora."""
    fila = _usuario_existente(conexion, usuario)
    nombre = nombre.strip()
    if not nombre:
        raise UsuarioRechazado("Falta el nombre de la persona.")
    if nombre == fila["nombre"]:
        return
    almacen.cambiar_nombre(conexion, fila["id"], nombre)
    auditoria.anotar(
        conexion, quien, acciones.NOMBRE_CAMBIADO, f"usuario:{fila['usuario']}", {"nombre": nombre, "antes": fila["nombre"]}
    )


def iniciar_sesion(conexion, usuario, clave, ahora=None, *, codigo=None):
    """Abre una sesion si coinciden el usuario, la contraseña y el codigo de la app. Con la
    contraseña bien y sin codigo, responde que falta (falta_codigo). Quien todavia no
    configura la app no entra: se le dice que pida un enlace.

    No lanza excepcion al rechazar: devuelve el motivo. Asi quien llama puede confirmar la
    transaccion igual, y el intento fallido queda anotado aunque no se haya entrado. Un
    codigo equivocado cuenta como un intento fallido, igual que una contraseña.

    Los intentos a una misma cuenta que llegan a la vez se deciden de a uno. La contraseña
    se compara sin candado, y una cuenta que ya estaba bloqueada se rechaza ahi. Si no, la
    fila se relee con candado, y el bloqueo, el contador de fallos y el ultimo codigo usado
    salen de esa relectura, con lo que dejo el intento anterior. Sin eso, once contraseñas
    equivocadas mandadas juntas contarian como una, y el mismo codigo mandado dos veces a la
    vez abriria dos sesiones.

    Cada intento queda en la bitacora de auditoria. El de un usuario que no existe se
    anota como desconocido y sin lo escrito: a veces lo que se escribe en «usuario» es la
    contraseña, y no puede quedar guardada en ninguna parte.
    """
    ahora = ahora or _ahora()
    leida = almacen.usuario(conexion, usuario_escrito(usuario))
    if leida is None or not leida["activo"] or leida["clave"] is None:
        _clave_coincide(_CLAVE_DE_NADIE, clave)
        if leida is None:
            _rechazada(conexion, acciones.DESCONOCIDO, "usuario que no existe")
        else:
            _rechazada(conexion, leida["usuario"],
                       "usuario inactivo" if not leida["activo"] else "todavía no pone su contraseña")
        return Entrada(rechazo=ENTRADA_RECHAZADA)

    # argon2 va antes del candado. Con el candado tomado, los intentos que llegan juntos a una
    # cuenta que existe pasarian por argon2 de a uno y responderian cada vez mas tarde, y los
    # de una que no existe no: el tiempo diria que cuentas existen. La contraseña se procesa
    # tambien si la cuenta resulta bloqueada, por lo mismo: sin argon2 la respuesta saldria
    # antes que la de un usuario que no existe.
    coincide = _clave_coincide(leida["clave"], clave)

    # La cuenta que ya estaba bloqueada se rechaza con la primera lectura, sin el candado: asi
    # hace lo mismo que una que no existe, una lectura y la bitacora. Con la relectura haria
    # una consulta mas, que ademas escribe el candado en la fila, y el tiempo la delataria:
    # despues de cinco fallos, todos los intentos que siguen pasan por aqui. Decidirla sin el
    # candado no cambia nada, porque antes de su hora un bloqueo solo se levanta cambiando la
    # contraseña, y una contraseña que cambia mientras se compara tampoco deja entrar.
    if Intentos(leida["intentos_fallidos"], leida["bloqueado_hasta"]).bloqueado(ahora):
        return _bloqueada(conexion, leida)

    fila = almacen.usuario_con_candado(conexion, leida["id"])
    if fila is None or not fila["activo"] or fila["clave"] != leida["clave"]:
        # Mientras se comparaba, la cuenta se desactivo, se borro o cambio de contraseña: lo
        # que dijo argon2 era sobre la de antes, y no sirve para decidir.
        _rechazada(conexion, leida["usuario"], "la cuenta cambió mientras se revisaba")
        return Entrada(rechazo=ENTRADA_RECHAZADA)

    intentos = Intentos(fila["intentos_fallidos"], fila["bloqueado_hasta"])
    if intentos.bloqueado(ahora):
        # Se bloqueo mientras se comparaba, con los intentos que terminaron entre las dos
        # lecturas.
        return _bloqueada(conexion, fila)

    if not coincide:
        return _fallo(conexion, fila, intentos, ahora, "contraseña incorrecta", ENTRADA_RECHAZADA, avisar_bloqueo=False)

    # Con la contraseña bien, decirle por que no entra no le cuenta nada que no sepa, y no es
    # un intento fallido: el que falla es el que no sabe la contraseña.
    if fila["secreto_dos_pasos"] is None:
        _rechazada(conexion, fila["usuario"], "todavía no configura su app")
        return Entrada(rechazo=APP_SIN_CONFIGURAR)
    secreto = _descifrado(fila["secreto_dos_pasos"], cifrado.donde_del_usuario(fila["id"]))
    if secreto is None:
        _rechazada(conexion, fila["usuario"], "el secreto de la app no se puede leer")
        return Entrada(rechazo=APP_ILEGIBLE)
    if not codigo:
        return Entrada(falta_codigo=True)
    paso = paso_del_codigo(secreto, codigo, ahora)
    if paso is None:
        return _fallo(conexion, fila, intentos, ahora, "código de la app incorrecto", CODIGO_RECHAZADO)
    if _ya_se_uso(paso, fila["ultimo_paso_dos_pasos"]):
        return _fallo(conexion, fila, intentos, ahora, "código de la app ya usado", CODIGO_YA_USADO)
    almacen.anotar_paso_usado(conexion, fila["id"], paso)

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
    return Entrada(token=token, usuario=_como_usuario(fila))


def _bloqueada(conexion, fila):
    """El intento a una cuenta bloqueada. No se dice si la contraseña coincidia: si se dijera,
    quien prueba contraseñas podria seguir probando durante el bloqueo."""
    _rechazada(conexion, fila["usuario"], "cuenta bloqueada por intentos fallidos")
    return Entrada(rechazo=ENTRADA_RECHAZADA)


def _fallo(conexion, fila, intentos, ahora, motivo, rechazo, *, avisar_bloqueo=True):
    """Un intento fallido, de contraseña o de codigo: se cuenta, y al quinto bloquea.

    La quinta contraseña equivocada responde lo mismo que las anteriores, para no contar que
    la cuenta existe (avisar_bloqueo=False). El quinto codigo equivocado si avisa: quien
    llega al codigo ya escribio bien la contraseña. La bitacora anota el bloqueo siempre.

    fila e intentos son los de la relectura con candado: el fallo se suma a lo que dejo el
    intento anterior, y nadie mas escribe la fila hasta que esta transaccion termine.
    """
    despues = intentos.tras_un_fallo(ahora)
    almacen.anotar_intentos(conexion, fila["id"], despues)
    bloqueada = despues.bloqueado(ahora)
    _rechazada(conexion, fila["usuario"], motivo + ("; la cuenta se bloqueó" if bloqueada else ""))
    return Entrada(rechazo=BLOQUEADO if bloqueada and avisar_bloqueo else rechazo)


def _ya_se_uso(paso, ultimo_usado):
    return ultimo_usado is not None and paso <= ultimo_usado


def _descifrado(guardado, donde):
    """El secreto de la app tal cual, o None si lo guardado ya no se puede leer. Quien llama
    decide que hacer: nunca dejar entrar solo con la contraseña."""
    try:
        return cifrado.descifrar(guardado, donde)
    except cifrado.SecretoIlegible:
        return None


def _como_usuario(fila):
    return Usuario(fila["id"], fila["usuario"], fila["nombre"], fila["rol"], fila["unidad"], fila["correo"])


def _rechazada(conexion, usuario, motivo):
    auditoria.anotar(conexion, usuario, acciones.SESION_RECHAZADA, f"usuario:{usuario}", {"motivo": motivo})


def usuario_de_la_sesion(conexion, token, ahora=None):
    """Quien tiene abierta esa sesion, o None si no hay, vencio, se cerro o lo desactivaron."""
    if not token:
        return None
    fila = almacen.usuario_de_la_sesion(conexion, huella(token), ahora or _ahora())
    return None if fila is None else _como_usuario(fila)


def cerrar_sesion(conexion, token, ahora=None):
    if not token:
        return
    ahora = ahora or _ahora()
    fila = almacen.usuario_de_la_sesion(conexion, huella(token), ahora)
    almacen.cerrar_sesion(conexion, huella(token), ahora)
    # Una sesion que ya habia vencido o se habia cerrado no se cierra de nuevo: no se anota.
    if fila is not None:
        auditoria.anotar(conexion, fila["usuario"], acciones.SESION_CERRADA, f"usuario:{fila['usuario']}")


# ---------------------------------------------------------------------------
# Los enlaces para poner la contraseña.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Enlace:
    """Un enlace recien abierto, con lo que hace falta para mandarlo o pasarlo a mano."""

    id: int
    direccion: str
    tipo: str
    vence_en: datetime
    usuario: str
    nombre: str
    correo: str | None


def direccion_del_enlace(token):
    """Donde se abre el enlace. El token va despues de #: el navegador no lo manda al
    servidor al abrir la pagina, asi que no queda en los registros de nginx."""
    base = os.environ.get("KRISHNA_URL", "http://localhost:5173").rstrip("/")
    return f"{base}/#/clave/{token}"


def _abrir_enlace(conexion, fila, vigencia, ahora, *, quien, del_administrador=False):
    token = secrets.token_urlsafe(32)
    tipo = ACTIVACION if fila["clave"] is None else RECUPERACION
    vence_en = ahora + vigencia
    enlace_id = almacen.abrir_enlace(conexion, fila["id"], huella(token), tipo, ahora, vence_en, del_administrador)
    # Como con las sesiones: cada enlace nuevo aprovecha de borrar los que terminaron hace
    # mucho, y la tabla no crece para siempre.
    almacen.borrar_enlaces_terminados(conexion, ahora - RETENCION_DE_SESIONES)
    auditoria.anotar(
        conexion, quien, acciones.ENLACE_DE_CLAVE, f"usuario:{fila['usuario']}", {"tipo": tipo, "vence_en": vence_en}
    )
    return Enlace(enlace_id, direccion_del_enlace(token), tipo, vence_en, fila["usuario"], fila["nombre"], fila["correo"])


# El turno de los pedidos de enlace de una cuenta es este numero mas el id de la cuenta.
# Es arbitrario, y empieza mas arriba que cualquier numero de 32 bits: los otros candados de
# la base, el del procesador, el de las cruzadas y el de la bitacora, caben en 32 bits, asi
# que ninguna cuenta comparte el suyo con ellos.
_TURNO_DE_LOS_ENLACES = 20261209 << 32


def _pidio_otro_recien(conexion, fila, ahora):
    ultimo = almacen.ultimo_enlace(conexion, fila["id"])
    return ultimo is not None and ahora - ultimo < ESPERA_ENTRE_ENLACES


def _llego_al_tope(conexion, fila, ahora):
    """Si el usuario ya pidio para si los cinco enlaces de las ultimas 24 horas; los que
    mando el administrador no cuentan. Se revisa antes de abrir uno: abrir un enlace cierra
    los que estaban abiertos, y un pedido rechazado no puede dejar sin servir el que ya le
    llego."""
    pedidos = almacen.enlaces_pedidos_despues_de(conexion, fila["id"], ahora - PLAZO_DEL_TOPE_DE_ENLACES)
    return pedidos >= ENLACES_PEDIDOS_POR_DIA


def enlace_del_administrador(conexion, usuario, ahora=None, *, quien):
    """Un enlace de tres dias, que el administrador manda al correo o pasa a mano.

    Sirve para la primera contraseña y para cambiarla: a quien no puede entrar y no tiene
    como pedirse uno, se lo pide el administrador. Con este enlace la app de autenticacion
    se configura de nuevo, porque puede ser de alguien que perdio el telefono.
    """
    fila = _usuario_existente(conexion, usuario)
    if not fila["activo"]:
        raise UsuarioRechazado(f"{fila['usuario']} está desactivado: un enlace no le serviría de nada.")
    return _abrir_enlace(
        conexion, fila, VIGENCIA_DEL_ENLACE_DEL_ADMINISTRADOR, ahora or _ahora(), quien=quien, del_administrador=True
    )


def pedir_enlace(conexion, usuario_o_correo, ahora=None):
    """El enlace que alguien pide para si con «¿Olvidaste tu contraseña?», o None.

    None si no hay un usuario activo con ese nombre o ese correo, si no tiene correo, si
    pidio otro hace menos de dos minutos o si ya pidio cinco en las ultimas 24 horas. Quien
    llama responde lo mismo en todos los casos: si no, se podria averiguar que usuarios y
    que correos existen.
    """
    ahora = ahora or _ahora()
    escrito = usuario_escrito(usuario_o_correo)
    fila = almacen.usuario(conexion, escrito) or almacen.usuario_por_correo(conexion, correo_escrito(escrito))
    if fila is None or not fila["activo"] or fila["correo"] is None:
        return None
    # La ruta responde antes de llamar aqui, asi que dos pedidos seguidos a una cuenta pueden
    # estar a la vez en la base. Van de a uno: el que llega espera aqui a que el otro termine,
    # y despues ve el enlace que abrio. Sin el turno, ninguno veria el del otro, todavia sin
    # confirmar, y los dos abririan el suyo y mandarian su correo. Solo esta funcion pide el
    # turno, y la ruta la llama en una transaccion propia: quien espera no tiene tomado nada
    # que otro necesite.
    repositorios.esperar_turno(conexion, _TURNO_DE_LOS_ENLACES + fila["id"])
    if _pidio_otro_recien(conexion, fila, ahora) or _llego_al_tope(conexion, fila, ahora):
        return None
    return _abrir_enlace(conexion, fila, VIGENCIA_DEL_ENLACE_PEDIDO, ahora, quien=fila["usuario"])


def enlace_para_cambiarla(conexion, usuario, ahora=None):
    """El enlace que pide quien esta adentro para cambiar su contraseña. Le llega al correo:
    tener la sesion abierta no basta, porque puede ser un computador que otro dejo abierto."""
    ahora = ahora or _ahora()
    fila = _usuario_existente(conexion, usuario.usuario)
    if fila["correo"] is None:
        raise UsuarioRechazado("No tienes un correo registrado. Pídele al administrador del sistema que lo agregue.")
    if _pidio_otro_recien(conexion, fila, ahora):
        raise UsuarioRechazado(
            "Ya te mandamos un enlace hace un momento. Revisa tu correo; si no llega, pide otro en dos minutos."
        )
    if _llego_al_tope(conexion, fila, ahora):
        raise UsuarioRechazado(TOPE_DE_ENLACES)
    return _abrir_enlace(conexion, fila, VIGENCIA_DEL_ENLACE_PEDIDO, ahora, quien=fila["usuario"])


def anotar_envio(conexion, enlace):
    """Anota que el enlace se mando a su correo: si despues se usa, ese correo es de quien lo usa."""
    almacen.anotar_envio(conexion, enlace.id, enlace.correo)


def _enlace_vigente(conexion, token, ahora):
    fila = almacen.enlace_vigente(conexion, huella(token), ahora) if token else None
    if fila is None:
        raise EnlaceQueNoSirve(ENLACE_QUE_NO_SIRVE)
    return fila


def _configura_la_app(fila):
    """Si con este enlace se configura la app, o se pide el codigo de la que ya esta.

    Se configura si la persona todavia no tiene una, o si el enlace lo mando el
    administrador. Si lo pidio ella misma y ya tiene la app, se le pide el codigo: quien
    entro a su correo sin tener su telefono no puede cambiarle la contraseña.
    """
    return fila["secreto_dos_pasos"] is None or fila["del_administrador"]


def revisar_enlace(conexion, token, ahora=None):
    """De quien es un enlace que todavia sirve, para saludar a la persona y recordarle su
    usuario, y que hace falta con la app de autenticacion.

    Si se configura la app, trae el codigo QR que se escanea, y su secreto para escribirlo a
    mano. El secreto se propone una sola vez por enlace, y se guarda cifrado: recargar la
    pagina muestra el mismo codigo, y la app que ya lo escaneo sigue sirviendo. Solo si el
    guardado ya no se puede leer se propone otro, y hay que confirmar su codigo de nuevo.
    """
    fila = _enlace_vigente(conexion, token, ahora or _ahora())
    respuesta = {"usuario": fila["usuario"], "nombre": fila["nombre"], "tipo": fila["tipo"],
                 "vence_en": fila["vence_en"], "dos_pasos": "pedir_codigo", "app": None}
    if _configura_la_app(fila):
        donde = cifrado.donde_del_enlace(fila["id"])
        guardado = fila["secreto_propuesto"]
        secreto = None if guardado is None else _descifrado(guardado, donde)
        if secreto is None:
            secreto = secreto_nuevo()
            almacen.proponer_secreto(conexion, fila["id"], cifrado.cifrar(secreto, donde))
        respuesta["dos_pasos"] = "configurar"
        respuesta["app"] = {
            "qr": imagen_del_qr(direccion_para_la_app(secreto, fila["usuario"])),
            "secreto": secreto_para_leer(secreto),
        }
    return respuesta


@dataclass(frozen=True)
class CodigoDelEnlace:
    """Lo que resulta de escribir el codigo de la app en el enlace: bien, o por que no.

    enlace_cerrado dice que fue el quinto codigo equivocado y el enlace ya no sirve.
    """

    rechazo: str | None = None
    enlace_cerrado: bool = False


def confirmar_codigo(conexion, token, codigo, ahora=None):
    """El primer paso del enlace: el codigo de la app. Si coincide, hay diez minutos para
    poner la contraseña en el segundo paso.

    Si toca configurar la app, el codigo se compara con el secreto del codigo QR; si no,
    con el de la app que la persona ya tiene, y ese codigo queda usado.

    Un codigo equivocado no lanza excepcion: se devuelve el motivo, para que quien llama
    confirme la transaccion y el fallo quede contado. Al quinto, el enlace deja de servir.
    Cada codigo equivocado queda en la bitacora como un intento de entrada rechazado, y el
    quinto dice que el enlace se cerro.
    """
    ahora = ahora or _ahora()
    fila = _enlace_vigente(conexion, token, ahora)
    configura = _configura_la_app(fila)
    if configura:
        guardado, donde = fila["secreto_propuesto"], cifrado.donde_del_enlace(fila["id"])
    else:
        guardado, donde = fila["secreto_dos_pasos"], cifrado.donde_del_usuario(fila["usuario_id"])
    secreto = None if guardado is None else _descifrado(guardado, donde)
    if secreto is None:
        # Al abrir el enlace de nuevo se propone otro secreto. El de una app que la persona
        # ya tiene, en cambio, solo lo arregla un enlace del administrador.
        raise UsuarioRechazado(
            "Falta configurar la app de autenticación: abre el enlace de nuevo." if configura else APP_ILEGIBLE
        )
    paso = paso_del_codigo(secreto, codigo or "", ahora)
    # El codigo de la app que la persona ya tiene se marca como usado en la misma consulta que
    # revisa si ya se uso. Si se revisara con lo que se leyo del enlace y se marcara despues,
    # una entrada con el mismo codigo, a la vez, abriria una sesion y este confirmaria el
    # enlace; y si la entrada usara un codigo mas nuevo, la marca retrocederia y ese codigo
    # volveria a servir.
    #
    # La marca va antes de confirmar el enlace, porque decide si se confirma, y es un UPDATE y
    # no usuario_con_candado. pedir_enlace toma los mismos dos al reves: el enlace al cerrar
    # los abiertos, y el usuario al anotar el nuevo, que apunta a el. El candado de
    # usuario_con_candado choca con ese, y los dos pedidos podrian quedar esperandose; el de
    # un UPDATE no.
    ya_usado = False
    if paso is not None and not configura:
        ya_usado = not almacen.anotar_paso_usado(conexion, fila["usuario_id"], paso)
    if paso is None or ya_usado:
        fallidos = almacen.anotar_codigo_fallido(conexion, fila["id"])
        cerrado = fallidos >= CODIGOS_FALLIDOS_POR_ENLACE
        if cerrado:
            almacen.cerrar_enlaces_de(conexion, fila["usuario_id"], ahora)
        motivo = "código de la app incorrecto en el enlace" if paso is None else "código de la app ya usado en el enlace"
        _rechazada(conexion, fila["usuario"], motivo + ("; el enlace se cerró" if cerrado else ""))
        if cerrado:
            return CodigoDelEnlace(rechazo=DEMASIADOS_CODIGOS, enlace_cerrado=True)
        return CodigoDelEnlace(rechazo=CODIGO_RECHAZADO if paso is None else CODIGO_YA_USADO)

    almacen.confirmar_codigo(conexion, fila["id"], ahora, paso)
    return CodigoDelEnlace()


def poner_clave_con_enlace(conexion, token, clave, ahora=None):
    """El segundo paso del enlace: pone la contraseña que la persona eligio, y el enlace deja
    de servir. Devuelve su usuario.

    Pide que el codigo de la app se haya confirmado hace menos de diez minutos; si toca
    configurar la app, queda configurada con ese codigo. Como cambiar_clave, desbloquea y
    cierra las sesiones abiertas. Si el enlace se mando al correo que tiene registrado, el
    correo queda verificado: lo abrio quien lo lee. Con una contraseña que no cumple, el
    enlace sigue sirviendo para intentar con otra.
    """
    ahora = ahora or _ahora()
    fila = _enlace_vigente(conexion, token, ahora)
    confirmado = fila["codigo_confirmado_en"]
    if confirmado is None or ahora - confirmado > VIGENCIA_DEL_CODIGO_CONFIRMADO:
        raise CodigoSinConfirmar(CODIGO_SIN_CONFIRMAR)
    problemas = problemas_de_la_clave(clave, fila["usuario"])
    if problemas:
        raise UsuarioRechazado(" ".join(problemas))

    configura = _configura_la_app(fila)
    para_ella = None
    if configura:
        # El secreto del codigo QR pasa a ser el de la persona: se descifra con el lugar del
        # enlace y se vuelve a cifrar con el de ella, antes de cambiar nada.
        guardado = fila["secreto_propuesto"]
        secreto = None if guardado is None else _descifrado(guardado, cifrado.donde_del_enlace(fila["id"]))
        if secreto is None:
            raise UsuarioRechazado("Falta configurar la app de autenticación: abre el enlace de nuevo.")
        para_ella = cifrado.cifrar(secreto, cifrado.donde_del_usuario(fila["usuario_id"]))
    almacen.cambiar_clave(conexion, fila["usuario_id"], _procesador.hash(clave))
    if para_ella is not None:
        almacen.poner_dos_pasos(conexion, fila["usuario_id"], para_ella, fila["paso_confirmado"])
    almacen.cerrar_sesiones_de(conexion, fila["usuario_id"], ahora)
    almacen.cerrar_enlaces_de(conexion, fila["usuario_id"], ahora)
    if fila["enviado_a"] is not None and fila["enviado_a"] == fila["correo"]:
        almacen.marcar_correo_verificado(conexion, fila["usuario_id"], ahora)
    auditoria.anotar(
        conexion, fila["usuario"], acciones.CLAVE_PUESTA_CON_ENLACE, f"usuario:{fila['usuario']}",
        {"tipo": fila["tipo"], "app": configura},
    )
    return fila["usuario"]


def mensaje_del_enlace(enlace):
    """El correo que lleva un enlace: a quien va, con que asunto y que dice."""
    vence = fecha_y_hora_en_chile(enlace.vence_en)
    if enlace.tipo == ACTIVACION:
        asunto = "KRISHNA: crea tu contraseña"
        texto = (
            f"Hola, {enlace.nombre}:\n\n"
            f"Tienes una cuenta nueva en {NOMBRE_DEL_SISTEMA}.\n\n"
            f"Tu usuario es: {enlace.usuario}\n\n"
            "Para entrar, primero crea tu contraseña en este enlace:\n\n"
            f"{enlace.direccion}\n\n"
            f"El enlace sirve una sola vez y vence el {vence}. Si vence, pide otro con "
            "«¿Olvidaste tu contraseña?» en la página de inicio de sesión.\n\n"
            "Si no esperabas este correo, ignóralo.\n"
        )
    else:
        asunto = "KRISHNA: cambia tu contraseña"
        texto = (
            f"Hola, {enlace.nombre}:\n\n"
            f"Se pidió cambiar la contraseña de tu usuario {enlace.usuario} en {NOMBRE_DEL_SISTEMA}.\n\n"
            "Si fuiste tú, pon la nueva en este enlace:\n\n"
            f"{enlace.direccion}\n\n"
            f"El enlace sirve una sola vez y vence el {vence}.\n\n"
            "Si no fuiste tú, ignora este correo: tu contraseña sigue siendo la misma.\n"
        )
    return Mensaje(para=enlace.correo, asunto=asunto, texto=texto)
