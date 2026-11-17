# Ninguna ruta atiende sin sesion, y ninguna atiende a un rol sin su permiso (RNF02).
#
# Las pruebas no nombran las rutas una por una: recorren todas las que tiene el servicio.
# Si mañana se agrega una ruta y se olvida protegerla, esta prueba falla sola.

import os
import re
from pathlib import Path

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import text

from krishna.dominio.acceso import (
    ANOTAR_COMPROMISOS,
    ANOTAR_PLANTILLAS,
    CERRAR_CORTES,
    GESTION_ESTRATEGICA,
    INFORMACION_PARA_LA_GESTION,
    MANEJAR_LIBROS,
    NOMBRE_DEL_ROL,
    PONER_METAS,
    PONER_POBLACION,
    REFERENTE,
    ROLES,
    VER_INDICADORES,
    VER_AUDITORIA,
    VER_COMPROMISOS,
    VER_INDICE,
    VER_SINTESIS,
    puede,
)
from krishna.ingesta.catalogo_yaml import leer_catalogo
from krishna.servicio.acceso import crear_usuario
from krishna.servicio.catalogo import aplicar_catalogo
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino.
from app_de_prueba import codigo_de_la_app, dejar_la_app
from test_catalogo import CATALOGO
from test_libros import MotorPrestado

# Las que atienden sin sesion: la que dice que el servicio responde, que el despliegue
# consulta, entrar y salir, y las del enlace para poner la contraseña, que usa justo
# quien no puede entrar.
ABIERTAS = {
    ("GET", "/"), ("POST", "/sesion"), ("DELETE", "/sesion"),
    ("POST", "/clave/olvido"), ("POST", "/clave/enlace"), ("POST", "/clave/codigo"), ("POST", "/clave/nueva"),
}
# Piden sesion pero ningun permiso: cualquiera que este adentro puede saber quien es, y
# pedir un enlace para cambiar su propia contraseña.
SOLO_CON_SESION = {("GET", "/sesion"), ("POST", "/clave/cambio")}
CLAVE = "una clave de prueba"

# El permiso de cada ruta, escrito aqui aparte del servicio. Que una ruta pida algun
# permiso no basta: tiene que pedir el que le toca. Una ruta nueva hace fallar la prueba
# hasta que alguien decida, aqui, quien puede usarla.
PERMISO_DE_LA_RUTA = {
    ("GET", "/mediciones"): VER_INDICADORES,
    ("GET", "/indicadores"): VER_INDICADORES,
    ("GET", "/mediciones/{medicion_id}"): VER_INDICADORES,
    ("GET", "/mediciones/{medicion_id}/historial"): VER_INDICADORES,
    ("GET", "/mediciones/{medicion_id}/linaje"): VER_INDICADORES,
    ("GET", "/mediciones/{medicion_id}/carga"): VER_INDICADORES,
    ("GET", "/mediciones/{medicion_id}/plantilla"): VER_INDICADORES,
    ("GET", "/establecimientos"): VER_INDICADORES,
    ("GET", "/establecimientos/{establecimiento_id}/metas"): VER_INDICADORES,
    ("GET", "/establecimientos/{establecimiento_id}/metas/{codigo}"): VER_INDICADORES,
    ("GET", "/establecimientos/{establecimiento_id}/poblacion"): VER_INDICADORES,
    ("GET", "/establecimientos/{establecimiento_id}/plantillas"): VER_INDICADORES,
    ("GET", "/establecimientos/{establecimiento_id}/plantillas/{codigo}/{corte}"): VER_INDICADORES,
    ("GET", "/establecimientos/{establecimiento_id}/indice"): VER_INDICE,
    ("GET", "/establecimientos/{establecimiento_id}/proyeccion"): VER_INDICADORES,
    ("GET", "/establecimientos/{establecimiento_id}/compromisos"): VER_COMPROMISOS,
    ("GET", "/establecimientos/{establecimiento_id}/indice/{anio}/cortes/{corte}/cierres"): VER_INDICE,
    ("GET", "/establecimientos/{establecimiento_id}/indice/{anio}/comparacion"): VER_INDICE,
    ("GET", "/establecimientos/{establecimiento_id}/sintesis"): VER_SINTESIS,
    ("GET", "/establecimientos/{establecimiento_id}/estado-del-corte"): VER_INDICADORES,
    ("GET", "/establecimientos/{establecimiento_id}/sintesis/exportar"): VER_SINTESIS,
    ("GET", "/indicadores/{codigo}/exportar"): VER_INDICADORES,
    ("GET", "/auditoria"): VER_AUDITORIA,
    ("GET", "/auditoria/integridad"): VER_AUDITORIA,
    ("POST", "/libros"): MANEJAR_LIBROS,
    ("GET", "/libros"): MANEJAR_LIBROS,
    ("POST", "/libros/archivar-todos"): MANEJAR_LIBROS,
    ("DELETE", "/libros/archivados"): MANEJAR_LIBROS,
    ("GET", "/libros/{carga_id}"): MANEJAR_LIBROS,
    ("POST", "/libros/{carga_id}/reintentar"): MANEJAR_LIBROS,
    ("POST", "/libros/{carga_id}/archivar"): MANEJAR_LIBROS,
    ("POST", "/libros/{carga_id}/sacar-del-archivo"): MANEJAR_LIBROS,
    ("DELETE", "/libros/{carga_id}"): MANEJAR_LIBROS,
    ("POST", "/cargas/{carga_id}/recalcular"): MANEJAR_LIBROS,
    ("POST", "/establecimientos/{establecimiento_id}/metas/{codigo}"): PONER_METAS,
    ("POST", "/establecimientos/{establecimiento_id}/poblacion"): PONER_POBLACION,
    ("POST", "/establecimientos/{establecimiento_id}/poblacion-total"): PONER_POBLACION,
    ("POST", "/establecimientos/{establecimiento_id}/indice/{anio}/cortes/{corte}/cierre"): CERRAR_CORTES,
    ("POST", "/establecimientos/{establecimiento_id}/plantillas/{codigo}"): ANOTAR_PLANTILLAS,
    ("POST", "/establecimientos/{establecimiento_id}/compromisos"): ANOTAR_COMPROMISOS,
    ("POST", "/compromisos/{compromiso_id}/seguimiento"): ANOTAR_COMPROMISOS,
}


@pytest.fixture
def principal(conexion, monkeypatch):
    """El servicio, atendiendo con la conexion de la prueba."""
    # El servicio arma su motor al importarse, con KRISHNA_BD_URL, que en el CI no existe.
    # No se conecta con ella: el motor se cambia enseguida por la conexion de la prueba.
    if "KRISHNA_BD_URL" not in os.environ:
        monkeypatch.setenv("KRISHNA_BD_URL", os.environ["KRISHNA_BD_PRUEBA_URL"])
    from krishna.servicio import principal

    monkeypatch.setattr(principal, "motor", MotorPrestado(conexion))
    return principal


def rutas(principal):
    """Cada ruta del servicio con cada uno de sus metodos."""
    for ruta in principal.app.routes:
        if isinstance(ruta, APIRoute):
            for metodo in sorted(ruta.methods):
                yield metodo, ruta


def permiso_de(ruta):
    """El permiso que pide una ruta, buscado entre sus dependencias, o None."""
    pendientes = list(ruta.dependant.dependencies)
    while pendientes:
        dependencia = pendientes.pop()
        if hasattr(dependencia.call, "permiso"):
            return dependencia.call.permiso
        pendientes.extend(dependencia.dependencies)
    return None


def direccion(ruta):
    """La ruta con un valor cualquiera en cada parametro: /libros/{carga_id} → /libros/1."""
    return re.sub(r"\{[^}]+\}", "1", ruta.path)


def pedir(cliente, metodo, ruta):
    return cliente.request(metodo, direccion(ruta))


def con_sesion(principal, rol):
    cliente = TestClient(principal.app)
    respuesta = cliente.post("/sesion", json={"usuario": rol.replace("_", "-"), "clave": CLAVE, "codigo": codigo_de_la_app()})
    assert respuesta.status_code == 200, respuesta.text
    return cliente


@pytest.fixture
def usuarios(conexion):
    """Un usuario de cada rol, que se llama como su rol, con su app configurada."""
    for rol in ROLES:
        crear_usuario(conexion, rol.replace("_", "-"), NOMBRE_DEL_ROL[rol], rol, CLAVE, quien="prueba")
    dejar_la_app(conexion, *(rol.replace("_", "-") for rol in ROLES))


def test_cada_ruta_pide_el_permiso_que_le_toca(principal):
    distintas = {
        f"{metodo} {ruta.path}": (permiso_de(ruta), PERMISO_DE_LA_RUTA.get((metodo, ruta.path)))
        for metodo, ruta in rutas(principal)
        if (metodo, ruta.path) not in ABIERTAS | SOLO_CON_SESION
        and permiso_de(ruta) != PERMISO_DE_LA_RUTA.get((metodo, ruta.path))
    }
    assert distintas == {}


def test_la_tabla_no_nombra_rutas_que_ya_no_existen(principal):
    existentes = {(metodo, ruta.path) for metodo, ruta in rutas(principal)}
    assert set(PERMISO_DE_LA_RUTA) - existentes == set()


def test_sin_sesion_ninguna_ruta_atiende(principal):
    cliente = TestClient(principal.app)
    atendidas = [
        f"{metodo} {ruta.path}: {respuesta.status_code}"
        for metodo, ruta in rutas(principal)
        if (metodo, ruta.path) not in ABIERTAS
        and (respuesta := pedir(cliente, metodo, ruta)).status_code != 401
    ]
    assert atendidas == []


def test_un_token_inventado_tampoco(principal):
    cliente = TestClient(principal.app, cookies={"krishna_sesion": "inventado"})
    assert cliente.get("/indicadores").status_code == 401


def test_ningun_rol_entra_donde_no_le_toca(principal, usuarios):
    """Las pruebas negativas de RNF02: cada rol, contra cada ruta que no le corresponde."""
    atendidas = []
    for rol in ROLES:
        cliente = con_sesion(principal, rol)
        for metodo, ruta in rutas(principal):
            permiso = permiso_de(ruta)
            if permiso is None or puede(rol, permiso):
                continue
            respuesta = pedir(cliente, metodo, ruta)
            if respuesta.status_code != 403:
                atendidas.append(f"{rol}: {metodo} {ruta.path}: {respuesta.status_code}")
    assert atendidas == []


def test_cada_rol_entra_donde_le_toca(principal, usuarios):
    """Del otro lado: lo que si le toca no lo rechaza el acceso. Solo lecturas, para no
    cambiar nada; puede faltar el dato (404) o un parametro (422), pero no el permiso."""
    rechazadas = []
    for rol in ROLES:
        cliente = con_sesion(principal, rol)
        for metodo, ruta in rutas(principal):
            permiso = permiso_de(ruta)
            if metodo != "GET" or permiso is None or not puede(rol, permiso):
                continue
            respuesta = pedir(cliente, metodo, ruta)
            if respuesta.status_code in (401, 403):
                rechazadas.append(f"{rol}: {metodo} {ruta.path}: {respuesta.status_code}")
    assert rechazadas == []


def test_la_cookie_no_la_lee_la_pagina_ni_viaja_desde_otro_sitio(principal, usuarios):
    respuesta = TestClient(principal.app).post("/sesion", json={"usuario": "referente", "clave": CLAVE, "codigo": codigo_de_la_app()})

    cookie = respuesta.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=strict" in cookie
    assert respuesta.json()["permisos"] == ["ver_compromisos", "ver_indicadores"]


def atributos(respuesta):
    """Las partes de cada Set-Cookie de una respuesta, como conjuntos: el orden no importa."""
    return [set(cookie.split("; ")) for cookie in respuesta.headers.get_list("set-cookie")]


def con_la_llave(principal, monkeypatch):
    """El servicio como en parra con KRISHNA_COOKIE_SEGURA=1 y su direccion con HTTPS."""
    monkeypatch.setattr(principal, "COOKIE_SEGURA", True)
    monkeypatch.setattr(
        principal, "RUTA_DE_LA_COOKIE", principal.ruta_de_la_cookie(True, "https://parra.chillan.ubiobio.cl/cvp")
    )


def test_sin_la_llave_la_cookie_es_para_todo_el_servidor(principal, usuarios):
    """Como en el Mac y por http://...:8006: ruta / y sin Secure, que por HTTP no volveria."""
    respuesta = TestClient(principal.app).post("/sesion", json={"usuario": "referente", "clave": CLAVE, "codigo": codigo_de_la_app()})

    [cookie] = atributos(respuesta)
    assert "Path=/" in cookie
    assert "Secure" not in cookie


def test_con_la_llave_la_cookie_viaja_cifrada_y_solo_a_la_carpeta(principal, usuarios, monkeypatch):
    """Y al entrar se borra la de ruta / que pudo quedar de antes: si quedara, el servicio
    leeria esa y no la nueva."""
    con_la_llave(principal, monkeypatch)

    respuesta = TestClient(principal.app).post("/sesion", json={"usuario": "referente", "clave": CLAVE, "codigo": codigo_de_la_app()})

    cookies = atributos(respuesta)
    [puesta] = [cookie for cookie in cookies if "Max-Age=0" not in cookie]
    [borrada] = [cookie for cookie in cookies if "Max-Age=0" in cookie]
    assert {"Secure", "Path=/cvp", "HttpOnly", "SameSite=strict"} <= puesta
    assert "Path=/" in borrada


def test_con_la_llave_salir_borra_la_de_la_carpeta_y_la_de_antes(principal, monkeypatch):
    con_la_llave(principal, monkeypatch)

    borradas = atributos(TestClient(principal.app).delete("/sesion"))

    assert all("Max-Age=0" in cookie for cookie in borradas)
    assert {parte for cookie in borradas for parte in cookie if parte.startswith("Path=")} == {"Path=/cvp", "Path=/"}


@pytest.mark.parametrize(("segura", "direccion", "ruta"), [
    (True, "https://parra.chillan.ubiobio.cl/cvp", "/cvp"),
    (True, "https://parra.chillan.ubiobio.cl/cvp/", "/cvp"),
    (True, "http://localhost:5173", "/"),
    (True, "", "/"),
    (False, "https://parra.chillan.ubiobio.cl/cvp", "/"),
])
def test_la_ruta_de_la_cookie_sale_de_la_direccion_de_krishna(principal, segura, direccion, ruta):
    assert principal.ruta_de_la_cookie(segura, direccion) == ruta


def test_la_clave_mala_no_abre_sesion(principal, usuarios):
    cliente = TestClient(principal.app)

    respuesta = cliente.post("/sesion", json={"usuario": "referente", "clave": "otra clave cualquiera"})

    assert respuesta.status_code == 401
    assert "set-cookie" not in respuesta.headers
    assert cliente.get("/sesion").status_code == 401


def test_salir_cierra_la_sesion(principal, usuarios):
    cliente = con_sesion(principal, REFERENTE)
    assert cliente.get("/sesion").json()["usuario"] == "referente"

    cliente.delete("/sesion")

    assert cliente.get("/sesion").status_code == 401


def test_un_libro_subido_queda_a_nombre_de_quien_lo_subio(
    principal, usuarios, conexion, libro_de_prueba, monkeypatch, tmp_path
):
    aplicar_catalogo(conexion, *leer_catalogo(CATALOGO))
    conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('123456', 'CESFAM DE PRUEBA', 'Servicio de Salud de prueba')"
    ))
    monkeypatch.setattr(principal, "CARPETA_DE_LIBROS", tmp_path)
    # Procesarlo no es lo que se prueba aqui, y tardaria.
    monkeypatch.setattr(principal, "procesar_lo_pendiente", lambda: None)
    cliente = con_sesion(principal, INFORMACION_PARA_LA_GESTION)

    with Path(libro_de_prueba("MARZO")).open("rb") as libro:
        respuesta = cliente.post("/libros", files={"archivo": ("marzo.xlsm", libro)})

    assert respuesta.status_code == 201, respuesta.text
    cargado_por = conexion.execute(
        text("SELECT cargado_por FROM cruda.carga WHERE id = :id"), {"id": respuesta.json()["carga"]}
    ).scalar()
    assert cargado_por == "informacion-para-la-gestion"


def test_la_poblacion_la_pone_informacion_para_la_gestion_y_no_gestion_estrategica(principal, usuarios, conexion):
    """Un solo responsable por registro: Gestión Estratégica la ve, pero no la pone."""
    cesfam = conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('123456', 'CESFAM DE PRUEBA', 'Servicio de Salud de prueba') RETURNING id"
    )).scalar()
    pedidos = {
        "poblacion": {
            "anio": 2025, "fuente": "FONASA, corte 2025",
            "tramos": [{"sexo": "hombres", "desde": 20, "hasta": 24, "cantidad": 100}],
        },
        "poblacion-total": {"anio": 2025, "cantidad": 7200, "fuente": "FONASA, corte 2025"},
    }
    gestion = con_sesion(principal, GESTION_ESTRATEGICA)
    informacion = con_sesion(principal, INFORMACION_PARA_LA_GESTION)

    assert "poner_poblacion" not in gestion.get("/sesion").json()["permisos"]
    for ruta, pedido in pedidos.items():
        respuesta = gestion.post(f"/establecimientos/{cesfam}/{ruta}", json=pedido)
        assert (respuesta.status_code, respuesta.json()["detail"]) == (403, "Tu rol no permite hacer esto.")
    nada = gestion.get(f"/establecimientos/{cesfam}/poblacion", params={"anio": 2025}).json()
    assert (nada["vigente"], nada["total"]) == (None, None)

    for ruta, pedido in pedidos.items():
        assert informacion.post(f"/establecimientos/{cesfam}/{ruta}", json=pedido).status_code == 201


def test_la_documentacion_de_la_api_no_esta_abierta(principal):
    """Sin KRISHNA_DOCUMENTACION=1, /docs y /openapi.json no existen: no se reparte el mapa."""
    cliente = TestClient(principal.app)

    assert cliente.get("/docs").status_code == 404
    assert cliente.get("/redoc").status_code == 404
    assert cliente.get("/openapi.json").status_code == 404
