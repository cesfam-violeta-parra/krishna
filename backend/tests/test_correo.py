# Los dos adaptadores del correo, sin mandar nada de verdad: el de la carpeta escribe un
# archivo que se puede leer, y el de SMTP habla con un servidor de mentira.

import email
from email import policy
import smtplib

import pytest

from krishna.dominio.puertos import CorreoNoEnviado, Mensaje
from krishna.salida.correo import CorreoEnCarpeta, CorreoSMTP, correo_configurado

MENSAJE = Mensaje(para="mperez@ejemplo.cl", asunto="KRISHNA: crea tu contraseña", texto="Hola, María:\n\nTu usuario…")


class ServidorDeMentira:
    """Hace de smtplib.SMTP y de SMTP_SSL: anota lo que se le pide, en orden."""

    abiertos = []

    def __init__(self, servidor, puerto, timeout=None, context=None):
        self.pasos = [f"abrir {servidor}:{puerto}" + (" cifrado" if context else "")]
        ServidorDeMentira.abiertos.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.pasos.append("cerrar")

    def starttls(self, context=None):
        self.pasos.append("starttls")

    def login(self, usuario, _clave):
        self.pasos.append(f"entrar como {usuario}")

    def send_message(self, mensaje):
        self.pasos.append(f"mandar a {mensaje['To']}: {mensaje['Subject']}")


class ServidorQueRechaza(ServidorDeMentira):
    def login(self, usuario, _clave):
        raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")


@pytest.fixture
def servidor(monkeypatch):
    ServidorDeMentira.abiertos = []
    monkeypatch.setattr(smtplib, "SMTP", ServidorDeMentira)
    monkeypatch.setattr(smtplib, "SMTP_SSL", ServidorDeMentira)
    return ServidorDeMentira.abiertos


def test_en_la_carpeta_queda_un_correo_que_se_puede_leer(tmp_path):
    CorreoEnCarpeta(tmp_path / "correos", "KRISHNA <krishna@localhost>").enviar(MENSAJE)

    [archivo] = (tmp_path / "correos").glob("*.eml")
    leido = email.message_from_bytes(archivo.read_bytes(), policy=policy.default)
    assert archivo.name.endswith("-mperez@ejemplo.cl.eml")
    assert leido["To"] == "mperez@ejemplo.cl" and leido["Subject"] == "KRISHNA: crea tu contraseña"
    assert leido.get_content().startswith("Hola, María:")


def test_por_el_puerto_587_se_cifra_antes_de_entrar(servidor):
    CorreoSMTP("smtp.ejemplo.cl", 587, "krishna@ejemplo.cl", "clave", "KRISHNA <krishna@ejemplo.cl>").enviar(MENSAJE)

    [abierto] = servidor
    assert abierto.pasos == [
        "abrir smtp.ejemplo.cl:587",
        "starttls",
        "entrar como krishna@ejemplo.cl",
        "mandar a mperez@ejemplo.cl: KRISHNA: crea tu contraseña",
        "cerrar",
    ]


def test_por_el_puerto_465_va_cifrado_desde_el_comienzo(servidor):
    CorreoSMTP("smtp.ejemplo.cl", 465, "krishna@ejemplo.cl", "clave", "krishna@ejemplo.cl").enviar(MENSAJE)

    [abierto] = servidor
    assert abierto.pasos[0] == "abrir smtp.ejemplo.cl:465 cifrado"
    assert "starttls" not in abierto.pasos


def test_si_el_servidor_rechaza_la_cuenta_se_dice_por_que(monkeypatch):
    monkeypatch.setattr(smtplib, "SMTP", ServidorQueRechaza)

    with pytest.raises(CorreoNoEnviado, match="Username and Password not accepted"):
        CorreoSMTP("smtp.ejemplo.cl", 587, "krishna@ejemplo.cl", "mala", "krishna@ejemplo.cl").enviar(MENSAJE)


def test_el_entorno_dice_que_correo_se_usa(monkeypatch, tmp_path):
    for nombre in ("SERVIDOR", "PUERTO", "USUARIO", "CLAVE", "REMITENTE", "CARPETA"):
        monkeypatch.delenv(f"KRISHNA_CORREO_{nombre}", raising=False)
    assert correo_configurado() is None

    monkeypatch.setenv("KRISHNA_CORREO_CARPETA", str(tmp_path))
    assert isinstance(correo_configurado(), CorreoEnCarpeta)

    monkeypatch.setenv("KRISHNA_CORREO_SERVIDOR", "smtp.ejemplo.cl")
    monkeypatch.setenv("KRISHNA_CORREO_USUARIO", "krishna@ejemplo.cl")
    de_verdad = correo_configurado()
    assert isinstance(de_verdad, CorreoSMTP)
    assert (de_verdad.puerto, de_verdad.remitente) == (587, "krishna@ejemplo.cl")
