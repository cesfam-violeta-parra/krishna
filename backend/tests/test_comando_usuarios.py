# El comando que crea y administra usuarios desde la terminal.

import re
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from krishna.almacen import auditoria
from krishna.comandos.usuarios import ClaveNoCoincide, ejecutar
from krishna.dominio.dos_pasos import codigo_en
from krishna.dominio.puertos import CorreoNoEnviado
from krishna.servicio.acceso import (
    EnlaceQueNoSirve,
    UsuarioRechazado,
    confirmar_codigo,
    iniciar_sesion,
    poner_clave_con_enlace,
    revisar_enlace,
    usuario_de_la_sesion,
)
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino.
from app_de_prueba import codigo_de_la_app, dejar_la_app
from test_libros import MotorPrestado

CLAVE = "una clave de prueba"
CREAR_DIRECTORA = ["crear", "directora", "--rol", "direccion", "--nombre", "Directora", "--correo", "directora@ejemplo.cl"]


def responde(texto):
    """Lo que la persona escribe cuando el comando le pide confirmar."""
    return lambda _pregunta: texto


def escribe(*claves):
    """Lo que la persona escribe cada vez que el comando le pide la contraseña."""
    pendientes = list(claves)
    return lambda _pregunta: pendientes.pop(0)


class CorreoDePrueba:
    """Guarda los mensajes en vez de mandarlos."""

    def __init__(self):
        self.mandados = []

    def enviar(self, mensaje):
        self.mandados.append(mensaje)


class CorreoCaido:
    def enviar(self, mensaje):
        raise CorreoNoEnviado("el servidor no respondió")


def token_de(texto):
    """El token del enlace que viene en un correo o en una linea del comando."""
    return re.search(r"#/clave/(\S+)", texto).group(1)


def poner_con_la_app(conexion, token, clave, momento=None):
    """Usa el enlace como la persona: abre la pagina, escanea el codigo QR, escribe el codigo
    que muestra la app y, en la pantalla siguiente, la contraseña. Devuelve el secreto que
    quedo en su app."""
    momento = momento or datetime.now(UTC)
    secreto = revisar_enlace(conexion, token, momento)["app"]["secreto"].replace(" ", "")
    confirmado = confirmar_codigo(conexion, token, codigo_en(secreto, momento), momento)
    assert confirmado.rechazo is None, confirmado.rechazo
    poner_clave_con_enlace(conexion, token, clave, momento)
    return secreto


def entra(conexion, usuario, clave, secreto, momento):
    """Si entra con su contraseña y el codigo que muestra su app en ese momento."""
    return iniciar_sesion(conexion, usuario, clave, momento, codigo=codigo_en(secreto, momento)).token is not None


def linea_de(motor, usuario):
    [linea] = [linea for linea in ejecutar(motor, ["listar"]) if f" {usuario} " in linea]
    return linea


@pytest.fixture
def motor(conexion):
    return MotorPrestado(conexion)


def test_crear_manda_el_enlace_y_con_el_se_pone_la_clave(conexion, motor):
    correo = CorreoDePrueba()
    lineas = ejecutar(
        motor,
        ["crear", "AOrtiz", "--rol", "administrador", "--nombre", "Alejandro Ortiz", "--correo", "AOrtiz@Ejemplo.cl"],
        correo=correo,
    )

    assert lineas[0] == "Usuario aortiz creado como Administrador."
    assert lineas[1].startswith("Se mandó a aortiz@ejemplo.cl el enlace para poner la contraseña. Vence el ")
    [mensaje] = correo.mandados
    assert mensaje.para == "aortiz@ejemplo.cl"
    assert "Tu usuario es: aortiz" in mensaje.texto
    # Hasta que use el enlace no entra con nada: nadie le invento una contraseña.
    assert iniciar_sesion(conexion, "aortiz", CLAVE).rechazo is not None

    ahora = datetime.now(UTC)
    secreto = poner_con_la_app(conexion, token_de(mensaje.texto), CLAVE, ahora)

    assert entra(conexion, "aortiz", CLAVE, secreto, ahora + timedelta(minutes=1))


def test_sin_correo_configurado_el_enlace_queda_en_la_terminal(conexion, motor):
    lineas = ejecutar(motor, CREAR_DIRECTORA)

    assert lineas[1] == "KRISHNA todavía no tiene cómo mandar correos."
    ahora = datetime.now(UTC)
    secreto = poner_con_la_app(conexion, token_de(lineas[-1]), CLAVE, ahora)
    assert entra(conexion, "directora", CLAVE, secreto, ahora + timedelta(minutes=1))


def test_si_el_correo_no_sale_el_enlace_queda_en_la_terminal(motor):
    lineas = ejecutar(motor, CREAR_DIRECTORA, correo=CorreoCaido())

    assert lineas[1] == "El correo no salió: el servidor no respondió."
    assert "#/clave/" in lineas[-1]


def test_un_correo_mal_escrito_no_se_acepta(motor):
    with pytest.raises(UsuarioRechazado, match="no es un correo"):
        ejecutar(motor, ["crear", "directora", "--rol", "direccion", "--nombre", "D", "--correo", "directora.cl"])


def test_dos_usuarios_no_comparten_correo(motor):
    ejecutar(motor, CREAR_DIRECTORA)

    with pytest.raises(UsuarioRechazado, match="ya es del usuario directora"):
        ejecutar(
            motor,
            ["crear", "subdirectora", "--rol", "direccion", "--nombre", "S", "--correo", "Directora@Ejemplo.cl"],
        )


def test_listar_muestra_rol_correo_y_desactivados(motor):
    ejecutar(motor, CREAR_DIRECTORA)
    ejecutar(motor, ["desactivar", "directora"])

    linea = linea_de(motor, "directora")

    assert "Dirección" in linea and "directora@ejemplo.cl (sin verificar)" in linea
    assert "todavía no pone su contraseña" in linea and "(desactivado)" in linea


def test_el_correo_queda_verificado_al_usar_un_enlace_que_llego_ahi(conexion, motor):
    correo = CorreoDePrueba()
    ejecutar(motor, CREAR_DIRECTORA, correo=correo)

    poner_con_la_app(conexion, token_de(correo.mandados[0].texto), CLAVE)

    linea = linea_de(motor, "directora")
    assert "directora@ejemplo.cl" in linea
    assert "sin verificar" not in linea and "todavía no pone" not in linea and "sin app" not in linea


def test_un_enlace_pasado_a_mano_no_verifica_el_correo(conexion, motor):
    lineas = ejecutar(motor, CREAR_DIRECTORA)

    poner_con_la_app(conexion, token_de(lineas[-1]), CLAVE)

    assert "directora@ejemplo.cl (sin verificar)" in linea_de(motor, "directora")


def test_cambiar_el_correo_lo_deja_sin_verificar_y_cierra_los_enlaces(conexion, motor):
    correo = CorreoDePrueba()
    ejecutar(motor, CREAR_DIRECTORA, correo=correo)

    lineas = ejecutar(motor, ["correo", "directora", "Nueva@Ejemplo.cl"])

    assert lineas[0] == "El correo de directora queda en nueva@ejemplo.cl."
    assert "nueva@ejemplo.cl (sin verificar)" in linea_de(motor, "directora")
    # El enlace iba al correo de antes.
    with pytest.raises(EnlaceQueNoSirve):
        poner_clave_con_enlace(conexion, token_de(correo.mandados[0].texto), CLAVE)


def test_enlace_manda_uno_nuevo_y_el_anterior_deja_de_servir(conexion, motor):
    correo = CorreoDePrueba()
    ejecutar(motor, CREAR_DIRECTORA, correo=correo)

    lineas = ejecutar(motor, ["enlace", "directora"], correo=correo)

    assert lineas[0].startswith("Se mandó a directora@ejemplo.cl")
    primero, segundo = (token_de(mensaje.texto) for mensaje in correo.mandados)
    with pytest.raises(EnlaceQueNoSirve):
        poner_clave_con_enlace(conexion, primero, CLAVE)
    ahora = datetime.now(UTC)
    secreto = poner_con_la_app(conexion, segundo, CLAVE, ahora)
    assert entra(conexion, "directora", CLAVE, secreto, ahora + timedelta(minutes=1))


def test_clave_pone_una_contraseña_a_mano_a_quien_ya_tiene_la_app(conexion, motor):
    ejecutar(motor, CREAR_DIRECTORA)
    dejar_la_app(conexion, "directora")

    ejecutar(motor, ["clave", "directora"], escribe("la clave nueva de hoy", "la clave nueva de hoy"))

    # La app sigue igual: entra con la contraseña nueva y el codigo de siempre.
    assert iniciar_sesion(conexion, "directora", "la clave nueva de hoy", codigo=codigo_de_la_app()).token
    assert "sin app de autenticación" not in linea_de(motor, "directora")


def test_a_quien_no_tiene_la_app_no_se_le_pide_la_contraseña(motor):
    """Sin la app no entraria igual: lo que le sirve es un enlace. Se dice antes de pedir la
    contraseña, para no escribirla dos veces para nada."""
    ejecutar(motor, CREAR_DIRECTORA)
    pedidas = []

    with pytest.raises(UsuarioRechazado, match="todavía no configura su app"):
        ejecutar(motor, ["clave", "directora"], lambda pregunta: pedidas.append(pregunta) or CLAVE)

    assert pedidas == []
    assert "todavía no pone su contraseña" in linea_de(motor, "directora")


def test_si_las_dos_claves_no_coinciden_no_se_cambia(conexion, motor):
    ejecutar(motor, CREAR_DIRECTORA)
    dejar_la_app(conexion, "directora")

    with pytest.raises(ClaveNoCoincide):
        ejecutar(motor, ["clave", "directora"], escribe(CLAVE, "otra clave cualquiera"))

    assert iniciar_sesion(conexion, "directora", CLAVE).rechazo is not None


def test_una_clave_corta_no_se_acepta(conexion, motor):
    ejecutar(motor, CREAR_DIRECTORA)
    dejar_la_app(conexion, "directora")

    with pytest.raises(UsuarioRechazado, match="al menos 10"):
        ejecutar(motor, ["clave", "directora"], escribe("corta", "corta"))


def test_eliminar_a_quien_nunca_registro_nada(conexion, motor):
    ejecutar(motor, CREAR_DIRECTORA)
    dejar_la_app(conexion, "directora")
    ejecutar(motor, ["clave", "directora"], escribe(CLAVE, CLAVE))
    # Entrar al sistema no cuenta como registrar algo, y su sesion se borra con ella.
    assert iniciar_sesion(conexion, "directora", CLAVE, codigo=codigo_de_la_app()).token

    lineas = ejecutar(motor, ["eliminar", "directora"], preguntar=responde("directora"))

    assert lineas == ["Usuario directora eliminado."]
    assert not any(" directora " in linea for linea in ejecutar(motor, ["listar"]))
    quien_era = conexion.execute(text(
        "SELECT detalle->>'nombre' FROM nucleo.registro_auditoria"
        " WHERE accion = 'usuario_eliminado' ORDER BY id DESC LIMIT 1"
    )).scalar()
    assert quien_era == "Directora"


def test_eliminar_pide_escribir_el_usuario_de_nuevo(motor):
    ejecutar(motor, CREAR_DIRECTORA)

    with pytest.raises(UsuarioRechazado, match="no coincide"):
        ejecutar(motor, ["eliminar", "directora"], preguntar=responde("otra"))

    assert linea_de(motor, "directora")


def test_a_quien_registro_algo_no_se_lo_elimina_ni_se_le_pregunta(conexion, motor):
    ejecutar(motor, CREAR_DIRECTORA)
    auditoria.anotar(conexion, "directora", "exportacion", "sintesis", {"que": "sintesis", "formato": "xlsx", "filas": 1})
    preguntas = []

    with pytest.raises(UsuarioRechazado, match="Desactívalo"):
        ejecutar(motor, ["eliminar", "directora"], preguntar=lambda pregunta: preguntas.append(pregunta) or "directora")

    assert preguntas == []
    assert linea_de(motor, "directora")


def test_cambiar_el_rol_cierra_las_sesiones_y_quita_la_unidad(conexion, motor):
    ejecutar(motor, ["crear", "referente1", "--rol", "referente", "--nombre", "R", "--correo", "r@ejemplo.cl"])
    dejar_la_app(conexion, "referente1")
    ejecutar(motor, ["clave", "referente1"], escribe(CLAVE, CLAVE))
    conexion.execute(text("UPDATE nucleo.usuario SET unidad = 'Curso de Vida' WHERE usuario = 'referente1'"))
    abierta = iniciar_sesion(conexion, "referente1", CLAVE, codigo=codigo_de_la_app()).token
    assert abierta

    lineas = ejecutar(motor, ["rol", "referente1", "direccion"])

    assert lineas == ["referente1 queda como Dirección. Sus sesiones abiertas se cerraron."]
    assert usuario_de_la_sesion(conexion, abierta) is None
    linea = linea_de(motor, "referente1")
    assert "Dirección" in linea and "Curso de Vida" not in linea


def test_quien_pasa_a_referente_queda_sin_unidad(motor):
    ejecutar(motor, CREAR_DIRECTORA)

    lineas = ejecutar(motor, ["rol", "directora", "referente"])

    assert lineas[1].startswith("Todavía no tiene unidad")


def test_renombrar_mantiene_el_correo_y_la_clave(conexion, motor):
    ejecutar(motor, CREAR_DIRECTORA)
    dejar_la_app(conexion, "directora")
    ejecutar(motor, ["clave", "directora"], escribe(CLAVE, CLAVE))

    lineas = ejecutar(motor, ["renombrar", "directora", "Directora2"])

    assert lineas == ["directora ahora entra como directora2. Su correo, su contraseña y su app siguen iguales."]
    assert iniciar_sesion(conexion, "directora2", CLAVE, codigo=codigo_de_la_app()).token is not None
    assert iniciar_sesion(conexion, "directora", CLAVE).rechazo is not None
    assert "directora@ejemplo.cl" in linea_de(motor, "directora2")


def test_no_se_renombra_con_un_usuario_que_ya_existe(motor):
    ejecutar(motor, CREAR_DIRECTORA)
    ejecutar(motor, ["crear", "otra", "--rol", "direccion", "--nombre", "Otra", "--correo", "otra@ejemplo.cl"])

    with pytest.raises(UsuarioRechazado, match="Ya existe el usuario otra"):
        ejecutar(motor, ["renombrar", "directora", "otra"])


def test_cambiar_el_nombre_de_la_persona(motor):
    ejecutar(motor, CREAR_DIRECTORA)

    lineas = ejecutar(motor, ["nombre", "directora", "  María Pérez "])

    assert lineas == ["El nombre de directora queda en «María Pérez»."]
    assert "María Pérez" in linea_de(motor, "directora")
