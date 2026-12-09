# Subir algo que no es un libro REM es un error esperable: «Libros REM» acepta varios
# archivos a la vez, y en la misma carpeta suele haber otras planillas. La respuesta es un
# 409 con una frase que dice que paso, y no queda nada: ni el archivo en el disco ni la
# carga en la base.
#
# Lo que no es culpa del archivo —que falte, que no se deje leer, que el disco falle— no
# se disfraza de «no es un libro de Excel».

import errno
import logging
import re
import struct
import zipfile
from io import BytesIO

import openpyxl
import pytest
from sqlalchemy import text

from krishna.dominio.acceso import INFORMACION_PARA_LA_GESTION
from krishna.ingesta.excel import abrir_libro, revisar_que_sea_un_libro
from krishna.ingesta.fuente_excel import LibroREM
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


# Un libro dañado, o con algo que zipfile no sabe leer, tampoco es un 500.

def libro_con_hoja_nombre():
    """Un libro chico con la hoja NOMBRE. De aqui salen los cinco dañados que siguen."""
    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.title = "NOMBRE"
    hoja["B6"] = "ENERO"
    hoja["B7"] = 2026
    contenido = BytesIO()
    libro.save(contenido)
    return contenido.getvalue()


def registros(contenido):
    """Donde empiezan los dos registros que describen cada parte del ZIP: el suyo en el
    directorio central, al final del archivo, y el que va antes de sus datos."""
    archivo = zipfile.ZipFile(BytesIO(bytes(contenido)))
    centrales, inicio = [], archivo.start_dir
    for parte in archivo.infolist():
        centrales.append(inicio)
        inicio += 46 + len(parte.orig_filename) + len(parte.extra) + len(parte.comment)
    locales = [parte.header_offset for parte in archivo.infolist()]
    assert all(contenido[i:i + 4] == b"PK\x01\x02" for i in centrales)
    assert all(contenido[i:i + 4] == b"PK\x03\x04" for i in locales)
    return centrales, locales


def con_una_version_que_zipfile_no_conoce():
    """La primera parte pide la version 25.5 del formato ZIP."""
    contenido = bytearray(libro_con_hoja_nombre())
    centrales, _ = registros(contenido)
    contenido[centrales[0] + 6] = 255
    return bytes(contenido)


def comprimido_con_deflate64():
    """Todas las partes dicen venir comprimidas con el metodo 9, Deflate64, el de 7-Zip."""
    contenido = bytearray(libro_con_hoja_nombre())
    centrales, locales = registros(contenido)
    for inicio in centrales:
        contenido[inicio + 10] = 9
    for inicio in locales:
        contenido[inicio + 8] = 9
    return bytes(contenido)


def cifrado():
    """Todas las partes dicen venir cifradas."""
    contenido = bytearray(libro_con_hoja_nombre())
    centrales, locales = registros(contenido)
    for inicio in centrales:
        contenido[inicio + 8] |= 1
    for inicio in locales:
        contenido[inicio + 6] |= 1
    return bytes(contenido)


def con_una_fecha_que_no_es_fecha():
    """B7 de la hoja NOMBRE dice ser una fecha y trae otra cosa. openpyxl recien lo nota al
    leer la hoja."""
    original = zipfile.ZipFile(BytesIO(libro_con_hoja_nombre()))
    contenido = BytesIO()
    with zipfile.ZipFile(contenido, "w", zipfile.ZIP_DEFLATED) as archivo:
        for parte in original.infolist():
            datos = original.read(parte)
            if parte.filename == "xl/worksheets/sheet1.xml":
                datos, cambiadas = re.subn(
                    rb'<c r="B7".*?</c>', b'<c r="B7" t="d"><v>no-es-fecha</v></c>', datos
                )
                assert cambiadas == 1
            archivo.writestr(parte, datos)
    return contenido.getvalue()


def con_el_directorio_corrido():
    """El final del ZIP dice que el directorio central empieza el doble de lejos de donde
    esta. zipfile corre todas las partes hacia atras en esa diferencia, y quedan antes del
    comienzo del archivo."""
    contenido = bytearray(libro_con_hoja_nombre())
    final = len(contenido) - 22
    assert contenido[final:final + 4] == b"PK\x05\x06"
    (directorio,) = struct.unpack("<I", contenido[final + 16:final + 20])
    contenido[final + 16:final + 20] = struct.pack("<I", 2 * directorio)
    return bytes(contenido)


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


@pytest.mark.parametrize(("armar", "causa"), [
    (con_una_version_que_zipfile_no_conoce, "NotImplementedError('zip file version 25.5')"),
    (comprimido_con_deflate64, "NotImplementedError('That compression method is not supported')"),
    (cifrado, "is encrypted, password required"),
    (con_una_fecha_que_no_es_fecha, "ValueError('Invalid datetime value no-es-fecha')"),
    (con_el_directorio_corrido, f"OSError({errno.EINVAL}, "),
], ids=["version-del-zip", "deflate64", "cifrado", "fecha-que-no-es-fecha", "directorio-corrido"])
def test_un_archivo_danado_responde_409_y_no_deja_nada(
    subir, conexion, tmp_path, caplog, monkeypatch, armar, causa
):
    monkeypatch.setattr(logging.getLogger("krishna.ingesta.excel"), "disabled", False)

    respuesta = subir("libro.xlsx", armar())

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"] == "El archivo no es un libro de Excel que se pueda leer."
    assert list(tmp_path.iterdir()) == []
    assert cargas_en_la_base(conexion) == 0
    # La causa queda en el registro, y dice que el rechazo fue por eso y no por otra cosa.
    assert causa in caplog.text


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


def test_tampoco_al_revisar_el_zip_ni_al_leer_una_hoja(tmp_path, monkeypatch):
    """Los otros dos pasos que leen el archivo: el que revisa el ZIP antes de abrirlo, y el
    que lee la hoja NOMBRE al anotar la carga. Un disco que falla (EIO) sigue siendo un error
    en los dos."""
    libro = tmp_path / "libro.xlsx"
    libro.write_bytes(libro_con_hoja_nombre())
    abierto = LibroREM(libro)
    falla = OSError(errno.EIO, "Input/output error")

    def zip_que_falla(*_args, **_kwargs):
        raise falla

    monkeypatch.setattr(zipfile, "ZipFile", zip_que_falla)

    with pytest.raises(OSError) as al_revisar:
        revisar_que_sea_un_libro(libro)
    with pytest.raises(OSError) as al_leer:
        abierto.identidad()
    assert al_revisar.value is falla
    assert al_leer.value is falla
