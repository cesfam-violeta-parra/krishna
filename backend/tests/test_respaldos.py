# Los respaldos de parra (backend/herramientas/respaldos.py): que la rotacion no borre lo que
# no debe, que se copien solo los libros nuevos y que el manifiesto lo entienda sha256sum.
#
# No usan base ni podman: el tar del volumen se arma aqui, igual al que entrega
# podman volume export, y la carpeta de respaldos es una carpeta temporal.

import contextlib
import hashlib
import importlib.util
import io
import os
import re
import shutil
import subprocess
import tarfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from krishna.almacen import auditoria

RAIZ = Path(__file__).parents[2]
especificacion = importlib.util.spec_from_file_location(
    "respaldos", RAIZ / "backend" / "herramientas" / "respaldos.py"
)
respaldos = importlib.util.module_from_spec(especificacion)
especificacion.loader.exec_module(respaldos)


def huella(contenido):
    return hashlib.sha256(contenido).hexdigest()


def volumen(libros):
    """Abre lo que entregaria podman volume export de un volumen con esos libros: nombres
    relativos, y una entrada por cada carpeta antes de lo que tiene adentro."""
    crudo = io.BytesIO()
    with tarfile.open(fileobj=crudo, mode="w") as tar:
        carpetas = set()
        for nombre, contenido in libros.items():
            for carpeta in list(Path(nombre).parents)[-2::-1]:
                if str(carpeta) not in carpetas:
                    carpetas.add(str(carpeta))
                    info = tarfile.TarInfo(str(carpeta))
                    info.type = tarfile.DIRTYPE
                    tar.addfile(info)
            info = tarfile.TarInfo(nombre)
            info.size = len(contenido)
            tar.addfile(info, io.BytesIO(contenido))
    datos = crudo.getvalue()
    return lambda: contextlib.nullcontext(io.BytesIO(datos))


def un_respaldo(carpeta, nombre, libros=None):
    """Un respaldo de mentira: la base vacia y, si se dan, el manifiesto con esos libros."""
    (carpeta / (nombre + ".sql.gz")).write_bytes(b"")
    if libros is not None:
        respaldos.escribir_manifiesto(carpeta / (nombre + ".libros"), libros)


LIBROS = {
    "20261105-101010-000001-REM A marzo (v2).xlsm": b"uno",
    "20261105-101010-000002-Año ñandú.xlsx": b"dos",
}


def cargas_de(libros):
    """Las cargas que nombrarian esos libros subidos por la pantalla."""
    return [
        {"id": numero, "ruta": "/libros/" + nombre, "huella": huella(contenido)}
        for numero, (nombre, contenido) in enumerate(libros.items(), 1)
    ]


def test_copia_solo_los_libros_que_faltan(tmp_path):
    copia = tmp_path / "libros"
    huellas, copiados, distintos = respaldos.copiar_libros(volumen(LIBROS), copia)
    assert sorted(copiados) == sorted(LIBROS)
    assert huellas == {nombre: huella(contenido) for nombre, contenido in LIBROS.items()}
    assert distintos == []
    primero = copia / "20261105-101010-000001-REM A marzo (v2).xlsm"
    antes = os.stat(primero).st_ino

    con_uno_nuevo = {**LIBROS, "sub/20261106-090000-000003-REM P junio.xlsm": b"tres"}
    huellas, copiados, distintos = respaldos.copiar_libros(volumen(con_uno_nuevo), copia)

    assert copiados == ["sub/20261106-090000-000003-REM P junio.xlsm"]
    assert len(huellas) == 3
    # El que ya estaba no se volvio a escribir: es el mismo archivo.
    assert os.stat(primero).st_ino == antes
    assert (copia / "sub" / "20261106-090000-000003-REM P junio.xlsm").read_bytes() == b"tres"
    assert not [nombre for nombre in os.listdir(copia) if nombre.startswith(respaldos.COPIANDO)]


@pytest.mark.parametrize("otra_copia", [b"otro largo", b"UNO"], ids=["otro tamano", "misma talla"])
def test_una_copia_distinta_del_volumen_se_avisa_y_no_se_toca(tmp_path, otra_copia):
    copia = tmp_path / "libros"
    respaldos.copiar_libros(volumen(LIBROS), copia)
    distinto = "20261105-101010-000001-REM A marzo (v2).xlsm"
    (copia / distinto).write_bytes(otra_copia)

    huellas, copiados, distintos = respaldos.copiar_libros(volumen(LIBROS), copia)
    assert (copiados, distintos) == ([], [distinto])
    assert huellas[distinto] == huella(b"uno")
    assert (copia / distinto).read_bytes() == otra_copia

    _, copiados, _ = respaldos.copiar_libros(volumen(LIBROS), copia, solo={distinto})
    assert copiados == [distinto]
    assert (copia / distinto).read_bytes() == b"uno"


def test_una_copia_danada_se_repone_desde_el_volumen(tmp_path):
    copia = tmp_path / "libros"
    respaldos.copiar_libros(volumen(LIBROS), copia)
    danado = "20261105-101010-000001-REM A marzo (v2).xlsm"
    (copia / danado).write_bytes(b"UNO")

    _, en_la_copia, _, repuestos, conservados, _ = respaldos.respaldar_los_libros(
        volumen(LIBROS), copia, cargas_de(LIBROS)
    )
    assert (repuestos, conservados) == ([danado], [])
    assert (copia / danado).read_bytes() == b"uno"
    assert en_la_copia[danado] == huella(b"uno")


def test_si_el_libro_cambio_en_el_volumen_la_copia_conserva_el_original(tmp_path):
    copia = tmp_path / "libros"
    cargas = cargas_de(LIBROS)
    respaldos.respaldar_los_libros(volumen(LIBROS), copia, cargas)
    cambiado = "20261105-101010-000001-REM A marzo (v2).xlsm"

    en_el_volumen, en_la_copia, _, repuestos, conservados, _ = respaldos.respaldar_los_libros(
        volumen({**LIBROS, cambiado: b"UNO"}), copia, cargas
    )
    assert (repuestos, conservados) == ([], [cambiado])
    assert (copia / cambiado).read_bytes() == b"uno"
    assert en_la_copia[cambiado] == huella(b"uno")
    # La revision con la base mira el volumen, asi que avisa que el original cambio.
    _, distintas, _ = respaldos.revisar_con_la_base(cargas, en_el_volumen)
    assert [carga["ruta"] for carga in distintas] == ["/libros/" + cambiado]


def test_si_el_libro_falta_en_el_volumen_la_copia_lo_sigue_guardando(tmp_path):
    copia = tmp_path / "libros"
    cargas = cargas_de(LIBROS)
    respaldos.respaldar_los_libros(volumen(LIBROS), copia, cargas)
    perdido, queda = list(LIBROS)

    en_el_volumen, en_la_copia, _, _, _, rescatados = respaldos.respaldar_los_libros(
        volumen({queda: LIBROS[queda]}), copia, cargas
    )
    assert rescatados == [perdido]
    assert set(en_la_copia) == set(LIBROS)
    faltan, _, _ = respaldos.revisar_con_la_base(cargas, en_el_volumen)
    assert [carga["ruta"] for carga in faltan] == ["/libros/" + perdido]

    # Cuando la base ya no lo nombra, deja de guardarse y sale con la rotacion.
    _, en_la_copia, _, _, _, rescatados = respaldos.respaldar_los_libros(
        volumen({queda: LIBROS[queda]}), copia, [carga for carga in cargas if carga["ruta"] != "/libros/" + perdido]
    )
    assert (rescatados, list(en_la_copia)) == ([], [queda])


def test_un_archivo_sin_carga_se_iguala_al_volumen(tmp_path):
    copia = tmp_path / "libros"
    respaldos.copiar_libros(volumen({"suelto.xlsm": b"viejo"}), copia)
    _, en_la_copia, _, repuestos, _, _ = respaldos.respaldar_los_libros(volumen({"suelto.xlsm": b"nuevo"}), copia, [])
    assert repuestos == ["suelto.xlsm"]
    assert en_la_copia == {"suelto.xlsm": huella(b"nuevo")}


def test_no_copia_nada_fuera_de_la_carpeta(tmp_path):
    copia = tmp_path / "copia" / "libros"
    raros = {"../fuera.xlsm": b"x", "/absoluto.xlsm": b"y", "bien.xlsm": b"z"}
    huellas, copiados, _ = respaldos.copiar_libros(volumen(raros), copia)
    assert copiados == ["bien.xlsm"]
    assert list(huellas) == ["bien.xlsm"]
    assert not (tmp_path / "copia" / "fuera.xlsm").exists()


@pytest.mark.parametrize("nombre", ["../fuera.xlsm", "/absoluto.xlsm", "sub/../../fuera.xlsm"])
def test_un_manifiesto_que_nombra_algo_fuera_de_la_copia_no_se_usa(tmp_path, nombre):
    manifiesto = tmp_path / "krishna-2026-11-12-1030-1a2b3c4.libros"
    manifiesto.write_text(f"{huella(b'x')}  {nombre}\n", encoding="utf-8")
    with pytest.raises(respaldos.Falla):
        respaldos.leer_manifiesto(manifiesto)


def test_lo_que_vuelve_al_volumen_son_solo_libros_de_la_copia(tmp_path):
    copia = tmp_path / "libros"
    (copia / "sub").mkdir(parents=True)
    (copia / "a.xlsm").write_bytes(b"uno")
    (copia / "sub" / "b.xlsm").write_bytes(b"dos")
    crudo = io.BytesIO()
    respaldos.armar_el_tar(copia, ["sub/b.xlsm", "a.xlsm"], crudo)
    crudo.seek(0)
    with tarfile.open(fileobj=crudo) as tar:
        miembros = {miembro.name: miembro for miembro in tar.getmembers()}
        assert sorted(miembros) == ["a.xlsm", "sub/b.xlsm"]
        assert all(m.isreg() and m.uid == 0 and m.mode == 0o644 for m in miembros.values())
        assert tar.extractfile("sub/b.xlsm").read() == b"dos"

    # Un nombre que sale de la copia, o un enlace simbolico puesto en ella, hacia afuera o hacia
    # otro libro: nada de eso se devuelve.
    (tmp_path / "afuera.xlsm").write_bytes(b"de otra parte")
    (copia / "hacia-afuera.xlsm").symlink_to(tmp_path / "afuera.xlsm")
    (copia / "hacia-adentro.xlsm").symlink_to(copia / "a.xlsm")
    for nombre in ("../afuera.xlsm", "hacia-afuera.xlsm", "hacia-adentro.xlsm"):
        with pytest.raises(respaldos.Falla):
            respaldos.armar_el_tar(copia, [nombre], io.BytesIO())


def test_un_respaldo_se_nombra_solo_por_su_nombre(tmp_path):
    for pedido in ("../../etc/passwd", "krishna-respaldo-parra.sql", "-h", "otra-cosa"):
        with pytest.raises(respaldos.Falla):
            respaldos.elegir(tmp_path, pedido)
    assert respaldos.elegir(tmp_path, "krishna-2026-11-12-1030-1a2b3c4.sql.gz") == "krishna-2026-11-12-1030-1a2b3c4"
    assert respaldos.elegir(tmp_path, "krishna-a-mano-2026-11-12-1030.libros") == "krishna-a-mano-2026-11-12-1030"


@pytest.mark.parametrize("opcion", ["--base", "--volumen", "--carpeta"])
def test_desde_la_terminal_no_se_elige_otra_base_ni_otra_carpeta(opcion):
    with pytest.raises(SystemExit):
        respaldos.main(["probar", opcion, "otra"])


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
    for nombre, contenido in LIBROS.items():
        (tmp_path / nombre).write_bytes(contenido)
    libros = {nombre: huella(contenido) for nombre, contenido in LIBROS.items()}
    respaldos.escribir_manifiesto(tmp_path / "manifiesto.libros", libros)
    revision = subprocess.run(
        [sha256sum, "--check", "manifiesto.libros"], cwd=tmp_path, capture_output=True, text=True
    )
    assert revision.returncode == 0, revision.stdout + revision.stderr


def test_una_linea_que_no_se_entiende_no_borra_ningun_libro(tmp_path):
    (tmp_path / "libros").mkdir()
    (tmp_path / "libros" / "a.xlsm").write_bytes(b"a")
    (tmp_path / "krishna-2026-11-12-1030-1a2b3c4.libros").write_text("esto no es un manifiesto\n")
    with pytest.raises(respaldos.Falla):
        respaldos.podar(tmp_path, tmp_path / "libros")
    assert (tmp_path / "libros" / "a.xlsm").exists()


def test_quedan_los_treinta_mas_nuevos_y_nunca_los_a_mano(tmp_path):
    inicio = datetime(2026, 10, 1, 9, 0)
    del_despliegue = []
    for dia in range(32):
        nombre = respaldos.nombre_nuevo(tmp_path, inicio + timedelta(days=dia), "1a2b3c4d5e6f")
        un_respaldo(tmp_path, nombre, {})
        del_despliegue.append(nombre)
    # Uno de antes de esta version, sin manifiesto, y el mas viejo de todos.
    un_respaldo(tmp_path, "krishna-2026-09-30-0900-0000000")
    # Los a mano, con la forma de antes, sin manifiesto, y con la de ahora.
    un_respaldo(tmp_path, "krishna-a-mano-2026-09-01-1200")
    un_respaldo(tmp_path, "krishna-a-mano-2026-09-02-1200", {})
    (tmp_path / "krishna-respaldo-parra.sql").write_bytes(b"")

    borrados = respaldos.rotar(tmp_path)

    assert borrados == ["krishna-2026-09-30-0900-0000000", *del_despliegue[:2]]
    quedan = sorted(archivo.name for archivo in tmp_path.iterdir())
    for nombre in borrados:
        assert nombre + ".sql.gz" not in quedan
        assert nombre + ".libros" not in quedan
    for nombre in del_despliegue[2:]:
        assert nombre + ".sql.gz" in quedan and nombre + ".libros" in quedan
    assert "krishna-a-mano-2026-09-01-1200.sql.gz" in quedan
    assert "krishna-a-mano-2026-09-02-1200.libros" in quedan
    assert "krishna-respaldo-parra.sql" in quedan
    assert len([n for n, es_del_despliegue in respaldos.respaldos_en(tmp_path) if es_del_despliegue]) == 30


def test_dos_respaldos_en_el_mismo_minuto(tmp_path):
    ahora = datetime(2026, 11, 12, 10, 30)
    nombres = []
    for _ in range(11):
        nombre = respaldos.nombre_nuevo(tmp_path, ahora, "1a2b3c4d5e6f")
        un_respaldo(tmp_path, nombre, {})
        nombres.append(nombre)
    assert nombres[:3] == [
        "krishna-2026-11-12-1030-1a2b3c4",
        "krishna-2026-11-12-1030-1a2b3c4-2",
        "krishna-2026-11-12-1030-1a2b3c4-3",
    ]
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

    assert escritos("krishna-2026-11-12-1030-bbbbbbb", "krishna-2026-11-12-1030-aaaaaaa") == [
        "krishna-2026-11-12-1030-bbbbbbb", "krishna-2026-11-12-1030-aaaaaaa"
    ]
    assert escritos("krishna-2026-11-12-1030-aaaaaaa", "krishna-2026-11-12-1030-bbbbbbb") == [
        "krishna-2026-11-12-1030-aaaaaaa", "krishna-2026-11-12-1030-bbbbbbb"
    ]


def test_un_libro_eliminado_sigue_mientras_algun_respaldo_lo_nombre(tmp_path):
    copia = tmp_path / "libros"
    (copia / "sub").mkdir(parents=True)
    for nombre in ("a.xlsm", "b.xlsm", "sub/c.xlsm"):
        (copia / nombre).write_bytes(nombre.encode())
    un_respaldo(tmp_path, "krishna-2026-11-10-0900-1a2b3c4", {"a.xlsm": huella(b"a"), "sub/c.xlsm": huella(b"c")})
    un_respaldo(tmp_path, "krishna-a-mano-2026-11-11-0900", {"b.xlsm": huella(b"b")})

    assert respaldos.podar(tmp_path, copia) == 0

    # Rotado el del despliegue, sus libros salen; el del respaldo a mano se queda.
    (tmp_path / "krishna-2026-11-10-0900-1a2b3c4.libros").unlink()
    assert respaldos.podar(tmp_path, copia) == 2
    assert sorted(respaldos.copias_en(copia)) == ["b.xlsm"]
    assert not (copia / "sub").exists()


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


def test_la_cadena_es_la_misma_de_la_auditoria():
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
    assert " ".join(respaldos.CADENA.split()) == " ".join(conexion.sql.split())


def test_el_rol_es_el_que_pide_la_documentacion():
    documentacion = (RAIZ / "docs" / "DESPLIEGUE-PARRA.md").read_text(encoding="utf-8")
    linea = next(linea for linea in documentacion.splitlines() if "CREATE ROLE krishna_servicio" in linea)
    assert tuple(re.findall(r'-c "([^"]+)"', linea)) == respaldos.ROL_EN_UN_SERVIDOR_NUEVO


def test_el_simulacro_no_toca_lo_de_krishna():
    for nombre in ("krishna_base_1", "krishna-libros", "krishna-datos"):
        with pytest.raises(respaldos.Falla):
            respaldos.desechable(nombre)
    assert respaldos.desechable(respaldos.SIMULACRO_BASE) == respaldos.SIMULACRO_BASE
    assert respaldos.desechable(respaldos.SIMULACRO_LIBROS) == respaldos.SIMULACRO_LIBROS


def test_desplegar_a_mano_sigue_corriendo_el_bloque_del_cd():
    """desplegar-krishna (atajos.sh) le pasa a bash todo lo que sigue a «run: |» en cd.yml,
    sin las diez columnas de sangria. Si el CD tuviera otro paso, o el respaldo saliera de ese
    bloque, el atajo dejaria de hacer lo mismo."""
    cd = (RAIZ / ".github" / "workflows" / "cd.yml").read_text(encoding="utf-8").splitlines()
    desde = next(i for i, linea in enumerate(cd) if linea.strip() == "run: |")
    script = "\n".join(re.sub(r"^ {10}", "", linea) for linea in cd[desde + 1:])
    assert "python3 backend/herramientas/respaldos.py respaldar --commit \"$COMMIT\"" in script
    revision = subprocess.run(["bash", "-n"], input=script, capture_output=True, text=True)
    assert revision.returncode == 0, revision.stderr
