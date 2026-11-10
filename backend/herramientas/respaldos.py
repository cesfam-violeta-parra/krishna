# Los respaldos de KRISHNA en parra: la base y los libros REM originales juntos, y un
# simulacro que prueba que un respaldo se puede volver a usar.
#
#   python3 backend/herramientas/respaldos.py respaldar --commit SHA     lo corre el despliegue
#   python3 backend/herramientas/respaldos.py respaldar --a-mano         atajo respaldar-krishna
#   python3 backend/herramientas/respaldos.py probar [RESPALDO]          atajo probar-respaldo
#   python3 backend/herramientas/respaldos.py devolver-libros RESPALDO   para volver a uno
#
# Cada respaldo deja un par en ~/respaldos:
#
#   krishna-2026-11-12-1030-1a2b3c4.sql.gz   la base, con pg_dump
#   krishna-2026-11-12-1030-1a2b3c4.libros   que libros habia en el volumen, con su huella
#
# y una sola copia de cada libro en ~/respaldos/libros. Un libro no se modifica nunca (RN4) y
# su nombre lleva la hora hasta el microsegundo, asi que cada respaldo copia solo los que
# faltan: el mismo nombre es el mismo archivo. Igual se compara cada copia con el volumen, y
# cada libro que nombra la base con la huella que ella guardo. La copia no pierde nunca un libro
# como llego mientras la base lo nombre: si el volumen tiene otro o ya no lo tiene, se queda con
# el suyo, y el respaldo avisa y falla para que el despliegue no siga.
#
# El manifiesto (.libros) tiene el formato de sha256sum, asi que tambien se revisa a mano:
#   cd ~/respaldos/libros && sha256sum -c ../krishna-2026-11-12-1030-1a2b3c4.libros
#
# Quedan los treinta respaldos de despliegue mas nuevos; los a mano no se borran solos. De
# ~/respaldos/libros sale lo que ya no nombra ningun manifiesto: un libro eliminado sigue
# respaldado mientras quede un respaldo de la base que lo tenga.
#
# Primero la base y despues los libros. Al subir un libro el archivo se escribe antes que su
# fila, y al eliminarlo la fila se borra antes que el archivo: todo libro que nombra la base
# respaldada ya estaba en el volumen cuando se copiaron los libros.
#
# Todo queda en parra, en la misma cuenta y el mismo disco. Sirve si una migracion sale mal o
# se borra algo por error, no si se pierde el servidor (docs/DESPLIEGUE-PARRA.md, seccion 7).
#
# Desde la terminal no se elige otra base, otro volumen ni otra carpeta: son siempre los de
# parra, y un respaldo se nombra solo por su nombre. Lo que llega por la linea de comandos
# termina en podman y en archivos que se borran, y un valor torcido -de una persona o de un
# asistente- no tiene que poder cambiar a que se aplica. Para ensayarlo con otros, se llaman las
# funciones desde Python: respaldar("otra_base", "otro-volumen", Path("otra/carpeta")).
#
# Usa solo la biblioteca estandar, y nada mas nuevo que Python 3.9, el de parra.

import argparse
import contextlib
import fcntl
import functools
import gzip
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import zlib
from datetime import datetime
from pathlib import Path, PurePosixPath

QUEDAN = 30
BASE = "krishna_base_1"
VOLUMEN = "krishna-libros"
CARPETA = Path.home() / "respaldos"
# Donde ve los libros el servicio (KRISHNA_LIBROS en compose.yaml). Cada libro subido por la
# pantalla queda en la base con una ruta que empieza asi.
LIBROS_EN_EL_SERVICIO = "/libros/"
# Lo unico que crea y borra el simulacro: ver desechable().
SIMULACRO_BASE = "krishna_simulacro_base"
SIMULACRO_LIBROS = "krishna-simulacro-libros"
REGISTRO_DEL_SIMULACRO = "pruebas-de-restauracion.log"

DEL_DESPLIEGUE = re.compile(r"krishna-(\d{4}-\d{2}-\d{2}-\d{4})-[0-9a-f]{7}(?:-(\d+))?")
A_MANO = re.compile(r"krishna-a-mano-(\d{4}-\d{2}-\d{2}-\d{4})(?:-(\d+))?")
HUELLA = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"[0-9a-f]{7,40}")
# Lo que se esta escribiendo todavia. Si un respaldo se corta, el siguiente lo borra: con el
# candado tomado, ya no es de nadie.
A_MEDIAS = ".parcial"
COPIANDO = ".copiando-"
TROZO = 1 << 20
# pg_dump lo escribe al final de un respaldo entero. Uno cortado justo entre dos ordenes se
# restauraria sin un solo error y con datos de menos: esto es lo que lo delata.
FIN_DEL_VOLCADO = b"-- PostgreSQL database dump complete"

# Lo que la seccion 7 de DESPLIEGUE-PARRA.md pide antes de restaurar en un servidor nuevo: el
# respaldo no trae el rol, que es de toda la instalacion, ni lo que se le quito a la base
# entera. El simulacro restaura como en un servidor nuevo, asi que prueba tambien estos pasos.
# Una prueba revisa que sean los mismos de la documentacion.
ROL_EN_UN_SERVIDOR_NUEVO = (
    "CREATE ROLE krishna_servicio LOGIN NOINHERIT",
    "ALTER ROLE krishna_servicio SET statement_timeout = '10min'",
    "REVOKE TEMPORARY ON DATABASE krishna FROM PUBLIC",
)

# Si la bitacora sigue entera: la consulta de revisar_la_cadena, en
# backend/src/krishna/almacen/auditoria.py. Aqui no se puede importar, porque en parra este
# script corre fuera de los contenedores, sin las librerias del servicio. Una prueba revisa
# que las dos digan lo mismo.
CADENA = (
    "SELECT count(*) AS registros, min(posicion) FILTER (WHERE alterado) AS primero_alterado"
    "  FROM ("
    "    SELECT posicion,"
    "           huella <> nucleo.huella_de_auditoria("
    "               huella_anterior, posicion, ocurrido_en, usuario, accion, objeto, detalle)"
    "           OR huella_anterior IS DISTINCT FROM lag(huella) OVER (ORDER BY posicion)"
    "           OR posicion <> coalesce(lag(posicion) OVER (ORDER BY posicion), 0) + 1"
    "           AS alterado"
    "      FROM nucleo.registro_auditoria"
    "  ) cadena"
)

CARGAS = (
    "SELECT coalesce(json_agg(json_build_object("
    "  'id', id, 'huella', huella_sha256, 'ruta', archivo_ruta) ORDER BY id), '[]')"
    " FROM cruda.carga"
)


class Falla(Exception):
    """Algo que impide terminar, con lo que hay que decirle a quien lo corrio."""


# --- Comandos y consultas ---------------------------------------------------------------

def ultimas_lineas(texto, cuantas=6):
    lineas = [linea for linea in texto.strip().splitlines() if linea.strip()]
    return " / ".join(lineas[-cuantas:]) or "sin mensaje"


def correr(comando, entrada=None):
    """La salida de un comando. Si falla, se detiene todo con lo que dijo el comando."""
    resultado = subprocess.run(
        comando, input=entrada, capture_output=True, encoding="utf-8", errors="replace"
    )
    if resultado.returncode != 0:
        raise Falla(f"Fallo «{' '.join(comando[:4])} ...»: {ultimas_lineas(resultado.stderr)}")
    return resultado.stdout


def consulta(contenedor, sql):
    """Lo que responde la base del contenedor, sin encabezados ni bordes."""
    return correr([
        "podman", "exec", contenedor, "psql", "-X", "-q", "-A", "-t", "-v", "ON_ERROR_STOP=1",
        "-U", "krishna", "-d", "krishna", "-c", sql,
    ]).strip()


def existe_la_tabla(contenedor, tabla):
    return consulta(contenedor, f"SELECT to_regclass('{tabla}') IS NOT NULL") == "t"


def cargas_de(contenedor):
    """Cada carga de la base, con la huella y la ruta de su libro. Ninguna si la base no tiene
    todavia sus tablas, como en un servidor nuevo antes de la primera migracion."""
    if not existe_la_tabla(contenedor, "cruda.carga"):
        return []
    return json.loads(consulta(contenedor, CARGAS))


def existe_el_volumen(volumen):
    return subprocess.run(["podman", "volume", "exists", volumen], capture_output=True).returncode == 0


def imagen_de(base):
    """La imagen del contenedor de la base: el simulacro usa la misma, que ya esta en parra."""
    return correr(["podman", "inspect", "--format", "{{.Image}}", base]).strip()


# --- El manifiesto --------------------------------------------------------------------

def linea_del_manifiesto(huella, nombre):
    """Una linea del manifiesto, como la escribe sha256sum. Un nombre con una barra invertida o
    un salto de linea va escapado, y entonces la linea empieza con una barra invertida."""
    if "\\" in nombre or "\n" in nombre:
        return "\\" + huella + "  " + nombre.replace("\\", "\\\\").replace("\n", "\\n") + "\n"
    return huella + "  " + nombre + "\n"


def _sin_escapes(nombre):
    letras, i = [], 0
    while i < len(nombre):
        if nombre[i] != "\\":
            letras.append(nombre[i])
            i += 1
            continue
        siguiente = nombre[i + 1:i + 2]
        if siguiente == "\\":
            letras.append("\\")
        elif siguiente == "n":
            letras.append("\n")
        else:
            raise ValueError(nombre)
        i += 2
    return "".join(letras)


def leer_manifiesto(ruta):
    """{nombre: huella} de un manifiesto. Una linea que no se entiende detiene todo: de esto
    depende que libros se borran de la copia y cuales vuelven al volumen. Un nombre que saldria
    de la copia, como uno con «..», tambien: con el, devolver-libros sacaria un archivo de otra
    parte."""
    libros = {}
    texto = ruta.read_text(encoding="utf-8", errors="surrogateescape")
    # split y no splitlines: un nombre puede traer caracteres que splitlines toma por saltos.
    for numero, renglon in enumerate(texto.split("\n"), 1):
        if not renglon:
            continue
        escapado = renglon.startswith("\\")
        if escapado:
            renglon = renglon[1:]
        huella, separador, nombre = renglon[:64], renglon[64:66], renglon[66:]
        if not HUELLA.fullmatch(huella) or separador not in ("  ", " *") or not nombre:
            raise Falla(f"No se entiende la linea {numero} de {ruta}: no se borro ningun libro.")
        if escapado:
            try:
                nombre = _sin_escapes(nombre)
            except ValueError:
                raise Falla(f"No se entiende la linea {numero} de {ruta}: no se borro ningun libro.") from None
        if nombre_del_libro(nombre) != nombre:
            raise Falla(f"La linea {numero} de {ruta} nombra un archivo fuera de la copia de los libros: "
                        "no se usa ese manifiesto.")
        libros[nombre] = huella
    return libros


def escribir_manifiesto(ruta, libros):
    """Entero o nada: se escribe aparte y se renombra al final."""
    a_medias = ruta.with_name(ruta.name + A_MEDIAS)
    with open(a_medias, "x", encoding="utf-8", errors="surrogateescape", newline="\n") as archivo:
        for nombre in sorted(libros):
            archivo.write(linea_del_manifiesto(libros[nombre], nombre))
        archivo.flush()
        os.fsync(archivo.fileno())
    os.replace(a_medias, ruta)


# --- La copia de los libros -----------------------------------------------------------

def huella_de(ruta):
    """La huella SHA-256 de un archivo: la misma que guarda la base de cada libro."""
    with open(ruta, "rb") as archivo:
        return _huella_del_flujo(archivo)


def _huella_del_flujo(flujo):
    suma = hashlib.sha256()
    for trozo in iter(lambda: flujo.read(TROZO), b""):
        suma.update(trozo)
    return suma.hexdigest()


def nombre_del_libro(nombre):
    """El nombre de un libro dentro del volumen, o None si copiarlo con ese nombre lo dejaria
    fuera de la carpeta de la copia."""
    ruta = PurePosixPath(nombre)
    partes = [parte for parte in ruta.parts if parte != "."]
    if ruta.is_absolute() or not partes or ".." in partes or partes[-1].startswith(COPIANDO):
        return None
    return "/".join(partes)


def _copiar(flujo, destino):
    """Copia un libro sin que quede nunca a medias con su nombre: se escribe aparte y se
    renombra cuando esta entero. Devuelve su huella."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    suma = hashlib.sha256()
    descriptor, a_medias = tempfile.mkstemp(prefix=COPIANDO, dir=destino.parent)
    try:
        with os.fdopen(descriptor, "wb") as archivo:
            for trozo in iter(lambda: flujo.read(TROZO), b""):
                suma.update(trozo)
                archivo.write(trozo)
            archivo.flush()
            os.fsync(archivo.fileno())
        os.replace(a_medias, destino)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(a_medias)
        raise
    return suma.hexdigest()


def copiar_libros(exportar, libros, solo=None):
    """Copia a `libros` los libros del volumen que faltan.

    `exportar` abre el tar del volumen: el de podman volume export o, en las pruebas, uno
    armado a mano. Devuelve la huella de cada libro que tenia el volumen, los que se copiaron y
    los que ya tenian una copia distinta. Esa copia no se toca: cual de los dos es el libro
    como llego lo decide quien llama, y si es el del volumen se copia en otra pasada, con
    `solo`, que copia esos nombres aunque ya esten.
    """
    huellas, copiados, distintos = {}, [], []
    with exportar() as flujo, tarfile.open(fileobj=flujo, mode="r|") as tar:
        for miembro in tar:
            if miembro.isdir():
                continue
            nombre = nombre_del_libro(miembro.name)
            if nombre is None or not miembro.isfile():
                print(f"Se salto {miembro.name!r} del volumen: no es un libro.", file=sys.stderr)
                continue
            if solo is not None and nombre not in solo:
                continue
            destino = libros / nombre
            contenido = tar.extractfile(miembro)
            if solo is None and destino.is_file():
                huella = _huella_del_flujo(contenido)
                if destino.stat().st_size != miembro.size or huella != huella_de(destino):
                    distintos.append(nombre)
            else:
                huella = _copiar(contenido, destino)
                copiados.append(nombre)
            huellas[nombre] = huella
    return huellas, copiados, distintos


def libros_de_la_base(cargas):
    """{nombre dentro del volumen: huella} de los libros que la base nombra en el volumen."""
    return {
        carga["ruta"][len(LIBROS_EN_EL_SERVICIO):]: carga["huella"]
        for carga in cargas
        if carga["ruta"].startswith(LIBROS_EN_EL_SERVICIO)
    }


def que_hacer_con_las_distintas(distintos, en_el_volumen, de_la_base, huella_de_la_copia):
    """Cuando una copia no coincide con el volumen, cual de los dos es el libro como llego.

    Si la copia tiene la huella que guardo la base y el volumen no, el que cambio es el volumen:
    la copia se conserva, porque es el original (RN4), y la revision con la base lo avisa. En
    cualquier otro caso se copia de nuevo desde el volumen. Devuelve (reponer, conservar).
    """
    reponer, conservar = [], []
    for nombre in distintos:
        original = de_la_base.get(nombre)
        if original is not None and en_el_volumen[nombre] != original and huella_de_la_copia(nombre) == original:
            conservar.append(nombre)
        else:
            reponer.append(nombre)
    return reponer, conservar


def respaldar_los_libros(exportar, libros, cargas):
    """Copia los libros nuevos del volumen y decide que guarda este respaldo de cada uno.

    La copia no pierde nunca un libro como llego mientras la base lo nombre: si el volumen
    tiene otra version que la que guardo la base, se conserva la copia, y si el volumen ya no lo
    tiene, la copia lo sigue guardando. En los dos casos la revision con la base lo avisa.

    Devuelve lo que habia en el volumen y lo que guarda este respaldo, que es lo que va al
    manifiesto (los dos {nombre: huella}), y los nombres que se copiaron, se repusieron, se
    conservaron y se rescataron.
    """
    en_el_volumen, copiados, distintos = copiar_libros(exportar, libros)
    de_la_base = libros_de_la_base(cargas)
    reponer, conservados = que_hacer_con_las_distintas(
        distintos, en_el_volumen, de_la_base, lambda nombre: huella_de(libros / nombre)
    )
    en_la_copia = dict(en_el_volumen)
    for nombre in conservados:
        en_la_copia[nombre] = de_la_base[nombre]
    repuestos = []
    if reponer:
        otra_vez, repuestos, _ = copiar_libros(exportar, libros, solo=set(reponer))
        en_la_copia.update(otra_vez)
    rescatados = []
    for nombre, huella in sorted(de_la_base.items()):
        copia = libros / nombre
        if nombre not in en_el_volumen and copia.is_file() and huella_de(copia) == huella:
            en_la_copia[nombre] = huella
            rescatados.append(nombre)
    return en_el_volumen, en_la_copia, copiados, repuestos, conservados, rescatados


@contextlib.contextmanager
def exportar_volumen(volumen):
    """El tar del volumen, como lo entrega podman volume export, que no necesita que el
    servicio este arriba."""
    with tempfile.TemporaryFile() as errores:
        exportacion = subprocess.Popen(
            ["podman", "volume", "export", volumen], stdout=subprocess.PIPE, stderr=errores
        )
        try:
            yield exportacion.stdout
            # tarfile se detiene en la marca de fin y deja el relleno: sin leerlo, podman se
            # quedaria escribiendo en una tuberia cerrada.
            while exportacion.stdout.read(TROZO):
                pass
        except BaseException:
            exportacion.kill()
            exportacion.wait()
            raise
        finally:
            exportacion.stdout.close()
        if exportacion.wait() != 0:
            errores.seek(0)
            mensaje = errores.read().decode("utf-8", "replace")
            raise Falla(f"No se pudo exportar el volumen {volumen}: {ultimas_lineas(mensaje)}")


def revisar_con_la_base(cargas, huellas):
    """Compara cada libro que nombra la base con los que hay en `huellas`.

    Devuelve las cargas cuyo libro falta, las que tienen otra huella y cuantas guardan una ruta
    fuera del volumen: las cargadas por terminal guardan la del computador de quien las cargo.
    """
    faltan, distintas, fuera = [], [], 0
    for carga in cargas:
        if not carga["ruta"].startswith(LIBROS_EN_EL_SERVICIO):
            fuera += 1
            continue
        nombre = carga["ruta"][len(LIBROS_EN_EL_SERVICIO):]
        if nombre not in huellas:
            faltan.append(carga)
        elif huellas[nombre] != carga["huella"]:
            distintas.append(carga)
    return faltan, distintas, fuera


def sin_carga(cargas, huellas):
    """Cuantos archivos del volumen no son el libro de ninguna carga de la base."""
    return len(set(huellas) - set(libros_de_la_base(cargas)))


def cuantos(numero, singular, plural):
    return f"{numero} {singular if numero == 1 else plural}"


# --- La base ---------------------------------------------------------------------------

def respaldar_la_base(base, destino):
    """pg_dump de la base, comprimido. Si falla, lo que alcanzo a escribirse queda como
    .parcial hasta el siguiente respaldo, y no se confunde con uno entero."""
    a_medias = destino.with_name(destino.name + A_MEDIAS)
    with tempfile.TemporaryFile() as errores:
        volcado = subprocess.Popen(
            ["podman", "exec", base, "pg_dump", "-U", "krishna", "krishna"],
            stdout=subprocess.PIPE, stderr=errores,
        )
        cola = b""
        try:
            with open(a_medias, "xb") as crudo:
                # Sin el nombre del archivo adentro: seria el del .parcial.
                with gzip.GzipFile(filename="", mode="wb", compresslevel=6, fileobj=crudo) as comprimido:
                    for trozo in iter(lambda: volcado.stdout.read(TROZO), b""):
                        comprimido.write(trozo)
                        cola = (cola + trozo)[-4096:]
                crudo.flush()
                os.fsync(crudo.fileno())
        except BaseException:
            volcado.kill()
            volcado.wait()
            raise
        finally:
            volcado.stdout.close()
        if volcado.wait() != 0:
            errores.seek(0)
            mensaje = errores.read().decode("utf-8", "replace")
            raise Falla(f"No se pudo respaldar la base: {ultimas_lineas(mensaje)}")
    if FIN_DEL_VOLCADO not in cola:
        raise Falla("pg_dump termino sin escribir el respaldo entero de la base.")
    os.replace(a_medias, destino)


# --- La carpeta de respaldos -------------------------------------------------------------

@contextlib.contextmanager
def candado(carpeta):
    """De a uno: dos respaldos, o un respaldo y un simulacro, se pisarian los archivos."""
    with open(carpeta / ".candado", "w") as archivo:
        try:
            fcntl.flock(archivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Hay otro respaldo o simulacro corriendo: se espera a que termine.", flush=True)
            fcntl.flock(archivo, fcntl.LOCK_EX)
        yield


def limpiar_lo_que_quedo_a_medias(carpeta, libros):
    for archivo in carpeta.glob("*" + A_MEDIAS):
        archivo.unlink()
    for raiz, _carpetas, archivos in os.walk(libros):
        for archivo in archivos:
            if archivo.startswith(COPIANDO):
                os.unlink(os.path.join(raiz, archivo))


def nombre_nuevo(carpeta, ahora, commit=None):
    """krishna-AAAA-MM-DD-HHMM-<commit>, o krishna-a-mano-AAAA-MM-DD-HHMM. Si ya hay uno con ese
    nombre, de dos respaldos en el mismo minuto, se le agrega -2, -3..."""
    fecha = ahora.strftime("%Y-%m-%d-%H%M")
    inicio = f"krishna-{fecha}-{commit[:7]}" if commit else f"krishna-a-mano-{fecha}"
    nombre, numero = inicio, 1
    while (carpeta / (nombre + ".sql.gz")).exists() or (carpeta / (nombre + ".libros")).exists():
        numero += 1
        nombre = f"{inicio}-{numero}"
    return nombre


def _sin_extension(nombre_de_archivo):
    for extension in (".sql.gz", ".libros"):
        if nombre_de_archivo.endswith(extension):
            return nombre_de_archivo[:-len(extension)]
    return None


def respaldos_en(carpeta):
    """Los respaldos de la carpeta, del mas viejo al mas nuevo, como (nombre, es_del_despliegue).

    Un respaldo cuenta aunque le falte una mitad: los de antes de la v0.1.53 no tienen manifiesto.
    El nombre dice el minuto; entre dos del mismo minuto decide cual se escribio despues.
    """
    del_despliegue, minuto, numero, escrito = {}, {}, {}, {}
    for archivo in carpeta.iterdir():
        nombre = _sin_extension(archivo.name)
        if nombre is None or not archivo.is_file():
            continue
        for patron, es_del_despliegue in ((DEL_DESPLIEGUE, True), (A_MANO, False)):
            coincide = patron.fullmatch(nombre)
            if coincide:
                del_despliegue[nombre] = es_del_despliegue
                minuto[nombre] = coincide.group(1)
                numero[nombre] = int(coincide.group(2) or 1)
                escrito[nombre] = max(escrito.get(nombre, 0.0), archivo.stat().st_mtime)

    def orden(nombre):
        return (minuto[nombre], escrito[nombre], numero[nombre], nombre)

    return [(nombre, del_despliegue[nombre]) for nombre in sorted(del_despliegue, key=orden)]


def sobrantes(respaldos, quedan=QUEDAN):
    """Los respaldos de despliegue que pasan de los `quedan` mas nuevos. Los a mano, nunca."""
    del_despliegue = [nombre for nombre, es_del_despliegue in respaldos if es_del_despliegue]
    return del_despliegue[:max(len(del_despliegue) - quedan, 0)]


def rotar(carpeta, quedan=QUEDAN):
    """Borra los respaldos de despliegue que sobran: la base y el manifiesto juntos."""
    borrados = sobrantes(respaldos_en(carpeta), quedan)
    for nombre in borrados:
        for extension in (".sql.gz", ".libros"):
            with contextlib.suppress(FileNotFoundError):
                (carpeta / (nombre + extension)).unlink()
    return borrados


def nombrados(carpeta):
    """Los libros que nombra algun manifiesto de la carpeta, de despliegue o a mano."""
    todos = set()
    for manifiesto in carpeta.glob("*.libros"):
        if manifiesto.is_file():
            todos.update(leer_manifiesto(manifiesto))
    return todos


def copias_en(libros):
    """Los libros que hay en la copia, con su nombre dentro del volumen."""
    copias = set()
    for raiz, _carpetas, archivos in os.walk(libros):
        for archivo in archivos:
            if not archivo.startswith(COPIANDO):
                copias.add(Path(raiz, archivo).relative_to(libros).as_posix())
    return copias


def podar(carpeta, libros):
    """Borra de la copia los libros que ya no nombra ningun manifiesto y las carpetas que quedan
    vacias. Devuelve cuantos libros borro."""
    sueltos = copias_en(libros) - nombrados(carpeta)
    for nombre in sueltos:
        (libros / nombre).unlink()
    for raiz, _carpetas, _archivos in os.walk(libros, topdown=False):
        if Path(raiz) != libros and not any(Path(raiz).iterdir()):
            Path(raiz).rmdir()
    return len(sueltos)


def peso(carpeta):
    total = 0
    for raiz, _carpetas, archivos in os.walk(carpeta):
        for archivo in archivos:
            with contextlib.suppress(FileNotFoundError):
                total += os.lstat(os.path.join(raiz, archivo)).st_size
    return total


def mb(cuanto):
    return f"{cuanto / 1_000_000:.1f} MB".replace(".", ",")


def elegir(carpeta, pedido=None):
    """El respaldo que se pidio, o el mas nuevo que tenga sus libros, o el mas nuevo.

    Lo pedido se reconoce solo si tiene la forma del nombre de un respaldo, con o sin su
    extension: cualquier otra cosa se rechaza, en vez de buscarla en otra parte."""
    if pedido:
        nombre = Path(pedido).name
        nombre = _sin_extension(nombre) or nombre
        if not (DEL_DESPLIEGUE.fullmatch(nombre) or A_MANO.fullmatch(nombre)):
            raise Falla(f"{pedido!r} no es el nombre de un respaldo, como krishna-2026-11-12-1030-1a2b3c4.")
        return nombre
    nombres = [nombre for nombre, _ in respaldos_en(carpeta)]
    con_la_base = [nombre for nombre in nombres if (carpeta / (nombre + ".sql.gz")).is_file()]
    con_libros = [nombre for nombre in con_la_base if (carpeta / (nombre + ".libros")).is_file()]
    if con_libros or con_la_base:
        return (con_libros or con_la_base)[-1]
    raise Falla(f"No hay respaldos en {carpeta}.")


# --- respaldar ---------------------------------------------------------------------------

def respaldar(base, volumen, carpeta, commit=None, ahora=None):
    os.umask(0o077)
    libros = carpeta / "libros"
    libros.mkdir(parents=True, exist_ok=True)
    with candado(carpeta):
        limpiar_lo_que_quedo_a_medias(carpeta, libros)
        nombre = nombre_nuevo(carpeta, ahora or datetime.now(), commit)
        if not existe_el_volumen(volumen):
            raise Falla(f"No existe el volumen {volumen}: no hay de donde copiar los libros.")

        cargas = cargas_de(base)
        volcado = carpeta / (nombre + ".sql.gz")
        respaldar_la_base(base, volcado)

        exportar = functools.partial(exportar_volumen, volumen)
        en_el_volumen, en_la_copia, copiados, repuestos, conservados, rescatados = respaldar_los_libros(
            exportar, libros, cargas
        )
        manifiesto = carpeta / (nombre + ".libros")
        escribir_manifiesto(manifiesto, en_la_copia)

        faltan, distintas, fuera = revisar_con_la_base(cargas, en_el_volumen)
        if faltan:
            # Una carga eliminada mientras se respaldaba ya no tiene libro, y esta bien.
            vigentes = {carga["id"] for carga in cargas_de(base)}
            faltan = [carga for carga in faltan if carga["id"] in vigentes]
        borrados = rotar(carpeta)
        sueltos = podar(carpeta, libros)

        print(f"Respaldo de la base: {volcado} ({mb(volcado.stat().st_size)}).")
        print(f"Respaldo de los libros: {manifiesto}, con {cuantos(len(en_la_copia), 'libro', 'libros')}; "
              f"{cuantos(len(copiados), 'nuevo copiado', 'nuevos copiados')} ahora.")
        for libro in repuestos:
            print(f"La copia de {libro} no coincidia con el volumen: se copio de nuevo.")
        if fuera:
            print(f"Cargas con su libro fuera del volumen, como las cargadas por terminal: {fuera}. "
                  "Este respaldo no tiene esos libros.")
        sueltos_del_volumen = sin_carga(cargas, en_el_volumen)
        if sueltos_del_volumen:
            print(f"Archivos del volumen que no son el libro de ninguna carga: {sueltos_del_volumen}. "
                  "Se respaldan igual.")
        if borrados:
            print(f"Respaldos viejos borrados: {len(borrados)}. Quedan los {QUEDAN} de despliegue mas "
                  "nuevos y los a mano.")
        if sueltos:
            print(f"Libros que salieron de la copia porque ya no los nombra ningun respaldo: {sueltos}.")
        print(f"{carpeta} ocupa {mb(peso(carpeta))}.")

        devolver = f"se devuelve en parra con «devolver-libros {nombre}»."
        for carga in faltan:
            nombre_del_libro_en_el_volumen = carga["ruta"][len(LIBROS_EN_EL_SERVICIO):]
            tiene_copia = nombre_del_libro_en_el_volumen in rescatados
            print(f"Falta en el volumen {volumen} el libro de la carga {carga['id']}, {carga['ruta']}. "
                  + (f"Este respaldo tiene su copia: {devolver}" if tiene_copia else "Este respaldo no tiene copia."),
                  file=sys.stderr)
        for carga in distintas:
            nombre_del_libro_en_el_volumen = carga["ruta"][len(LIBROS_EN_EL_SERVICIO):]
            print(f"El libro de la carga {carga['id']}, {carga['ruta']}, cambio en el volumen: no tiene la "
                  "huella que guardo la base. "
                  + (f"Este respaldo conserva el original: {devolver}"
                     if nombre_del_libro_en_el_volumen in conservados else "Este respaldo no tiene el original."),
                  file=sys.stderr)
        if faltan or distintas:
            raise Falla("La base nombra libros que el volumen no tiene tal como llegaron (RN4); "
                        "arriba dice cuales. El respaldo quedo hecho igual.")


# --- El simulacro ------------------------------------------------------------------------

def desechable(nombre):
    """El simulacro solo crea y borra lo que se llama simulacro: nunca la base ni el volumen de
    KRISHNA, aunque alguien cambie un nombre por error."""
    if "simulacro" not in nombre:
        raise Falla(f"El simulacro no toca {nombre}: solo lo que se llama simulacro.")
    return nombre


def quitar_lo_desechable():
    subprocess.run(
        ["podman", "rm", "--force", "--ignore", "--time", "0", desechable(SIMULACRO_BASE)],
        capture_output=True,
    )
    subprocess.run(["podman", "volume", "rm", "--force", desechable(SIMULACRO_LIBROS)], capture_output=True)


def carpeta_de_datos(imagen):
    """Donde guarda sus datos PostgreSQL en esa imagen: ahi va la memoria del simulacro."""
    entorno = json.loads(correr(["podman", "image", "inspect", "--format", "{{json .Config.Env}}", imagen]))
    for variable in entorno or []:
        if variable.startswith("PGDATA="):
            return variable[len("PGDATA="):]
    return "/var/lib/postgresql/data"


def levantar_la_base(imagen):
    """Un PostgreSQL desechable, sin red y con los datos en memoria: no gasta cuota, y lo que
    se restaura no queda escrito en ningun disco. Sin red no hace falta una clave."""
    correr([
        "podman", "run", "--detach", "--name", desechable(SIMULACRO_BASE), "--network", "none",
        "--tmpfs", carpeta_de_datos(imagen),
        "--env", "POSTGRES_USER=krishna", "--env", "POSTGRES_DB=krishna",
        "--env", "POSTGRES_HOST_AUTH_METHOD=trust", imagen,
    ])
    # Por TCP y no por el socket: al iniciarse, la imagen levanta un servidor que escucha solo
    # en el socket y despues lo reinicia. Por TCP responde solo el definitivo.
    for _ in range(60):
        listo = subprocess.run(
            ["podman", "exec", SIMULACRO_BASE, "pg_isready", "-q", "-h", "127.0.0.1",
             "-U", "krishna", "-d", "krishna"],
            capture_output=True,
        )
        if listo.returncode == 0:
            return
        time.sleep(1)
    raise Falla("La base del simulacro no respondio en 60 segundos.")


def crear_el_rol():
    comando = ["podman", "exec", SIMULACRO_BASE, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1",
               "-U", "krishna", "-d", "krishna"]
    for orden in ROL_EN_UN_SERVIDOR_NUEVO:
        comando += ["-c", orden]
    correr(comando)


def restaurar_la_base(volcado):
    """Como dice la seccion 7: con ON_ERROR_STOP y en una sola transaccion, para que el primer
    error la detenga sin dejar nada a medias."""
    cola = b""
    with tempfile.TemporaryFile() as errores:
        psql = subprocess.Popen(
            ["podman", "exec", "-i", SIMULACRO_BASE, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1",
             "--single-transaction", "-U", "krishna", "-d", "krishna"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errores,
        )
        try:
            with gzip.open(volcado, "rb") as comprimido:
                for trozo in iter(lambda: comprimido.read(TROZO), b""):
                    cola = (cola + trozo)[-4096:]
                    psql.stdin.write(trozo)
        except BrokenPipeError:
            pass  # psql se detuvo en el primer error: lo dice lo que escribio
        except (OSError, EOFError, zlib.error) as error:
            psql.kill()
            psql.wait()
            raise Falla(f"El respaldo de la base no se puede leer entero: {error}") from error
        finally:
            with contextlib.suppress(BrokenPipeError):
                psql.stdin.close()
        if psql.wait() != 0:
            errores.seek(0)
            mensaje = errores.read().decode("utf-8", "replace")
            raise Falla(f"La base no se pudo restaurar: {ultimas_lineas(mensaje)}")
    if FIN_DEL_VOLCADO not in cola:
        raise Falla("El respaldo de la base esta incompleto: no termina como termina pg_dump.")


def contar(contenedor, tabla):
    if not existe_la_tabla(contenedor, tabla):
        return None
    return int(consulta(contenedor, f"SELECT count(*) FROM {tabla}"))


def armar_el_tar(libros, nombres, destino):
    """Un tar con esos libros de la copia, como los deja el servicio: archivos comunes, de root
    dentro del contenedor, que en parra es la cuenta.

    Cada entrada se arma aqui con su nombre, y no copiando lo que dice el disco: solo entran
    nombres que quedan dentro de la copia, y solo archivos comunes. Un enlace simbolico puesto en
    la copia no se sigue, asi que al volumen no llega nada de otra parte."""
    raiz = libros.resolve()
    with tarfile.open(fileobj=destino, mode="w|", format=tarfile.PAX_FORMAT) as tar:
        for nombre in sorted(nombres):
            ruta = libros / nombre
            if nombre_del_libro(nombre) != nombre or raiz not in ruta.resolve().parents:
                raise Falla(f"{nombre!r} queda fuera de la copia de los libros: no se devuelve.")
            try:
                descriptor = os.open(ruta, os.O_RDONLY | os.O_NOFOLLOW)
            except OSError as error:
                raise Falla(f"No se puede leer {ruta} como un archivo comun: {error}") from error
            with os.fdopen(descriptor, "rb") as archivo:
                datos = os.fstat(archivo.fileno())
                if not stat.S_ISREG(datos.st_mode):
                    raise Falla(f"{ruta} no es un archivo comun: no se devuelve.")
                info = tarfile.TarInfo(nombre)
                info.size = datos.st_size
                info.mtime = int(datos.st_mtime)
                info.mode = 0o644
                info.uid = info.gid = 0
                info.uname = info.gname = "root"
                tar.addfile(info, archivo)


def importar_libros(libros, nombres, volumen):
    """Pasa esos libros de la copia al volumen con podman volume import, que agrega lo que trae
    a lo que ya esta y no borra nada."""
    with tempfile.TemporaryFile() as errores:
        importacion = subprocess.Popen(
            ["podman", "volume", "import", volumen, "-"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errores,
        )
        try:
            armar_el_tar(libros, nombres, importacion.stdin)
        except BrokenPipeError:
            pass  # podman se detuvo: lo dice lo que escribio
        except BaseException:
            importacion.kill()
            importacion.wait()
            raise
        finally:
            with contextlib.suppress(BrokenPipeError):
                importacion.stdin.close()
        if importacion.wait() != 0:
            errores.seek(0)
            mensaje = errores.read().decode("utf-8", "replace")
            raise Falla(f"No se pudieron pasar los libros al volumen {volumen}: {ultimas_lineas(mensaje)}")


def verificar_en_el_volumen(imagen, volumen, libros_del_respaldo):
    """Compara cada libro del volumen con su huella, con sha256sum y desde un contenedor que lo
    monta solo para leer, como lo ve el servicio."""
    manifiesto = "".join(
        linea_del_manifiesto(huella, nombre) for nombre, huella in sorted(libros_del_respaldo.items())
    )
    revision = subprocess.run(
        ["podman", "run", "--rm", "--interactive", "--network", "none",
         "--volume", f"{volumen}:/libros:ro", "--workdir", "/libros",
         imagen, "sha256sum", "--check", "--quiet", "-"],
        input=manifiesto.encode("utf-8", "surrogateescape"), capture_output=True,
    )
    if revision.returncode != 0:
        dijo = (revision.stdout + revision.stderr).decode("utf-8", "replace")
        raise Falla(f"Hay libros que no volvieron identicos: {ultimas_lineas(dijo)}")


def faltan_copias(libros, libros_del_respaldo):
    faltan = sorted(nombre for nombre in libros_del_respaldo if not (libros / nombre).is_file())
    if faltan:
        raise Falla(f"Faltan {len(faltan)} libros del manifiesto en {libros}; el primero, {faltan[0]}.")


def _simulacro(imagen, volcado, manifiesto, libros):
    """Restaura y revisa. Devuelve el resumen que queda en el registro."""
    quitar_lo_desechable()
    levantar_la_base(imagen)
    crear_el_rol()
    restaurar_la_base(volcado)
    if not existe_la_tabla(SIMULACRO_BASE, "cruda.carga"):
        raise Falla("El respaldo se restauro, pero no trae las tablas de KRISHNA: es de una base vacia.")
    revision = None
    if existe_la_tabla(SIMULACRO_BASE, "alembic_version"):
        revision = consulta(SIMULACRO_BASE, "SELECT version_num FROM alembic_version")
    print("  La base se restauro entera y sin errores en un PostgreSQL limpio"
          + (f", en la migracion {revision}." if revision else "."))

    cargas = cargas_de(SIMULACRO_BASE)
    casillas = contar(SIMULACRO_BASE, "curada.celda_origen")
    mediciones = contar(SIMULACRO_BASE, "indicadores.medicion")
    print(f"  Tiene {cuantos(len(cargas), 'carga', 'cargas')}, {cuantos(casillas or 0, 'casilla', 'casillas')} "
          f"y {cuantos(mediciones or 0, 'medicion', 'mediciones')}.")
    resumen = f"{cuantos(len(cargas), 'carga', 'cargas')}, {cuantos(mediciones or 0, 'medicion', 'mediciones')}"

    if existe_la_tabla(SIMULACRO_BASE, "nucleo.registro_auditoria"):
        registros, primero_alterado = consulta(SIMULACRO_BASE, CADENA).split("|")
        if primero_alterado:
            raise Falla(f"La bitacora restaurada no esta entera: desde el registro {primero_alterado} "
                        "no coincide con su huella.")
        print(f"  La bitacora esta entera: {registros} registros, cada uno con su huella.")
        resumen += f", bitacora entera de {registros} registros"

    if not manifiesto.is_file():
        print("  Este respaldo es de antes de que se respaldaran los libros: se probo solo la base.")
        return resumen + ", solo la base"

    libros_del_respaldo = leer_manifiesto(manifiesto)
    faltan_copias(libros, libros_del_respaldo)
    correr(["podman", "volume", "create", desechable(SIMULACRO_LIBROS)])
    importar_libros(libros, libros_del_respaldo, SIMULACRO_LIBROS)
    if libros_del_respaldo:
        verificar_en_el_volumen(imagen, SIMULACRO_LIBROS, libros_del_respaldo)
    faltan, distintas, fuera = revisar_con_la_base(cargas, libros_del_respaldo)
    for carga in faltan:
        print(f"  Falta el libro de la carga {carga['id']}: {carga['ruta']}.", file=sys.stderr)
    for carga in distintas:
        print(f"  El libro de la carga {carga['id']}, {carga['ruta']}, no tiene su huella.", file=sys.stderr)
    if faltan or distintas:
        raise Falla("La base restaurada nombra libros que el respaldo no tiene tal como llegaron.")
    print(f"  Volvieron identicos {cuantos(len(libros_del_respaldo), 'libro', 'libros')} con podman volume "
          "import, y cada libro que nombra la base tiene la huella que ella guardo.")
    if fuera:
        print(f"  Cargas con su libro fuera del volumen, como las cargadas por terminal: {fuera}. "
              "El respaldo no tiene esos libros.")
    return resumen + f", {cuantos(len(libros_del_respaldo), 'libro identico', 'libros identicos')}"


def _anotar(carpeta, nombre, resultado, detalle, ahora=None):
    """Una linea por simulacro: la evidencia de que los respaldos se prueban."""
    momento = (ahora or datetime.now()).strftime("%Y-%m-%d %H:%M")
    with open(carpeta / REGISTRO_DEL_SIMULACRO, "a", encoding="utf-8", errors="backslashreplace") as registro:
        registro.write(f"{momento}  {nombre}  {resultado}  {' '.join(detalle.split())}\n")


def probar(base, carpeta, pedido=None):
    os.umask(0o077)
    if not carpeta.is_dir():
        raise Falla(f"No hay respaldos en {carpeta}.")
    with candado(carpeta):
        nombre = elegir(carpeta, pedido)
        volcado = carpeta / (nombre + ".sql.gz")
        if not volcado.is_file():
            raise Falla(f"No existe {volcado}.")
        imagen = imagen_de(base)
        print(f"Simulacro de {nombre}, en {SIMULACRO_BASE} y {SIMULACRO_LIBROS}, que se borran al terminar.")
        try:
            resumen = _simulacro(imagen, volcado, carpeta / (nombre + ".libros"), carpeta / "libros")
        except Exception as error:
            _anotar(carpeta, nombre, "fallo", str(error))
            raise
        finally:
            quitar_lo_desechable()
        _anotar(carpeta, nombre, "bien", resumen)
        print(f"Bien. Queda anotado en {carpeta / REGISTRO_DEL_SIMULACRO}.")


def devolver_libros(base, volumen, carpeta, pedido):
    """Vuelve a poner en el volumen los libros de un respaldo. Agrega y no borra: un libro que
    ya esta es el mismo libro. Despues compara cada uno con su huella."""
    os.umask(0o077)
    if not carpeta.is_dir():
        raise Falla(f"No hay respaldos en {carpeta}.")
    with candado(carpeta):
        nombre = elegir(carpeta, pedido)
        manifiesto = carpeta / (nombre + ".libros")
        if not manifiesto.is_file():
            raise Falla(f"{nombre} no tiene manifiesto: es de antes de que se respaldaran los libros.")
        libros_del_respaldo = leer_manifiesto(manifiesto)
        faltan_copias(carpeta / "libros", libros_del_respaldo)
        if not existe_el_volumen(volumen):
            correr(["podman", "volume", "create", volumen])
        importar_libros(carpeta / "libros", libros_del_respaldo, volumen)
        if libros_del_respaldo:
            verificar_en_el_volumen(imagen_de(base), volumen, libros_del_respaldo)
        print(f"Volvieron a {volumen} los {len(libros_del_respaldo)} libros de {nombre}, "
              "identicos a su huella.")


def main(argumentos=None):
    analizador = argparse.ArgumentParser(
        prog="respaldos.py", description="Los respaldos de KRISHNA: la base y los libros REM originales."
    )
    acciones = analizador.add_subparsers(dest="accion", required=True)
    respaldo = acciones.add_parser("respaldar", help="respalda la base y los libros")
    cual = respaldo.add_mutually_exclusive_group(required=True)
    cual.add_argument("--commit", help="el commit que se despliega; lo pasa el CD")
    cual.add_argument("--a-mano", action="store_true", help="fuera de un despliegue; no se borra solo")
    simulacro = acciones.add_parser("probar", help="restaura un respaldo en una base y un volumen desechables")
    simulacro.add_argument("respaldo", nargs="?", help="uno de la carpeta; sin nada, el mas nuevo")
    devolver = acciones.add_parser("devolver-libros", help="vuelve a poner en el volumen los libros de un respaldo")
    devolver.add_argument("respaldo", help="uno de la carpeta")
    opciones = analizador.parse_args(argumentos)

    # La base, el volumen y la carpeta son siempre los de parra: ver el comienzo del archivo.
    try:
        if opciones.accion == "respaldar":
            if opciones.commit is not None and not COMMIT.fullmatch(opciones.commit):
                raise Falla(f"{opciones.commit!r} no es un commit.")
            respaldar(BASE, VOLUMEN, CARPETA, opciones.commit)
        elif opciones.accion == "probar":
            probar(BASE, CARPETA, opciones.respaldo)
        else:
            devolver_libros(BASE, VOLUMEN, CARPETA, opciones.respaldo)
    except Falla as falla:
        print(falla, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # Los nombres de los libros traen tildes: que nunca se caiga por no poder escribir uno. Y
    # linea por linea, para que en el registro del despliegue los avisos queden en su lugar.
    for salida in (sys.stdout, sys.stderr):
        salida.reconfigure(errors="backslashreplace", line_buffering=True)
    sys.exit(main())
