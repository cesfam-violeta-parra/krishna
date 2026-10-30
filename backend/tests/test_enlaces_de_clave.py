# Los enlaces para poner la contraseña. Quien crea un usuario le manda uno al correo, y
# quien olvido la suya, o la quiere cambiar, se pide otro. Un enlace sirve una vez y
# vence; en la base queda solo su huella; y pedir uno no dice si la cuenta existe.

import hashlib
import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from krishna.dominio.acceso import ACTIVACION, DIRECCION, RECUPERACION
from krishna.servicio.acceso import (
    ENTRADA_RECHAZADA,
    EnlaceQueNoSirve,
    UsuarioRechazado,
    anotar_envio,
    cambiar_clave,
    crear_usuario,
    desactivar,
    direccion_del_enlace,
    enlace_del_administrador,
    enlace_para_cambiarla,
    iniciar_sesion,
    mensaje_del_enlace,
    pedir_enlace,
    poner_clave_con_enlace,
    revisar_enlace,
    usuario_de_la_sesion,
)
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino. principal es una fixture de alla.
from test_comando_usuarios import CorreoDePrueba, token_de
from test_rutas_protegidas import principal  # noqa: F401

CLAVE = "una clave de prueba"
HOY = datetime(2026, 10, 30, 15, 0, tzinfo=UTC)


@pytest.fixture
def nueva(conexion):
    """Una directora recien creada, con correo y todavia sin contraseña."""
    crear_usuario(conexion, "directora", "Directora", DIRECCION, None, correo="directora@ejemplo.cl", quien="prueba")


@pytest.fixture
def con_clave(conexion):
    """Una directora que ya tiene contraseña y correo."""
    crear_usuario(conexion, "directora", "Directora", DIRECCION, CLAVE, correo="directora@ejemplo.cl", quien="prueba")


def token(enlace):
    return token_de(enlace.direccion)


def verificado(conexion, usuario="directora"):
    return conexion.execute(
        text("SELECT correo_verificado_en FROM nucleo.usuario WHERE usuario = :u"), {"u": usuario}
    ).scalar()


# --- Los enlaces, en el servicio --------------------------------------------------

def test_quien_todavia_no_pone_su_clave_no_puede_entrar(conexion, nueva):
    assert iniciar_sesion(conexion, "directora", "").rechazo == ENTRADA_RECHAZADA

    motivo = conexion.execute(text(
        "SELECT detalle->>'motivo' FROM nucleo.registro_auditoria"
        " WHERE accion = 'sesion_rechazada' ORDER BY id DESC LIMIT 1"
    )).scalar()
    assert motivo == "todavía no pone su contraseña"


def test_un_usuario_sin_clave_necesita_correo(conexion):
    with pytest.raises(UsuarioRechazado, match="Falta el correo"):
        crear_usuario(conexion, "directora", "Directora", DIRECCION, None, quien="prueba")


def test_el_enlace_sirve_una_sola_vez(conexion, nueva):
    enlace = enlace_del_administrador(conexion, "directora", quien="prueba")

    assert enlace.tipo == ACTIVACION
    assert revisar_enlace(conexion, token(enlace))["nombre"] == "Directora"
    assert poner_clave_con_enlace(conexion, token(enlace), CLAVE) == "directora"
    assert iniciar_sesion(conexion, "directora", CLAVE).rechazo is None

    with pytest.raises(EnlaceQueNoSirve):
        poner_clave_con_enlace(conexion, token(enlace), "otra clave cualquiera")


def test_el_enlace_del_administrador_vence_en_tres_dias(conexion, nueva):
    enlace = enlace_del_administrador(conexion, "directora", HOY, quien="prueba")

    assert revisar_enlace(conexion, token(enlace), HOY + timedelta(days=3, seconds=-1))
    with pytest.raises(EnlaceQueNoSirve):
        revisar_enlace(conexion, token(enlace), HOY + timedelta(days=3, seconds=1))


def test_en_la_base_queda_solo_la_huella(conexion, nueva):
    enlace = enlace_del_administrador(conexion, "directora", quien="prueba")

    [guardada] = conexion.execute(text("SELECT huella FROM nucleo.enlace_de_clave WHERE id = :id"), {"id": enlace.id})
    assert guardada.huella == hashlib.sha256(token(enlace).encode()).hexdigest()


def test_una_clave_que_no_cumple_no_gasta_el_enlace(conexion, nueva):
    enlace = enlace_del_administrador(conexion, "directora", quien="prueba")

    with pytest.raises(UsuarioRechazado, match="al menos 10"):
        poner_clave_con_enlace(conexion, token(enlace), "corta")

    poner_clave_con_enlace(conexion, token(enlace), CLAVE)
    assert iniciar_sesion(conexion, "directora", CLAVE).rechazo is None


def test_se_pide_con_el_usuario_o_con_el_correo(conexion, con_clave):
    por_usuario = pedir_enlace(conexion, " Directora ", HOY)
    por_correo = pedir_enlace(conexion, "DIRECTORA@ejemplo.cl", HOY + timedelta(minutes=3))

    assert por_usuario.tipo == por_correo.tipo == RECUPERACION
    assert por_correo.vence_en == HOY + timedelta(minutes=3, hours=1)
    # Sirve solo el ultimo que se pidio.
    with pytest.raises(EnlaceQueNoSirve):
        revisar_enlace(conexion, token(por_usuario), HOY + timedelta(minutes=4))
    assert revisar_enlace(conexion, token(por_correo), HOY + timedelta(minutes=4))


def test_pedir_un_enlace_no_da_nada_a_quien_no_corresponde(conexion, con_clave):
    crear_usuario(conexion, "sin-correo", "Sin correo", DIRECCION, CLAVE, quien="prueba")
    crear_usuario(conexion, "inactiva", "Inactiva", DIRECCION, None, correo="inactiva@ejemplo.cl", quien="prueba")
    desactivar(conexion, "inactiva", quien="prueba")

    assert pedir_enlace(conexion, "nadie", HOY) is None
    assert pedir_enlace(conexion, "nadie@ejemplo.cl", HOY) is None
    assert pedir_enlace(conexion, "sin-correo", HOY) is None
    assert pedir_enlace(conexion, "inactiva", HOY) is None


def test_entre_dos_pedidos_hay_que_esperar_dos_minutos(conexion, con_clave):
    assert pedir_enlace(conexion, "directora", HOY) is not None
    assert pedir_enlace(conexion, "directora", HOY + timedelta(minutes=1)) is None
    assert pedir_enlace(conexion, "directora", HOY + timedelta(minutes=2, seconds=1)) is not None


def test_el_correo_se_verifica_solo_si_el_enlace_llego_ahi(conexion, nueva):
    pasado_a_mano = enlace_del_administrador(conexion, "directora", quien="prueba")
    poner_clave_con_enlace(conexion, token(pasado_a_mano), CLAVE)
    assert verificado(conexion) is None

    por_correo = enlace_del_administrador(conexion, "directora", quien="prueba")
    anotar_envio(conexion, por_correo)
    poner_clave_con_enlace(conexion, token(por_correo), "otra clave cualquiera")
    assert verificado(conexion) is not None


def test_poner_la_clave_cierra_las_sesiones_y_desbloquea(conexion, con_clave):
    abierta = iniciar_sesion(conexion, "directora", CLAVE).token
    for _ in range(5):
        iniciar_sesion(conexion, "directora", "una clave equivocada")
    assert iniciar_sesion(conexion, "directora", CLAVE).rechazo is not None

    enlace = pedir_enlace(conexion, "directora")
    poner_clave_con_enlace(conexion, token(enlace), "la clave nueva de hoy")

    assert usuario_de_la_sesion(conexion, abierta) is None
    assert iniciar_sesion(conexion, "directora", "la clave nueva de hoy").rechazo is None


def test_desactivar_o_cambiar_la_clave_a_mano_cierra_los_enlaces(conexion, nueva):
    crear_usuario(conexion, "otra", "Otra", DIRECCION, None, correo="otra@ejemplo.cl", quien="prueba")
    de_la_directora = enlace_del_administrador(conexion, "directora", quien="prueba")
    de_la_otra = enlace_del_administrador(conexion, "otra", quien="prueba")

    desactivar(conexion, "directora", quien="prueba")
    cambiar_clave(conexion, "otra", CLAVE, quien="prueba")

    for enlace in (de_la_directora, de_la_otra):
        with pytest.raises(EnlaceQueNoSirve):
            revisar_enlace(conexion, token(enlace))
    with pytest.raises(UsuarioRechazado, match="desactivado"):
        enlace_del_administrador(conexion, "directora", quien="prueba")


def test_quien_esta_adentro_se_pide_un_enlace_a_su_correo(conexion, con_clave):
    adentro = usuario_de_la_sesion(conexion, iniciar_sesion(conexion, "directora", CLAVE).token)

    enlace = enlace_para_cambiarla(conexion, adentro, HOY)

    assert enlace.correo == "directora@ejemplo.cl" and enlace.tipo == RECUPERACION
    with pytest.raises(UsuarioRechazado, match="hace un momento"):
        enlace_para_cambiarla(conexion, adentro, HOY + timedelta(minutes=1))


def test_sin_correo_no_hay_enlace_para_cambiarla(conexion):
    crear_usuario(conexion, "sin-correo", "Sin correo", DIRECCION, CLAVE, quien="prueba")
    adentro = usuario_de_la_sesion(conexion, iniciar_sesion(conexion, "sin-correo", CLAVE).token)

    with pytest.raises(UsuarioRechazado, match="No tienes un correo"):
        enlace_para_cambiarla(conexion, adentro)


def test_los_dos_correos_dicen_lo_que_tienen_que_decir(conexion, nueva):
    activacion = mensaje_del_enlace(enlace_del_administrador(conexion, "directora", HOY, quien="prueba"))
    poner_clave_con_enlace(conexion, token_de(activacion.texto), CLAVE, HOY + timedelta(minutes=1))
    recuperacion = mensaje_del_enlace(pedir_enlace(conexion, "directora", HOY + timedelta(minutes=5)))

    assert activacion.asunto == "KRISHNA: crea tu contraseña"
    assert "Tu usuario es: directora" in activacion.texto
    assert "KRISHNA — Plataforma de Gobernanza de Indicadores para la APS" in activacion.texto
    assert recuperacion.asunto == "KRISHNA: cambia tu contraseña"
    assert "Si no fuiste tú, ignora este correo" in recuperacion.texto
    assert re.search(r"vence el \d+ de \w+ a las \d\d:\d\d", recuperacion.texto)


def test_el_token_va_despues_del_numeral(monkeypatch):
    monkeypatch.setenv("KRISHNA_URL", "http://parra.chillan.ubiobio.cl:8006/")

    assert direccion_del_enlace("abc") == "http://parra.chillan.ubiobio.cl:8006/#/clave/abc"


# --- Las rutas --------------------------------------------------------------------

@pytest.fixture
def buzon(principal, monkeypatch):  # noqa: F811
    """Por donde el servicio manda los correos durante la prueba."""
    buzon = CorreoDePrueba()
    monkeypatch.setattr(principal, "correo", buzon)
    return buzon


def test_olvido_responde_igual_exista_o_no_la_cuenta(principal, buzon, con_clave):  # noqa: F811
    cliente = TestClient(principal.app)

    existe = cliente.post("/clave/olvido", json={"usuario": "directora"})
    no_existe = cliente.post("/clave/olvido", json={"usuario": "nadie"})

    assert existe.status_code == no_existe.status_code == 202
    assert existe.json() == no_existe.json()
    [mensaje] = buzon.mandados
    assert mensaje.para == "directora@ejemplo.cl"


def test_sin_correo_configurado_olvido_lo_dice(principal, monkeypatch, con_clave):  # noqa: F811
    monkeypatch.setattr(principal, "correo", None)

    respuesta = TestClient(principal.app).post("/clave/olvido", json={"usuario": "directora"})

    assert respuesta.status_code == 503
    assert "todavía no tiene cómo mandar correos" in respuesta.json()["detail"]


def test_con_el_enlace_del_correo_se_pone_la_clave_y_se_entra(principal, buzon, conexion, nueva):  # noqa: F811
    cliente = TestClient(principal.app)
    cliente.post("/clave/olvido", json={"usuario": "directora@ejemplo.cl"})
    enlace = token_de(buzon.mandados[0].texto)

    revisado = cliente.post("/clave/enlace", json={"token": enlace})
    puesta = cliente.post("/clave/nueva", json={"token": enlace, "clave": CLAVE})

    assert revisado.status_code == 200
    assert revisado.json()["usuario"] == "directora" and revisado.json()["tipo"] == ACTIVACION
    assert puesta.status_code == 200 and puesta.json() == {"usuario": "directora"}
    assert cliente.post("/sesion", json={"usuario": "directora", "clave": CLAVE}).status_code == 200
    assert verificado(conexion) is not None


def test_un_enlace_que_no_sirve_responde_410(principal, buzon):  # noqa: F811
    cliente = TestClient(principal.app)

    revisado = cliente.post("/clave/enlace", json={"token": "inventado"})
    puesta = cliente.post("/clave/nueva", json={"token": "inventado", "clave": CLAVE})

    assert revisado.status_code == puesta.status_code == 410
    assert "ya no sirve" in revisado.json()["detail"]


def test_una_clave_corta_responde_422_y_el_enlace_sigue_sirviendo(principal, buzon, nueva):  # noqa: F811
    cliente = TestClient(principal.app)
    cliente.post("/clave/olvido", json={"usuario": "directora"})
    enlace = token_de(buzon.mandados[0].texto)

    corta = cliente.post("/clave/nueva", json={"token": enlace, "clave": "corta"})
    buena = cliente.post("/clave/nueva", json={"token": enlace, "clave": CLAVE})

    assert corta.status_code == 422 and "al menos 10" in corta.json()["detail"]
    assert buena.status_code == 200


def test_cambiar_mi_clave_manda_el_enlace_a_mi_correo(principal, buzon, con_clave):  # noqa: F811
    cliente = TestClient(principal.app)
    sesion = cliente.post("/sesion", json={"usuario": "directora", "clave": CLAVE})

    pedido = cliente.post("/clave/cambio")
    otra_vez = cliente.post("/clave/cambio")

    assert sesion.json()["correo"] == "directora@ejemplo.cl"
    assert pedido.status_code == 202 and pedido.json()["correo"] == "directora@ejemplo.cl"
    assert otra_vez.status_code == 409
    [mensaje] = buzon.mandados
    assert mensaje.asunto == "KRISHNA: cambia tu contraseña"


def test_cambiar_mi_clave_sin_correo_registrado_lo_dice(principal, buzon, conexion):  # noqa: F811
    crear_usuario(conexion, "sin-correo", "Sin correo", DIRECCION, CLAVE, quien="prueba")
    cliente = TestClient(principal.app)
    cliente.post("/sesion", json={"usuario": "sin-correo", "clave": CLAVE})

    respuesta = cliente.post("/clave/cambio")

    assert respuesta.status_code == 409
    assert "No tienes un correo registrado" in respuesta.json()["detail"]
