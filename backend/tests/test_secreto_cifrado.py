# El secreto de la app de autenticacion se guarda cifrado (servicio/cifrado.py).
#
# Primero el cifrado solo, sin base. Despues en la base: que lo guardado no sea el secreto,
# que uno copiado de otra cuenta o escrito a mano no abra nada, que con otra clave la salida
# sea un enlace del administrador, y la migracion que cifra los que ya habia.

import base64
import importlib.util
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import text

from krishna.dominio.acceso import DIRECCION
from krishna.dominio.dos_pasos import codigo_en
from krishna.servicio import cifrado
from krishna.servicio.acceso import (
    APP_ILEGIBLE,
    ENTRADA_RECHAZADA,
    CodigoSinConfirmar,
    UsuarioRechazado,
    confirmar_codigo,
    crear_usuario,
    enlace_del_administrador,
    iniciar_sesion,
    pedir_enlace,
    poner_clave_con_enlace,
    revisar_enlace,
)
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino.
from test_comando_usuarios import entra, poner_con_la_app, token_de

MIGRACION = Path(__file__).parents[1] / "migraciones" / "versions" / "b5d9e3a7c214_secreto_de_la_app_cifrado.py"
CLAVE = "una clave de prueba"
HOY = datetime(2026, 11, 10, 15, 0, tzinfo=UTC)
UN_MINUTO = timedelta(minutes=1)
# Otra clave valida, como si se hubiera perdido la del .env y el despliegue hubiera creado otra.
OTRA_CLAVE = "fedcba9876543210" * 4
# Un secreto como los que arma dominio/dos_pasos.py: veinte bytes en base32.
SECRETO = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"


# --- El cifrado, sin base ----------------------------------------------------------

def test_lo_cifrado_se_lee_igual():
    guardado = cifrado.cifrar(SECRETO, cifrado.donde_del_usuario(7))

    assert guardado.startswith("v1:")
    assert SECRETO not in guardado
    assert cifrado.descifrar(guardado, cifrado.donde_del_usuario(7)) == SECRETO


def test_cada_vez_sale_distinto():
    """Asi no se puede saber, mirando la base, si dos personas tienen el mismo secreto."""
    primero = cifrado.cifrar(SECRETO, "un lugar")
    segundo = cifrado.cifrar(SECRETO, "un lugar")

    assert primero != segundo


def test_en_otro_lugar_no_se_lee():
    """Un secreto copiado a la fila de otra persona no le sirve a ella."""
    guardado = cifrado.cifrar(SECRETO, cifrado.donde_del_usuario(7))

    with pytest.raises(cifrado.SecretoIlegible):
        cifrado.descifrar(guardado, cifrado.donde_del_usuario(8))


def test_con_otra_clave_no_se_lee(monkeypatch):
    guardado = cifrado.cifrar(SECRETO, "un lugar")
    monkeypatch.setenv("KRISHNA_CLAVE_DOS_PASOS", OTRA_CLAVE)

    with pytest.raises(cifrado.SecretoIlegible):
        cifrado.descifrar(guardado, "un lugar")


def test_un_cambio_en_lo_guardado_se_nota():
    crudo = bytearray(base64.urlsafe_b64decode(cifrado.cifrar(SECRETO, "un lugar")[3:]))
    crudo[-1] ^= 1

    with pytest.raises(cifrado.SecretoIlegible):
        cifrado.descifrar("v1:" + base64.urlsafe_b64encode(bytes(crudo)).decode(), "un lugar")


@pytest.mark.parametrize("guardado", [SECRETO, "v1:", "v1:no-es-base64!", "v1:" + "A" * 8])
def test_lo_que_no_se_cifro_aqui_no_se_acepta(guardado):
    """Ni un secreto escrito tal cual en la base, ni algo cualquiera con la version adelante."""
    with pytest.raises(cifrado.SecretoIlegible):
        cifrado.descifrar(guardado, "un lugar")


def test_sin_clave_dice_cual_falta(monkeypatch):
    monkeypatch.delenv("KRISHNA_CLAVE_DOS_PASOS")

    with pytest.raises(cifrado.ClaveFaltante, match="KRISHNA_CLAVE_DOS_PASOS"):
        cifrado.cifrar(SECRETO, "un lugar")


@pytest.mark.parametrize("escrita", ["corta", "0123456789abcdef", "z" * 64])
def test_una_clave_mal_escrita_no_se_usa(escrita, monkeypatch):
    monkeypatch.setenv("KRISHNA_CLAVE_DOS_PASOS", escrita)

    with pytest.raises(cifrado.ClaveFaltante):
        cifrado.cifrar(SECRETO, "un lugar")


# --- En la base ----------------------------------------------------------------------

@pytest.fixture
def dos_con_la_app(conexion):
    """Dos personas que ya configuraron su app con un enlace del administrador. Devuelve el
    secreto que quedo en la app de cada una."""
    secretos = {}
    for usuario in ("directora", "subdirectora"):
        crear_usuario(
            conexion, usuario, usuario.capitalize(), DIRECCION, None, correo=f"{usuario}@ejemplo.cl", quien="prueba"
        )
        enlace = enlace_del_administrador(conexion, usuario, HOY, quien="prueba")
        secretos[usuario] = poner_con_la_app(conexion, token_de(enlace.direccion), CLAVE, HOY)
    return secretos


def guardado(conexion, usuario):
    """El id de una persona y lo que hay en la base en lugar de su secreto."""
    return tuple(conexion.execute(
        text("SELECT id, secreto_dos_pasos FROM nucleo.usuario WHERE usuario = :usuario"), {"usuario": usuario}
    ).one())


def propuesto(conexion, enlace_id):
    return conexion.execute(
        text("SELECT secreto_propuesto FROM nucleo.enlace_de_clave WHERE id = :id"), {"id": enlace_id}
    ).scalar()


def poner_a_mano(conexion, usuario, valor):
    """Lo que haria quien pudiera escribir en la base."""
    conexion.execute(
        text("UPDATE nucleo.usuario SET secreto_dos_pasos = :valor WHERE usuario = :usuario"),
        {"valor": valor, "usuario": usuario},
    )


def test_en_la_base_queda_cifrado_y_se_entra_igual(conexion, dos_con_la_app):
    usuario_id, valor = guardado(conexion, "directora")
    secreto = dos_con_la_app["directora"]

    assert valor.startswith("v1:")
    assert secreto not in valor
    assert cifrado.descifrar(valor, cifrado.donde_del_usuario(usuario_id)) == secreto
    assert entra(conexion, "directora", CLAVE, secreto, HOY + UN_MINUTO)


def test_el_del_codigo_qr_tambien_queda_cifrado(conexion):
    crear_usuario(conexion, "directora", "Directora", DIRECCION, None, correo="directora@ejemplo.cl", quien="prueba")
    enlace = enlace_del_administrador(conexion, "directora", HOY, quien="prueba")
    token = token_de(enlace.direccion)

    secreto = revisar_enlace(conexion, token, HOY)["app"]["secreto"].replace(" ", "")

    assert propuesto(conexion, enlace.id).startswith("v1:")
    assert secreto not in propuesto(conexion, enlace.id)
    # Recargar la pagina muestra el mismo secreto: se descifra el que quedo guardado.
    assert revisar_enlace(conexion, token, HOY)["app"]["secreto"].replace(" ", "") == secreto


def test_un_secreto_copiado_de_otra_cuenta_no_abre_nada(conexion, dos_con_la_app):
    """Quien pudiera escribir en la base no le pone a otra persona el secreto de su app."""
    poner_a_mano(conexion, "subdirectora", guardado(conexion, "directora")[1])
    luego = HOY + UN_MINUTO

    entrada = iniciar_sesion(conexion, "subdirectora", CLAVE, luego, codigo=codigo_en(dos_con_la_app["directora"], luego))

    assert (entrada.rechazo, entrada.token) == (APP_ILEGIBLE, None)


def test_un_secreto_escrito_a_mano_no_abre_nada(conexion, dos_con_la_app):
    """Y el aviso lo ve solo quien escribio bien la contraseña."""
    poner_a_mano(conexion, "directora", SECRETO)
    luego = HOY + UN_MINUTO

    entrada = iniciar_sesion(conexion, "directora", CLAVE, luego, codigo=codigo_en(SECRETO, luego))

    assert (entrada.rechazo, entrada.token) == (APP_ILEGIBLE, None)
    assert iniciar_sesion(conexion, "directora", "otra clave cualquiera", luego).rechazo == ENTRADA_RECHAZADA


def test_con_otra_clave_la_salida_es_un_enlace_del_administrador(conexion, dos_con_la_app, monkeypatch):
    """Si se pierde la clave, los secretos guardados ya no se leen. El enlace del
    administrador no necesita leerlos: configura la app de nuevo, con la clave nueva."""
    monkeypatch.setenv("KRISHNA_CLAVE_DOS_PASOS", OTRA_CLAVE)
    luego = HOY + UN_MINUTO
    viejo = dos_con_la_app["directora"]
    assert iniciar_sesion(conexion, "directora", CLAVE, luego, codigo=codigo_en(viejo, luego)).rechazo == APP_ILEGIBLE

    enlace = enlace_del_administrador(conexion, "directora", luego, quien="prueba")
    nuevo = poner_con_la_app(conexion, token_de(enlace.direccion), CLAVE, luego)

    assert entra(conexion, "directora", CLAVE, nuevo, luego + UN_MINUTO)


def test_con_otra_clave_el_enlace_pedido_por_una_misma_manda_al_administrador(conexion, dos_con_la_app, monkeypatch):
    """Ese enlace pide el codigo de la app que la persona ya tiene, y su secreto no se lee."""
    monkeypatch.setenv("KRISHNA_CLAVE_DOS_PASOS", OTRA_CLAVE)
    luego = HOY + timedelta(minutes=5)
    token = token_de(pedir_enlace(conexion, "directora", luego).direccion)

    assert revisar_enlace(conexion, token, luego)["dos_pasos"] == "pedir_codigo"
    with pytest.raises(UsuarioRechazado, match="administrador"):
        confirmar_codigo(conexion, token, codigo_en(dos_con_la_app["directora"], luego), luego)


def test_si_el_del_codigo_qr_no_se_lee_se_propone_otro_y_hay_que_confirmarlo(conexion, monkeypatch):
    """Un codigo confirmado con el secreto anterior no sirve para dejar puesto el nuevo."""
    crear_usuario(conexion, "directora", "Directora", DIRECCION, None, correo="directora@ejemplo.cl", quien="prueba")
    token = token_de(enlace_del_administrador(conexion, "directora", HOY, quien="prueba").direccion)
    primero = revisar_enlace(conexion, token, HOY)["app"]["secreto"].replace(" ", "")
    assert confirmar_codigo(conexion, token, codigo_en(primero, HOY), HOY).rechazo is None

    monkeypatch.setenv("KRISHNA_CLAVE_DOS_PASOS", OTRA_CLAVE)
    segundo = revisar_enlace(conexion, token, HOY)["app"]["secreto"].replace(" ", "")

    assert segundo != primero
    with pytest.raises(CodigoSinConfirmar):
        poner_clave_con_enlace(conexion, token, CLAVE, HOY)


# --- La migracion que cifra los que ya habia ------------------------------------------

@pytest.fixture(scope="module")
def migracion():
    especificacion = importlib.util.spec_from_file_location("migracion_del_secreto", MIGRACION)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def test_la_migracion_cifra_los_que_estaban_tal_cual(conexion, dos_con_la_app, migracion):
    usuario_id, _ = guardado(conexion, "directora")
    poner_a_mano(conexion, "directora", SECRETO)
    enlace = enlace_del_administrador(conexion, "subdirectora", HOY + UN_MINUTO, quien="prueba")
    conexion.execute(
        text("UPDATE nucleo.enlace_de_clave SET secreto_propuesto = :valor WHERE id = :id"),
        {"valor": SECRETO, "id": enlace.id},
    )
    de_la_subdirectora = guardado(conexion, "subdirectora")

    migracion.cifrar_los_secretos(conexion)

    assert cifrado.descifrar(guardado(conexion, "directora")[1], cifrado.donde_del_usuario(usuario_id)) == SECRETO
    assert cifrado.descifrar(propuesto(conexion, enlace.id), cifrado.donde_del_enlace(enlace.id)) == SECRETO
    # Lo que ya estaba cifrado no se toca.
    assert guardado(conexion, "subdirectora") == de_la_subdirectora
    assert entra(conexion, "directora", CLAVE, SECRETO, HOY + 2 * UN_MINUTO)


def test_correr_la_migracion_dos_veces_no_cambia_nada(conexion, dos_con_la_app, migracion):
    antes = guardado(conexion, "directora")

    migracion.cifrar_los_secretos(conexion)

    assert guardado(conexion, "directora") == antes


def test_la_vuelta_atras_los_deja_tal_cual(conexion, dos_con_la_app, migracion):
    migracion.descifrar_los_secretos(conexion)

    assert guardado(conexion, "directora")[1] == dos_con_la_app["directora"]


def test_sin_clave_la_migracion_se_detiene(conexion, dos_con_la_app, migracion, monkeypatch):
    """Si siguiera, dejaria secretos que el servicio no sabria leer."""
    poner_a_mano(conexion, "directora", SECRETO)
    monkeypatch.delenv("KRISHNA_CLAVE_DOS_PASOS")

    with pytest.raises(RuntimeError, match="KRISHNA_CLAVE_DOS_PASOS"):
        migracion.cifrar_los_secretos(conexion)


def test_sin_secretos_que_cifrar_la_migracion_no_pide_la_clave(conexion, migracion, monkeypatch):
    """Una base nueva, como la del CI, migra aunque no haya clave."""
    monkeypatch.delenv("KRISHNA_CLAVE_DOS_PASOS")

    migracion.cifrar_los_secretos(conexion)
