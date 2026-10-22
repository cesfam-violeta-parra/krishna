# El comando que crea y administra usuarios desde la terminal.

import pytest

from krishna.comandos.usuarios import ClaveNoCoincide, ejecutar
from krishna.servicio.acceso import UsuarioRechazado, iniciar_sesion
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino.
from test_libros import MotorPrestado

CLAVE = "una clave de prueba"


def escribe(*claves):
    """Lo que la persona escribe cada vez que el comando le pide la contraseña."""
    pendientes = list(claves)
    return lambda _pregunta: pendientes.pop(0)


@pytest.fixture
def motor(conexion):
    return MotorPrestado(conexion)


def test_crear_un_administrador_y_entrar_con_el(conexion, motor):
    lineas = ejecutar(motor, ["crear", "AOrtiz", "--rol", "administrador", "--nombre", "Alejandro Ortiz"],
                      escribe(CLAVE, CLAVE))

    assert lineas == ["Usuario aortiz creado como Administrador."]
    assert iniciar_sesion(conexion, "aortiz", CLAVE).rechazo is None


def test_si_las_dos_claves_no_coinciden_no_se_crea(conexion, motor):
    with pytest.raises(ClaveNoCoincide):
        ejecutar(motor, ["crear", "aortiz", "--rol", "administrador", "--nombre", "A"],
                 escribe(CLAVE, "otra clave cualquiera"))

    # Se mira que aortiz no este, y no que la lista este vacia: la base de pruebas puede
    # tener otros usuarios que dejo alguien mas.
    assert not any("aortiz" in linea for linea in ejecutar(motor, ["listar"]))


def test_una_clave_corta_no_se_acepta(motor):
    with pytest.raises(UsuarioRechazado, match="al menos 10"):
        ejecutar(motor, ["crear", "aortiz", "--rol", "administrador", "--nombre", "A"], escribe("corta", "corta"))


def test_listar_muestra_rol_y_desactivados(motor):
    ejecutar(motor, ["crear", "directora", "--rol", "direccion", "--nombre", "Directora"], escribe(CLAVE, CLAVE))
    ejecutar(motor, ["desactivar", "directora"])

    [linea] = [linea for linea in ejecutar(motor, ["listar"]) if "directora" in linea]

    assert "Dirección" in linea and "(desactivado)" in linea


def test_cambiar_la_clave(conexion, motor):
    ejecutar(motor, ["crear", "directora", "--rol", "direccion", "--nombre", "Directora"], escribe(CLAVE, CLAVE))

    ejecutar(motor, ["clave", "directora"], escribe("la clave nueva de hoy", "la clave nueva de hoy"))

    assert iniciar_sesion(conexion, "directora", "la clave nueva de hoy").rechazo is None
