# El comando que crea y administra usuarios desde la terminal.

import re

import pytest

from krishna.comandos.usuarios import ClaveNoCoincide, ejecutar
from krishna.dominio.puertos import CorreoNoEnviado
from krishna.servicio.acceso import EnlaceQueNoSirve, UsuarioRechazado, iniciar_sesion, poner_clave_con_enlace
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino.
from test_libros import MotorPrestado

CLAVE = "una clave de prueba"
CREAR_DIRECTORA = ["crear", "directora", "--rol", "direccion", "--nombre", "Directora", "--correo", "directora@ejemplo.cl"]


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

    poner_clave_con_enlace(conexion, token_de(mensaje.texto), CLAVE)

    assert iniciar_sesion(conexion, "aortiz", CLAVE).rechazo is None


def test_sin_correo_configurado_el_enlace_queda_en_la_terminal(conexion, motor):
    lineas = ejecutar(motor, CREAR_DIRECTORA)

    assert lineas[1] == "KRISHNA todavía no tiene cómo mandar correos."
    poner_clave_con_enlace(conexion, token_de(lineas[-1]), CLAVE)
    assert iniciar_sesion(conexion, "directora", CLAVE).rechazo is None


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

    poner_clave_con_enlace(conexion, token_de(correo.mandados[0].texto), CLAVE)

    linea = linea_de(motor, "directora")
    assert "directora@ejemplo.cl" in linea
    assert "sin verificar" not in linea and "todavía no pone" not in linea


def test_un_enlace_pasado_a_mano_no_verifica_el_correo(conexion, motor):
    lineas = ejecutar(motor, CREAR_DIRECTORA)

    poner_clave_con_enlace(conexion, token_de(lineas[-1]), CLAVE)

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
    poner_clave_con_enlace(conexion, segundo, CLAVE)
    assert iniciar_sesion(conexion, "directora", CLAVE).rechazo is None


def test_clave_pone_una_contraseña_a_mano(conexion, motor):
    ejecutar(motor, CREAR_DIRECTORA)

    ejecutar(motor, ["clave", "directora"], escribe("la clave nueva de hoy", "la clave nueva de hoy"))

    assert iniciar_sesion(conexion, "directora", "la clave nueva de hoy").rechazo is None


def test_si_las_dos_claves_no_coinciden_no_se_cambia(conexion, motor):
    ejecutar(motor, CREAR_DIRECTORA)

    with pytest.raises(ClaveNoCoincide):
        ejecutar(motor, ["clave", "directora"], escribe(CLAVE, "otra clave cualquiera"))

    assert iniciar_sesion(conexion, "directora", CLAVE).rechazo is not None


def test_una_clave_corta_no_se_acepta(motor):
    ejecutar(motor, CREAR_DIRECTORA)

    with pytest.raises(UsuarioRechazado, match="al menos 10"):
        ejecutar(motor, ["clave", "directora"], escribe("corta", "corta"))
