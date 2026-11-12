# Los compromisos de gestion con la base (RF12, HU-11, HU-12, HU-28): se anotan, se les
# hace seguimiento sin cambiarlos, y cada uno los ve y los anota segun su unidad.

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from krishna.almacen.auditoria import registros
from krishna.dominio import auditoria as acciones
from krishna.dominio.acceso import DIRECCION, GESTION_ESTRATEGICA, INFORMACION_PARA_LA_GESTION, REFERENTE
from krishna.dominio.compromisos import COMPROMISO, CUMPLIDO, OBSERVACION, PENDIENTE, CompromisoPedido
from krishna.servicio.acceso import asignar_unidad, crear_usuario
from krishna.servicio.compromisos import NoExiste, anotar_compromiso, compromisos_del_establecimiento, seguir_compromiso
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from app_de_prueba import codigo_de_la_app, dejar_la_app
from test_libros import MotorPrestado, motor  # noqa: F401
from test_rutas_protegidas import principal  # noqa: F401

HOY = date(2026, 10, 29)
CLAVE = "una clave de prueba"
# IAAPS-12, el ingreso precoz, es de Curso de Vida; IAAPS-14, la diabetes, de Condiciones
# de Salud.
DE_CURSO_DE_VIDA = "IAAPS-12"
DE_CONDICIONES_DE_SALUD = "IAAPS-14"


def cesfam(conexion):
    return conexion.execute(text("SELECT id FROM nucleo.establecimiento WHERE codigo_deis = '123456'")).scalar()


def un_compromiso(conexion, codigo=DE_CURSO_DE_VIDA, plazo=date(2026, 11, 30)):
    pedido = CompromisoPedido(COMPROMISO, "Rescatar a las gestantes que no llegaron", "Matrona de sector", plazo)
    return anotar_compromiso(conexion, cesfam(conexion), codigo, 2026, 3, pedido, HOY, quien="gestora")


def test_un_compromiso_queda_pendiente_hasta_que_se_le_anota_que_paso(conexion, motor):  # noqa: F811
    compromiso = un_compromiso(conexion)

    [anotado] = compromisos_del_establecimiento(conexion, cesfam(conexion), HOY)
    assert (anotado["estado"], anotado["vencido"], anotado["seguimiento"]) == (PENDIENTE, False, [])
    assert (anotado["unidad"], anotado["corte"]) == ("Curso de Vida", 3)
    assert "Ingreso precoz" in anotado["enunciado"]

    seguir_compromiso(conexion, compromiso, CUMPLIDO, "Se rescataron doce", quien="gestora")

    [seguido] = compromisos_del_establecimiento(conexion, cesfam(conexion), HOY)
    assert seguido["estado"] == CUMPLIDO
    assert [s["nota"] for s in seguido["seguimiento"]] == ["Se rescataron doce"]
    [registro] = registros(conexion, accion=acciones.COMPROMISO_SEGUIDO)
    assert (registro["detalle"]["estado"], registro["detalle"]["antes"]) == ("cumplido", "pendiente")
    assert len(registros(conexion, accion=acciones.COMPROMISO_ANOTADO)) == 1


def test_pasado_el_plazo_sin_cumplirse_queda_vencido(conexion, motor):  # noqa: F811
    un_compromiso(conexion, plazo=date(2026, 11, 30))

    [en_diciembre] = compromisos_del_establecimiento(conexion, cesfam(conexion), date(2026, 12, 1))

    assert en_diciembre["vencido"]


def test_la_base_no_deja_cambiar_ni_borrar_un_compromiso(conexion, motor):  # noqa: F811
    compromiso = un_compromiso(conexion)

    for orden in (
        "UPDATE indicadores.compromiso SET responsable = 'otra persona' WHERE id = :id",
        "DELETE FROM indicadores.compromiso WHERE id = :id",
    ):
        with pytest.raises(DBAPIError, match="se le anota un seguimiento"), conexion.begin_nested():
            conexion.execute(text(orden), {"id": compromiso})


def test_un_indicador_que_no_esta_en_el_catalogo_no_lleva_compromisos(conexion, motor):  # noqa: F811
    with pytest.raises(NoExiste, match="no tiene un indicador IAAPS-99"):
        un_compromiso(conexion, codigo="IAAPS-99")


# ---------------------------------------------------------------------------
# Quien ve y quien anota: la unidad del indicador y Dirección.
# ---------------------------------------------------------------------------

@pytest.fixture
def personas(conexion, motor):  # noqa: F811
    """Un referente de Curso de Vida, uno de Condiciones de Salud, la gestora, Dirección y la
    U. de Información para la Gestión."""
    for usuario, rol in (
        ("referente", REFERENTE), ("otro-referente", REFERENTE), ("gestora", GESTION_ESTRATEGICA),
        ("direccion", DIRECCION), ("uig", INFORMACION_PARA_LA_GESTION),
    ):
        crear_usuario(conexion, usuario, usuario, rol, CLAVE, quien="prueba")
        dejar_la_app(conexion, usuario)
    asignar_unidad(conexion, "referente", "Curso de Vida", quien="admin")
    asignar_unidad(conexion, "otro-referente", "Condiciones de Salud", quien="admin")


def entrar(principal, usuario):  # noqa: F811
    cliente = TestClient(principal.app)
    respuesta = cliente.post("/sesion", json={"usuario": usuario, "clave": CLAVE, "codigo": codigo_de_la_app()})
    assert respuesta.status_code == 200, respuesta.text
    return cliente


def pedido(codigo, tipo=COMPROMISO):
    datos = {"codigo": codigo, "anio": 2026, "corte": 3, "tipo": tipo, "descripcion": "Revisar la agenda"}
    if tipo == COMPROMISO:
        datos |= {"responsable": "Jefa de SOME", "plazo": "2099-12-31"}
    return datos


def test_el_referente_anota_en_los_de_su_unidad_y_no_en_otros(principal, conexion, personas):  # noqa: F811
    cliente = entrar(principal, "referente")
    ruta = f"/establecimientos/{cesfam(conexion)}/compromisos"

    assert cliente.post(ruta, json=pedido(DE_CURSO_DE_VIDA)).status_code == 201
    assert cliente.post(ruta, json=pedido(DE_CONDICIONES_DE_SALUD)).status_code == 403


def test_cada_uno_ve_los_compromisos_que_le_tocan(principal, conexion, personas):  # noqa: F811
    un_compromiso(conexion, codigo=DE_CURSO_DE_VIDA)
    un_compromiso(conexion, codigo=DE_CONDICIONES_DE_SALUD)
    ruta = f"/establecimientos/{cesfam(conexion)}/compromisos"

    def codigos(usuario):
        return {c["codigo"] for c in entrar(principal, usuario).get(ruta).json()}

    assert codigos("referente") == {DE_CURSO_DE_VIDA}
    assert codigos("direccion") == {DE_CURSO_DE_VIDA, DE_CONDICIONES_DE_SALUD}
    # Tabula los libros, pero lo que una unidad se comprometio a hacer no es asunto suyo.
    assert entrar(principal, "uig").get(ruta).status_code == 403


def test_direccion_los_mira_pero_no_los_anota(principal, conexion, personas):  # noqa: F811
    respuesta = entrar(principal, "direccion").post(
        f"/establecimientos/{cesfam(conexion)}/compromisos", json=pedido(DE_CURSO_DE_VIDA)
    )

    assert respuesta.status_code == 403


def test_el_seguimiento_de_otra_unidad_no_se_anota(principal, conexion, personas):  # noqa: F811
    propio = un_compromiso(conexion, codigo=DE_CURSO_DE_VIDA)
    ajeno = un_compromiso(conexion, codigo=DE_CONDICIONES_DE_SALUD)
    cliente = entrar(principal, "referente")

    assert cliente.post(f"/compromisos/{ajeno}/seguimiento", json={"estado": "cumplido"}).status_code == 403
    assert cliente.post(f"/compromisos/{propio}/seguimiento", json={"estado": "cumplido"}).status_code == 201
    assert cliente.post("/compromisos/999999/seguimiento", json={"estado": "cumplido"}).status_code == 404


def test_una_observacion_se_anota_sin_plazo_y_no_tiene_seguimiento(principal, conexion, personas):  # noqa: F811
    cliente = entrar(principal, "gestora")
    anotada = cliente.post(
        f"/establecimientos/{cesfam(conexion)}/compromisos", json=pedido(DE_CURSO_DE_VIDA, OBSERVACION)
    )
    assert anotada.status_code == 201

    seguida = cliente.post(f"/compromisos/{anotada.json()['id']}/seguimiento", json={"estado": "cumplido"})

    assert seguida.status_code == 422
    assert "Una observación no tiene seguimiento" in seguida.json()["detail"]
