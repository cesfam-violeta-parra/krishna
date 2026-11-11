# Usuarios y sesiones guardados en la base.

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from krishna.dominio.acceso import ADMINISTRADOR, DIRECCION
from krishna.servicio import acceso
from krishna.servicio.acceso import (
    ENTRADA_RECHAZADA,
    UsuarioRechazado,
    cambiar_clave,
    cerrar_sesion,
    crear_usuario,
    desactivar,
    huella,
    iniciar_sesion,
    usuario_de_la_sesion,
)

AHORA = datetime(2026, 10, 19, 9, 0, tzinfo=UTC)
CLAVE = "una clave de prueba"


@pytest.fixture
def directora(conexion):
    crear_usuario(conexion, "Directora", "Directora de prueba", DIRECCION, CLAVE, quien="prueba")
    return "directora"


def test_la_clave_no_se_guarda_tal_cual(conexion, directora):
    guardada = conexion.execute(text("SELECT clave FROM nucleo.usuario WHERE usuario = 'directora'")).scalar()

    assert CLAVE not in guardada
    assert guardada.startswith("$argon2id$")


def test_entrar_abre_una_sesion_que_dice_quien_es(conexion, directora):
    entrada = iniciar_sesion(conexion, "  DIRECTORA ", CLAVE, AHORA)

    assert entrada.rechazo is None
    quien = usuario_de_la_sesion(conexion, entrada.token, AHORA + timedelta(hours=1))
    assert (quien.usuario, quien.rol) == ("directora", DIRECCION)


def test_en_la_base_queda_la_huella_y_no_el_token(conexion, directora):
    entrada = iniciar_sesion(conexion, directora, CLAVE, AHORA)

    guardado = conexion.execute(text(
        "SELECT s.huella FROM nucleo.sesion s JOIN nucleo.usuario u ON u.id = s.usuario_id"
        " WHERE u.usuario = 'directora'"
    )).scalar()
    assert guardado == huella(entrada.token) != entrada.token


def test_usuario_inexistente_y_clave_mala_dicen_lo_mismo(conexion, directora):
    assert iniciar_sesion(conexion, "nadie", CLAVE, AHORA).rechazo == ENTRADA_RECHAZADA
    assert iniciar_sesion(conexion, directora, "otra clave cualquiera", AHORA).rechazo == ENTRADA_RECHAZADA


def test_el_quinto_intento_fallido_bloquea_aunque_despues_acierte(conexion, directora):
    """Bloquea sin decirlo: si la quinta respuesta avisara el bloqueo, cinco intentos
    bastarian para saber que la cuenta existe, porque una que no existe nunca se bloquea."""
    for _ in range(4):
        iniciar_sesion(conexion, directora, "otra clave cualquiera", AHORA)

    assert iniciar_sesion(conexion, directora, "otra clave cualquiera", AHORA).rechazo == ENTRADA_RECHAZADA
    bloqueada = iniciar_sesion(conexion, directora, CLAVE, AHORA + timedelta(minutes=5))
    assert (bloqueada.rechazo, bloqueada.token) == (ENTRADA_RECHAZADA, None)
    assert iniciar_sesion(conexion, directora, CLAVE, AHORA + timedelta(minutes=16)).rechazo is None


def test_una_cuenta_bloqueada_responde_como_una_que_no_existe(conexion, directora, monkeypatch):
    """Lo mismo y con el mismo trabajo: las dos procesan la contraseña con argon2. Si la
    bloqueada respondiera sin procesarla, saldria antes, y el tiempo diria que la cuenta
    existe."""
    for _ in range(5):
        iniciar_sesion(conexion, directora, "otra clave cualquiera", AHORA)
    procesadas = []
    comparar = acceso._clave_coincide

    def contar(guardada, escrita):
        procesadas.append(escrita)
        return comparar(guardada, escrita)

    monkeypatch.setattr(acceso, "_clave_coincide", contar)

    bloqueada = iniciar_sesion(conexion, directora, CLAVE, AHORA)
    inexistente = iniciar_sesion(conexion, "nadie", CLAVE, AHORA)

    assert bloqueada.rechazo == inexistente.rechazo == ENTRADA_RECHAZADA
    assert procesadas == [CLAVE, CLAVE]


def test_acertar_borra_los_fallos_anteriores(conexion, directora):
    for _ in range(4):
        iniciar_sesion(conexion, directora, "otra clave cualquiera", AHORA)
    iniciar_sesion(conexion, directora, CLAVE, AHORA)

    # Si la cuenta siguiera en cuatro, este fallo bloquearia.
    assert iniciar_sesion(conexion, directora, "otra clave cualquiera", AHORA).rechazo == ENTRADA_RECHAZADA


def test_la_sesion_vence_a_las_diez_horas(conexion, directora):
    token = iniciar_sesion(conexion, directora, CLAVE, AHORA).token

    assert usuario_de_la_sesion(conexion, token, AHORA + timedelta(hours=9, minutes=59)) is not None
    assert usuario_de_la_sesion(conexion, token, AHORA + timedelta(hours=10)) is None


def test_cerrar_sesion_la_corta(conexion, directora):
    token = iniciar_sesion(conexion, directora, CLAVE, AHORA).token

    cerrar_sesion(conexion, token, AHORA)

    assert usuario_de_la_sesion(conexion, token, AHORA) is None


def test_desactivar_corta_la_sesion_y_no_deja_volver_a_entrar(conexion, directora):
    token = iniciar_sesion(conexion, directora, CLAVE, AHORA).token

    desactivar(conexion, directora, AHORA, quien="prueba")

    assert usuario_de_la_sesion(conexion, token, AHORA) is None
    assert iniciar_sesion(conexion, directora, CLAVE, AHORA).rechazo == ENTRADA_RECHAZADA


def test_un_token_inventado_no_es_nadie(conexion, directora):
    assert usuario_de_la_sesion(conexion, "inventado", AHORA) is None
    assert usuario_de_la_sesion(conexion, None, AHORA) is None


def test_cambiar_la_clave_desbloquea(conexion, directora):
    for _ in range(5):
        iniciar_sesion(conexion, directora, "otra clave cualquiera", AHORA)

    cambiar_clave(conexion, directora, "la clave nueva de hoy", quien="prueba")

    assert iniciar_sesion(conexion, directora, "la clave nueva de hoy", AHORA).rechazo is None


def test_cambiar_la_clave_cierra_las_sesiones_abiertas(conexion, directora):
    """Si alguien supo la contraseña y entro, cambiarla tiene que sacarlo."""
    token = iniciar_sesion(conexion, directora, CLAVE, AHORA).token

    cambiar_clave(conexion, directora, "la clave nueva de hoy", AHORA, quien="prueba")

    assert usuario_de_la_sesion(conexion, token, AHORA) is None


def test_las_sesiones_que_terminaron_hace_mas_de_tres_meses_se_borran(conexion, directora):
    vieja = iniciar_sesion(conexion, directora, CLAVE, AHORA - timedelta(days=200)).token
    reciente = iniciar_sesion(conexion, directora, CLAVE, AHORA - timedelta(days=10)).token

    iniciar_sesion(conexion, directora, CLAVE, AHORA)

    huellas = set(conexion.execute(text("SELECT huella FROM nucleo.sesion")).scalars())
    assert huella(vieja) not in huellas
    assert huella(reciente) in huellas


def test_no_se_crea_un_usuario_repetido_ni_con_clave_corta_ni_rol_inventado(conexion, directora):
    with pytest.raises(UsuarioRechazado, match="Ya existe"):
        crear_usuario(conexion, "DIRECTORA", "Otra", ADMINISTRADOR, CLAVE, quien="prueba")
    with pytest.raises(UsuarioRechazado, match="al menos 10"):
        crear_usuario(conexion, "admin", "Admin", ADMINISTRADOR, "corta", quien="prueba")
    with pytest.raises(UsuarioRechazado, match="No existe el rol"):
        crear_usuario(conexion, "admin", "Admin", "superusuario", CLAVE, quien="prueba")
