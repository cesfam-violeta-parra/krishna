# Crear y administrar los usuarios de KRISHNA desde la terminal.
#
# Uso:  python -m krishna.comandos.usuarios crear USUARIO --rol ROL --nombre "NOMBRE"
#       python -m krishna.comandos.usuarios clave USUARIO
#       python -m krishna.comandos.usuarios desactivar USUARIO
#       python -m krishna.comandos.usuarios listar
#
# Los roles son: direccion, referente, informacion_para_la_gestion,
# gestion_estrategica y administrador.
#
# La contraseña se pide aparte y sin mostrarla, dos veces. Nunca va en la linea del
# comando: ahi quedaria guardada en el historial de la terminal.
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
from krishna.dominio.acceso import NOMBRE_DEL_ROL, ROLES
from krishna.servicio.acceso import UsuarioRechazado, cambiar_clave, crear_usuario, desactivar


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

    crear = ordenes.add_parser("crear", help="crea un usuario")
    crear.add_argument("usuario")
    crear.add_argument("--rol", required=True, choices=sorted(ROLES))
    crear.add_argument("--nombre", required=True, help="nombre de la persona, entre comillas")

    ordenes.add_parser("clave", help="cambia la contraseña y desbloquea").add_argument("usuario")
    ordenes.add_parser("desactivar", help="no deja entrar mas y cierra sus sesiones").add_argument("usuario")
    ordenes.add_parser("listar", help="muestra todos los usuarios")
    return lector.parse_args(argv)


def ejecutar(motor, argv, pedir=getpass):
    """Hace lo pedido y devuelve las lineas que lo cuentan. Separado de main para probarlo."""
    argumentos = _argumentos(argv)

    if argumentos.orden == "listar":
        with motor.connect() as conexion:
            filas = almacen.usuarios(conexion)
        if not filas:
            return ["Todavía no hay usuarios."]
        return [
            f"  {f['usuario']:<28} {NOMBRE_DEL_ROL[f['rol']]:<32} {f['nombre']}"
            + ("" if f["activo"] else "  (desactivado)")
            for f in filas
        ]

    if argumentos.orden == "desactivar":
        with motor.begin() as conexion:
            desactivar(conexion, argumentos.usuario, datetime.now(UTC), quien=quien_en_la_terminal())
        return [f"Usuario {argumentos.usuario} desactivado. Sus sesiones abiertas se cerraron."]

    clave = pedir_clave_dos_veces(pedir)
    with motor.begin() as conexion:
        if argumentos.orden == "crear":
            crear_usuario(
                conexion, argumentos.usuario, argumentos.nombre, argumentos.rol, clave, quien=quien_en_la_terminal()
            )
            return [f"Usuario {argumentos.usuario.strip().lower()} creado como {NOMBRE_DEL_ROL[argumentos.rol]}."]
        cambiar_clave(conexion, argumentos.usuario, clave, quien=quien_en_la_terminal())
        return [f"Contraseña de {argumentos.usuario} cambiada."]


def main():
    load_dotenv()
    motor = create_engine(os.environ["KRISHNA_BD_URL"])
    try:
        for linea in ejecutar(motor, sys.argv[1:]):
            print(linea)
    except (UsuarioRechazado, ClaveNoCoincide) as motivo:
        sys.exit(f"No se hizo nada: {motivo}")


if __name__ == "__main__":
    main()
