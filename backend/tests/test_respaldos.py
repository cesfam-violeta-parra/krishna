# Los respaldos de parra (krishna/comandos/respaldos.py): que la rotacion no borre lo que no
# debe, que se copien solo los libros nuevos, que las cargas salgan del mismo pg_dump, que el
# simulacro revise lo que dice y que en el servidor no se corra nada fuera de una caja.
#
# No usan base ni podman: el pg_dump y el volumen de los libros se arman aqui, y las carpetas
# del respaldo son carpetas temporales.

import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import yaml

from krishna.almacen import auditoria
from krishna.almacen import respaldos as almacen_respaldos
from krishna.comandos import respaldos

RAIZ = Path(__file__).parents[2]


def huella(contenido):
    return hashlib.sha256(contenido).hexdigest()


def volumen(carpeta, libros):
    """Un volumen de libros con esos archivos."""
    for nombre, contenido in libros.items():
        (carpeta / nombre).parent.mkdir(parents=True, exist_ok=True)
        (carpeta / nombre).write_bytes(contenido)
    return carpeta


def de_copy(texto):
    return texto.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")


def un_volcado(cargas, entero=True):
    """Un pg_dump con el bloque de cruda.carga, con las columnas en otro orden que el de la
    tabla, como para que se lean por su nombre."""
    lineas = [
        "--\n-- PostgreSQL database dump\n--\n\n\\restrict abc\n\n",
        "COPY cruda.carga (id, establecimiento_id, archivo_ruta, nombre_archivo, huella_sha256) FROM stdin;\n",
    ]
    for carga in cargas:
        lineas.append(f"{carga['id']}\t1\t{de_copy(carga['ruta'])}\t\\N\t{carga['huella']}\n")
    lineas.append("\\.\n\n")
    if entero:
        lineas.append("--\n-- PostgreSQL database dump complete\n--\n\n\\unrestrict abc\n\n")
    return io.BytesIO("".join(lineas).encode())


def cargas_de(libros):
    """Las cargas que nombrarian esos libros subidos por la pantalla."""
    return [
        {"id": numero, "ruta": "/libros/" + nombre, "huella": huella(contenido)}
        for numero, (nombre, contenido) in enumerate(libros.items(), 1)
    ]


def un_respaldo(carpeta, nombre, libros=None):
    """Un respaldo de mentira: la base vacia y, si se dan, el manifiesto con esos libros."""
    (carpeta / (nombre + ".sql.gz")).write_bytes(b"")
    if libros is not None:
        respaldos.escribir_manifiesto(carpeta / (nombre + ".libros"), libros)


LIBROS = {
    "20261105-101010-000001-REM A marzo (v2).xlsm": b"uno",
    "20261105-101010-000002-A\u00f1o \u00f1and\u00fa.xlsx": b"dos",
}


# --- La base ---------------------------------------------------------------------------------

def test_los_campos_de_copy_vuelven_a_su_texto():
    assert respaldos.campo_de_copy(b"\\N") is None
    assert respaldos.campo_de_copy(b"/libros/con\\ttab\\\\barra\\nsalto.xlsm") == "/libros/con\ttab\\barra\nsalto.xlsm"
    assert respaldos.campo_de_copy("/libros/A\u00f1o.xlsx".encode()) == "/libros/A\u00f1o.xlsx"


def test_las_cargas_salen_del_mismo_pg_dump(tmp_path):
    cargas = cargas_de({**LIBROS, "con\ttab.xlsm": b"t"}) + [
        {"id": 9, "ruta": "/Users/alguien/REM.xlsm", "huella": huella(b"x")}
    ]
    destino = tmp_path / "krishna-2026-11-12-1030-1a2b3c4.sql.gz"
    leidas = respaldos.guardar_la_base(un_volcado(cargas), destino)
    assert leidas == cargas
    assert gzip.decompress(destino.read_bytes()) == un_volcado(cargas).getvalue()
    assert respaldos.volcado_entero(destino)


def test_un_pg_dump_incompleto_no_cuenta_como_respaldo(tmp_path):
    destino = tmp_path / "krishna-2026-11-12-1030-1a2b3c4.sql.gz"
    with pytest.raises(respaldos.Falla):
        respaldos.guardar_la_base(un_volcado(cargas_de(LIBROS), entero=False), destino)
    assert not destino.exists()
    assert (tmp_path / (destino.name + ".parcial")).exists()


def test_un_respaldo_cortado_no_pasa_el_simulacro(tmp_path):
    entero = tmp_path / "entero.sql.gz"
    respaldos.guardar_la_base(un_volcado(cargas_de(LIBROS)), entero)
    cortado = tmp_path / "cortado.sql.gz"
    cortado.write_bytes(entero.read_bytes()[:-20])
    with pytest.raises(respaldos.Falla):
        respaldos.volcado_entero(cortado)
    vacio = tmp_path / "vacio.sql.gz"
    vacio.write_bytes(b"")
    assert not respaldos.volcado_entero(vacio)


# --- La copia de los libros ----------------------------------------------------------------

def test_copia_solo_los_libros_que_faltan(tmp_path):
    origen, copia = volumen(tmp_path / "volumen", LIBROS), tmp_path / "libros"
    huellas, copiados, distintos = respaldos.copiar_libros(origen, copia)
    assert sorted(copiados) == sorted(LIBROS)
    assert huellas == {nombre: huella(contenido) for nombre, contenido in LIBROS.items()}
    assert distintos == []
    primero = copia / "20261105-101010-000001-REM A marzo (v2).xlsm"
    antes = os.stat(primero).st_ino

    volumen(origen, {"sub/20261106-090000-000003-REM P junio.xlsm": b"tres"})
    huellas, copiados, distintos = respaldos.copiar_libros(origen, copia)

    assert copiados == ["sub/20261106-090000-000003-REM P junio.xlsm"]
    assert len(huellas) == 3
    # El que ya estaba no se volvio a escribir: es el mismo archivo.
    assert os.stat(primero).st_ino == antes
    assert not [nombre for nombre in os.listdir(copia) if nombre.startswith(respaldos.COPIANDO)]


def test_no_copia_enlaces_ni_nada_que_no_sea_un_libro(tmp_path):
    origen, copia = volumen(tmp_path / "volumen", {"bien.xlsm": b"z"}), tmp_path / "libros"
    (tmp_path / "afuera.xlsm").write_bytes(b"de otra parte")
    (origen / "enlace.xlsm").symlink_to(tmp_path / "afuera.xlsm")
    huellas, copiados, _ = respaldos.copiar_libros(origen, copia)
    assert (copiados, list(huellas)) == (["bien.xlsm"], ["bien.xlsm"])
    assert not (copia / "enlace.xlsm").exists()


@pytest.mark.parametrize("otra_copia", [b"otro largo", b"UNO"], ids=["otro tamano", "mismo tamano"])
def test_una_copia_distinta_del_volumen_se_avisa_y_no_se_toca(tmp_path, otra_copia):
    origen, copia = volumen(tmp_path / "volumen", LIBROS), tmp_path / "libros"
    respaldos.copiar_libros(origen, copia)
    distinto = "20261105-101010-000001-REM A marzo (v2).xlsm"
    (copia / distinto).write_bytes(otra_copia)

    huellas, copiados, distintos = respaldos.copiar_libros(origen, copia)
    assert (copiados, distintos) == ([], [distinto])
    assert huellas[distinto] == huella(b"uno")
    assert (copia / distinto).read_bytes() == otra_copia

    _, copiados, _ = respaldos.copiar_libros(origen, copia, solo={distinto})
    assert copiados == [distinto]
    assert (copia / distinto).read_bytes() == b"uno"


def test_una_copia_danada_se_repone_desde_el_volumen(tmp_path):
    origen, copia = volumen(tmp_path / "volumen", LIBROS), tmp_path / "libros"
    respaldos.copiar_libros(origen, copia)
    danado = "20261105-101010-000001-REM A marzo (v2).xlsm"
    (copia / danado).write_bytes(b"UNO")

    _, en_la_copia, _, repuestos, conservados, _ = respaldos.respaldar_los_libros(origen, copia, cargas_de(LIBROS))
    assert (repuestos, conservados) == ([danado], [])
    assert (copia / danado).read_bytes() == b"uno"
    assert en_la_copia[danado] == huella(b"uno")


def test_si_el_libro_cambio_en_el_volumen_la_copia_conserva_el_original(tmp_path):
    origen, copia = volumen(tmp_path / "volumen", LIBROS), tmp_path / "libros"
    cargas = cargas_de(LIBROS)
    respaldos.respaldar_los_libros(origen, copia, cargas)
    cambiado = "20261105-101010-000001-REM A marzo (v2).xlsm"
    (origen / cambiado).write_bytes(b"UNO")

    en_el_volumen, en_la_copia, _, repuestos, conservados, _ = respaldos.respaldar_los_libros(origen, copia, cargas)
    assert (repuestos, conservados) == ([], [cambiado])
    assert (copia / cambiado).read_bytes() == b"uno"
    assert en_la_copia[cambiado] == huella(b"uno")
    # La revision con la base mira el volumen, asi que avisa que el original cambio.
    _, distintas, _ = respaldos.revisar_con_la_base(cargas, en_el_volumen)
    assert [carga["ruta"] for carga in distintas] == ["/libros/" + cambiado]


def test_si_el_libro_falta_en_el_volumen_la_copia_lo_sigue_guardando(tmp_path):
    origen, copia = volumen(tmp_path / "volumen", LIBROS), tmp_path / "libros"
    cargas = cargas_de(LIBROS)
    respaldos.respaldar_los_libros(origen, copia, cargas)
    perdido, queda = list(LIBROS)
    (origen / perdido).unlink()

    en_el_volumen, en_la_copia, _, _, _, rescatados = respaldos.respaldar_los_libros(origen, copia, cargas)
    assert rescatados == [perdido]
    assert set(en_la_copia) == set(LIBROS)
    faltan, _, _ = respaldos.revisar_con_la_base(cargas, en_el_volumen)
    assert [carga["ruta"] for carga in faltan] == ["/libros/" + perdido]

    # Cuando la base ya no lo nombra, deja de guardarse y sale con la rotacion.
    sin_el = [carga for carga in cargas if carga["ruta"] != "/libros/" + perdido]
    _, en_la_copia, _, _, _, rescatados = respaldos.respaldar_los_libros(origen, copia, sin_el)
    assert (rescatados, list(en_la_copia)) == ([], [queda])


def test_un_archivo_sin_carga_se_iguala_al_volumen(tmp_path):
    origen, copia = volumen(tmp_path / "volumen", {"suelto.xlsm": b"viejo"}), tmp_path / "libros"
    respaldos.copiar_libros(origen, copia)
    (origen / "suelto.xlsm").write_bytes(b"nuevo")
    _, en_la_copia, _, repuestos, _, _ = respaldos.respaldar_los_libros(origen, copia, [])
    assert repuestos == ["suelto.xlsm"]
    assert en_la_copia == {"suelto.xlsm": huella(b"nuevo")}


def test_revisa_cada_libro_de_la_base_con_su_huella():
    huellas = {"a.xlsm": huella(b"a"), "b.xlsm": huella(b"b"), "suelto.xlsm": huella(b"s")}
    cargas = [
        {"id": 1, "ruta": "/libros/a.xlsm", "huella": huella(b"a")},
        {"id": 2, "ruta": "/libros/b.xlsm", "huella": huella(b"otra")},
        {"id": 3, "ruta": "/libros/no-esta.xlsm", "huella": huella(b"n")},
        {"id": 4, "ruta": "/Users/alguien/Descargas/REM.xlsm", "huella": huella(b"t")},
    ]
    faltan, distintas, fuera = respaldos.revisar_con_la_base(cargas, huellas)
    assert [carga["id"] for carga in faltan] == [3]
    assert [carga["id"] for carga in distintas] == [2]
    assert fuera == 1
    assert respaldos.sin_carga(cargas, huellas) == 1


# --- El respaldo entero ------------------------------------------------------------------------

def test_un_respaldo_deja_la_base_el_manifiesto_y_los_libros(tmp_path):
    origen, carpeta = volumen(tmp_path / "volumen", LIBROS), tmp_path / "respaldos"
    carpeta.mkdir()
    nombre = respaldos.respaldar(un_volcado(cargas_de(LIBROS)), origen, carpeta, "1a2b3c4d5e6f",
                                 datetime(2026, 11, 12, 10, 30))
    assert nombre == "krishna-2026-11-12-1030-1a2b3c4"
    assert respaldos.volcado_entero(carpeta / (nombre + ".sql.gz"))
    assert respaldos.leer_manifiesto(carpeta / (nombre + ".libros")) == {
        nombre_del_libro: huella(contenido) for nombre_del_libro, contenido in LIBROS.items()
    }
    assert sorted(respaldos.copias_en(carpeta / "libros")) == sorted(LIBROS)


def test_un_respaldo_con_un_libro_cambiado_queda_hecho_y_falla(tmp_path):
    origen, carpeta = volumen(tmp_path / "volumen", LIBROS), tmp_path / "respaldos"
    carpeta.mkdir()
    cargas = cargas_de(LIBROS)
    (origen / "20261105-101010-000001-REM A marzo (v2).xlsm").write_bytes(b"UNO")
    with pytest.raises(respaldos.Falla):
        respaldos.respaldar(un_volcado(cargas), origen, carpeta, "1a2b3c4", datetime(2026, 11, 12, 10, 30))
    assert (carpeta / "krishna-2026-11-12-1030-1a2b3c4.sql.gz").is_file()
    assert (carpeta / "krishna-2026-11-12-1030-1a2b3c4.libros").is_file()


# --- El manifiesto -------------------------------------------------------------------------

def test_el_manifiesto_es_el_de_sha256sum(tmp_path):
    libros = {
        **{nombre: huella(contenido) for nombre, contenido in LIBROS.items()},
        "con\\barra.xlsm": huella(b"b"),
        "con\nsalto.xlsm": huella(b"s"),
    }
    manifiesto = tmp_path / "krishna-2026-11-12-1030-1a2b3c4.libros"
    respaldos.escribir_manifiesto(manifiesto, libros)

    assert respaldos.leer_manifiesto(manifiesto) == libros
    lineas = manifiesto.read_text(encoding="utf-8").split("\n")
    assert f"{huella(b'uno')}  20261105-101010-000001-REM A marzo (v2).xlsm" in lineas
    assert f"\\{huella(b'b')}  con\\\\barra.xlsm" in lineas
    assert f"\\{huella(b's')}  con\\nsalto.xlsm" in lineas


def test_sha256sum_entiende_el_manifiesto(tmp_path):
    sha256sum = shutil.which("sha256sum")
    if sha256sum is None:
        pytest.skip("Este computador no tiene sha256sum")
    volumen(tmp_path, LIBROS)
    respaldos.escribir_manifiesto(tmp_path / "manifiesto.libros", {n: huella(c) for n, c in LIBROS.items()})
    revision = subprocess.run(
        [sha256sum, "--check", "manifiesto.libros"], cwd=tmp_path, capture_output=True, text=True
    )
    assert revision.returncode == 0, revision.stdout + revision.stderr


def test_una_linea_que_no_se_entiende_no_borra_ningun_libro(tmp_path):
    volumen(tmp_path / "libros", {"a.xlsm": b"a"})
    (tmp_path / "krishna-2026-11-12-1030-1a2b3c4.libros").write_text("esto no es un manifiesto\n")
    with pytest.raises(respaldos.Falla):
        respaldos.podar(tmp_path, tmp_path / "libros")
    assert (tmp_path / "libros" / "a.xlsm").exists()


@pytest.mark.parametrize("nombre", ["../fuera.xlsm", "/absoluto.xlsm", "sub/../../fuera.xlsm"])
def test_un_manifiesto_que_nombra_algo_fuera_de_la_copia_no_se_usa(tmp_path, nombre):
    manifiesto = tmp_path / "krishna-2026-11-12-1030-1a2b3c4.libros"
    manifiesto.write_text(f"{huella(b'x')}  {nombre}\n", encoding="utf-8")
    with pytest.raises(respaldos.Falla):
        respaldos.leer_manifiesto(manifiesto)


# --- Devolver los libros --------------------------------------------------------------------

def test_vuelven_solo_libros_de_la_copia_y_cada_uno_con_su_huella(tmp_path):
    copia = volumen(tmp_path / "libros", {"a.xlsm": b"uno", "sub/b.xlsm": b"dos"})
    destino = volumen(tmp_path / "destino", {"ya-estaba.xlsm": b"x"})
    libros = {"a.xlsm": huella(b"uno"), "sub/b.xlsm": huella(b"dos")}
    assert respaldos.devolver(copia, libros, destino) == 2
    assert (destino / "sub" / "b.xlsm").read_bytes() == b"dos"
    # Agrega y no borra.
    assert (destino / "ya-estaba.xlsm").read_bytes() == b"x"

    with pytest.raises(respaldos.Falla):
        respaldos.devolver(copia, {"a.xlsm": huella(b"otra")}, destino)

    (tmp_path / "afuera.xlsm").write_bytes(b"de otra parte")
    (copia / "hacia-afuera.xlsm").symlink_to(tmp_path / "afuera.xlsm")
    (copia / "hacia-adentro.xlsm").symlink_to(copia / "a.xlsm")
    for nombre in ("../afuera.xlsm", "hacia-afuera.xlsm", "hacia-adentro.xlsm"):
        with pytest.raises(respaldos.Falla):
            respaldos.devolver(copia, {nombre: huella(b"uno")}, tmp_path / "otro-destino")


# --- El simulacro -------------------------------------------------------------------------

def respuesta(cargas, primero_alterado=None):
    """Lo que responde la base restaurada a la consulta del simulacro."""
    return json.dumps({
        "migracion": "c1f4a8e26d37", "casillas": 10, "mediciones": 2, "cargas": cargas,
        "cadena": {"registros": 5, "primero_alterado": primero_alterado},
    })


def un_respaldo_hecho(tmp_path):
    origen, carpeta = volumen(tmp_path / "volumen", LIBROS), tmp_path / "respaldos"
    carpeta.mkdir()
    nombre = respaldos.respaldar(un_volcado(cargas_de(LIBROS)), origen, carpeta, "1a2b3c4",
                                 datetime(2026, 11, 12, 10, 30))
    return carpeta, nombre


def test_el_simulacro_devuelve_los_libros_y_lo_anota(tmp_path):
    carpeta, nombre = un_respaldo_hecho(tmp_path)
    destino = tmp_path / "destino"
    respaldos.comprobar(nombre, respuesta(cargas_de(LIBROS)), carpeta, destino)
    assert sorted(respaldos.copias_en(destino)) == sorted(LIBROS)
    registro = (carpeta / respaldos.REGISTRO_DEL_SIMULACRO).read_text(encoding="utf-8")
    assert f"{nombre}  bien  2 cargas, 2 mediciones, bitacora entera de 5 registros, 2 libros identicos" in registro


@pytest.mark.parametrize("que_falla", ["bitacora", "libro", "respuesta", "base"])
def test_el_simulacro_falla_y_lo_anota(tmp_path, que_falla):
    carpeta, nombre = un_respaldo_hecho(tmp_path)
    cargas = cargas_de(LIBROS)
    contestado = respuesta(cargas)
    if que_falla == "bitacora":
        contestado = respuesta(cargas, primero_alterado=3)
    elif que_falla == "libro":
        cargas[0]["huella"] = huella(b"otra")
        contestado = respuesta(cargas)
    elif que_falla == "respuesta":
        contestado = ""
    else:
        volcado = carpeta / (nombre + ".sql.gz")
        volcado.write_bytes(volcado.read_bytes()[:-20])
    with pytest.raises(respaldos.Falla):
        respaldos.comprobar(nombre, contestado, carpeta, tmp_path / "destino")
    assert f"{nombre}  fallo" in (carpeta / respaldos.REGISTRO_DEL_SIMULACRO).read_text(encoding="utf-8")


def test_la_cadena_es_la_misma_de_la_auditoria():
    """El simulacro revisa la bitacora restaurada con la misma consulta del servicio."""
    class Conexion:
        def execute(self, sql):
            self.sql = str(sql)
            return self

        def mappings(self):
            return self

        def one(self):
            return {"registros": 0, "primero_alterado": None}

    conexion = Conexion()
    auditoria.revisar_la_cadena(conexion)
    assert conexion.sql == auditoria.CADENA
    assert auditoria.CADENA in almacen_respaldos.CONSULTA_DEL_SIMULACRO


def test_el_rol_es_el_que_pide_la_documentacion():
    documentacion = (RAIZ / "docs" / "DESPLIEGUE-PARRA.md").read_text(encoding="utf-8")
    linea = next(linea for linea in documentacion.splitlines() if "CREATE ROLE krishna_servicio" in linea)
    assert tuple(re.findall(r'-c "([^"]+)"', linea)) == almacen_respaldos.ROL_EN_UN_SERVIDOR_NUEVO


def test_el_simulacro_le_pasa_a_psql_el_sql_del_almacen(capsys):
    """cd.yml le manda a psql lo que escriben «rol», antes de restaurar, y «consulta», despues."""
    assert respaldos.main(["rol"]) == 0
    assert capsys.readouterr().out == (
        "CREATE ROLE krishna_servicio LOGIN NOINHERIT;\n"
        "ALTER ROLE krishna_servicio SET statement_timeout = '10min';\n"
        "REVOKE TEMPORARY ON DATABASE krishna FROM PUBLIC;\n"
    )
    assert respaldos.main(["consulta"]) == 0
    assert capsys.readouterr().out == almacen_respaldos.CONSULTA_DEL_SIMULACRO + ";\n"


# --- La carpeta de respaldos ---------------------------------------------------------------

def test_quedan_los_treinta_mas_nuevos_y_nunca_los_a_mano(tmp_path):
    inicio = datetime(2026, 10, 1, 9, 0)
    del_despliegue = []
    for dia in range(32):
        nombre = respaldos.nombre_nuevo(tmp_path, inicio + timedelta(days=dia), "1a2b3c4d5e6f")
        un_respaldo(tmp_path, nombre, {})
        del_despliegue.append(nombre)
    un_respaldo(tmp_path, "krishna-2026-09-30-0900-0000000")
    un_respaldo(tmp_path, "krishna-a-mano-2026-09-01-1200")
    un_respaldo(tmp_path, "krishna-a-mano-2026-09-02-1200", {})

    borrados = respaldos.rotar(tmp_path)

    assert borrados == ["krishna-2026-09-30-0900-0000000", *del_despliegue[:2]]
    quedan = sorted(archivo.name for archivo in tmp_path.iterdir())
    for nombre in borrados:
        assert nombre + ".sql.gz" not in quedan and nombre + ".libros" not in quedan
    for nombre in del_despliegue[2:]:
        assert nombre + ".sql.gz" in quedan and nombre + ".libros" in quedan
    assert "krishna-a-mano-2026-09-01-1200.sql.gz" in quedan
    assert "krishna-a-mano-2026-09-02-1200.libros" in quedan
    assert len([n for n, es_del_despliegue in respaldos.respaldos_en(tmp_path) if es_del_despliegue]) == 30


def test_dos_respaldos_en_el_mismo_minuto(tmp_path):
    ahora = datetime(2026, 11, 12, 10, 30)
    nombres = []
    for _ in range(11):
        nombre = respaldos.nombre_nuevo(tmp_path, ahora, "1a2b3c4d5e6f")
        un_respaldo(tmp_path, nombre, {})
        nombres.append(nombre)
    assert nombres[:2] == ["krishna-2026-11-12-1030-1a2b3c4", "krishna-2026-11-12-1030-1a2b3c4-2"]
    # El -10 va despues del -9, aunque como texto vaya antes.
    assert [nombre for nombre, _ in respaldos.respaldos_en(tmp_path)] == nombres
    assert respaldos.nombre_nuevo(tmp_path, ahora) == "krishna-a-mano-2026-11-12-1030"


def test_en_el_mismo_minuto_va_despues_el_que_se_escribio_despues(tmp_path):
    for nombre in ("krishna-2026-11-12-1030-aaaaaaa", "krishna-2026-11-12-1030-bbbbbbb"):
        un_respaldo(tmp_path, nombre, {})

    def escritos(primero, segundo):
        for momento, nombre in ((1000, primero), (2000, segundo)):
            for extension in (".sql.gz", ".libros"):
                os.utime(tmp_path / (nombre + extension), (momento, momento))
        return [nombre for nombre, _ in respaldos.respaldos_en(tmp_path)]

    assert escritos("krishna-2026-11-12-1030-bbbbbbb", "krishna-2026-11-12-1030-aaaaaaa")[0].endswith("bbbbbbb")
    assert escritos("krishna-2026-11-12-1030-aaaaaaa", "krishna-2026-11-12-1030-bbbbbbb")[0].endswith("aaaaaaa")


def test_un_libro_eliminado_sigue_mientras_algun_respaldo_lo_nombre(tmp_path):
    copia = volumen(tmp_path / "libros", {"a.xlsm": b"a", "b.xlsm": b"b", "sub/c.xlsm": b"c"})
    un_respaldo(tmp_path, "krishna-2026-11-10-0900-1a2b3c4", {"a.xlsm": huella(b"a"), "sub/c.xlsm": huella(b"c")})
    un_respaldo(tmp_path, "krishna-a-mano-2026-11-11-0900", {"b.xlsm": huella(b"b")})

    assert respaldos.podar(tmp_path, copia) == 0

    (tmp_path / "krishna-2026-11-10-0900-1a2b3c4.libros").unlink()
    assert respaldos.podar(tmp_path, copia) == 2
    assert sorted(respaldos.copias_en(copia)) == ["b.xlsm"]
    assert not (copia / "sub").exists()


def test_un_respaldo_se_nombra_solo_por_su_nombre(tmp_path):
    for pedido in ("../../etc/passwd", "krishna-respaldo-parra.sql", "-h", "otra-cosa"):
        with pytest.raises(respaldos.Falla):
            respaldos.elegir(tmp_path, pedido)
    assert respaldos.elegir(tmp_path, "krishna-2026-11-12-1030-1a2b3c4.sql.gz") == "krishna-2026-11-12-1030-1a2b3c4"
    assert respaldos.elegir(tmp_path, "krishna-a-mano-2026-11-12-1030.libros") == "krishna-a-mano-2026-11-12-1030"


def test_sin_su_volumen_montado_no_escribe_nada_en_la_caja():
    # En el Mac y en el CI no hay /respaldos montado: tiene que negarse, no escribir en la caja.
    assert respaldos.main(["listar"]) == 1
    assert respaldos.main(["respaldar", "--commit", "x; rm -rf /"]) == 1
    assert respaldos.main(["respaldar", "--a-mano", "--fecha", "ayer"]) == 1


# --- En parra, nada fuera de las cajas -------------------------------------------------------

def comandos_de(texto):
    """Cada comando de un bloque de bash: las lineas que siguen con «\\» se juntan, y cada
    parte de una tuberia cuenta aparte."""
    juntas = re.sub(r"\\\n\s*", " ", texto)
    for linea in juntas.splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#"):
            yield from (parte.strip() for parte in linea.split("|") if parte.strip())


def bloque_del_cd():
    """desplegar-krishna (atajos.sh) le pasa a bash todo lo que sigue a «run: |» en cd.yml, sin
    las diez columnas de sangria: es lo mismo que corre el runner."""
    cd = (RAIZ / ".github" / "workflows" / "cd.yml").read_text(encoding="utf-8").splitlines()
    desde = next(i for i, linea in enumerate(cd) if linea.strip() == "run: |")
    return "\n".join(re.sub(r"^ {10}", "", linea) for linea in cd[desde + 1:])


def test_el_despliegue_respalda_y_prueba_el_respaldo_en_cajas():
    script = bloque_del_cd()
    revision = subprocess.run(["bash", "-n"], input=script, capture_output=True, text=True)
    assert revision.returncode == 0, revision.stderr
    assert "python -m krishna.comandos.respaldos respaldar --commit" in script
    assert "python -m krishna.comandos.respaldos comprobar" in script
    # El simulacro va antes de las migraciones: la base no se toca sin un respaldo que sirva.
    assert script.index("respaldos comprobar") < script.index("alembic upgrade head")
    assert script.index("esperar_a_la_base krishna_base_1") < script.index("alembic upgrade head")


def lo_que_se_corre_en_el_servidor(archivo):
    """El texto de un archivo que se corre en parra. De una guia, solo sus bloques de bash: son
    los que alguien copia y pega en la terminal."""
    texto = (RAIZ / archivo).read_text(encoding="utf-8")
    if archivo.endswith(".md"):
        return "\n".join(re.findall(r"^```bash\n(.*?)^```", texto, re.MULTILINE | re.DOTALL))
    return texto


@pytest.mark.parametrize(
    "archivo", [".github/workflows/cd.yml", "backend/herramientas/atajos.sh", "docs/DESPLIEGUE-PARRA.md"]
)
def test_en_el_servidor_no_se_corre_python_fuera_de_una_caja(archivo):
    texto = lo_que_se_corre_en_el_servidor(archivo)
    assert texto.strip(), f"{archivo} no tiene nada que revisar"
    for comando in comandos_de(texto):
        primera = comando.split()[0].strip("(")
        assert not primera.startswith("python"), f"{archivo} corre Python en el servidor: {comando}"
    # Cada python que aparece va dentro de un podman run o de un podman compose run.
    for linea in re.sub(r"\\\n\s*", " ", texto).splitlines():
        if re.search(r"\bpython3?\b", linea) and not linea.lstrip().startswith("#"):
            assert "podman" in linea, f"{archivo}: {linea.strip()}"


def test_los_respaldos_tienen_siempre_una_caja_que_los_monta():
    """En Podman 5.8, `podman volume prune` borra todo volumen que ninguna caja usa, tenga nombre
    o no. La base monta los respaldos, de solo lectura, para que una limpieza no se los lleve."""
    compose = yaml.safe_load((RAIZ / "compose.yaml").read_text("utf-8"))
    assert "krishna-respaldos:/respaldos:ro" in compose["services"]["base"]["volumes"]
    assert compose["volumes"]["krishna-respaldos"] == {"name": "krishna-respaldos"}


@pytest.mark.parametrize(
    "archivo", [".github/workflows/cd.yml", "backend/herramientas/atajos.sh", "docs/DESPLIEGUE-PARRA.md"]
)
def test_compose_corre_los_comandos_sin_volver_a_levantar_la_base(archivo):
    """Si alguna caja viene de un compose.yaml anterior, `podman compose run` sin --no-deps baja
    todas las cajas y vuelve a partir la base justo cuando el comando se conecta. De la guia
    cuentan sus bloques de bash, que son los que alguien copia y pega en parra."""
    for comando in comandos_de(lo_que_se_corre_en_el_servidor(archivo)):
        if "podman compose run" in comando:
            assert "--no-deps" in comando, f"{archivo}: {comando}"


# Lo que muestra `quota -w` en parra: el sistema de archivos en una sola linea, lo usado y las
# cuotas en KB. Cuando se pasa de la blanda, lo usado lleva un * y aparece el plazo de gracia.
QUOTA_DE_PARRA = (
    "Disk quotas for user alejandroortiz2101 (uid 1004): \n"
    "     Filesystem  blocks   quota   limit   grace   files   quota   limit   grace\n"
    "/dev/mapper/rl_parra-home {usado}  8388608 10485760  {gracia}  44310       0       0\n"
)


@pytest.mark.parametrize(("usado", "gracia", "aviso"), [
    ("1912832", "", ""),
    ("6400000", "", "::warning::La cuenta de parra usa 6250 MB de su cuota de 8192 MB"),
    ("8500000*", "6days", "::warning::La cuenta de parra usa 8300 MB de su cuota de 8192 MB"),
])
def test_el_despliegue_avisa_antes_de_llenar_la_cuota(usado, gracia, aviso):
    linea = next(linea for linea in bloque_del_cd().splitlines() if linea.startswith("quota -w"))
    muestra = QUOTA_DE_PARRA.format(usado=usado, gracia=gracia)
    # quota se reemplaza por una funcion que responde lo que responderia en parra.
    script = f"quota() {{ cat <<'FIN'\n{muestra}FIN\n}}\nset -e -o pipefail\n{linea}\n"
    salida = subprocess.run(["bash"], input=script, capture_output=True, text=True, check=True).stdout
    assert salida.startswith(aviso)
    assert (aviso == "") == (salida == "")


def el_final_del_cd():
    """Lo que corre el despliegue desde que levanta las cajas nuevas del servicio y la pantalla."""
    script = bloque_del_cd().splitlines()
    desde = script.index("podman compose up -d --force-recreate servicio pantalla")
    return "\n".join(script[desde:])


@pytest.mark.parametrize(("codigo", "borra"), [("401", True), ("000", False), ("502", False)])
def test_las_imagenes_viejas_se_borran_solo_si_krishna_responde(tmp_path, codigo, borra):
    """Si /api/sesion no responde 401, el despliegue termina con error sin borrar ninguna imagen:
    la de la version anterior se queda en parra. 000 es que nadie contesta, y 502, que contesta la
    pantalla y no el servicio."""
    registro = tmp_path / "pedidos.log"
    # podman y curl se reemplazan por funciones que anotan, en orden, lo que se les pide, y curl
    # contesta siempre el mismo codigo; quota y sleep, por unas que no hacen nada.
    simulado = (
        'podman() { echo "podman $*" >> "$REGISTRO"; }\n'
        'curl() { echo curl >> "$REGISTRO"; printf %s "$CODIGO"; }\n'
        "quota() { :; }\n"
        "sleep() { :; }\n"
        "set -e -o pipefail\n"
    )
    resultado = subprocess.run(
        ["bash"], input=simulado + el_final_del_cd(), capture_output=True, text=True,
        env={**os.environ, "REGISTRO": str(registro), "CODIGO": codigo},
    )
    pedido = registro.read_text()
    assert (resultado.returncode == 0) == borra, resultado.stderr
    assert ("podman image prune" in pedido) == borra
    if borra:
        # Primero responde KRISHNA y despues se borra.
        assert pedido.index("podman image prune") > pedido.rindex("curl")
    else:
        assert "podman logs --tail 50 krishna_servicio_1" in pedido


def test_desplegar_krishna_recibe_el_guion_entero():
    """desplegar-krishna (atajos.sh) le pasa a bash todo lo que sigue a la primera «run: |» de
    cd.yml, hasta el final del archivo. Un paso nuevo despues de ese, como uno aparte para borrar
    las imagenes, le llegaria a bash como si fuera un comando."""
    cd = (RAIZ / ".github" / "workflows" / "cd.yml").read_text(encoding="utf-8").splitlines()
    con_run = [i for i, linea in enumerate(cd) if "run: |" in linea]
    assert len(con_run) == 1, "cd.yml tiene un solo «run: |»"
    for linea in cd[con_run[0] + 1:]:
        assert not linea.strip() or linea.startswith(" " * 10), f"cd.yml, fuera del guion: {linea}"
