# El alcance por unidad (RF14, RNF02, RN7): un referente ve los indicadores de su unidad
# y no los de otras, por ninguna ruta. Son las pruebas negativas que pide RNF02: lo de
# otra unidad no llega ni en una lista, ni en una ficha, ni en una planilla.

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from krishna.almacen.auditoria import registros
from krishna.dominio import auditoria as acciones
from krishna.dominio.acceso import (
    ADMINISTRADOR,
    ANOTAR_PLANTILLAS,
    PERMISOS_DEL_ROL,
    REFERENTE,
    ve_el_indicador,
)
from krishna.dominio.plantilla import LA_RESPUESTA
from krishna.ingesta.fuente_excel import LibroREM
from krishna.servicio.acceso import UsuarioRechazado, asignar_unidad, crear_usuario
from krishna.servicio.alcance import DE_OTRA_UNIDAD as FUERA_DE_SU_ALCANCE
from krishna.servicio.cargas import guardar_libro, procesar_carga
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from app_de_prueba import codigo_de_la_app, dejar_la_app
from test_libros import MotorPrestado, abrir, motor  # noqa: F401
from test_rutas_protegidas import principal  # noqa: F401

CLAVE = "una clave de prueba"

# Con la propuesta del catalogo: IAAPS-12, el ingreso precoz, es de Curso de Vida; IAAPS-3,
# las consultas de morbilidad, de Gestión Estratégica.
DE_CURSO_DE_VIDA = "IAAPS-12"
DE_OTRA_UNIDAD = "IAAPS-3"


def test_un_referente_ve_solo_lo_de_su_unidad():
    assert ve_el_indicador(REFERENTE, "Curso de Vida", "Curso de Vida")
    assert not ve_el_indicador(REFERENTE, "Curso de Vida", "Condiciones de Salud")


def test_un_referente_sin_unidad_no_ve_nada():
    assert not ve_el_indicador(REFERENTE, None, "Curso de Vida")
    assert not ve_el_indicador(REFERENTE, None, None)


def test_los_demas_roles_ven_todo():
    assert ve_el_indicador(ADMINISTRADOR, None, "Curso de Vida")
    assert ve_el_indicador(ADMINISTRADOR, None, None)


@pytest.fixture
def con_libro(
    conexion, motor, libro_de_prueba  # noqa: F811
):
    """El catalogo, el CESFAM y un libro de marzo procesado. Devuelve el id del CESFAM."""
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    procesar_carga(motor, carga["id"], abrir)
    return conexion.execute(text("SELECT id FROM nucleo.establecimiento WHERE codigo_deis = '123456'")).scalar()


@pytest.fixture
def referente(conexion, con_libro):
    crear_usuario(conexion, "referente", "Referente de prueba", REFERENTE, CLAVE, quien="prueba")
    dejar_la_app(conexion, "referente")
    asignar_unidad(conexion, "referente", "Curso de Vida", quien="admin")
    return "referente"


def entrar(
    principal, usuario  # noqa: F811
):
    cliente = TestClient(principal.app)
    respuesta = cliente.post("/sesion", json={"usuario": usuario, "clave": CLAVE, "codigo": codigo_de_la_app()})
    assert respuesta.status_code == 200, respuesta.text
    return cliente


def medicion_de(conexion, codigo):
    return conexion.execute(text(
        "SELECT m.id FROM indicadores.medicion m"
        "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
        " WHERE d.codigo = :codigo LIMIT 1"
    ), {"codigo": codigo}).scalar()


def test_la_unidad_se_asigna_como_la_escribe_el_catalogo(conexion, con_libro):
    crear_usuario(conexion, "ana", "Ana", REFERENTE, CLAVE, quien="prueba")

    with pytest.raises(UsuarioRechazado, match="No hay indicadores de la unidad «Curso de vida»"):
        asignar_unidad(conexion, "ana", "Curso de vida", quien="admin")

    asignar_unidad(conexion, "ana", "Curso de Vida", quien="admin")
    [registro] = registros(conexion, accion=acciones.UNIDAD_ASIGNADA)
    assert registro["detalle"] == {"unidad": "Curso de Vida", "antes": None}


def test_la_sesion_dice_la_unidad(
    principal, referente  # noqa: F811
):
    sesion = entrar(principal, referente).get("/sesion").json()
    assert (sesion["unidad"], sesion["ve_solo_su_unidad"]) == ("Curso de Vida", True)


def test_la_lista_de_indicadores_trae_solo_los_de_su_unidad(
    principal, referente  # noqa: F811
):
    codigos = {i["codigo"] for i in entrar(principal, referente).get("/indicadores").json()}

    assert DE_CURSO_DE_VIDA in codigos and DE_OTRA_UNIDAD not in codigos


def test_las_mediciones_de_otra_unidad_no_llegan(
    principal, referente, conexion  # noqa: F811
):
    cliente = entrar(principal, referente)
    ajena, propia = medicion_de(conexion, DE_OTRA_UNIDAD), medicion_de(conexion, DE_CURSO_DE_VIDA)

    for ruta in ("", "/historial", "/linaje", "/carga"):
        assert cliente.get(f"/mediciones/{ajena}{ruta}").status_code == 403, ruta
        assert cliente.get(f"/mediciones/{propia}{ruta}").status_code == 200, ruta
    assert {m["codigo"] for m in cliente.get("/mediciones").json()} <= {DE_CURSO_DE_VIDA, "IAAPS-6.1.A",
                                                                       "IAAPS-6.1.B", "IAAPS-6.2", "IAAPS-7",
                                                                       "IAAPS-8", "IAAPS-13", "IAAPS-17",
                                                                       "IAAPS-18"}
    assert cliente.get(f"/mediciones?codigo={DE_OTRA_UNIDAD}").json() == []


def test_el_estado_la_proyeccion_y_las_metas_traen_solo_lo_suyo(
    principal, referente, con_libro, monkeypatch  # noqa: F811
):
    # Un dia fijo de 2026: con la fecha real, en un año que el catalogo todavia no tiene,
    # la proyeccion viene vacia y la prueba no miraria nada.
    monkeypatch.setattr(principal, "hoy_en_chile", lambda: date(2026, 8, 10))
    cliente = entrar(principal, referente)

    for ruta in ("estado-del-corte", "proyeccion"):
        codigos = {i["codigo"] for i in cliente.get(f"/establecimientos/{con_libro}/{ruta}").json()["indicadores"]}
        assert DE_CURSO_DE_VIDA in codigos and DE_OTRA_UNIDAD not in codigos, ruta
    metas = {m["codigo"] for m in cliente.get(f"/establecimientos/{con_libro}/metas").json()}
    assert DE_CURSO_DE_VIDA in metas and DE_OTRA_UNIDAD not in metas
    ajena = cliente.get(f"/establecimientos/{con_libro}/metas/{DE_OTRA_UNIDAD}?anio=2026")
    assert ajena.status_code == 403


def test_las_plantillas_de_otra_unidad_no_se_ven(
    principal, referente, con_libro  # noqa: F811
):
    """IAAPS-1 y 2.x se anotan en plantillas, y la propuesta no los pone en Curso de Vida."""
    cliente = entrar(principal, referente)

    assert cliente.get(f"/establecimientos/{con_libro}/plantillas?anio=2026").json() == []


def visita():
    """Lo que dice el formulario de la visita de supervision, para IAAPS-2.1."""
    return {
        "anio": 2026, "corte": 1, "respuestas": {LA_RESPUESTA: True}, "fuente": "Visita de supervisión",
        "fecha_del_documento": "2026-05-20", "en_lugar_de": None,
    }


def test_el_referente_no_anota_plantillas_ni_las_de_su_unidad(
    principal, conexion, referente, con_libro  # noqa: F811
):
    """Las ve, pero las anota Gestión Estratégica: IAAPS-2.1 es de la unidad de Gestión Estratégica."""
    asignar_unidad(conexion, referente, "Gestión Estratégica", quien="admin")
    cliente = entrar(principal, referente)

    visibles = {p["codigo"] for p in cliente.get(f"/establecimientos/{con_libro}/plantillas?anio=2026").json()}
    assert "IAAPS-2.1" in visibles
    rechazada = cliente.post(f"/establecimientos/{con_libro}/plantillas/IAAPS-2.1", json=visita())
    assert (rechazada.status_code, rechazada.json()["detail"]) == (403, "Tu rol no permite hacer esto.")


def test_si_un_referente_anotara_plantillas_seguiria_limitado_a_su_unidad(
    principal, conexion, referente, con_libro, monkeypatch  # noqa: F811
):
    """Hoy ningun rol que ve solo su unidad anota, pero la ruta revisa igual el alcance: con el
    permiso prestado, el referente anota la de su unidad y no la de Farmacia."""
    monkeypatch.setitem(PERMISOS_DEL_ROL, REFERENTE, PERMISOS_DEL_ROL[REFERENTE] | {ANOTAR_PLANTILLAS})
    asignar_unidad(conexion, referente, "Gestión Estratégica", quien="admin")
    cliente = entrar(principal, referente)

    propia = cliente.post(f"/establecimientos/{con_libro}/plantillas/IAAPS-2.1", json=visita())
    ajena = cliente.post(f"/establecimientos/{con_libro}/plantillas/IAAPS-2.2", json=visita())

    assert propia.status_code == 201, propia.text
    assert (ajena.status_code, ajena.json()["detail"]) == (403, FUERA_DE_SU_ALCANCE)


def test_no_exporta_un_indicador_de_otra_unidad(
    principal, referente, con_libro  # noqa: F811
):
    cliente = entrar(principal, referente)

    assert cliente.get(f"/indicadores/{DE_OTRA_UNIDAD}/exportar?establecimiento={con_libro}").status_code == 403
    assert cliente.get(f"/indicadores/{DE_CURSO_DE_VIDA}/exportar?establecimiento={con_libro}").status_code == 200


def test_un_referente_sin_unidad_no_ve_ningun_indicador(
    principal, conexion, con_libro  # noqa: F811
):
    crear_usuario(conexion, "nuevo", "Referente nuevo", REFERENTE, CLAVE, quien="prueba")
    dejar_la_app(conexion, "nuevo")

    assert entrar(principal, "nuevo").get("/indicadores").json() == []


def test_el_administrador_sigue_viendo_todo(
    principal, conexion, con_libro  # noqa: F811
):
    crear_usuario(conexion, "admin", "Administrador", ADMINISTRADOR, CLAVE, quien="prueba")
    dejar_la_app(conexion, "admin")

    codigos = {i["codigo"] for i in entrar(principal, "admin").get("/indicadores").json()}
    assert {DE_CURSO_DE_VIDA, DE_OTRA_UNIDAD} <= codigos
