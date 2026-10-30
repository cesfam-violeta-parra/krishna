# El codigo de la app de autenticacion, sin base de datos. Los valores de referencia son
# los del RFC 6238 (apendice B, SHA1): con seis digitos, son los ultimos seis de cada uno.

import base64
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from krishna.dominio.dos_pasos import (
    codigo_en,
    direccion_para_la_app,
    paso_del_codigo,
    paso_en,
    secreto_nuevo,
    secreto_para_leer,
)

SECRETO_DEL_RFC = base64.b32encode(b"12345678901234567890").decode()
HOY = datetime(2026, 10, 30, 15, 0, 10, tzinfo=UTC)


@pytest.mark.parametrize("segundos, codigo", [
    (59, "287082"),
    (1111111109, "081804"),
    (1111111111, "050471"),
    (1234567890, "005924"),
    (2000000000, "279037"),
    (20000000000, "353130"),
])
def test_el_codigo_es_el_del_rfc(segundos, codigo):
    assert codigo_en(SECRETO_DEL_RFC, datetime.fromtimestamp(segundos, UTC)) == codigo


def test_se_acepta_el_codigo_de_al_lado_porque_los_relojes_no_van_exactos():
    secreto = secreto_nuevo()
    antes = codigo_en(secreto, HOY - timedelta(seconds=30))
    despues = codigo_en(secreto, HOY + timedelta(seconds=30))

    assert paso_del_codigo(secreto, codigo_en(secreto, HOY), HOY) == paso_en(HOY)
    assert paso_del_codigo(secreto, antes, HOY) == paso_en(HOY) - 1
    assert paso_del_codigo(secreto, despues, HOY) == paso_en(HOY) + 1


def test_uno_de_hace_dos_minutos_no_sirve():
    secreto = secreto_nuevo()
    viejo = codigo_en(secreto, HOY - timedelta(minutes=2))

    if viejo not in {codigo_en(secreto, HOY + timedelta(seconds=corrido)) for corrido in (-30, 0, 30)}:
        assert paso_del_codigo(secreto, viejo, HOY) is None


@pytest.mark.parametrize("escrito", ["", "12345", "1234567", "12a456", "１２３４５６"])
def test_lo_que_no_son_seis_digitos_no_es_un_codigo(escrito):
    assert paso_del_codigo(secreto_nuevo(), escrito, HOY) is None


def test_los_espacios_no_cuentan():
    secreto = secreto_nuevo()
    codigo = codigo_en(secreto, HOY)

    assert paso_del_codigo(secreto, f" {codigo[:3]} {codigo[3:]} ", HOY) == paso_en(HOY)


def test_cada_secreto_es_distinto_y_se_lee_en_grupos_de_cuatro():
    uno, otro = secreto_nuevo(), secreto_nuevo()

    assert uno != otro
    assert len(uno) == 32 and base64.b32decode(uno)
    assert secreto_para_leer(uno).split() == [uno[i:i + 4] for i in range(0, 32, 4)]


def test_el_codigo_qr_dice_krishna_y_el_usuario():
    direccion = urlparse(direccion_para_la_app("JBSWY3DPEHPK3PXP", "aortiz"))
    datos = parse_qs(direccion.query)

    assert direccion.scheme == "otpauth" and direccion.netloc == "totp"
    assert direccion.path == "/KRISHNA%3Aaortiz"
    assert datos["secret"] == ["JBSWY3DPEHPK3PXP"] and datos["issuer"] == ["KRISHNA"]
    assert datos["digits"] == ["6"] and datos["period"] == ["30"]
