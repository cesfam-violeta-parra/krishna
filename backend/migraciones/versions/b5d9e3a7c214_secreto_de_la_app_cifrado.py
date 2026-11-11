"""secreto de la app cifrado: el de cada usuario y el que muestra el codigo QR de un enlace

Revision ID: b5d9e3a7c214
Revises: c1f4a8e26d37
Create Date: 2026-11-10 15:00:00.000000

"""
import base64
import os
import secrets
from typing import Sequence, Union

from alembic import op
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import text


# revision identifiers, used by Alembic.
revision: str = 'b5d9e3a7c214'
down_revision: Union[str, Sequence[str], None] = 'c1f4a8e26d37'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# El secreto de la app de autenticacion estaba tal cual en la base. Desde aqui se guarda
# cifrado con AES-256-GCM y la clave de KRISHNA_CLAVE_DOS_PASOS, que vive en el .env y no en
# la base (krishna/servicio/cifrado.py). Esta migracion cifra los que ya habia, en las dos
# columnas donde se guardan; la vuelta atras los deja tal cual otra vez.
#
# Las dos necesitan la clave si hay algun secreto, y sin ella se detienen: no pueden dejar
# la base con secretos que el servicio no sabria leer. El despliegue crea la clave en el
# .env antes de migrar.
#
# La forma de cifrar se escribe aqui de nuevo, en vez de importarla del sistema: una
# migracion tiene que seguir haciendo lo mismo aunque el sistema cambie despues.
# tests/test_secreto_cifrado.py revisa que lo de aqui y lo del servicio se entiendan.

VERSION = "v1:"
LARGO_DEL_NONCE = 12


def _clave():
    escrita = os.environ.get("KRISHNA_CLAVE_DOS_PASOS", "").strip()
    try:
        clave = bytes.fromhex(escrita)
    except ValueError:
        clave = b""
    if len(clave) != 32:
        raise RuntimeError(
            "Hay secretos de la app que cifrar o descifrar, y para eso hace falta KRISHNA_CLAVE_DOS_PASOS, "
            "de 64 caracteres hexadecimales. El despliegue la crea en el .env antes de migrar."
        )
    return clave


def _cifrar(clave, secreto, donde):
    nonce = secrets.token_bytes(LARGO_DEL_NONCE)
    cifrado = AESGCM(clave).encrypt(nonce, secreto.encode("ascii"), donde.encode("utf-8"))
    return VERSION + base64.urlsafe_b64encode(nonce + cifrado).decode("ascii")


def _descifrar(clave, guardado, donde):
    crudo = base64.urlsafe_b64decode(guardado[len(VERSION):].encode("ascii"))
    nonce, cifrado = crudo[:LARGO_DEL_NONCE], crudo[LARGO_DEL_NONCE:]
    return AESGCM(clave).decrypt(nonce, cifrado, donde.encode("utf-8")).decode("ascii")


def _de_los_usuarios(conexion, cifrados):
    return conexion.execute(
        text(
            "SELECT id, secreto_dos_pasos FROM nucleo.usuario"
            " WHERE secreto_dos_pasos IS NOT NULL AND (secreto_dos_pasos LIKE 'v1:%') = :cifrados"
        ),
        {"cifrados": cifrados},
    ).all()


def _de_los_enlaces(conexion, cifrados):
    return conexion.execute(
        text(
            "SELECT id, secreto_propuesto FROM nucleo.enlace_de_clave"
            " WHERE secreto_propuesto IS NOT NULL AND (secreto_propuesto LIKE 'v1:%') = :cifrados"
        ),
        {"cifrados": cifrados},
    ).all()


def _reemplazar(conexion, usuarios, enlaces, cambiar):
    """Escribe cambiar(clave, valor, lugar) en cada secreto. Sin ninguno, no pide la clave."""
    if not usuarios and not enlaces:
        return
    clave = _clave()
    for usuario_id, valor in usuarios:
        conexion.execute(
            text("UPDATE nucleo.usuario SET secreto_dos_pasos = :valor WHERE id = :id"),
            {"valor": cambiar(clave, valor, f"nucleo.usuario.secreto_dos_pasos:{usuario_id}"), "id": usuario_id},
        )
    for enlace_id, valor in enlaces:
        conexion.execute(
            text("UPDATE nucleo.enlace_de_clave SET secreto_propuesto = :valor WHERE id = :id"),
            {"valor": cambiar(clave, valor, f"nucleo.enlace_de_clave.secreto_propuesto:{enlace_id}"), "id": enlace_id},
        )


def cifrar_los_secretos(conexion):
    """Cifra los secretos que estan tal cual. Los que ya estan cifrados no se tocan, asi que
    correrla dos veces no cambia nada."""
    _reemplazar(conexion, _de_los_usuarios(conexion, False), _de_los_enlaces(conexion, False), _cifrar)


def descifrar_los_secretos(conexion):
    """Deja tal cual los secretos cifrados, para volver a la version anterior."""
    _reemplazar(conexion, _de_los_usuarios(conexion, True), _de_los_enlaces(conexion, True), _descifrar)


def upgrade() -> None:
    cifrar_los_secretos(op.get_bind())


def downgrade() -> None:
    descifrar_los_secretos(op.get_bind())
