# Los correos que KRISHNA manda: hoy, solo los enlaces para poner la contraseña.
#
# Es un adaptador de salida, como planilla.py: aqui solo se entrega el mensaje, que llega
# ya escrito desde servicio. Hay dos:
#
#   CorreoSMTP       lo manda por un servidor de correo: el de la institucion, o una
#                    cuenta creada para KRISHNA. Siempre cifrado: por el puerto 465 desde
#                    el comienzo, y por cualquier otro con STARTTLS. Un servidor que no
#                    sepa cifrar no recibe nada, porque el enlace sirve para entrar.
#   CorreoEnCarpeta  lo deja como archivo .eml en una carpeta. Es para programar y probar
#                    sin mandar correos de verdad; un .eml se abre con cualquier lector.
#
# Cual se usa lo dice el entorno (correo_configurado). Si no dice nada, KRISHNA no manda
# correos: el comando de usuarios muestra el enlace, y se pasa a mano.

import os
import re
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

from krishna.dominio.puertos import CorreoNoEnviado

# Cuanto se espera al servidor antes de darlo por perdido.
ESPERA_DEL_SERVIDOR = 20
PUERTO_CIFRADO_DESDE_EL_COMIENZO = 465


def _armar(mensaje, remitente):
    correo = EmailMessage()
    correo["From"] = remitente
    correo["To"] = mensaje.para
    correo["Subject"] = mensaje.asunto
    correo["Date"] = formatdate(localtime=True)
    correo["Message-ID"] = make_msgid()
    correo.set_content(mensaje.texto)
    return correo


class CorreoSMTP:
    def __init__(self, servidor, puerto, usuario, clave, remitente):
        self.servidor = servidor
        self.puerto = puerto
        self.usuario = usuario
        self.clave = clave
        self.remitente = remitente

    def enviar(self, mensaje):
        cifrado = ssl.create_default_context()
        try:
            if self.puerto == PUERTO_CIFRADO_DESDE_EL_COMIENZO:
                conexion = smtplib.SMTP_SSL(self.servidor, self.puerto, timeout=ESPERA_DEL_SERVIDOR, context=cifrado)
            else:
                conexion = smtplib.SMTP(self.servidor, self.puerto, timeout=ESPERA_DEL_SERVIDOR)
            with conexion:
                if self.puerto != PUERTO_CIFRADO_DESDE_EL_COMIENZO:
                    conexion.starttls(context=cifrado)
                if self.usuario:
                    conexion.login(self.usuario, self.clave)
                conexion.send_message(_armar(mensaje, self.remitente))
        except (OSError, smtplib.SMTPException) as error:
            raise CorreoNoEnviado(f"el servidor {self.servidor}:{self.puerto} respondió «{error}»") from error


class CorreoEnCarpeta:
    def __init__(self, carpeta, remitente):
        self.carpeta = Path(carpeta)
        self.remitente = remitente

    def enviar(self, mensaje):
        # El nombre lleva la hora y a quien va, para encontrar el ultimo de una persona.
        para = re.sub(r"[^a-z0-9@._-]", "_", mensaje.para.lower())
        archivo = self.carpeta / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{para}.eml"
        try:
            self.carpeta.mkdir(parents=True, exist_ok=True)
            archivo.write_bytes(bytes(_armar(mensaje, self.remitente)))
        except OSError as error:
            raise CorreoNoEnviado(f"no se pudo escribir en {self.carpeta}: {error}") from error


def correo_configurado():
    """El correo que dice el entorno, o None si no dice ninguno.

    KRISHNA_CORREO_SERVIDOR y los demas KRISHNA_CORREO_ arman uno de verdad, y
    KRISHNA_CORREO_CARPETA, uno de prueba. Si estan los dos, manda el de verdad.
    """
    servidor = os.environ.get("KRISHNA_CORREO_SERVIDOR", "").strip()
    remitente = os.environ.get("KRISHNA_CORREO_REMITENTE", "").strip()
    if servidor:
        usuario = os.environ.get("KRISHNA_CORREO_USUARIO", "").strip()
        return CorreoSMTP(
            servidor,
            int(os.environ.get("KRISHNA_CORREO_PUERTO") or 587),
            usuario,
            os.environ.get("KRISHNA_CORREO_CLAVE", ""),
            remitente or usuario,
        )
    carpeta = os.environ.get("KRISHNA_CORREO_CARPETA", "").strip()
    if carpeta:
        return CorreoEnCarpeta(carpeta, remitente or "KRISHNA <krishna@localhost>")
    return None
