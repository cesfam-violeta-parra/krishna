# La app de autenticacion de los usuarios de prueba.
#
# Nadie entra sin la app (servicio/acceso.py, RF20), asi que toda prueba que entra la
# necesita. Las que no tratan de los dos pasos se la dejan configurada en la base, como a
# quien ya escaneo el codigo QR, y entran con el codigo que mostraria la app en ese momento.
# Las que tratan de configurarla usan el enlace, como la persona (test_comando_usuarios.py).

from datetime import UTC, datetime

from krishna.almacen import acceso as almacen
from krishna.dominio.acceso import usuario_escrito
from krishna.dominio.dos_pasos import codigo_en
from krishna.servicio import cifrado

# El mismo para todos: cada usuario lo guarda cifrado con su propio lugar, como en parra.
SECRETO = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"


def dejar_la_app(conexion, *usuarios):
    """Les deja configurada la app, sin ningun codigo usado todavia."""
    for usuario in usuarios:
        usuario_id = almacen.usuario(conexion, usuario_escrito(usuario))["id"]
        guardado = cifrado.cifrar(SECRETO, cifrado.donde_del_usuario(usuario_id))
        almacen.poner_dos_pasos(conexion, usuario_id, guardado, None)


def codigo_de_la_app(momento=None):
    """El codigo que muestra la app en ese momento. Sin momento, el de ahora: el que pide el
    servicio cuando se entra por la API."""
    return codigo_en(SECRETO, momento or datetime.now(UTC))
