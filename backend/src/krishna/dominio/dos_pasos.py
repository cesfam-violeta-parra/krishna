# El segundo paso al entrar: el codigo de seis digitos de una app de autenticacion, como
# Google Authenticator o Microsoft Authenticator. Es el TOTP del RFC 6238.
#
# La app y KRISHNA comparten un secreto, que la app recibe una sola vez al escanear un
# codigo QR. Con ese secreto y la hora, los dos calculan el mismo numero, que cambia cada
# treinta segundos. Quien sabe la contraseña pero no tiene el telefono no puede entrar.
#
# Se acepta tambien el codigo de los treinta segundos anteriores y el de los siguientes,
# porque el reloj del telefono y el del servidor nunca van exactos. Cada codigo sirve una
# vez: quien lo vio por encima del hombro no lo puede repetir. Eso lo lleva quien llama,
# con el ultimo paso que se uso.

import base64
import hashlib
import hmac
import secrets
import struct
from urllib.parse import quote

SEGUNDOS_POR_CODIGO = 30
DIGITOS = 6
# Cuantos pasos de treinta segundos antes y despues del de ahora se aceptan.
TOLERANCIA = 1
# Como aparece KRISHNA en la lista de cuentas de la app.
EMISOR = "KRISHNA"


def secreto_nuevo() -> str:
    """Veinte bytes al azar, en base32: la forma en que las apps leen el secreto."""
    return base64.b32encode(secrets.token_bytes(20)).decode()


def paso_en(momento) -> int:
    """El numero del tramo de treinta segundos en que cae un momento."""
    return int(momento.timestamp()) // SEGUNDOS_POR_CODIGO


def codigo_del_paso(secreto: str, paso: int) -> str:
    resumen = hmac.new(base64.b32decode(secreto), struct.pack(">Q", paso), hashlib.sha1).digest()
    desde = resumen[-1] & 0x0F
    numero = struct.unpack(">I", resumen[desde:desde + 4])[0] & 0x7FFFFFFF
    return str(numero % 10**DIGITOS).zfill(DIGITOS)


def codigo_en(secreto: str, momento) -> str:
    """El codigo que muestra la app en ese momento."""
    return codigo_del_paso(secreto, paso_en(momento))


def paso_del_codigo(secreto: str, codigo: str, momento) -> int | None:
    """El paso al que corresponde un codigo escrito, o None si no es ninguno de los que
    valen ahora. Los espacios no cuentan: algunas apps muestran «123 456»."""
    escrito = "".join(codigo.split())
    if len(escrito) != DIGITOS or not (escrito.isascii() and escrito.isdigit()):
        return None
    ahora = paso_en(momento)
    for paso in range(ahora - TOLERANCIA, ahora + TOLERANCIA + 1):
        if hmac.compare_digest(codigo_del_paso(secreto, paso), escrito):
            return paso
    return None


def direccion_para_la_app(secreto: str, usuario: str) -> str:
    """Lo que lleva el codigo QR. La app lo lee y queda configurada, con el nombre de
    KRISHNA y el del usuario."""
    etiqueta = quote(f"{EMISOR}:{usuario}")
    return (
        f"otpauth://totp/{etiqueta}?secret={secreto}&issuer={EMISOR}"
        f"&algorithm=SHA1&digits={DIGITOS}&period={SEGUNDOS_POR_CODIGO}"
    )


def secreto_para_leer(secreto: str) -> str:
    """El secreto en grupos de cuatro, para escribirlo a mano si no se puede escanear."""
    return " ".join(secreto[i:i + 4] for i in range(0, len(secreto), 4))
