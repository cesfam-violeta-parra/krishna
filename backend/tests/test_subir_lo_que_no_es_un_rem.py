# Subir algo que no es un libro REM es un error esperable: «Libros REM» acepta varios
# archivos a la vez, y en la misma carpeta suele haber otras planillas. La respuesta es un
# 409 con una frase que dice que paso, y no queda nada: ni el archivo en el disco ni la
# carga en la base.
#
# Lo que no es culpa del archivo —que falte, que no se deje leer, que el disco falle— no
# se disfraza de «no es un libro de Excel».

import logging
import zipfile
from io import BytesIO

import openpyxl
import pytest
from sqlalchemy import text

from krishna.dominio.acceso import INFORMACION_PARA_LA_GESTION
from krishna.ingesta.excel import abrir_libro
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from test_rutas_protegidas import con_sesion, principal, usuarios  # noqa: F401


def planilla_sin_hoja_nombre():
    """Una planilla de Excel cualquiera: se abre bien, pero no es un REM."""
    libro = openpyxl.Workbook()
    libro.active.title = "Hoja1"
    libro.active["A1"] = "Indicador"
    contenido = BytesIO()
    libro.save(contenido)
    return contenido.getvalue()


def documento_de_word():
    """Lo que trae un .docx por dentro: un ZIP como el de un libro, pero sin hoja de calculo."""
    contenido = BytesIO()
    with zipfile.ZipFile(contenido, "w") as archivo:
        archivo.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType='
            '"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        archivo.writestr("word/document.xml", "<w:document/>")
    return contenido.getvalue()


@pytest.fixture
def subir(
    principal, usuarios, monkeypatch, tmp_path  # noqa: F811
):
    """Sube un archivo como lo hace la pantalla, con la sesion de Información para la Gestión."""
    monkeypatch.setattr(principal, "CARPETA_DE_LIBROS", tmp_path)
    monkeypatch.setattr(principal, "procesar_lo_pendiente", lambda: None)
    cliente = con_sesion(principal, INFORMACION_PARA_LA_GESTION)
    return lambda nombre, contenido: cliente.post("/libros", files={"archivo": (nombre, contenido)})


def cargas_en_la_base(conexion):
    return conexion.execute(text("SELECT count(*) FROM cruda.carga")).scalar()


def test_una_planilla_sin_la_hoja_nombre_responde_409_y_no_deja_nada(subir, conexion, tmp_path):
    respuesta = subir("indicadores.xlsx", planilla_sin_hoja_nombre())

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"] == "El libro no tiene la hoja NOMBRE: no parece un libro REM."
    assert list(tmp_path.iterdir()) == []
    assert cargas_en_la_base(conexion) == 0


def test_un_docx_renombrado_responde_409_y_no_deja_nada(subir, conexion, tmp_path, caplog, monkeypatch):
    # Las migraciones de la sesion de pruebas configuran el registro con alembic.ini, y eso
    # apaga los que ya existian, como el del lector. Aqui se vuelve a prender.
    monkeypatch.setattr(logging.getLogger("krishna.ingesta.excel"), "disabled", False)

    respuesta = subir("informe.xlsx", documento_de_word())

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"] == "El archivo no es un libro de Excel que se pueda leer."
    assert list(tmp_path.iterdir()) == []
    assert cargas_en_la_base(conexion) == 0
    # Lo que dijo openpyxl queda en el registro del servicio, por si alguna vez no es el archivo.
    assert "File contains no valid workbook part" in caplog.text


@pytest.mark.parametrize("falla", [
    FileNotFoundError(2, "No such file or directory"),
    PermissionError(13, "Permission denied"),
    OSError(5, "Input/output error"),
], ids=["falta", "sin-permiso", "disco"])
def test_una_falla_del_sistema_al_abrir_no_se_disfraza(tmp_path, monkeypatch, falla):
    """Ninguna dice nada del archivo, que puede ser un REM perfecto: decir que no es un libro
    de Excel seria mentir. La que falta la traduce LibroREM; las otras siguen siendo error."""
    libro = tmp_path / "libro.xlsx"
    libro.write_bytes(planilla_sin_hoja_nombre())

    def abrir_con_la_falla(*_args, **_kwargs):
        raise falla

    monkeypatch.setattr(openpyxl, "load_workbook", abrir_con_la_falla)

    with pytest.raises(OSError) as error:
        abrir_libro(libro)
    assert error.value is falla
