# El secreto de la app de autenticacion se guarda cifrado.
#
# KRISHNA lo necesita tal cual para calcular el codigo, asi que no puede quedar solo su
# huella, como la contraseña. Cifrado con una clave que no vive en la base, quien lea las
# tablas —con una inyeccion de SQL o con un respaldo que salga de parra— no tiene el
# segundo paso de nadie. Quien tenga la cuenta de parra o ejecute codigo en el servicio si
# lo tiene, porque ahi esta la clave.
#
# AES-256-GCM cifra y ademas nota cualquier cambio. Cada secreto lleva atado el lugar donde
# se guarda —tabla, columna y fila—: copiado a otra fila no se puede leer, y uno escrito a
# mano en la base, sin la clave, tampoco.
#
# La clave son 32 bytes al azar, escritos en hexadecimal en KRISHNA_CLAVE_DOS_PASOS. En
# parra la crea el despliegue en el .env, como la del rol de la base. Si se pierde, los
# secretos guardados ya no se pueden leer: cada persona necesita un enlace del
# administrador, que le configura la app de nuevo.
#
# Se descifra solo donde se calcula un codigo, y no al leer la fila: asi el resto de lo que
# se hace con un usuario, como mandarle ese enlace, funciona aunque su secreto no se pueda
# leer.

import base64
import binascii
import os
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# Va al comienzo de cada secreto cifrado. Si algun dia cambia la forma de cifrar, la
# version dice como leer cada uno.
VERSION = "v1:"
_LARGO_DEL_NONCE = 12


class ClaveFaltante(Exception):
    """KRISHNA_CLAVE_DOS_PASOS no esta, o no son 32 bytes en hexadecimal."""


class SecretoIlegible(Exception):
    """Un secreto guardado que no se puede descifrar: la clave cambio, lo copiaron de otra
    fila o lo escribieron a mano en la base."""


def _clave():
    escrita = os.environ.get("KRISHNA_CLAVE_DOS_PASOS", "").strip()
    if not escrita:
        raise ClaveFaltante("Falta KRISHNA_CLAVE_DOS_PASOS, la clave que cifra el secreto de la app de autenticacion.")
    try:
        clave = bytes.fromhex(escrita)
    except ValueError:
        clave = b""
    if len(clave) != 32:
        raise ClaveFaltante("KRISHNA_CLAVE_DOS_PASOS tiene que tener 64 caracteres hexadecimales: 32 bytes.")
    return clave


def donde_del_usuario(usuario_id):
    """El lugar del secreto de la app que una persona ya configuro."""
    return f"nucleo.usuario.secreto_dos_pasos:{usuario_id}"


def donde_del_enlace(enlace_id):
    """El lugar del secreto que muestra el codigo QR de un enlace."""
    return f"nucleo.enlace_de_clave.secreto_propuesto:{enlace_id}"


def cifrar(secreto, donde):
    """El secreto listo para guardarlo en ese lugar. Cada vez sale distinto."""
    nonce = secrets.token_bytes(_LARGO_DEL_NONCE)
    cifrado = AESGCM(_clave()).encrypt(nonce, secreto.encode("ascii"), donde.encode("utf-8"))
    return VERSION + base64.urlsafe_b64encode(nonce + cifrado).decode("ascii")


def descifrar(guardado, donde):
    """El secreto tal cual, desde lo guardado en ese lugar. Lo que no se cifro con esta
    clave y para ese lugar no se lee: lanza SecretoIlegible, tambien si esta sin cifrar."""
    if not guardado.startswith(VERSION):
        raise SecretoIlegible(f"El secreto de {donde} no esta cifrado.")
    try:
        crudo = base64.urlsafe_b64decode(guardado[len(VERSION):].encode("ascii"))
        nonce, cifrado = crudo[:_LARGO_DEL_NONCE], crudo[_LARGO_DEL_NONCE:]
        return AESGCM(_clave()).decrypt(nonce, cifrado, donde.encode("utf-8")).decode("ascii")
    except (InvalidTag, binascii.Error, ValueError) as error:
        raise SecretoIlegible(f"El secreto de {donde} no se puede descifrar con esta clave.") from error
