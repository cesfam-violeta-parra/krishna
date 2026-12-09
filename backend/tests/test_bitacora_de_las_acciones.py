# Que cada accion quede en la bitacora de auditoria, con quien la hizo (RF15, RN9).

import csv
import io
import json
import re
from datetime import date
from decimal import Decimal

from openpyxl import load_workbook
from sqlalchemy import text

from krishna.almacen.auditoria import registros, revisar_la_cadena
from krishna.dominio import auditoria as acciones
from krishna.ingesta.fuente_excel import LibroREM
from krishna.servicio.acceso import crear_usuario, iniciar_sesion
from krishna.servicio.cargas import (
    archivar_libro,
    eliminar_libro,
    guardar_libro,
    procesar_carga,
    sacar_libro_del_archivo,
)
from krishna.servicio.catalogo import cargar_catalogo
from krishna.servicio.exportaciones import exportar_indicador, exportar_sintesis
from krishna.servicio.metas import poner_meta
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from app_de_prueba import codigo_de_la_app, dejar_la_app
from test_libros import CATALOGO, MotorPrestado, abrir, motor  # noqa: F401

FINES_DE_OCTUBRE = date(2026, 10, 25)
CLAVE = "una clave bien larga"


def ultimos(conexion, cuantos):
    """Los ultimos registros, del mas viejo al mas nuevo."""
    return list(reversed(registros(conexion, limite=cuantos)))


def cesfam(conexion):
    return conexion.execute(
        text("SELECT id FROM nucleo.establecimiento WHERE codigo_deis = '123456'")
    ).scalar()


def test_subir_y_procesar_un_libro(
    conexion, motor, libro_de_prueba  # noqa: F811
):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "ana", "marzo.xlsm")
    procesar_carga(motor, carga["id"], abrir)

    subido, procesado = ultimos(conexion, 2)

    assert (subido["usuario"], subido["accion"], subido["objeto"]) == ("ana", acciones.LIBRO_SUBIDO, f"carga:{carga['id']}")
    assert subido["detalle"] == {"anio": 2026, "mes": 3, "serie": "A", "archivo": "marzo.xlsm"}
    # Las cifras las publica la cola sola: firma «sistema», y dice cuales publico.
    assert (procesado["usuario"], procesado["accion"]) == (acciones.SISTEMA, acciones.LIBRO_PROCESADO)
    assert {p["codigo"] for p in procesado["detalle"]["publicadas"]} >= {"IAAPS-3"}


def test_un_libro_rechazado_dice_por_que(
    conexion, motor, libro_de_prueba  # noqa: F811
):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "ana")

    def disco_que_no_responde(_ruta):
        raise OSError("el disco no responde")

    try:
        procesar_carga(motor, carga["id"], disco_que_no_responde)
    except Exception:
        pass

    [rechazado] = ultimos(conexion, 1)
    assert (rechazado["usuario"], rechazado["accion"]) == (acciones.SISTEMA, acciones.LIBRO_RECHAZADO)
    assert "el disco no responde" in rechazado["detalle"]["motivo"]


def test_archivar_devolver_y_eliminar(
    conexion, motor, libro_de_prueba, tmp_path  # noqa: F811
):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "ana")

    archivar_libro(motor, carga["id"], quien="beto")
    sacar_libro_del_archivo(motor, carga["id"], quien="beto")
    archivar_libro(motor, carga["id"], quien="carla")
    eliminar_libro(motor, carga["id"], tmp_path, quien="carla")

    pasos = [(r["usuario"], r["accion"]) for r in ultimos(conexion, 4)]
    assert pasos == [
        ("beto", acciones.LIBRO_ARCHIVADO),
        ("beto", acciones.LIBRO_DEVUELTO),
        ("carla", acciones.LIBRO_ARCHIVADO),
        ("carla", acciones.LIBRO_ELIMINADO),
    ]
    # El libro se borro, pero lo que paso con el no: la bitacora no depende de la carga.
    assert ultimos(conexion, 1)[0]["detalle"] == {"anio": 2026, "mes": 3, "serie": "A"}


def test_poner_una_meta(
    conexion, motor  # noqa: F811
):
    poner_meta(conexion, cesfam(conexion), "IAAPS-3", 2026, "numero", Decimal("1.3"), "Ord. N°301", None,
               registrado_por="ana")

    [meta] = ultimos(conexion, 1)

    assert (meta["usuario"], meta["accion"], meta["objeto"]) == ("ana", acciones.META_PUESTA, "meta:IAAPS-3/2026")
    assert meta["detalle"]["valor"] == "1.3" and meta["detalle"]["fuente"] == "Ord. N°301"


def test_entrar_salir_bien_y_mal(conexion):
    crear_usuario(conexion, "directora", "Directora de prueba", "direccion", CLAVE, quien="admin")
    dejar_la_app(conexion, "directora")
    iniciar_sesion(conexion, "directora", CLAVE, codigo=codigo_de_la_app())
    iniciar_sesion(conexion, "directora", "otra clave cualquiera")

    creado, entro, fallo = ultimos(conexion, 3)

    assert (creado["usuario"], creado["accion"], creado["objeto"]) == ("admin", acciones.USUARIO_CREADO, "usuario:directora")
    assert (entro["usuario"], entro["accion"]) == ("directora", acciones.SESION_INICIADA)
    assert (fallo["usuario"], fallo["accion"]) == ("directora", acciones.SESION_RECHAZADA)
    assert fallo["detalle"] == {"motivo": "contraseña incorrecta"}


def test_lo_escrito_como_usuario_desconocido_no_se_guarda(conexion):
    """Quien escribe su contraseña en «usuario» no la deja anotada en la bitacora."""
    iniciar_sesion(conexion, "MiClaveSecreta2026", "cualquier cosa")

    [rechazo] = ultimos(conexion, 1)

    assert rechazo["usuario"] == acciones.DESCONOCIDO
    assert "MiClaveSecreta2026".lower() not in json.dumps(dict(rechazo), default=str).lower()


def test_un_cambio_del_catalogo_se_anota_una_vez(conexion):
    motor_prestado = MotorPrestado(conexion)

    cargar_catalogo(motor_prestado, CATALOGO, quien="despliegue")
    antes = revisar_la_cadena(conexion)["registros"]
    cargar_catalogo(motor_prestado, CATALOGO, quien="despliegue")

    [cambio] = registros(conexion, accion=acciones.CATALOGO_CAMBIADO, usuario="despliegue", limite=5)
    assert cambio["detalle"]["cambios"]
    # Cargarlo otra vez igual, como hace cada despliegue, no anota nada.
    assert revisar_la_cadena(conexion)["registros"] == antes


def test_exportar_el_cuadro_sintesis_en_excel(
    conexion, motor  # noqa: F811
):
    exportacion = exportar_sintesis(conexion, cesfam(conexion), FINES_DE_OCTUBRE, "xlsx", quien="directora")

    hoja = load_workbook(io.BytesIO(exportacion.contenido))["Cuadro síntesis"]
    textos = [celda.value for fila in hoja.iter_rows() for celda in fila if isinstance(celda.value, str)]
    assert exportacion.nombre == "krishna-sintesis-2026-corte-3.xlsx"
    assert "KRISHNA — Cuadro síntesis" in textos
    assert any("por directora" in t for t in textos)
    assert "IAAPS-12" in textos

    [registro] = ultimos(conexion, 1)
    assert (registro["usuario"], registro["accion"]) == ("directora", acciones.EXPORTACION)
    assert registro["detalle"]["que"] == "sintesis" and registro["detalle"]["formato"] == "xlsx"
    assert registro["detalle"]["filas"] == 24


def test_exportar_un_indicador_en_csv(
    conexion, motor, libro_de_prueba  # noqa: F811
):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "ana")
    procesar_carga(motor, carga["id"], abrir)

    exportacion = exportar_indicador(conexion, "IAAPS-3", cesfam(conexion), FINES_DE_OCTUBRE, "csv", quien="ana")

    filas = list(csv.reader(io.StringIO(exportacion.contenido.decode("utf-8-sig"))))
    assert filas[0][:3] == ["codigo_hoy", "anio", "mes"]
    assert [fila[:3] for fila in filas[1:]] == [["IAAPS-3", "2026", "3"]]
    # La cifra va con dos decimales, como en la pantalla, y no con todos los de la division.
    assert re.fullmatch(r"\d+\.\d{2}", filas[1][5])
    [registro] = ultimos(conexion, 1)
    assert registro["detalle"] == {
        "que": "indicador", "codigo": "IAAPS-3", "establecimiento_id": cesfam(conexion), "formato": "csv", "filas": 1,
    }


def test_la_cadena_sigue_entera_despues_de_todo(
    conexion, motor, libro_de_prueba  # noqa: F811
):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "ana")
    procesar_carga(motor, carga["id"], abrir)
    exportar_sintesis(conexion, cesfam(conexion), FINES_DE_OCTUBRE, "csv", quien="directora")

    assert revisar_la_cadena(conexion)["primero_alterado"] is None
