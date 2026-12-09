# Intentos de entrada a la misma cuenta que llegan a la vez. iniciar_sesion compara la
# contraseña con argon2 sin candado, y despues relee la fila del usuario con candado: el
# bloqueo, el contador de fallos y el ultimo codigo usado salen de esa relectura. Solo una
# cuenta que ya estaba bloqueada se rechaza con la primera lectura. Y el codigo de la app
# escrito en un enlace mientras una entrada usa ese mismo codigo, o uno mas nuevo. Y dos
# pedidos de enlace a la misma cuenta, que van de a uno.
#
# Hacen falta dos conexiones que vean la misma cuenta, asi que estas pruebas no usan la
# transaccion que se deshace sola (conftest.py): la cuenta se crea con SQL directo, ya
# confirmada y con un nombre que no se repite, y se borra al terminar. El intento que se
# estudia corre en su propia transaccion y se deshace siempre, porque lo que anota en la
# bitacora no se puede borrar.
#
# No hay hilos. Lo que hace el otro intento se confirma desde otra conexion mientras el
# primero esta en argon2, entre su primera lectura y la relectura: asi el orden es siempre
# el mismo. El otro pedido de enlace, en cambio, espera un candado hasta cansarse, y se
# deshace. La ultima prueba no usa la base: cuenta las consultas de una cuenta bloqueada.

import secrets
from datetime import UTC, datetime

import pytest
from argon2 import PasswordHasher
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from krishna.almacen import acceso as almacen
from krishna.almacen.auditoria import registros
from krishna.dominio import auditoria as acciones
from krishna.dominio.acceso import BLOQUEO, RECUPERACION, VIGENCIA_DEL_ENLACE_PEDIDO
from krishna.dominio.dos_pasos import paso_en
from krishna.servicio import acceso, cifrado
from krishna.servicio.acceso import CODIGO_YA_USADO, ENTRADA_RECHAZADA, confirmar_codigo, iniciar_sesion
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from app_de_prueba import SECRETO, codigo_de_la_app

AHORA = datetime(2026, 10, 19, 9, 0, tzinfo=UTC)
CLAVE = "una clave de prueba"
OTRA = "otra clave cualquiera"
# Lo que responde PostgreSQL cuando se cumple lock_timeout esperando un candado.
CANDADO_NO_DISPONIBLE = "55P03"


@pytest.fixture
def cuenta(motor_de_prueba):
    """Una cuenta con contraseña y app, confirmada en la base. Devuelve su id y su usuario, y
    al terminar se borra."""
    usuario = f"a-la-vez-{secrets.token_hex(4)}"
    with motor_de_prueba.begin() as conexion:
        usuario_id = conexion.execute(text(
            "INSERT INTO nucleo.usuario (usuario, nombre, rol, clave)"
            " VALUES (:usuario, 'Prueba a la vez', 'direccion', :clave) RETURNING id"
        ), {"usuario": usuario, "clave": PasswordHasher().hash(CLAVE)}).scalar()
        conexion.execute(
            text("UPDATE nucleo.usuario SET secreto_dos_pasos = :secreto WHERE id = :id"),
            {"secreto": cifrado.cifrar(SECRETO, cifrado.donde_del_usuario(usuario_id)), "id": usuario_id},
        )
    yield usuario_id, usuario
    with motor_de_prueba.begin() as conexion:
        conexion.execute(text("DELETE FROM nucleo.sesion WHERE usuario_id = :id"), {"id": usuario_id})
        conexion.execute(text("DELETE FROM nucleo.usuario WHERE id = :id"), {"id": usuario_id})


@pytest.fixture
def intento(motor_de_prueba, cuenta):
    """La conexion del intento que se estudia, con su transaccion abierta. Se deshace antes
    de borrar la cuenta: hasta entonces puede tener el candado de su fila."""
    with motor_de_prueba.connect() as conexion:
        transaccion = conexion.begin()
        yield conexion
        transaccion.rollback()


def mientras_compara(monkeypatch, otro_intento):
    """Hace que otro_intento termine mientras el intento que se estudia pasa por argon2."""
    comparar = acceso._clave_coincide

    def comparar_y_dejar_terminar_al_otro(guardada, escrita):
        coincide = comparar(guardada, escrita)
        otro_intento()
        return coincide

    monkeypatch.setattr(acceso, "_clave_coincide", comparar_y_dejar_terminar_al_otro)


def estado(conexion, usuario_id):
    """Los fallos seguidos, hasta cuando esta bloqueada y cuantas sesiones tiene la cuenta."""
    return conexion.execute(text(
        "SELECT intentos_fallidos, bloqueado_hasta,"
        "       (SELECT count(*) FROM nucleo.sesion WHERE usuario_id = u.id)"
        "  FROM nucleo.usuario u WHERE id = :id"
    ), {"id": usuario_id}).one()


def test_el_candado_se_espera_despues_de_argon2(motor_de_prueba, cuenta, intento, monkeypatch):
    """Otro intento tiene el candado de la fila: este pasa igual por argon2, y recien despues
    espera, aunque con la contraseña bien y sin codigo no vaya a escribir nada. Si esperara
    antes de argon2, los intentos a una cuenta que existe saldrian en fila, mas tarde que los
    de una que no existe, y el tiempo diria que la cuenta existe."""
    usuario_id, usuario = cuenta
    procesadas = []
    comparar = acceso._clave_coincide

    def contar(guardada, escrita):
        procesadas.append(escrita)
        return comparar(guardada, escrita)

    monkeypatch.setattr(acceso, "_clave_coincide", contar)
    intento.execute(text("SET LOCAL lock_timeout = '200ms'"))

    with motor_de_prueba.begin() as otro:
        assert almacen.usuario_con_candado(otro, usuario_id) is not None
        with pytest.raises(OperationalError) as espera:
            iniciar_sesion(intento, usuario, CLAVE, AHORA)

    assert espera.value.orig.sqlstate == CANDADO_NO_DISPONIBLE
    assert procesadas == [CLAVE]


def test_el_fallo_se_suma_a_los_que_terminaron_mientras_tanto(motor_de_prueba, cuenta, intento, monkeypatch):
    """Mientras este intento pasa por argon2, terminan otros cuatro con contraseñas malas: el
    suyo es el quinto y bloquea la cuenta. Decidido con la primera lectura, contaria uno."""
    usuario_id, usuario = cuenta

    def terminan_otros_cuatro():
        with motor_de_prueba.begin() as otro:
            otro.execute(text("UPDATE nucleo.usuario SET intentos_fallidos = 4 WHERE id = :id"), {"id": usuario_id})

    mientras_compara(monkeypatch, terminan_otros_cuatro)

    entrada = iniciar_sesion(intento, usuario, OTRA, AHORA)

    assert entrada.rechazo == ENTRADA_RECHAZADA
    assert tuple(estado(intento, usuario_id)) == (0, AHORA + BLOQUEO, 0)


def test_el_codigo_que_otro_uso_mientras_tanto_no_abre_otra_sesion(motor_de_prueba, cuenta, intento, monkeypatch):
    """Dos entradas con la contraseña y el mismo codigo: la otra termina mientras esta pasa
    por argon2. El codigo ya se uso, asi que esta no abre sesion y cuenta como un fallo."""
    usuario_id, usuario = cuenta

    def la_otra_entra_con_el_mismo_codigo():
        with motor_de_prueba.begin() as otro:
            otro.execute(
                text("UPDATE nucleo.usuario SET ultimo_paso_dos_pasos = :paso WHERE id = :id"),
                {"paso": paso_en(AHORA), "id": usuario_id},
            )

    mientras_compara(monkeypatch, la_otra_entra_con_el_mismo_codigo)

    entrada = iniciar_sesion(intento, usuario, CLAVE, AHORA, codigo=codigo_de_la_app(AHORA))

    assert (entrada.rechazo, entrada.token) == (CODIGO_YA_USADO, None)
    assert tuple(estado(intento, usuario_id)) == (1, None, 0)


def test_si_la_contraseña_cambia_mientras_tanto_no_se_entra(motor_de_prueba, cuenta, intento, monkeypatch):
    """Mientras este intento compara la contraseña de antes, se pone otra. Lo que dijo argon2
    ya no sirve para decidir: no entra, y no cuenta como un fallo."""
    usuario_id, usuario = cuenta

    def se_pone_otra():
        with motor_de_prueba.begin() as otro:
            otro.execute(
                text("UPDATE nucleo.usuario SET clave = :clave WHERE id = :id"),
                {"clave": PasswordHasher().hash("la clave nueva de hoy"), "id": usuario_id},
            )

    mientras_compara(monkeypatch, se_pone_otra)

    entrada = iniciar_sesion(intento, usuario, CLAVE, AHORA, codigo=codigo_de_la_app(AHORA))

    assert (entrada.rechazo, entrada.token) == (ENTRADA_RECHAZADA, None)
    assert tuple(estado(intento, usuario_id)) == (0, None, 0)
    [rechazo] = registros(intento, accion=acciones.SESION_RECHAZADA, usuario=usuario)
    assert rechazo["detalle"] == {"motivo": "la cuenta cambió mientras se revisaba"}


def test_la_cuenta_que_se_bloquea_mientras_tanto_no_entra(motor_de_prueba, cuenta, intento, monkeypatch):
    """Este intento trae la contraseña y el codigo bien, y mientras pasa por argon2 otros
    bloquean la cuenta. La primera lectura no lo sabia; la relectura si, y no entra."""
    usuario_id, usuario = cuenta

    def otros_la_bloquean():
        with motor_de_prueba.begin() as otro:
            otro.execute(
                text("UPDATE nucleo.usuario SET bloqueado_hasta = :hasta WHERE id = :id"),
                {"hasta": AHORA + BLOQUEO, "id": usuario_id},
            )

    mientras_compara(monkeypatch, otros_la_bloquean)

    entrada = iniciar_sesion(intento, usuario, CLAVE, AHORA, codigo=codigo_de_la_app(AHORA))

    assert (entrada.rechazo, entrada.token) == (ENTRADA_RECHAZADA, None)
    assert tuple(estado(intento, usuario_id)) == (0, AHORA + BLOQUEO, 0)
    [rechazo] = registros(intento, accion=acciones.SESION_RECHAZADA, usuario=usuario)
    assert rechazo["detalle"] == {"motivo": "cuenta bloqueada por intentos fallidos"}


def enlace_pedido(conexion, usuario_id):
    """Un enlace que la persona pidio para si, y que por eso le pide el codigo de la app que
    ya tiene. Va en la transaccion del intento y se deshace con ella. Devuelve su token."""
    token = secrets.token_urlsafe(32)
    almacen.abrir_enlace(
        conexion, usuario_id, acceso.huella(token), RECUPERACION, AHORA, AHORA + VIGENCIA_DEL_ENLACE_PEDIDO
    )
    return token


@pytest.mark.parametrize("pasos_despues", [0, 1], ids=["el-mismo-codigo", "uno-mas-nuevo"])
def test_el_codigo_que_una_entrada_uso_mientras_tanto_no_confirma_el_enlace(
    motor_de_prueba, cuenta, intento, monkeypatch, pasos_despues
):
    """Mientras se revisa el codigo escrito en el enlace, termina una entrada con ese mismo
    codigo, o con uno mas nuevo. Es un codigo ya usado: el enlace no se confirma, y la marca
    del ultimo codigo usado se queda en el de la entrada, sin retroceder."""
    usuario_id, _usuario = cuenta
    token = enlace_pedido(intento, usuario_id)
    de_la_entrada = paso_en(AHORA) + pasos_despues
    revisar = acceso.paso_del_codigo

    def revisar_y_dejar_terminar_a_la_entrada(secreto, codigo, momento):
        paso = revisar(secreto, codigo, momento)
        with motor_de_prueba.begin() as otro:
            otro.execute(
                text("UPDATE nucleo.usuario SET ultimo_paso_dos_pasos = :paso WHERE id = :id"),
                {"paso": de_la_entrada, "id": usuario_id},
            )
        return paso

    monkeypatch.setattr(acceso, "paso_del_codigo", revisar_y_dejar_terminar_a_la_entrada)

    resultado = confirmar_codigo(intento, token, codigo_de_la_app(AHORA), AHORA)

    assert resultado.rechazo == CODIGO_YA_USADO
    confirmado, fallidos = intento.execute(text(
        "SELECT codigo_confirmado_en, codigos_fallidos FROM nucleo.enlace_de_clave WHERE huella = :huella"
    ), {"huella": acceso.huella(token)}).one()
    assert (confirmado, fallidos) == (None, 1)
    ultimo = intento.execute(
        text("SELECT ultimo_paso_dos_pasos FROM nucleo.usuario WHERE id = :id"), {"id": usuario_id}
    ).scalar()
    assert ultimo == de_la_entrada


def otro_pedido_de_enlace(motor, usuario):
    """Otro «¿Olvidaste tu contraseña?» a la misma cuenta, desde otra conexion. Devuelve el
    enlace que abrio, o el codigo de PostgreSQL si se canso de esperar un candado. Se deshace
    siempre: lo que anota en la bitacora no se puede borrar."""
    with motor.connect() as otro:
        transaccion = otro.begin()
        try:
            otro.execute(text("SET LOCAL lock_timeout = '200ms'"))
            return acceso.pedir_enlace(otro, usuario, AHORA)
        except OperationalError as espera:
            return espera.orig.sqlstate
        finally:
            transaccion.rollback()


def test_dos_pedidos_de_enlace_a_la_vez_van_de_a_uno(motor_de_prueba, cuenta, intento, monkeypatch):
    """La ruta responde antes de buscar la cuenta, asi que dos pedidos seguidos pueden estar a
    la vez en la base. Este ya reviso la espera y el tope, y va a abrir su enlace, cuando llega
    el otro: el otro espera su turno, y aqui se cansa de esperar. Sin el turno no veria el
    enlace de este, todavia sin confirmar, y abriria el suyo: dos enlaces y dos correos."""
    usuario_id, usuario = cuenta
    with motor_de_prueba.begin() as conexion:
        conexion.execute(
            text("UPDATE nucleo.usuario SET correo = :correo WHERE id = :id"),
            {"correo": f"{usuario}@ejemplo.cl", "id": usuario_id},
        )
    abrir = acceso._abrir_enlace
    llego_el_otro, lo_del_otro = False, None

    def el_otro_llega_antes_de_abrir(*args, **kwargs):
        nonlocal llego_el_otro, lo_del_otro
        # Una sola vez: si el otro no esperara, tambien pasaria por aqui.
        if not llego_el_otro:
            llego_el_otro = True
            lo_del_otro = otro_pedido_de_enlace(motor_de_prueba, usuario)
        return abrir(*args, **kwargs)

    monkeypatch.setattr(acceso, "_abrir_enlace", el_otro_llega_antes_de_abrir)

    enlace = acceso.pedir_enlace(intento, usuario, AHORA)

    assert enlace is not None
    assert lo_del_otro == CANDADO_NO_DISPONIBLE


# Sin base: lo que le pide a la base una cuenta que ya estaba bloqueada.

class AlmacenQueAnota:
    """Hace de almacen y de bitacora sin base: anota el nombre de cada consulta que se le
    pide, y a las que leen un usuario les devuelve la fila que se le dio."""

    def __init__(self, fila):
        self.fila = fila
        self.consultas = []

    def __getattr__(self, consulta):
        def anotar(*_argumentos, **_nombrados):
            self.consultas.append(consulta)
            return self.fila if consulta.startswith("usuario") else None

        return anotar


def al_entrar(monkeypatch, fila):
    """Lo que responde iniciar_sesion a una contraseña equivocada si la cuenta es esa fila, y
    las consultas que hizo para responderlo. argon2 corre de verdad."""
    anotadas = AlmacenQueAnota(fila)
    monkeypatch.setattr(acceso, "almacen", anotadas)
    monkeypatch.setattr(acceso, "auditoria", anotadas)
    return iniciar_sesion(None, "directora", OTRA, AHORA).rechazo, anotadas.consultas


def test_una_cuenta_bloqueada_hace_las_mismas_consultas_que_una_que_no_existe(monkeypatch):
    """Se rechaza con la primera lectura y sin pedir el candado: una lectura y la bitacora,
    igual que una que no existe. Con la relectura haria una consulta mas, y despues de cinco
    fallos todos los intentos que siguen pasan por aqui."""
    bloqueada = {
        "id": 1, "usuario": "directora", "activo": True, "clave": PasswordHasher().hash(CLAVE),
        "intentos_fallidos": 0, "bloqueado_hasta": AHORA + BLOQUEO,
    }

    assert al_entrar(monkeypatch, bloqueada) == al_entrar(monkeypatch, None) == (
        ENTRADA_RECHAZADA, ["usuario", "anotar"]
    )
