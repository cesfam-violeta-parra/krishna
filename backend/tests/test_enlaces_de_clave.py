# Los enlaces para poner la contraseña. Quien crea un usuario le manda uno al correo, y
# quien olvido la suya, o la quiere cambiar, se pide otro. Un enlace sirve una vez y
# vence; en la base queda solo su huella; pedir uno no dice si la cuenta existe; y entre
# un pedido y otro hay una espera, y en 24 horas un tope.
#
# Con el enlace se configura la app de autenticacion, y desde ahi se entra en dos pasos:
# la contraseña y el codigo de la app. Las pruebas calculan el codigo como lo haria la
# app, con el secreto del codigo QR y la hora que se le pasa a cada funcion.

import hashlib
import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from krishna.almacen.auditoria import registros
from krishna.dominio import auditoria as acciones
from krishna.dominio.acceso import ACTIVACION, DIRECCION, RECUPERACION
from krishna.dominio.dos_pasos import codigo_del_paso, codigo_en, paso_en
from krishna.servicio.acceso import (
    BLOQUEADO,
    CODIGO_RECHAZADO,
    CODIGO_YA_USADO,
    DEMASIADOS_CODIGOS,
    ENTRADA_RECHAZADA,
    CodigoSinConfirmar,
    EnlaceQueNoSirve,
    UsuarioRechazado,
    anotar_envio,
    cambiar_clave,
    confirmar_codigo,
    crear_usuario,
    desactivar,
    direccion_del_enlace,
    enlace_del_administrador,
    enlace_para_cambiarla,
    iniciar_sesion,
    mensaje_del_enlace,
    pedir_enlace,
    poner_clave_con_enlace,
    que_se_puede_eliminar,
    revisar_enlace,
    usuario_de_la_sesion,
)
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino. principal es una fixture de alla.
from app_de_prueba import codigo_de_la_app, dejar_la_app
from test_comando_usuarios import CorreoDePrueba, entra, poner_con_la_app, token_de
from test_rutas_protegidas import principal  # noqa: F401

CLAVE = "una clave de prueba"
HOY = datetime(2026, 10, 30, 15, 0, tzinfo=UTC)
UN_MINUTO = timedelta(minutes=1)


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


def uno_equivocado(secreto, momento):
    """Un codigo de seis digitos que no es ninguno de los que valen en ese momento."""
    validos = {codigo_del_paso(secreto, paso_en(momento) + corrido) for corrido in (-1, 0, 1)}
    return next(codigo for codigo in ("000000", "111111", "222222", "333333") if codigo not in validos)


def con_la_app(conexion, momento=HOY):
    """La directora recien creada pone su contraseña y configura la app con el enlace del
    administrador. Devuelve el secreto que quedo en su app."""
    enlace = enlace_del_administrador(conexion, "directora", momento, quien="prueba")
    return poner_con_la_app(conexion, token(enlace), CLAVE, momento)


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
    enlace = enlace_del_administrador(conexion, "directora", HOY, quien="prueba")

    assert enlace.tipo == ACTIVACION
    assert revisar_enlace(conexion, token(enlace), HOY)["nombre"] == "Directora"
    secreto = poner_con_la_app(conexion, token(enlace), CLAVE, HOY)
    assert entra(conexion, "directora", CLAVE, secreto, HOY + UN_MINUTO)

    with pytest.raises(EnlaceQueNoSirve):
        poner_clave_con_enlace(conexion, token(enlace), "otra clave cualquiera", HOY + UN_MINUTO)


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
    enlace = enlace_del_administrador(conexion, "directora", HOY, quien="prueba")
    secreto = revisar_enlace(conexion, token(enlace), HOY)["app"]["secreto"].replace(" ", "")
    confirmar_codigo(conexion, token(enlace), codigo_en(secreto, HOY), HOY)

    with pytest.raises(UsuarioRechazado, match="al menos 10"):
        poner_clave_con_enlace(conexion, token(enlace), "corta", HOY)

    poner_clave_con_enlace(conexion, token(enlace), CLAVE, HOY)
    assert entra(conexion, "directora", CLAVE, secreto, HOY + UN_MINUTO)


def test_la_contraseña_va_despues_del_codigo(conexion, nueva):
    enlace = enlace_del_administrador(conexion, "directora", HOY, quien="prueba")
    secreto = revisar_enlace(conexion, token(enlace), HOY)["app"]["secreto"].replace(" ", "")

    with pytest.raises(CodigoSinConfirmar):
        poner_clave_con_enlace(conexion, token(enlace), CLAVE, HOY)
    assert confirmar_codigo(conexion, token(enlace), codigo_en(secreto, HOY), HOY).rechazo is None
    # Confirmado el codigo hay diez minutos; despues hay que escribir otro.
    with pytest.raises(CodigoSinConfirmar):
        poner_clave_con_enlace(conexion, token(enlace), CLAVE, HOY + timedelta(minutes=10, seconds=1))
    assert poner_clave_con_enlace(conexion, token(enlace), CLAVE, HOY + 9 * UN_MINUTO) == "directora"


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


def test_en_24_horas_se_piden_a_lo_mas_cinco_enlaces(conexion, con_clave):
    pedidos = [pedir_enlace(conexion, "directora", HOY + n * 3 * UN_MINUTO) for n in range(6)]

    assert [pedido is not None for pedido in pedidos] == [True] * 5 + [False]
    # El sexto pedido no cerro el quinto enlace, que sigue sirviendo.
    assert revisar_enlace(conexion, token(pedidos[4]), HOY + 16 * UN_MINUTO)
    # A las 24 horas del primero, ese deja de contar y se puede pedir otro.
    assert pedir_enlace(conexion, "directora", HOY + timedelta(days=1)) is not None


def test_los_del_administrador_no_cuentan_para_el_tope_y_siempre_se_mandan(conexion, con_clave):
    for n in range(5):
        enlace_del_administrador(conexion, "directora", HOY + n * 3 * UN_MINUTO, quien="prueba")

    propios = [pedir_enlace(conexion, "directora", HOY + n * 3 * UN_MINUTO) for n in range(5, 11)]
    del_administrador = enlace_del_administrador(conexion, "directora", HOY + 33 * UN_MINUTO, quien="prueba")

    assert [propio is not None for propio in propios] == [True] * 5 + [False]
    assert revisar_enlace(conexion, token(del_administrador), HOY + 34 * UN_MINUTO)


def test_el_correo_se_verifica_solo_si_el_enlace_llego_ahi(conexion, nueva):
    pasado_a_mano = enlace_del_administrador(conexion, "directora", HOY, quien="prueba")
    poner_con_la_app(conexion, token(pasado_a_mano), CLAVE, HOY)
    assert verificado(conexion) is None

    por_correo = enlace_del_administrador(conexion, "directora", HOY + UN_MINUTO, quien="prueba")
    anotar_envio(conexion, por_correo)
    poner_con_la_app(conexion, token(por_correo), "otra clave cualquiera", HOY + UN_MINUTO)
    assert verificado(conexion) is not None


def test_poner_la_clave_cierra_las_sesiones_y_desbloquea(conexion, con_clave):
    abierta = iniciar_sesion(conexion, "directora", CLAVE, HOY).token
    for _ in range(5):
        iniciar_sesion(conexion, "directora", "una clave equivocada", HOY)
    # Bloqueada: ni la contraseña buena entra, y la respuesta no lo dice.
    assert iniciar_sesion(conexion, "directora", CLAVE, HOY).rechazo == ENTRADA_RECHAZADA

    enlace = pedir_enlace(conexion, "directora", HOY)
    secreto = poner_con_la_app(conexion, token(enlace), "la clave nueva de hoy", HOY)

    assert usuario_de_la_sesion(conexion, abierta, HOY + UN_MINUTO) is None
    assert entra(conexion, "directora", "la clave nueva de hoy", secreto, HOY + UN_MINUTO)


def test_desactivar_o_cambiar_la_clave_a_mano_cierra_los_enlaces(conexion, nueva):
    crear_usuario(conexion, "otra", "Otra", DIRECCION, None, correo="otra@ejemplo.cl", quien="prueba")
    dejar_la_app(conexion, "otra")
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
    dejar_la_app(conexion, "directora")
    entrada = iniciar_sesion(conexion, "directora", CLAVE, codigo=codigo_de_la_app())
    adentro = usuario_de_la_sesion(conexion, entrada.token)

    enlace = enlace_para_cambiarla(conexion, adentro, HOY)

    assert enlace.correo == "directora@ejemplo.cl" and enlace.tipo == RECUPERACION
    with pytest.raises(UsuarioRechazado, match="hace un momento"):
        enlace_para_cambiarla(conexion, adentro, HOY + timedelta(minutes=1))


def test_sin_correo_no_hay_enlace_para_cambiarla(conexion):
    crear_usuario(conexion, "sin-correo", "Sin correo", DIRECCION, CLAVE, quien="prueba")
    dejar_la_app(conexion, "sin-correo")
    entrada = iniciar_sesion(conexion, "sin-correo", CLAVE, codigo=codigo_de_la_app())
    adentro = usuario_de_la_sesion(conexion, entrada.token)

    with pytest.raises(UsuarioRechazado, match="No tienes un correo"):
        enlace_para_cambiarla(conexion, adentro)


def test_los_dos_correos_dicen_lo_que_tienen_que_decir(conexion, nueva):
    activacion = mensaje_del_enlace(enlace_del_administrador(conexion, "directora", HOY, quien="prueba"))
    poner_con_la_app(conexion, token_de(activacion.texto), CLAVE, HOY + UN_MINUTO)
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


# --- Los dos pasos -----------------------------------------------------------------

def test_con_la_app_se_entra_en_dos_pasos(conexion, nueva):
    secreto = con_la_app(conexion)
    luego = HOY + UN_MINUTO

    assert iniciar_sesion(conexion, "directora", CLAVE, luego).falta_codigo
    assert iniciar_sesion(conexion, "directora", CLAVE, luego, codigo=uno_equivocado(secreto, luego)).rechazo == (
        CODIGO_RECHAZADO
    )
    assert entra(conexion, "directora", CLAVE, secreto, luego)
    # Sin la contraseña, el codigo no sirve de nada.
    otro = HOY + 2 * UN_MINUTO
    assert iniciar_sesion(conexion, "directora", "otra clave", otro, codigo=codigo_en(secreto, otro)).rechazo == (
        ENTRADA_RECHAZADA
    )


def test_un_codigo_no_sirve_dos_veces(conexion, nueva):
    secreto = con_la_app(conexion)
    luego = HOY + UN_MINUTO
    codigo = codigo_en(secreto, luego)

    # Ni el que se uso al configurar la app.
    assert iniciar_sesion(conexion, "directora", CLAVE, HOY, codigo=codigo_en(secreto, HOY)).rechazo == CODIGO_YA_USADO
    assert iniciar_sesion(conexion, "directora", CLAVE, luego, codigo=codigo).token is not None
    assert iniciar_sesion(conexion, "directora", CLAVE, luego, codigo=codigo).rechazo == CODIGO_YA_USADO


def test_cinco_codigos_equivocados_bloquean_la_cuenta(conexion, nueva):
    secreto = con_la_app(conexion)
    luego = HOY + UN_MINUTO

    for _ in range(5):
        rechazo = iniciar_sesion(conexion, "directora", CLAVE, luego, codigo=uno_equivocado(secreto, luego)).rechazo

    # El quinto codigo avisa el bloqueo: quien llega al codigo ya escribio bien la contraseña.
    assert rechazo == BLOQUEADO
    # Mientras dura, ni con la contraseña y el codigo buenos, y sin avisarlo: si se avisara,
    # durante el bloqueo se podria seguir probando contraseñas.
    assert iniciar_sesion(conexion, "directora", CLAVE, luego, codigo=codigo_en(secreto, luego)).rechazo == (
        ENTRADA_RECHAZADA
    )


def test_recargar_la_pagina_muestra_el_mismo_codigo_qr(conexion, nueva):
    enlace = enlace_del_administrador(conexion, "directora", HOY, quien="prueba")

    primero = revisar_enlace(conexion, token(enlace), HOY)
    segundo = revisar_enlace(conexion, token(enlace), HOY + UN_MINUTO)

    assert primero["dos_pasos"] == "configurar"
    assert primero["app"] == segundo["app"]
    assert len(primero["app"]["secreto"].replace(" ", "")) == 32


def test_el_enlace_que_pide_uno_mismo_pide_el_codigo_de_su_app(conexion, nueva):
    secreto = con_la_app(conexion)
    momento = HOY + 5 * UN_MINUTO
    enlace = pedir_enlace(conexion, "directora", momento)

    revisado = revisar_enlace(conexion, token(enlace), momento)
    codigo = codigo_en(secreto, momento)
    confirmado = confirmar_codigo(conexion, token(enlace), codigo, momento)
    puesta = poner_clave_con_enlace(conexion, token(enlace), "la clave nueva de hoy", momento)

    assert revisado["dos_pasos"] == "pedir_codigo" and revisado["app"] is None
    assert confirmado.rechazo is None and puesta == "directora"
    # El codigo del enlace quedo usado: no sirve para entrar.
    assert iniciar_sesion(conexion, "directora", "la clave nueva de hoy", momento, codigo=codigo).rechazo == (
        CODIGO_YA_USADO
    )
    # La app es la misma de antes.
    assert entra(conexion, "directora", "la clave nueva de hoy", secreto, momento + UN_MINUTO)


def test_cinco_codigos_equivocados_cierran_el_enlace(conexion, nueva):
    secreto = con_la_app(conexion)
    momento = HOY + 5 * UN_MINUTO
    enlace = pedir_enlace(conexion, "directora", momento)

    rechazos = [
        confirmar_codigo(conexion, token(enlace), uno_equivocado(secreto, momento), momento) for _ in range(5)
    ]

    assert [rechazo.rechazo for rechazo in rechazos[:4]] == [CODIGO_RECHAZADO] * 4
    assert rechazos[4].rechazo == DEMASIADOS_CODIGOS and rechazos[4].enlace_cerrado
    with pytest.raises(EnlaceQueNoSirve):
        revisar_enlace(conexion, token(enlace), momento)
    # La contraseña sigue siendo la de antes.
    assert entra(conexion, "directora", CLAVE, secreto, momento + UN_MINUTO)


def test_los_codigos_equivocados_del_enlace_quedan_en_la_bitacora(conexion, nueva):
    secreto = con_la_app(conexion)
    momento = HOY + 5 * UN_MINUTO
    enlace = pedir_enlace(conexion, "directora", momento)

    for _ in range(5):
        confirmar_codigo(conexion, token(enlace), uno_equivocado(secreto, momento), momento)

    rechazos = registros(conexion, accion=acciones.SESION_RECHAZADA, usuario="directora")
    assert [rechazo["detalle"]["motivo"] for rechazo in reversed(rechazos)] == (
        ["código de la app incorrecto en el enlace"] * 4
        + ["código de la app incorrecto en el enlace; el enlace se cerró"]
    )
    # Quedan como lo que hizo con su cuenta, igual que sus entradas: quien solo se equivoco
    # de codigo se puede eliminar todavia.
    assert que_se_puede_eliminar(conexion, "directora")["usuario"] == "directora"


def test_el_enlace_del_administrador_vuelve_a_configurar_la_app(conexion, nueva):
    del_telefono_perdido = con_la_app(conexion)
    momento = HOY + 5 * UN_MINUTO
    enlace = enlace_del_administrador(conexion, "directora", momento, quien="prueba")

    assert revisar_enlace(conexion, token(enlace), momento)["dos_pasos"] == "configurar"
    del_telefono_nuevo = poner_con_la_app(conexion, token(enlace), "la clave nueva de hoy", momento)

    luego = momento + UN_MINUTO
    assert del_telefono_nuevo != del_telefono_perdido
    assert entra(conexion, "directora", "la clave nueva de hoy", del_telefono_nuevo, luego)
    otro = luego + UN_MINUTO
    viejo = codigo_en(del_telefono_perdido, otro)
    if viejo not in {codigo_del_paso(del_telefono_nuevo, paso_en(otro) + corrido) for corrido in (-1, 0, 1)}:
        assert iniciar_sesion(conexion, "directora", "la clave nueva de hoy", otro, codigo=viejo).rechazo == (
            CODIGO_RECHAZADO
        )


# --- Las rutas --------------------------------------------------------------------

def ahora():
    """La hora de verdad: las rutas no reciben otra."""
    return datetime.now(UTC)


@pytest.fixture
def buzon(
    principal, monkeypatch  # noqa: F811
):
    """Por donde el servicio manda los correos durante la prueba."""
    buzon = CorreoDePrueba()
    monkeypatch.setattr(principal, "correo", buzon)
    return buzon


def test_olvido_responde_igual_exista_o_no_la_cuenta(
    principal, buzon, con_clave  # noqa: F811
):
    cliente = TestClient(principal.app)

    existe = cliente.post("/clave/olvido", json={"usuario": "directora"})
    no_existe = cliente.post("/clave/olvido", json={"usuario": "nadie"})

    assert existe.status_code == no_existe.status_code == 202
    assert existe.json() == no_existe.json()
    [mensaje] = buzon.mandados
    assert mensaje.para == "directora@ejemplo.cl"


def test_olvido_responde_antes_de_buscar_la_cuenta(
    principal, buzon, monkeypatch, caplog  # noqa: F811
):
    """La respuesta sale antes de que se busque la cuenta, asi que lo que tarde la base no
    llega a ella. Aqui la base falla al buscarla: la respuesta es la de siempre, y la falla
    queda en el registro."""
    # Las migraciones de la sesion de pruebas apagan los registros que ya existian. Aqui se
    # vuelve a prender el del servicio.
    monkeypatch.setattr(principal.log, "disabled", False)
    enviado, al_buscar = [], []

    async def servicio_que_anota(scope, receive, send):
        """El servicio, anotando lo que va respondiendo."""

        async def anotar(mensaje):
            enviado.append(mensaje["type"])
            await send(mensaje)

        await principal.app(scope, receive, anotar)

    def la_base_no_responde(_conexion, _usuario):
        al_buscar.append(list(enviado))
        raise OperationalError("SELECT", None, ConnectionError("la base no responde"))

    monkeypatch.setattr(principal, "pedir_enlace", la_base_no_responde)

    respuesta = TestClient(servicio_que_anota).post("/clave/olvido", json={"usuario": "directora"})

    assert respuesta.status_code == 202
    assert respuesta.json() == {"pedido": "recibido"}
    # Cuando se busco la cuenta, la respuesta ya habia salido entera.
    assert al_buscar == [["http.response.start", "http.response.body"]]
    assert "No se pudo atender un pedido de «¿Olvidaste tu contraseña?»" in caplog.text
    assert "la base no responde" in caplog.text
    assert buzon.mandados == []


def test_olvido_con_un_nul_en_el_usuario_responde_422_sin_buscar_la_cuenta(
    principal, buzon, monkeypatch, caplog  # noqa: F811
):
    """La base no admite el caracter NUL en un texto. Si llegara a la busqueda, que corre
    despues de responder, fallaria ahi y dejaria su traceback en el registro, por cada pedido
    que cualquiera mande sin sesion. Se rechaza antes, por lo escrito y no por la cuenta."""
    monkeypatch.setattr(principal.log, "disabled", False)

    respuesta = TestClient(principal.app).post("/clave/olvido", json={"usuario": "direc\u0000tora"})

    assert respuesta.status_code == 422
    assert "No se pudo atender" not in caplog.text
    assert buzon.mandados == []


def test_sin_correo_configurado_olvido_lo_dice(
    principal, monkeypatch, con_clave  # noqa: F811
):
    monkeypatch.setattr(principal, "correo", None)

    respuesta = TestClient(principal.app).post("/clave/olvido", json={"usuario": "directora"})

    assert respuesta.status_code == 503
    assert "todavía no tiene cómo mandar correos" in respuesta.json()["detail"]


def test_con_el_enlace_del_correo_se_pone_la_clave_y_se_entra(
    principal, buzon, conexion, nueva  # noqa: F811
):
    cliente = TestClient(principal.app)
    cliente.post("/clave/olvido", json={"usuario": "directora@ejemplo.cl"})
    enlace = token_de(buzon.mandados[0].texto)

    revisado = cliente.post("/clave/enlace", json={"token": enlace})
    secreto = revisado.json()["app"]["secreto"].replace(" ", "")
    sin_codigo = cliente.post("/clave/nueva", json={"token": enlace, "clave": CLAVE})
    codigo = cliente.post("/clave/codigo", json={"token": enlace, "codigo": codigo_en(secreto, ahora())})
    puesta = cliente.post("/clave/nueva", json={"token": enlace, "clave": CLAVE})

    assert sin_codigo.status_code == 409
    assert codigo.status_code == 200

    assert revisado.status_code == 200
    assert revisado.json()["usuario"] == "directora" and revisado.json()["tipo"] == ACTIVACION
    assert revisado.json()["dos_pasos"] == "configurar"
    assert revisado.json()["app"]["qr"].startswith("data:image/svg+xml")
    assert puesta.status_code == 200 and puesta.json() == {"usuario": "directora"}
    assert verificado(conexion) is not None

    # Para entrar, primero la contraseña: no abre la sesion y pide el codigo.
    primero = cliente.post("/sesion", json={"usuario": "directora", "clave": CLAVE})
    assert primero.status_code == 200 and primero.json() == {"falta_codigo": True}
    assert "krishna_sesion" not in primero.cookies
    # Despues los dos juntos. El codigo con que se configuro la app ya se uso: sirve el
    # siguiente, que la app muestra treinta segundos despues.
    siguiente = codigo_del_paso(secreto, paso_en(ahora()) + 1)
    segundo = cliente.post("/sesion", json={"usuario": "directora", "clave": CLAVE, "codigo": siguiente})
    assert segundo.status_code == 200 and segundo.json()["usuario"] == "directora"


def test_un_codigo_equivocado_responde_422_y_el_quinto_410(
    principal, buzon, nueva  # noqa: F811
):
    cliente = TestClient(principal.app)
    cliente.post("/clave/olvido", json={"usuario": "directora"})
    enlace = token_de(buzon.mandados[0].texto)
    secreto = cliente.post("/clave/enlace", json={"token": enlace}).json()["app"]["secreto"].replace(" ", "")

    respuestas = [
        cliente.post("/clave/codigo", json={"token": enlace, "codigo": uno_equivocado(secreto, ahora())})
        for _ in range(5)
    ]

    assert [respuesta.status_code for respuesta in respuestas] == [422, 422, 422, 422, 410]
    assert "no coincide" in respuestas[0].json()["detail"]
    assert "demasiadas veces" in respuestas[4].json()["detail"]


def test_un_enlace_que_no_sirve_responde_410(
    principal, buzon  # noqa: F811
):
    cliente = TestClient(principal.app)

    revisado = cliente.post("/clave/enlace", json={"token": "inventado"})
    puesta = cliente.post("/clave/nueva", json={"token": "inventado", "clave": CLAVE})

    assert revisado.status_code == puesta.status_code == 410
    assert "ya no sirve" in revisado.json()["detail"]


def test_una_clave_corta_responde_422_y_el_enlace_sigue_sirviendo(
    principal, buzon, nueva  # noqa: F811
):
    cliente = TestClient(principal.app)
    cliente.post("/clave/olvido", json={"usuario": "directora"})
    enlace = token_de(buzon.mandados[0].texto)

    secreto = cliente.post("/clave/enlace", json={"token": enlace}).json()["app"]["secreto"].replace(" ", "")
    cliente.post("/clave/codigo", json={"token": enlace, "codigo": codigo_en(secreto, ahora())})

    corta = cliente.post("/clave/nueva", json={"token": enlace, "clave": "corta"})
    buena = cliente.post("/clave/nueva", json={"token": enlace, "clave": CLAVE})

    assert corta.status_code == 422 and "al menos 10" in corta.json()["detail"]
    assert buena.status_code == 200


def test_cambiar_mi_clave_manda_el_enlace_a_mi_correo(
    principal, buzon, conexion, con_clave  # noqa: F811
):
    dejar_la_app(conexion, "directora")
    cliente = TestClient(principal.app)
    sesion = cliente.post("/sesion", json={"usuario": "directora", "clave": CLAVE, "codigo": codigo_de_la_app()})

    pedido = cliente.post("/clave/cambio")
    otra_vez = cliente.post("/clave/cambio")

    assert sesion.json()["correo"] == "directora@ejemplo.cl"
    assert pedido.status_code == 202 and pedido.json()["correo"] == "directora@ejemplo.cl"
    assert otra_vez.status_code == 409
    [mensaje] = buzon.mandados
    assert mensaje.asunto == "KRISHNA: cambia tu contraseña"


def test_pasado_el_tope_cambiar_mi_clave_responde_409(
    principal, buzon, conexion, con_clave  # noqa: F811
):
    dejar_la_app(conexion, "directora")
    for horas in (5, 4, 3, 2, 1):
        pedir_enlace(conexion, "directora", ahora() - timedelta(hours=horas))
    cliente = TestClient(principal.app)
    cliente.post("/sesion", json={"usuario": "directora", "clave": CLAVE, "codigo": codigo_de_la_app()})

    respuesta = cliente.post("/clave/cambio")

    assert respuesta.status_code == 409
    assert "tope de cinco enlaces en 24 horas" in respuesta.json()["detail"]
    assert buzon.mandados == []


def test_cambiar_mi_clave_sin_correo_registrado_lo_dice(
    principal, buzon, conexion  # noqa: F811
):
    crear_usuario(conexion, "sin-correo", "Sin correo", DIRECCION, CLAVE, quien="prueba")
    dejar_la_app(conexion, "sin-correo")
    cliente = TestClient(principal.app)
    cliente.post("/sesion", json={"usuario": "sin-correo", "clave": CLAVE, "codigo": codigo_de_la_app()})

    respuesta = cliente.post("/clave/cambio")

    assert respuesta.status_code == 409
    assert "No tienes un correo registrado" in respuesta.json()["detail"]
