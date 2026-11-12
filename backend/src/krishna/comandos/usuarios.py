# Crear y administrar los usuarios de KRISHNA desde la terminal.
#
# Uso:  python -m krishna.comandos.usuarios crear USUARIO --rol ROL --nombre "NOMBRE" --correo CORREO
#       python -m krishna.comandos.usuarios correo USUARIO CORREO
#       python -m krishna.comandos.usuarios enlace USUARIO
#       python -m krishna.comandos.usuarios unidad USUARIO "Curso de Vida"
#       python -m krishna.comandos.usuarios clave USUARIO
#       python -m krishna.comandos.usuarios rol USUARIO ROL
#       python -m krishna.comandos.usuarios renombrar USUARIO NUEVO
#       python -m krishna.comandos.usuarios nombre USUARIO "NOMBRE"
#       python -m krishna.comandos.usuarios desactivar USUARIO
#       python -m krishna.comandos.usuarios eliminar USUARIO
#       python -m krishna.comandos.usuarios listar
#
# Los roles son: direccion, referente, informacion_para_la_gestion,
# gestion_estrategica y administrador.
#
# Crear un usuario no le pone contraseña: le manda a su correo un enlace para que ponga
# la suya y configure su app de autenticacion, y el enlace vence en tres dias. «enlace» le
# manda otro, si se le vencio, si olvido la contraseña y no puede pedirlo el mismo, o si
# perdio el telefono: con ese enlace vuelve a configurar la app. Si KRISHNA no tiene como
# mandar correos, o el correo no sale, el enlace se muestra aqui, para pasarselo por otro
# medio.
#
# Un referente ve solo los indicadores de su unidad, y sin unidad no ve ninguno: despues
# de crearlo hay que asignarsela con «unidad». Sin nombre de unidad, se la quita.
#
# «clave» le pone una contraseña a mano, cuando no hay otra salida. Se pide aparte y sin
# mostrarla, dos veces. Nunca va en la linea del comando: ahi quedaria guardada en el
# historial de la terminal. Solo a quien ya configuro su app: sin ella nadie entra, y a
# quien no la tiene lo que le sirve es «enlace».
#
# «rol» le cambia el rol y cierra sus sesiones. «renombrar» le cambia el usuario con que
# entra, y «nombre», el de la persona; lo demas sigue igual. «eliminar» borra solo a quien
# nunca registro nada, y pide escribir el usuario de nuevo antes; a quien registro algo se
# lo desactiva, porque su nombre tiene que seguir en lo que hizo.
#
# Mientras no exista la pantalla de usuarios, asi se crea el primer administrador en
# parra, y asi se crean los demas.

import argparse
import os
import sys
from datetime import UTC, datetime
from getpass import getpass

from dotenv import load_dotenv
from sqlalchemy import create_engine

from krishna.almacen import acceso as almacen
from krishna.comandos.firma import quien_en_la_terminal
from krishna.comun.tiempo import fecha_y_hora_en_chile
from krishna.dominio.acceso import NOMBRE_DEL_ROL, REFERENTE, ROLES, correo_escrito, usuario_escrito
from krishna.dominio.puertos import CorreoNoEnviado
from krishna.salida.correo import correo_configurado
from krishna.servicio.acceso import (
    UsuarioRechazado,
    anotar_envio,
    asignar_unidad,
    cambiar_clave,
    cambiar_nombre,
    cambiar_rol,
    crear_usuario,
    desactivar,
    eliminar_usuario,
    enlace_del_administrador,
    exigir_la_app,
    mensaje_del_enlace,
    poner_correo,
    que_se_puede_eliminar,
    renombrar_usuario,
)


class ClaveNoCoincide(Exception):
    pass


def pedir_clave_dos_veces(pedir=getpass):
    clave = pedir("Contraseña (no se ve al escribir): ")
    if pedir("Repítela: ") != clave:
        raise ClaveNoCoincide("Las dos contraseñas no coinciden. No se cambió nada.")
    return clave


def _argumentos(argv):
    lector = argparse.ArgumentParser(prog="python -m krishna.comandos.usuarios")
    ordenes = lector.add_subparsers(dest="orden", required=True)

    crear = ordenes.add_parser("crear", help="crea un usuario y le manda el enlace para poner su contraseña")
    crear.add_argument("usuario")
    crear.add_argument("--rol", required=True, choices=sorted(ROLES))
    crear.add_argument("--nombre", required=True, help="nombre de la persona, entre comillas")
    crear.add_argument("--correo", required=True, help="a donde le llega el enlace")

    correo = ordenes.add_parser("correo", help="le pone o le cambia el correo a un usuario")
    correo.add_argument("usuario")
    correo.add_argument("correo")

    ordenes.add_parser("enlace", help="le manda un enlace nuevo para poner su contraseña").add_argument("usuario")

    unidad = ordenes.add_parser("unidad", help="asigna la unidad de un usuario, o se la quita")
    unidad.add_argument("usuario")
    unidad.add_argument("unidad", nargs="?", help="como la escribe el catalogo, entre comillas")

    ordenes.add_parser("clave", help="le pone una contraseña a mano y lo desbloquea").add_argument("usuario")

    rol = ordenes.add_parser("rol", help="le cambia el rol y cierra sus sesiones")
    rol.add_argument("usuario")
    rol.add_argument("rol", choices=sorted(ROLES))

    renombrar = ordenes.add_parser("renombrar", help="le cambia el usuario con que entra")
    renombrar.add_argument("usuario")
    renombrar.add_argument("nuevo")

    nombre = ordenes.add_parser("nombre", help="le cambia el nombre de la persona")
    nombre.add_argument("usuario")
    nombre.add_argument("nombre", help="entre comillas")

    ordenes.add_parser("desactivar", help="no deja entrar mas y cierra sus sesiones").add_argument("usuario")
    ordenes.add_parser("eliminar", help="borra a quien nunca registro nada").add_argument("usuario")
    ordenes.add_parser("listar", help="muestra todos los usuarios")
    return lector.parse_args(argv)


def _estado(fila):
    """Lo que hay que saber de un usuario ademas de quien es: su unidad, su correo, si ya
    puede entrar y si entra en dos pasos."""
    partes = [fila["unidad"]] if fila["unidad"] else []
    if fila["correo"] is None:
        partes.append("sin correo")
    else:
        partes.append(fila["correo"] + ("" if fila["correo_verificado_en"] else " (sin verificar)"))
    if fila["clave"] is None:
        partes.append("todavía no pone su contraseña")
    elif fila["secreto_dos_pasos"] is None:
        partes.append("sin app de autenticación")
    return "  · ".join(partes)


def _mandar(motor, correo, enlace):
    """Manda el enlace a su correo. Si no se puede, lo deja aqui para pasarlo a mano."""
    vence = fecha_y_hora_en_chile(enlace.vence_en)
    if enlace.correo is None:
        motivo = f"{enlace.usuario} no tiene correo registrado."
    elif correo is None:
        motivo = "KRISHNA todavía no tiene cómo mandar correos."
    else:
        try:
            correo.enviar(mensaje_del_enlace(enlace))
        except CorreoNoEnviado as error:
            motivo = f"El correo no salió: {error}."
        else:
            with motor.begin() as conexion:
                anotar_envio(conexion, enlace)
            return [f"Se mandó a {enlace.correo} el enlace para poner la contraseña. Vence el {vence}."]
    return [
        motivo,
        f"Pásale este enlace por otro medio. Sirve una sola vez y vence el {vence}:",
        f"  {enlace.direccion}",
    ]


def ejecutar(motor, argv, pedir=getpass, correo=None, preguntar=input):
    """Hace lo pedido y devuelve las lineas que lo cuentan. Separado de main para probarlo.

    correo es por donde salen los enlaces; sin correo, se muestran en las lineas. preguntar
    es como se le pide a quien corre el comando que confirme lo que no tiene vuelta atras.
    """
    argumentos = _argumentos(argv)
    quien = quien_en_la_terminal()

    if argumentos.orden == "listar":
        with motor.connect() as conexion:
            filas = almacen.usuarios(conexion)
        if not filas:
            return ["Todavía no hay usuarios."]
        return [
            f"  {f['usuario']:<28} {NOMBRE_DEL_ROL[f['rol']]:<32} {f['nombre']}  · {_estado(f)}"
            + ("" if f["activo"] else "  (desactivado)")
            for f in filas
        ]

    if argumentos.orden == "crear":
        with motor.begin() as conexion:
            crear_usuario(
                conexion, argumentos.usuario, argumentos.nombre, argumentos.rol, None,
                correo=argumentos.correo, quien=quien,
            )
            enlace = enlace_del_administrador(conexion, argumentos.usuario, quien=quien)
        creado = f"Usuario {enlace.usuario} creado como {NOMBRE_DEL_ROL[argumentos.rol]}."
        return [creado] + _mandar(motor, correo, enlace)

    if argumentos.orden == "correo":
        with motor.begin() as conexion:
            poner_correo(conexion, argumentos.usuario, argumentos.correo, quien=quien)
        return [
            f"El correo de {usuario_escrito(argumentos.usuario)} queda en {correo_escrito(argumentos.correo)}.",
            "Queda sin verificar hasta que use un enlace que le llegue ahí.",
        ]

    if argumentos.orden == "enlace":
        with motor.begin() as conexion:
            enlace = enlace_del_administrador(conexion, argumentos.usuario, quien=quien)
        return _mandar(motor, correo, enlace)

    if argumentos.orden == "unidad":
        with motor.begin() as conexion:
            asignar_unidad(conexion, argumentos.usuario, argumentos.unidad, quien=quien)
        if argumentos.unidad:
            return [f"{argumentos.usuario} queda en la unidad {argumentos.unidad.strip()}."]
        return [f"{argumentos.usuario} queda sin unidad."]

    if argumentos.orden == "desactivar":
        with motor.begin() as conexion:
            desactivar(conexion, argumentos.usuario, datetime.now(UTC), quien=quien)
        return [f"Usuario {argumentos.usuario} desactivado. Sus sesiones abiertas se cerraron."]

    if argumentos.orden == "eliminar":
        # Se revisa antes de preguntar: no se pide confirmar algo que despues se rechaza.
        with motor.connect() as conexion:
            fila = que_se_puede_eliminar(conexion, argumentos.usuario)
        escrito = preguntar(f"Para eliminar a {fila['usuario']} ({fila['nombre']}), escribe su usuario de nuevo: ")
        if usuario_escrito(escrito) != fila["usuario"]:
            raise UsuarioRechazado("El usuario escrito no coincide.")
        with motor.begin() as conexion:
            eliminar_usuario(conexion, fila["usuario"], quien=quien)
        return [f"Usuario {fila['usuario']} eliminado."]

    if argumentos.orden == "rol":
        with motor.begin() as conexion:
            cambiar_rol(conexion, argumentos.usuario, argumentos.rol, quien=quien)
        lineas = [f"{usuario_escrito(argumentos.usuario)} queda como {NOMBRE_DEL_ROL[argumentos.rol]}. "
                  "Sus sesiones abiertas se cerraron."]
        with motor.connect() as conexion:
            fila = almacen.usuario(conexion, usuario_escrito(argumentos.usuario))
        if argumentos.rol == REFERENTE and fila["unidad"] is None:
            lineas.append("Todavía no tiene unidad: asígnasela con «unidad», o no verá ningún indicador.")
        return lineas

    if argumentos.orden == "renombrar":
        with motor.begin() as conexion:
            renombrar_usuario(conexion, argumentos.usuario, argumentos.nuevo, quien=quien)
        return [
            f"{usuario_escrito(argumentos.usuario)} ahora entra como {usuario_escrito(argumentos.nuevo)}. "
            "Su correo, su contraseña y su app siguen iguales."
        ]

    if argumentos.orden == "nombre":
        with motor.begin() as conexion:
            cambiar_nombre(conexion, argumentos.usuario, argumentos.nombre, quien=quien)
        return [f"El nombre de {usuario_escrito(argumentos.usuario)} queda en «{argumentos.nombre.strip()}»."]

    # Antes de pedir la contraseña: sin la app no le serviria, y se escribiria dos veces para nada.
    with motor.connect() as conexion:
        exigir_la_app(conexion, argumentos.usuario)
    clave = pedir_clave_dos_veces(pedir)
    with motor.begin() as conexion:
        cambiar_clave(conexion, argumentos.usuario, clave, quien=quien)
    return [f"Contraseña de {argumentos.usuario} cambiada."]


def main():
    load_dotenv()
    motor = create_engine(os.environ["KRISHNA_BD_URL"])
    try:
        for linea in ejecutar(motor, sys.argv[1:], correo=correo_configurado()):
            print(linea)
    except (UsuarioRechazado, ClaveNoCoincide) as motivo:
        sys.exit(f"No se hizo nada: {motivo}")


if __name__ == "__main__":
    main()
