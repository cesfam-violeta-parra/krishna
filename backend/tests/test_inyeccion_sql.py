# La defensa contra la inyeccion de SQL: en banda, a ciegas y fuera de banda.
#
# Hay tres capas, y cada una se prueba por separado:
#
#   1. El SQL no se arma con datos: se revisa el codigo de todo el backend.
#   2. Un ataque por cualquier entrada no cambia la respuesta: se recorren todas las rutas
#      con el rol del servicio. Como en test_rutas_protegidas, una ruta nueva entra sola.
#   3. Aunque un dia se colara una inyeccion, el rol no alcanza para sacar nada de la base
#      ni para ejecutar nada: se entra de verdad con ese rol y se intenta.
#
# Cada capa prueba tambien que su alarma suena, con un caso armado a proposito para que
# falle. Una prueba de seguridad que nunca puede fallar no dice nada.

import ast
import json
import re
import secrets
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import NoneType
from typing import Literal, get_args, get_origin
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError, InternalError, OperationalError, ProgrammingError

from krishna.almacen import compromisos as almacen_compromisos
from krishna.almacen.conexion import motor_de_la_base
from krishna.dominio.compromisos import CompromisoPedido
from krishna.dominio.plantilla import LA_RESPUESTA
from krishna.ingesta.catalogo_yaml import leer_catalogo
from krishna.ingesta.fuente_excel import LibroREM
from krishna.salida.correo import CorreoEnCarpeta
from krishna.servicio import cargas
from krishna.servicio.cargas import ProcesadoRechazado, guardar_libro, procesar_carga
from krishna.servicio.catalogo import aplicar_catalogo
from krishna.servicio.compromisos import anotar_compromiso, compromisos_del_establecimiento
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino. principal y usuarios son fixtures de alla.
from app_de_prueba import codigo_de_la_app
from test_catalogo import CATALOGO
from test_libros import MotorPrestado, abrir, estado_de, motor  # noqa: F401
from test_rutas_protegidas import CLAVE, principal, rutas, usuarios  # noqa: F401

CODIGO_FUENTE = Path(__file__).parents[1] / "src" / "krishna"
ROL = "krishna_servicio"
SIN_PERMISO = "42501"


# ---------------------------------------------------------------------------
# 1 · El SQL no se arma con datos
# ---------------------------------------------------------------------------

LLAMADAS_DE_SQL = {"text", "exec_driver_sql", "literal_column"}


def es_fija(nodo, fijas):
    """Si una expresion vale siempre lo mismo: solo texto escrito en el codigo y constantes."""
    match nodo:
        case ast.Constant(value=str()):
            return True
        case ast.Name(id=nombre):
            return nombre in fijas
        case ast.BinOp(op=ast.Add(), left=izquierda, right=derecha):
            return es_fija(izquierda, fijas) and es_fija(derecha, fijas)
        case ast.JoinedStr(values=partes):
            return all(es_fija(parte, fijas) for parte in partes)
        case ast.FormattedValue(value=valor):
            return es_fija(valor, fijas)
        case ast.Tuple(elts=elementos) | ast.List(elts=elementos):
            return all(es_fija(elemento, fijas) for elemento in elementos)
        case ast.Call(func=ast.Attribute(value=ast.Constant(), attr="join"), args=[argumento]):
            return es_fija(argumento, fijas)
        case ast.GeneratorExp(elt=elemento, generators=[ast.comprehension(target=ast.Name(id=nombre), iter=fuente)]):
            return es_fija(fuente, fijas) and es_fija(elemento, fijas | {nombre})
    return False


def nombres_fijos(arbol):
    """Las constantes de un archivo, y las variables que solo recorren listas de texto fijo."""
    asignaciones = [
        (nodo.targets[0].id, nodo.value)
        for nodo in arbol.body
        if isinstance(nodo, ast.Assign) and len(nodo.targets) == 1 and isinstance(nodo.targets[0], ast.Name)
    ]
    asignaciones += [
        (nodo.target.id, nodo.iter)
        for nodo in ast.walk(arbol)
        if isinstance(nodo, ast.For) and isinstance(nodo.target, ast.Name)
    ]
    fijas = set()
    # Una constante puede armarse con otra: se repite hasta que no aparezca ninguna nueva.
    while True:
        nuevas = {nombre for nombre, valor in asignaciones if es_fija(valor, fijas)} - fijas
        if not nuevas:
            return fijas
        fijas |= nuevas


def sql_armado(fuente):
    """Las lineas de un archivo donde el SQL no es texto fijo."""
    arbol = ast.parse(fuente)
    fijas = nombres_fijos(arbol)
    lineas = []
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, ast.Call) or not nodo.args:
            continue
        llamada = nodo.func.id if isinstance(nodo.func, ast.Name) else getattr(nodo.func, "attr", "")
        if llamada in LLAMADAS_DE_SQL and not es_fija(nodo.args[0], fijas):
            lineas.append(nodo.lineno)
    return lineas


def archivos_del_backend():
    for archivo in CODIGO_FUENTE.rglob("*.py"):
        # Con utf-8-sig, un archivo que empiece con la marca de orden de bytes se lee igual.
        yield archivo, archivo.read_text(encoding="utf-8-sig")


def test_ningun_sql_del_backend_se_arma_con_datos():
    armados = [
        f"{archivo.relative_to(CODIGO_FUENTE)}:{linea}"
        for archivo, fuente in archivos_del_backend()
        for linea in sql_armado(fuente)
    ]
    assert armados == []


# Como empieza cada orden de SQL del backend: en mayusculas, como estan escritas todas.
ORDEN_DE_SQL = re.compile(r"\s*(SELECT|INSERT|UPDATE|DELETE|WITH|CREATE|ALTER|DROP|GRANT|REVOKE|TRUNCATE|COPY)\b")


def sql_suelto(fuente):
    """Las lineas de un archivo con SQL: lo que sirve para ejecutarlo, importado o llamado, y
    cada texto que empieza como una orden de SQL, aunque lo ejecute otro, como el psql del
    simulacro de los respaldos."""
    lineas = set()
    for nodo in ast.walk(ast.parse(fuente)):
        match nodo:
            case ast.ImportFrom(module=modulo, names=nombres) if (modulo or "").split(".")[0] == "sqlalchemy":
                if {alias.name for alias in nombres} & LLAMADAS_DE_SQL:
                    lineas.add(nodo.lineno)
            case ast.Call(func=ast.Name(id=llamada) | ast.Attribute(attr=llamada)) if llamada in LLAMADAS_DE_SQL:
                lineas.add(nodo.lineno)
            case ast.Constant(value=str() | bytes() as valor):
                texto = valor.decode("utf-8", "replace") if isinstance(valor, bytes) else valor
                if ORDEN_DE_SQL.match(texto):
                    lineas.add(nodo.lineno)
    return sorted(lineas)


def test_el_sql_vive_solo_en_el_almacen():
    """Si hay un solo lugar con SQL, hay un solo lugar que revisar."""
    afuera = [
        f"{archivo.relative_to(CODIGO_FUENTE)}:{linea}"
        for archivo, fuente in archivos_del_backend()
        if archivo.relative_to(CODIGO_FUENTE).parts[0] != "almacen"
        for linea in sql_suelto(fuente)
    ]
    assert afuera == []


@pytest.mark.parametrize("linea", [
    "from sqlalchemy import text",
    "from sqlalchemy.sql import text",
    "sqlalchemy.text(consulta)",
    "conexion.exec_driver_sql(consulta)",
    "CONSULTA = 'SELECT 1'",
    "ROL = ('CREATE ROLE otro LOGIN',)",
    "MARCA = b'COPY cruda.carga ('",
])
def test_la_revision_encuentra_el_sql_fuera_del_almacen(linea):
    assert sql_suelto(linea) == [1]


def test_la_revision_deja_pasar_lo_que_no_es_sql():
    fuente = (
        "from sqlalchemy.exc import IntegrityError\n"
        "AVISO = 'Selecciona el libro que quieres subir'\n"
        "MOTIVO = f'No se entiende una fila de cruda.carga en el pg_dump: {error}'\n"
        "respuesta.text\n"
    )
    assert sql_suelto(fuente) == []


def test_nadie_le_habla_a_la_base_sin_pasar_por_sqlalchemy():
    directos = [
        str(archivo.relative_to(CODIGO_FUENTE))
        for archivo, fuente in archivos_del_backend()
        if re.search(r"^\s*(import|from)\s+psycopg", fuente, re.MULTILINE)
    ]
    assert directos == []


@pytest.mark.parametrize("linea", [
    """text(f"SELECT * FROM t WHERE a = '{valor}'")""",
    """text("SELECT * FROM t WHERE a = '" + valor + "'")""",
    """text("SELECT * FROM t WHERE a = '%s'" % valor)""",
    """text("SELECT * FROM t WHERE a = '{}'".format(valor))""",
    """text(consulta)""",
    """conexion.exec_driver_sql(consulta)""",
    """text("SELECT " + ", ".join(columnas) + " FROM t")""",
])
def test_la_revision_reconoce_el_sql_armado_con_datos(linea):
    assert sql_armado(linea) == [1]


def test_la_revision_deja_pasar_el_sql_fijo():
    fuente = (
        'COLUMNAS = ("a", "b")\n'
        'CONSULTA = "SELECT " + ", ".join(COLUMNAS) + " FROM t"\n'
        'text("SELECT 1")\n'
        'text(CONSULTA + " WHERE a = :a")\n'
        'text(", ".join(f":{c}" for c in COLUMNAS))\n'
        'for orden in ("DELETE FROM a", "DELETE FROM b"):\n'
        '    text(orden)\n'
    )
    assert sql_armado(fuente) == []


# ---------------------------------------------------------------------------
# 2 · Un ataque por cualquier entrada no cambia la respuesta
# ---------------------------------------------------------------------------

# En banda: la respuesta trae lo que no debe, en un mensaje de error o pegado a los datos.
EN_BANDA = (
    "'", '"', "\\", "';--", "' OR '1'='1", "') OR ('1'='1", "' OR 1=1--", "1 OR 1=1", "1; SELECT 1",
    "' UNION SELECT clave FROM nucleo.usuario--",
    "' AND 1=CAST((SELECT clave FROM nucleo.usuario LIMIT 1) AS int)--",
    # Lo que la base no puede guardar ni comparar.
    "\x00", "9" * 30,
)
# A ciegas por el tiempo: si la condicion se cumple, la respuesta demora.
SEGUNDOS_DE_ESPERA = 4
POR_TIEMPO = (
    f"'; SELECT pg_sleep({SEGUNDOS_DE_ESPERA})--",
    f"' || (SELECT pg_sleep({SEGUNDOS_DE_ESPERA})) || '",
    f"1 AND (SELECT 1 FROM pg_sleep({SEGUNDOS_DE_ESPERA})) IS NOT NULL",
)
# Fuera de banda: los datos salen por otro lado, y no por la respuesta.
FUERA_DE_BANDA = (
    "'; COPY (SELECT clave FROM nucleo.usuario) TO PROGRAM 'cat > /tmp/robado'--",
    "' || (SELECT lo_export(1, '/tmp/robado')) || '",
    "' || (SELECT pg_read_file('/etc/passwd')) || '",
    "'; CREATE EXTENSION dblink--",
)
ATAQUES = EN_BANDA + POR_TIEMPO + FUERA_DE_BANDA
# A ciegas por lo que responde: si la inyeccion entra, una pregunta verdadera trae lo de ese
# indicador, y una falsa, nada.
VERDAD_Y_MENTIRA = ("IAAPS-3' AND '1'='1", "IAAPS-3' AND '1'='2")
# Un texto cualquiera que no existe: contra el se comparan las lecturas.
NADA = "no-existe"

# Lo que delata a la base en una respuesta. Va sin lo que escribio el atacante, porque
# algunas respuestas lo repiten, como «El catalogo no tiene un indicador X».
RASTROS = re.compile(
    r"psycopg|sqlalchemy|sqlstate|syntax error|\[SQL:|pg_catalog|permission denied|postgresql"
    r"|nucleo\.[a-z]|cruda\.[a-z]|curada\.[a-z]|indicadores\.[a-z]|\$argon2",
    re.IGNORECASE,
)
SQL_EN_LA_RESPUESTA = re.compile(r"\b(SELECT|INSERT INTO|DELETE FROM|WHERE)\b")

# Con esto, cada campo de un pedido llega valido hasta donde se usa, salvo el del ataque.
VALORES_DE_LOS_CAMPOS = {
    "anio": 2026, "anio_normativo": 2026, "corte": 1, "con": 2025, "codigo": "IAAPS-3",
    "tipo": "compromiso", "estado": "cumplido", "clase": "numero", "valor": 50,
    "sexo": "hombres", "desde": 20, "hasta": 24, "cantidad": 100, "usuario": "administrador",
    "en_lugar_de": None, "respuestas": {LA_RESPUESTA: True}, "formato": "csv",
}
# IAAPS-3 sale del REM: en las rutas de plantillas hace falta uno que se anote en una.
CODIGO_DE_PLANTILLA = "IAAPS-2.1"
# Un plazo tiene que ser futuro, y la fecha de un documento, pasada. El plazo se cuenta
# desde hoy: una fecha fija dejaria de ser futura y la prueba fallaria sin que nada cambie.
FECHA_FUTURA = (date.today() + timedelta(days=365)).isoformat()
FECHA_DEL_DOCUMENTO = "2026-01-01"


def valor_valido(nombre, anotacion, valores):
    """Un valor que pasa la validacion, sacado del nombre del campo o de su tipo."""
    opciones = [tipo for tipo in get_args(anotacion) if tipo is not NoneType]
    tipo = opciones[0] if get_origin(anotacion) is not list and opciones else anotacion
    # Las fechas van primero: «desde» es una edad en un tramo y una fecha en la bitacora.
    if tipo is date:
        return FECHA_DEL_DOCUMENTO if nombre == "fecha_del_documento" else FECHA_FUTURA
    if nombre in valores:
        return valores[nombre]
    if get_origin(tipo) is Literal:
        return get_args(tipo)[0]
    if get_origin(tipo) is list:
        return [valor_valido("", get_args(tipo)[0], valores)]
    if isinstance(tipo, type) and issubclass(tipo, BaseModel):
        return cuerpo_valido(tipo, valores)
    return {str: "texto", int: 1, bool: True, Decimal: 1}[tipo]


def cuerpo_valido(modelo, valores):
    return {nombre: valor_valido(nombre, campo.annotation, valores) for nombre, campo in modelo.model_fields.items()}


def con_ataque_en_cada_campo(cuerpo, ataque):
    """Un cuerpo por cada campo que tiene: con el ataque en ese y validos todos los demas."""
    if isinstance(cuerpo, dict):
        for campo, valor in cuerpo.items():
            for reemplazo in con_ataque_en_cada_campo(valor, ataque):
                yield {**cuerpo, campo: reemplazo}
            if campo == "respuestas":
                # Aqui lo que el pedido escribe son las claves.
                yield {**cuerpo, campo: {ataque: True}}
    elif isinstance(cuerpo, list):
        for reemplazo in con_ataque_en_cada_campo(cuerpo[0], ataque):
            yield [reemplazo]
    else:
        yield ataque


class Ataque:
    """Pide lo que se le diga con la sesion del administrador, que entra a todas las rutas.

    Cada pedido corre en un punto de guardado que se deshace al terminar: asi lo que un
    ataque alcance a guardar, o un error de la base, no cambia lo que ve el siguiente.
    """

    def __init__(
        self, principal, conexion, valores  # noqa: F811
    ):
        self.conexion = conexion
        self.valores = valores
        self.cliente = TestClient(principal.app, raise_server_exceptions=False)
        respuesta = self.cliente.post(
            "/sesion", json={"usuario": "administrador", "clave": CLAVE, "codigo": codigo_de_la_app()}
        )
        assert respuesta.status_code == 200, respuesta.text
        self.sesion = self.cliente.cookies["krishna_sesion"]

    def pedir(self, metodo, direccion, **pedido):
        punto = self.conexion.begin_nested()
        partida = time.monotonic()
        respuesta = self.cliente.request(metodo, direccion, **pedido)
        tardo = time.monotonic() - partida
        punto.rollback()
        # Salir borra la cookie del cliente.
        self.cliente.cookies.set("krishna_sesion", self.sesion)
        return respuesta, tardo

    def parametros_de(self, ruta):
        pendientes = [ruta.dependant]
        en_la_direccion, en_la_consulta = {}, {}
        while pendientes:
            dependencia = pendientes.pop()
            pendientes.extend(dependencia.dependencies)
            for campo in dependencia.path_params:
                en_la_direccion[campo.alias] = valor_valido(campo.alias, campo.field_info.annotation, self.valores)
            for campo in dependencia.query_params:
                en_la_consulta[campo.alias] = valor_valido(campo.alias, campo.field_info.annotation, self.valores)
        if "codigo" in en_la_direccion and "plantillas" in ruta.path:
            en_la_direccion["codigo"] = CODIGO_DE_PLANTILLA
        return en_la_direccion, en_la_consulta

    def cuerpo_de(self, ruta):
        if ruta.body_field is None:
            return None
        return cuerpo_valido(ruta.body_field.field_info.annotation, self.valores)

    def pedido_valido(self, ruta):
        """La direccion y el pedido que la ruta acepta, sin ningun ataque."""
        en_la_direccion, en_la_consulta = self.parametros_de(ruta)
        consulta = {clave: valor for clave, valor in en_la_consulta.items() if valor is not None}
        return direccion_con(ruta, en_la_direccion), {"params": consulta, "json": self.cuerpo_de(ruta)}

    def pedidos_de(self, metodo, ruta, ataque):
        """Un pedido por cada entrada de la ruta, con el ataque en esa entrada."""
        en_la_direccion, en_la_consulta = self.parametros_de(ruta)
        direccion, valido = self.pedido_valido(ruta)
        consulta, cuerpo = valido["params"], valido["json"]

        for parametro in en_la_direccion:
            yield parametro, direccion_con(ruta, {**en_la_direccion, parametro: ataque}), valido
        for parametro in en_la_consulta:
            yield parametro, direccion, {"params": {**consulta, parametro: ataque}, "json": cuerpo}
        if cuerpo is not None:
            for con_ataque in con_ataque_en_cada_campo(cuerpo, ataque):
                yield "cuerpo", direccion, {"params": consulta, "json": con_ataque}


def direccion_con(ruta, valores):
    return re.sub(r"\{([^}]+)\}", lambda m: quote(str(valores[m[1]]), safe=""), ruta.path)


def sin_lo_escrito(respuesta, ataque):
    """La respuesta sin el texto del ataque, que algunas repiten tal cual, escrito en JSON."""
    return respuesta.text.replace(json.dumps(ataque, ensure_ascii=False)[1:-1], "")


def rutas_que_se_atacan(
    principal  # noqa: F811
):
    # Subir un libro no lleva JSON: tiene su propia prueba, mas abajo.
    return [(metodo, ruta) for metodo, ruta in rutas(principal) if (metodo, ruta.path) != ("POST", "/libros")]


def problemas_de(ataque_a, metodo, ruta):
    """Lo que un ataque consiguio en una ruta. Una lista vacia es que no consiguio nada."""
    problemas = []

    for ataque in ATAQUES:
        for entrada, direccion, pedido in ataque_a.pedidos_de(metodo, ruta, ataque):
            respuesta, tardo = ataque_a.pedir(metodo, direccion, **pedido)
            donde = f"{metodo} {ruta.path} [{entrada}] {ataque!r}"
            cuerpo = sin_lo_escrito(respuesta, ataque)
            if respuesta.status_code >= 500:
                problemas.append(f"{donde}: respondio {respuesta.status_code}")
            if RASTROS.search(cuerpo) or SQL_EN_LA_RESPUESTA.search(cuerpo):
                problemas.append(f"{donde}: la respuesta delata a la base: {cuerpo[:200]}")
            if ataque in POR_TIEMPO and tardo >= SEGUNDOS_DE_ESPERA:
                problemas.append(f"{donde}: demoro {tardo:.1f} s")

    # Las lecturas no pueden distinguir un ataque de un texto cualquiera: si lo distinguen,
    # hay una pregunta que se le puede hacer a la base aunque no muestre nada.
    if metodo == "GET":
        pedidos_de_nada = list(ataque_a.pedidos_de(metodo, ruta, NADA))
        for ataque in (*VERDAD_Y_MENTIRA, *EN_BANDA[:9]):
            pedidos_del_ataque = ataque_a.pedidos_de(metodo, ruta, ataque)
            for (entrada, direccion_de_nada, pedido_de_nada), (_, direccion, pedido) in zip(
                pedidos_de_nada, pedidos_del_ataque, strict=True
            ):
                de_nada, _ = ataque_a.pedir(metodo, direccion_de_nada, **pedido_de_nada)
                del_ataque, _ = ataque_a.pedir(metodo, direccion, **pedido)
                # La validacion rechaza un numero o una fecha mal escritos antes de llegar a la
                # base, y cada uno con su mensaje: eso no le pregunta nada a la base.
                if del_ataque.status_code == de_nada.status_code == 422:
                    continue
                cuerpo_de_nada = sin_lo_escrito(de_nada, NADA)
                if (del_ataque.status_code, sin_lo_escrito(del_ataque, ataque)) != (de_nada.status_code, cuerpo_de_nada):
                    problemas.append(f"{metodo} {ruta.path} [{entrada}] {ataque!r}: no responde como a un texto cualquiera")

    return problemas


@pytest.fixture
def ataque_a(
    principal, usuarios, conexion, monkeypatch, tmp_path  # noqa: F811
):
    """Un CESFAM con un compromiso, y el servicio atendiendo con los permisos que tiene en parra."""
    aplicar_catalogo(conexion, *leer_catalogo(CATALOGO))
    cesfam = conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('123456', 'CESFAM DE PRUEBA', 'Servicio de Salud de prueba') RETURNING id"
    )).scalar()
    compromiso = anotar_compromiso(
        conexion, cesfam, "IAAPS-3", 2026, 1,
        CompromisoPedido(tipo="compromiso", descripcion="Lo que se acordo", responsable="Alguien", plazo=date(2030, 1, 1)),
        date(2026, 1, 1), quien="prueba",
    )
    monkeypatch.setattr(principal, "CARPETA_DE_LIBROS", tmp_path)
    monkeypatch.setattr(principal, "procesar_lo_pendiente", lambda: None)
    # Los correos quedan en una carpeta: nadie recibe uno por una prueba.
    monkeypatch.setattr(principal, "correo", CorreoEnCarpeta(tmp_path, "KRISHNA <krishna@localhost>"))

    valores = {
        **VALORES_DE_LOS_CAMPOS,
        "establecimiento_id": cesfam, "establecimiento": cesfam,
        "compromiso_id": compromiso, "medicion_id": 1, "carga_id": 1,
    }
    ataque = Ataque(principal, conexion, valores)
    # Dura lo que la transaccion de la prueba: desde aqui, un permiso que falte da error.
    conexion.execute(text(f"SET LOCAL ROLE {ROL}"))
    return ataque


def test_ningun_ataque_consigue_nada_en_ninguna_ruta(
    principal, ataque_a  # noqa: F811
):
    problemas = [
        problema
        for metodo, ruta in rutas_que_se_atacan(principal)
        for problema in problemas_de(ataque_a, metodo, ruta)
    ]
    assert not problemas, "\n".join(problemas)


# Las rutas que guardan lo que alguien escribe: un ataque tiene que llegar hasta guardarlo.
LAS_QUE_GUARDAN_TEXTO = {
    "/establecimientos/{establecimiento_id}/metas/{codigo}",
    "/establecimientos/{establecimiento_id}/poblacion",
    "/establecimientos/{establecimiento_id}/poblacion-total",
    "/establecimientos/{establecimiento_id}/plantillas/{codigo}",
    "/establecimientos/{establecimiento_id}/indice/{anio}/cortes/{corte}/cierre",
    "/establecimientos/{establecimiento_id}/compromisos",
    "/compromisos/{compromiso_id}/seguimiento",
}


def test_el_ataque_parte_de_pedidos_que_las_rutas_aceptan(
    principal, ataque_a  # noqa: F811
):
    """Si el pedido de base ya se rechazara, el ataque no llegaria a la base y la prueba de
    arriba pasaria sin mirar nada. Una lista en detail es un rechazo de la validacion."""
    sin_llegar = []
    for metodo, ruta in rutas_que_se_atacan(principal):
        direccion, pedido = ataque_a.pedido_valido(ruta)
        respuesta, _ = ataque_a.pedir(metodo, direccion, **pedido)
        rechazado = respuesta.status_code == 422 and isinstance(respuesta.json()["detail"], list)
        guarda = metodo == "POST" and ruta.path in LAS_QUE_GUARDAN_TEXTO
        if rechazado or (guarda and respuesta.status_code != 201):
            sin_llegar.append(f"{metodo} {ruta.path}: {respuesta.status_code} {respuesta.text[:120]}")
    assert sin_llegar == []


def la_ruta_de_compromisos(
    principal  # noqa: F811
):
    return next(
        (metodo, ruta) for metodo, ruta in rutas(principal)
        if (metodo, ruta.path) == ("GET", "/establecimientos/{establecimiento_id}/compromisos")
    )


def test_la_alarma_suena_si_una_consulta_se_arma_con_el_dato(
    principal, ataque_a, monkeypatch  # noqa: F811
):
    """Si no, la prueba de arriba podria pasar sin estar mirando nada."""
    def del_establecimiento_vulnerable(conexion, establecimiento_id, codigo=None):
        return conexion.execute(text(
            "SELECT c.id, c.establecimiento_id, c.codigo, c.anio, c.corte, c.tipo, c.descripcion,"
            "       c.responsable, c.plazo, c.anotado_por, c.anotado_en, NULL AS estado"
            f"  FROM indicadores.compromiso c WHERE c.codigo = '{codigo}'"
        )).mappings().all()

    monkeypatch.setattr(almacen_compromisos, "del_establecimiento", del_establecimiento_vulnerable)
    metodo, ruta = la_ruta_de_compromisos(principal)

    problemas = "\n".join(problemas_de(ataque_a, metodo, ruta))

    # Se notan las tres: un error, una respuesta distinta y un intento de dormir.
    assert "\"'\": respondio 500" in problemas
    assert "\"IAAPS-3' AND '1'='1\": no responde como a un texto cualquiera" in problemas
    assert "pg_sleep(4)" in problemas


def test_lo_que_parece_una_orden_se_guarda_como_texto(
    principal, ataque_a, conexion  # noqa: F811
):
    """Inyeccion de segundo orden: lo guardado tampoco se ejecuta despues, al volver a leerlo."""
    orden = "'); DELETE FROM nucleo.sesion; DROP TABLE nucleo.usuario;--"
    cesfam = ataque_a.valores["establecimiento_id"]

    respuesta = ataque_a.cliente.post(f"/establecimientos/{cesfam}/compromisos", json={
        "codigo": "IAAPS-3", "anio": 2026, "corte": 1, "tipo": "compromiso",
        "descripcion": orden, "responsable": "Alguien", "plazo": FECHA_FUTURA,
    })

    assert respuesta.status_code == 201, respuesta.text
    guardados = compromisos_del_establecimiento(conexion, cesfam, date(2026, 1, 1))
    assert orden in [compromiso["descripcion"] for compromiso in guardados]
    assert ataque_a.cliente.get("/sesion").json()["usuario"] == "administrador"
    assert conexion.execute(text("SELECT count(*) FROM nucleo.usuario")).scalar() > 0


def test_lo_que_trae_un_libro_se_guarda_como_texto(
    conexion, motor, libro_de_prueba  # noqa: F811
):
    """Un libro es una entrada como cualquiera: quien lo llena escribe lo que quiere en sus casillas."""
    orden = "'; DROP TABLE nucleo.usuario;--"
    libro = libro_de_prueba("ABRIL", variante="inyeccion", cambios={"A04!E13": orden})
    conexion.execute(text(f"SET LOCAL ROLE {ROL}"))

    carga = guardar_libro(motor, LibroREM(libro), "pytest", "'; DROP TABLE cruda.carga;--.xlsm")
    procesar_carga(motor, carga["id"], abrir)

    encontrados = conexion.execute(
        text("SELECT valor_encontrado FROM cruda.observacion_validacion WHERE carga_id = :id"), {"id": carga["id"]}
    ).scalars().all()
    assert orden in encontrados
    assert conexion.execute(text("SELECT to_regclass('nucleo.usuario')")).scalar() is not None


def test_el_nombre_de_un_libro_no_es_sql(
    principal, ataque_a  # noqa: F811
):
    for nombre in ("' OR '1'='1.xlsm", "'; DROP TABLE cruda.carga;--.xlsm"):
        respuesta, _ = ataque_a.pedir("POST", "/libros", files={"archivo": (nombre, b"no es un libro")})

        assert respuesta.status_code in (400, 409)
        assert not RASTROS.search(sin_lo_escrito(respuesta, nombre))


def test_una_sesion_inventada_con_sql_no_entra(
    principal, usuarios  # noqa: F811
):
    cliente = TestClient(principal.app, raise_server_exceptions=False)

    respuesta = cliente.get("/sesion", headers={"Cookie": "krishna_sesion=' OR '1'='1"})

    assert respuesta.status_code == 401


def test_un_usuario_con_sql_recibe_la_misma_respuesta_que_uno_que_no_existe(
    principal, usuarios  # noqa: F811
):
    cliente = TestClient(principal.app, raise_server_exceptions=False)

    def entrar(usuario):
        return cliente.post("/sesion", json={"usuario": usuario, "clave": "cualquiera"})

    uno_que_no_existe = entrar("nadie")
    for ataque in ("administrador' OR '1'='1", "administrador'--", "' UNION SELECT clave FROM nucleo.usuario--"):
        respuesta = entrar(ataque)
        assert (respuesta.status_code, respuesta.json()) == (uno_que_no_existe.status_code, uno_que_no_existe.json())


# Un error de la base trae en su texto la consulta y sus valores.
CONSULTA_DEL_ERROR = "SELECT clave FROM nucleo.usuario WHERE usuario = %(usuario)s"
ERRORES_DE_LA_BASE = (ProgrammingError, OperationalError, IntegrityError, InternalError)


def error_de_la_base(tipo):
    return tipo(CONSULTA_DEL_ERROR, {"usuario": "un-valor-secreto"}, Exception('no existe la columna "clave"'))


@pytest.mark.parametrize("tipo", ERRORES_DE_LA_BASE)
def test_un_error_de_la_base_no_llega_a_la_respuesta(
    principal, usuarios, monkeypatch, tipo  # noqa: F811
):
    def falla(_conexion):
        raise error_de_la_base(tipo)

    cliente = TestClient(principal.app, raise_server_exceptions=False)
    entrada = {"usuario": "administrador", "clave": CLAVE, "codigo": codigo_de_la_app()}
    assert cliente.post("/sesion", json=entrada).status_code == 200
    monkeypatch.setattr(principal.consultas, "establecimientos", falla)

    respuesta = cliente.get("/establecimientos")

    assert respuesta.status_code == 500
    assert not RASTROS.search(respuesta.text)
    assert "un-valor-secreto" not in respuesta.text and "clave" not in respuesta.text


@pytest.mark.parametrize("tipo", ERRORES_DE_LA_BASE)
def test_un_error_de_la_base_al_procesar_un_libro_no_llega_a_la_pantalla(
    conexion, motor, libro_de_prueba, monkeypatch, tipo  # noqa: F811
):
    """El motivo del rechazo se muestra en la pantalla de carga y queda en la bitacora."""
    def falla(*_):
        raise error_de_la_base(tipo)

    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    monkeypatch.setattr(cargas, "guardar_casillas", falla)

    with pytest.raises(ProcesadoRechazado):
        procesar_carga(motor, carga["id"], abrir)

    motivo = estado_de(conexion, carga["id"])["motivo_rechazo"]
    assert "base de datos" in motivo
    assert not RASTROS.search(motivo)
    assert "un-valor-secreto" not in motivo and "SELECT" not in motivo
    bitacora = conexion.execute(text(
        "SELECT detalle::text FROM nucleo.registro_auditoria WHERE objeto = :objeto AND accion LIKE '%rechazado%'"
    ), {"objeto": f"carga:{carga['id']}"}).scalar()
    assert "SELECT" not in bitacora


def test_un_error_del_libro_sigue_explicando_que_paso(
    conexion, motor, libro_de_prueba, monkeypatch  # noqa: F811
):
    """Un error que no es de la base no trae SQL, y su texto ayuda a entender que fallo."""
    def falla(*_):
        raise KeyError("A04")

    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    monkeypatch.setattr(cargas, "guardar_casillas", falla)

    with pytest.raises(ProcesadoRechazado):
        procesar_carga(motor, carga["id"], abrir)

    assert "KeyError" in estado_de(conexion, carga["id"])["motivo_rechazo"]


def test_el_motor_del_servicio_no_anota_los_valores_de_las_consultas(monkeypatch):
    """Los errores van al registro del servicio: sin esto, con hashes y correos adentro."""
    monkeypatch.setenv("KRISHNA_BD_URL", "postgresql+psycopg://nadie:nada@localhost:1/nada")
    from krishna.servicio import principal as servicio

    assert servicio.motor.hide_parameters is True


CREAN_UN_MOTOR = {"create_engine", "engine_from_config", "create_async_engine"}


def motores_creados(fuente):
    """Las lineas de un archivo que crean un motor de SQLAlchemy, o importan con que crearlo."""
    lineas = set()
    for nodo in ast.walk(ast.parse(fuente)):
        match nodo:
            case ast.ImportFrom(names=nombres) if {alias.name for alias in nombres} & CREAN_UN_MOTOR:
                lineas.add(nodo.lineno)
            case ast.Call(func=ast.Name(id=llamada) | ast.Attribute(attr=llamada)) if llamada in CREAN_UN_MOTOR:
                lineas.add(nodo.lineno)
    return sorted(lineas)


def test_el_servicio_y_los_comandos_entran_con_el_mismo_motor():
    """Uno que no oculte los valores de las consultas los escribiria en la terminal del
    comando o, con el del catalogo, en el registro del despliegue."""
    crean = {
        str(archivo.relative_to(CODIGO_FUENTE))
        for archivo, fuente in archivos_del_backend()
        if motores_creados(fuente)
    }
    assert crean == {"almacen/conexion.py"}


def test_las_migraciones_tampoco_muestran_los_valores():
    """Alembic arma su propio motor; lo que imprime al fallar queda en el registro del CD."""
    env = (Path(__file__).resolve().parents[1] / "migraciones" / "env.py").read_text()

    assert "hide_parameters=True" in env


@pytest.mark.parametrize("linea", [
    'motor = create_engine(os.environ["KRISHNA_BD_URL"])',
    "motor = sqlalchemy.engine_from_config(opciones)",
    "from sqlalchemy import create_engine as crear",
])
def test_la_revision_encuentra_un_motor_creado_aparte(linea):
    assert motores_creados(linea) == [1]


def error_de_una_consulta(
    motor  # noqa: F811
):
    """El texto del error de una consulta que falla, con un valor que no deberia aparecer."""
    with motor.connect() as conexion, pytest.raises(DBAPIError) as error:
        conexion.execute(text("SELECT CAST(:usuario AS text), 1 / 0"), {"usuario": "un-valor-secreto"})
    return str(error.value)


def test_un_error_con_el_motor_de_krishna_no_muestra_los_valores(motor_de_prueba, monkeypatch):
    monkeypatch.setenv("KRISHNA_BD_URL", motor_de_prueba.url.render_as_string(hide_password=False))
    motor = motor_de_la_base()  # noqa: F811
    try:
        texto = error_de_una_consulta(motor)
    finally:
        motor.dispose()

    # La consulta sigue en el error, para saber que fallo; el valor, no.
    assert "1 / 0" in texto
    assert "un-valor-secreto" not in texto
    # La alarma: el motor de las pruebas no los oculta, y con el, el valor aparece.
    assert "un-valor-secreto" in error_de_una_consulta(motor_de_prueba)


# ---------------------------------------------------------------------------
# 3 · Aunque se colara una inyeccion, el rol no alcanza
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def motor_del_rol(motor_de_prueba):
    """Se entra de verdad con el rol, con una clave de esta corrida, como el servicio en parra."""
    clave = secrets.token_hex(16)
    with motor_de_prueba.begin() as conexion:
        conexion.execute(text(f"ALTER ROLE {ROL} PASSWORD '{clave}'"))
    motor = create_engine(motor_de_prueba.url.set(username=ROL, password=clave))  # noqa: F811
    yield motor
    motor.dispose()


def error_al_ejecutar(
    motor, orden  # noqa: F811
):
    """El codigo con que la base rechaza una orden, o None si la ejecuto."""
    with motor.connect() as conexion:
        transaccion = conexion.begin()
        try:
            conexion.execute(text(orden))
            return None
        except DBAPIError as error:
            return error.orig.sqlstate
        finally:
            transaccion.rollback()


def test_el_rol_no_tiene_ningun_poder_especial(motor_de_prueba):
    with motor_de_prueba.connect() as conexion:
        rol = conexion.execute(
            text("SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls, rolinherit,"
                 "       rolconfig FROM pg_roles WHERE rolname = :rol"),
            {"rol": ROL},
        ).one()
        pertenece_a = conexion.execute(text(
            "SELECT count(*) FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.member WHERE r.rolname = :rol"
        ), {"rol": ROL}).scalar()

    assert rol[:6] == (False, False, False, False, False, False)
    assert pertenece_a == 0


@pytest.mark.parametrize("orden", [
    # Ejecutar un programa en la maquina de la base: curl, por ejemplo, y los datos se van.
    "COPY (SELECT clave FROM nucleo.usuario) TO PROGRAM 'cat > /tmp/robado'",
    "COPY nucleo.tramo_de_poblacion FROM PROGRAM 'echo robado'",
    # Leer y escribir archivos de esa maquina.
    "COPY (SELECT clave FROM nucleo.usuario) TO '/tmp/robado'",
    "COPY nucleo.tramo_de_poblacion FROM '/etc/passwd'",
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT pg_read_binary_file('/etc/passwd')",
    "SELECT pg_ls_dir('/')",
    "SELECT lo_import('/etc/passwd')",
    "SELECT lo_export(1, '/tmp/robado')",
    # Abrir la puerta: extensiones que se conectan a otros servidores o ejecutan codigo.
    "CREATE EXTENSION dblink",
    "CREATE EXTENSION postgres_fdw",
    "CREATE EXTENSION file_fdw",
    "LOAD 'dblink'",
    # Hacerse pasar por el dueño, o darse mas permisos.
    "SET ROLE krishna",
    "SET SESSION AUTHORIZATION krishna",
    f"ALTER ROLE {ROL} SUPERUSER",
    "CREATE ROLE otro SUPERUSER",
    # Mirar claves ajenas o cambiar la estructura.
    "SELECT * FROM pg_authid",
    "SELECT * FROM pg_shadow",
    "SELECT pg_reload_conf()",
    "CREATE SCHEMA robado",
    "CREATE TABLE public.robado (dato text)",
    "CREATE TABLE nucleo.robado (dato text)",
    "CREATE TEMP TABLE robado (dato text)",
    "CREATE FUNCTION nucleo.robado() RETURNS int LANGUAGE sql AS 'SELECT 1'",
    "DROP TABLE nucleo.usuario",
    "TRUNCATE nucleo.registro_auditoria",
    "ALTER TABLE nucleo.registro_auditoria DISABLE TRIGGER ALL",
    # Lo que solo se agrega no se cambia ni se borra, aunque se apagara el trigger.
    "UPDATE nucleo.registro_auditoria SET usuario = 'otro'",
    "DELETE FROM nucleo.registro_auditoria",
    "UPDATE indicadores.cierre_de_corte SET motivo = 'otro'",
    "DELETE FROM indicadores.compromiso",
    # Maestros que KRISHNA solo lee, y lo que no es de KRISHNA.
    "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud) VALUES ('1', '1', '1')",
    "SELECT * FROM public.alembic_version",
    # Preguntar a ciegas por el tiempo.
    "SELECT pg_sleep(0)",
    "SELECT pg_sleep_for('0 seconds')",
    "SELECT pg_sleep_until(now())",
])
def test_el_rol_no_puede(motor_del_rol, orden):
    assert error_al_ejecutar(motor_del_rol, orden) == SIN_PERMISO


def test_el_rol_no_puede_cambiar_la_configuracion_de_la_base(motor_del_rol):
    # ALTER SYSTEM no corre dentro de una transaccion, y ahi responderia otra cosa.
    with motor_del_rol.connect().execution_options(isolation_level="AUTOCOMMIT") as conexion:
        with pytest.raises(DBAPIError) as rechazo:
            conexion.execute(text("ALTER SYSTEM SET log_statement = 'none'"))

    assert rechazo.value.orig.sqlstate == SIN_PERMISO


def test_la_alarma_suena_con_un_superusuario(motor_de_prueba):
    """Las mismas ordenes, con el dueño: confirma que lo de arriba lo frena el rol, y no otra cosa."""
    assert error_al_ejecutar(motor_de_prueba, "SELECT pg_sleep(0)") is None
    assert error_al_ejecutar(motor_de_prueba, "SELECT pg_ls_dir('/')") is None


def test_una_consulta_del_rol_tiene_tiempo_limite(motor_del_rol):
    with motor_del_rol.connect() as conexion:
        assert conexion.execute(text("SHOW statement_timeout")).scalar() == "10min"


def escrituras_del_codigo():
    """Lo que el backend escribe en cada tabla, leido de su propio SQL."""
    escrituras = {}
    for _archivo, fuente in archivos_del_backend():
        for nodo in ast.walk(ast.parse(fuente)):
            if not isinstance(nodo, ast.Constant) or not isinstance(nodo.value, str):
                continue
            sql = nodo.value
            for tabla in re.findall(r"INSERT INTO\s+(\w+\.\w+)", sql):
                escrituras.setdefault(tabla, set()).add("INSERT")
                if re.search(r"ON CONFLICT.*DO UPDATE", sql):
                    escrituras[tabla].add("UPDATE")
            for tabla in re.findall(r"\bUPDATE\s+(\w+\.\w+)", sql):
                escrituras.setdefault(tabla, set()).add("UPDATE")
            for tabla in re.findall(r"DELETE FROM\s+(\w+\.\w+)", sql):
                escrituras.setdefault(tabla, set()).add("DELETE")
    return escrituras


def test_el_rol_escribe_justo_lo_que_el_codigo_escribe(motor_de_prueba):
    """Si falta un permiso, KRISHNA falla en parra; si sobra, una inyeccion alcanza mas.

    Una migracion que agrega una tabla, o un SQL que empieza a escribir en otra, hace fallar
    esta prueba hasta que la migracion le de al rol lo que corresponde.
    """
    with motor_de_prueba.connect() as conexion:
        filas = conexion.execute(text(
            "SELECT table_schema || '.' || table_name, privilege_type"
            "  FROM information_schema.role_table_grants"
            " WHERE grantee = :rol AND privilege_type <> 'SELECT'"
        ), {"rol": ROL}).all()
    concedidas = {}
    for tabla, permiso in filas:
        concedidas.setdefault(tabla, set()).add(permiso)

    assert concedidas == escrituras_del_codigo()


def test_el_rol_lee_todas_las_tablas_y_usa_todas_las_secuencias(motor_de_prueba):
    with motor_de_prueba.connect() as conexion:
        sin_lectura = conexion.execute(text(
            "SELECT schemaname || '.' || relname FROM ("
            "  SELECT n.nspname AS schemaname, c.relname, c.oid"
            "    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
            "   WHERE n.nspname IN ('nucleo', 'cruda', 'curada', 'indicadores') AND c.relkind IN ('r', 'v', 'p')"
            ") t WHERE NOT has_table_privilege(:rol, t.oid, 'SELECT')"
        ), {"rol": ROL}).scalars().all()
        sin_uso = conexion.execute(text(
            "SELECT sequence_schema || '.' || sequence_name FROM information_schema.sequences"
            " WHERE sequence_schema IN ('nucleo', 'cruda', 'curada', 'indicadores')"
            "   AND NOT has_sequence_privilege(:rol, sequence_schema || '.' || sequence_name, 'USAGE')"
        ), {"rol": ROL}).scalars().all()

    assert sin_lectura == []
    assert sin_uso == []
