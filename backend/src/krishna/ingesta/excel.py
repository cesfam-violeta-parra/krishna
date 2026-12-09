# Lectura de los libros REM con openpyxl: celdas combinadas, secciones, casillas
# de dato y la hoja NOMBRE.
#
# Las celdas combinadas son el primer obstaculo: openpyxl devuelve el valor solo en
# la esquina de arriba a la izquierda y None en el resto. En la hoja A04 eso afecta
# a 1.023 celdas.

import errno
import logging
import re
import zipfile
import zlib
from contextlib import contextmanager
from xml.etree.ElementTree import ParseError

import openpyxl
from openpyxl.cell.read_only import EmptyCell
from openpyxl.utils import get_column_letter
from openpyxl.utils.cell import coordinate_to_tuple
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.worksheet.cell_range import CellRange

from krishna.comun.errores import FuenteNoDisponible

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Abrir un libro rapido.
# ---------------------------------------------------------------------------
#
# Abrir un libro REM de la manera corriente tardaba tres segundos y medio, de los
# cuatro que tarda cargarlo entero: openpyxl lee las treinta hojas del libro y arma
# cada celda con su estilo, aunque se usen ocho. Leer, validar y calcular despues
# tarda un tercio de segundo.
#
# El modo de solo lectura abre el mismo libro en medio segundo, pero tiene dos
# limites, y los dos se resuelven aqui:
#
#   No entrega las celdas combinadas, y el lector las necesita: en A04 el valor de
#   un encabezado esta solo en la esquina de su rango. Se leen del propio libro, de
#   la lista <mergeCell> que el archivo guarda por hoja.
#
#   Buscar una celda suelta cuesta cuatro milesimas, porque vuelve a recorrer la hoja.
#   El lector hace miles de busquedas. Por eso cada hoja se lee entera una vez, a
#   memoria, y las busquedas se hacen ahi.
#
# La hoja leida responde las mismas preguntas que una de openpyxl —cell(), max_row,
# max_column, merged_cells, hoja["B3"]—, asi que el resto del lector no cambia y
# sigue funcionando tambien con una hoja abierta de la manera corriente, que es como
# la abren las pruebas y el generador de datos.
#
# Se comprobo celda por celda contra la lectura corriente: 158.433 celdas de las ocho
# hojas que se usan, con su valor y su bloqueo, y ninguna diferencia. La prueba que lo
# repite esta en test_excel.py.


class _Proteccion:
    __slots__ = ("locked",)

    def __init__(self, locked):
        self.locked = locked


class _Celda:
    """Lo unico que el lector le pregunta a una celda: que dice y si esta bloqueada."""

    __slots__ = ("value", "protection")

    def __init__(self, value, locked):
        self.value = value
        self.protection = _Proteccion(locked)


# Una celda que no aparece en el archivo esta vacia y bloqueada, que es lo que
# openpyxl responde de una celda que nunca se escribio.
_VACIA = _Celda(None, True)


class _Combinadas:
    __slots__ = ("ranges",)

    def __init__(self, rangos):
        self.ranges = rangos


# Como el archivo guarda cada rango combinado: <mergeCell ref="A9:C11"/>.
_RANGO_COMBINADO = re.compile(r'<mergeCell\b[^>]*\bref="([^"]+)"')


def _combinadas_del_archivo(ruta, hoja_de_solo_lectura):
    """Los rangos combinados de una hoja, leidos de su XML dentro del libro."""
    # Es un atributo interno de openpyxl, y por eso la prueba de equivalencia de
    # test_excel.py importa: si una version nueva lo cambia, esa prueba falla.
    dentro_del_zip = hoja_de_solo_lectura._worksheet_path.lstrip("/")
    with zipfile.ZipFile(ruta) as archivo:
        xml = archivo.read(dentro_del_zip).decode("utf-8", "replace")
    return [CellRange(rango) for rango in _RANGO_COMBINADO.findall(xml)]


class HojaLeida:
    """Una hoja del libro, leida entera a memoria una sola vez."""

    def __init__(self, hoja_de_solo_lectura, combinadas):
        self.title = hoja_de_solo_lectura.title
        self.merged_cells = _Combinadas(combinadas)
        self._celdas = {}
        for fila in hoja_de_solo_lectura.iter_rows():
            for celda in fila:
                if not isinstance(celda, EmptyCell):
                    self._celdas[(celda.row, celda.column)] = _Celda(
                        celda.value, celda.protection.locked
                    )

        # El tamaño se cuenta desde las celdas que existen, igual que la lectura
        # corriente, y no se le cree al tamaño que el archivo declara. Excel suele
        # declarar mas: en el formato de 2026, A01 dice llegar a la columna 114 y su
        # ultima celda esta en la 111. No cambiaria ninguna casilla —las columnas de
        # mas estan vacias y bloqueadas—, pero asi las dos lecturas son identicas.
        self.max_row = max((f for f, _ in self._celdas), default=0)
        self.max_column = max((c for _, c in self._celdas), default=0)

    def cell(self, row, column):
        return self._celdas.get((row, column), _VACIA)

    def __getitem__(self, coordenada):
        fila, columna = coordinate_to_tuple(coordenada)
        return self.cell(fila, columna)


# Lo que lanzan openpyxl y zipfile al leer un archivo que no trae un libro que se pueda
# leer. Un .zip o un .ods renombrados no traen [Content_Types].xml: KeyError. Un .docx
# renombrado no trae hoja de calculo: OSError. Una parte que no es XML da ParseError. Una
# que openpyxl no entiende da ValueError, como una celda que dice ser fecha y no lo es. Una
# parte dañada da BadZipFile o zlib.error. Una con una version del formato ZIP o un metodo
# de compresion que zipfile no conoce da NotImplementedError: pasa con el Deflate64 de
# 7-Zip. Una que dice venir cifrada da RuntimeError. Una que se acaba antes del largo que
# declara da EOFError. Y una posicion dañada, que manda a leer antes del comienzo del
# archivo, da OSError con EINVAL. InvalidFileException es por la extension y solo llega por
# la terminal: la subida solo acepta .xlsm y .xlsx.
#
# Un atributo que tiene que ser un numero y trae texto, como el tamaño de una letra en los
# estilos o un margen de la hoja, da TypeError, y ese no esta aqui: TypeError es tambien lo
# que lanza un error de programacion, y traducirlo lo esconderia. Al subir un archivo asi,
# la ruta responde 500, lo borra y no deja ninguna carga.
_NO_ES_UN_LIBRO = (
    KeyError, OSError, ParseError, ValueError, zipfile.BadZipFile, zlib.error, InvalidFileException,
    NotImplementedError, RuntimeError, EOFError,
)


@contextmanager
def fallas_del_archivo(ruta):
    """Lo que falla adentro por culpa del archivo sale como FuenteNoDisponible, con la causa
    en el registro. Una falla del sistema sale tal cual."""
    try:
        yield
    except _NO_ES_UN_LIBRO as falla:
        # Un OSError es culpa del archivo si no trae numero de error, como el de openpyxl, o
        # si es EINVAL, el de una posicion dañada. Con otro numero es una falla del sistema,
        # como no tener permiso o un disco que falla, y sigue siendo un error. El archivo que
        # falta lo dice LibroREM con su frase.
        if isinstance(falla, OSError) and falla.errno not in (None, errno.EINVAL):
            raise
        # La causa queda en el registro: si alguna vez es una falla de verdad, ahi se ve.
        log.warning("No se pudo leer %r como libro de Excel: %r", str(ruta), falla)
        raise FuenteNoDisponible("El archivo no es un libro de Excel que se pueda leer.") from falla


class LibroLeido:
    """Un libro REM abierto rapido. Cada hoja se lee la primera vez que se pide."""

    def __init__(self, ruta):
        self.ruta = ruta
        with fallas_del_archivo(ruta):
            self._libro = openpyxl.load_workbook(ruta, data_only=True, read_only=True)
        self.sheetnames = self._libro.sheetnames
        self._leidas = {}

    def __getitem__(self, nombre):
        # En modo de solo lectura, la hoja se lee del archivo recien aqui, y lo que falle al
        # leerla sale tal cual. La falla de la hoja NOMBRE la traduce LibroREM.identidad().
        if nombre not in self._leidas:
            hoja = self._libro[nombre]
            self._leidas[nombre] = HojaLeida(hoja, _combinadas_del_archivo(self.ruta, hoja))
        return self._leidas[nombre]

    def __contains__(self, nombre):
        return nombre in self.sheetnames


# Lo mas que puede pesar un libro ya descomprimido. Un .xlsm es un ZIP: un REM real
# pesa unos 12 MB por dentro, y uno armado para expandirse a varios GB pesaria poco
# comprimido y tumbaria el servidor al abrirlo. Se mira antes de abrirlo, en la lista
# del ZIP, que no descomprime nada.
TAMANO_DESCOMPRIMIDO_MAXIMO = 200 * 1024 * 1024


def revisar_que_sea_un_libro(ruta, maximo=TAMANO_DESCOMPRIMIDO_MAXIMO):
    """Que el archivo sea un libro de Excel y que descomprimido no pase del maximo.

    El tamaño declarado en el ZIP alcanza: al leer, Python no entrega mas que eso.
    """
    with fallas_del_archivo(ruta), zipfile.ZipFile(ruta) as archivo:
        total = sum(parte.file_size for parte in archivo.infolist())
    if total > maximo:
        raise FuenteNoDisponible(
            f"El libro descomprimido pesa {total // 1_000_000} MB, y un REM pesa unos 12:"
            " no se abre."
        )


def abrir_libro(ruta):
    """Abre un libro REM ya calculado: de las formulas interesa su resultado."""
    revisar_que_sea_un_libro(ruta)
    return LibroLeido(ruta)


def nombre_de_celda(fila, columna):
    """La fila 41 y la columna 7 se llaman G41 en Excel."""
    return f"{get_column_letter(columna)}{fila}"


def mapa_de_combinadas(hoja):
    """Arma la lista de equivalencias: que celda hay que mirar en vez de cual."""
    mapa = {}
    for rango in hoja.merged_cells.ranges:
        ancla = (rango.min_row, rango.min_col)
        for fila in range(rango.min_row, rango.max_row + 1):
            for col in range(rango.min_col, rango.max_col + 1):
                mapa[(fila, col)] = ancla
    return mapa




def texto(hoja, fila, columna, mapa):
    """El texto de una celda, siguiendo la equivalencia si la hay."""
    if (fila, columna) in mapa:
        fila, columna = mapa[(fila, columna)]

    valor = hoja.cell(row=fila, column=columna).value

    if valor is None:
        return ""
    return str(valor).strip()




def encabezado_de_columna(hoja, columna, filas, nombres, mapa):
    """Junta los pisos del encabezado de una columna.

    filas   = [9, 10, 11]                          en que filas esta cada piso
    nombres = ['grupo', 'rango_etario', 'sexo']    como se llama cada piso

    Si un piso es la misma celda combinada que uno de arriba, no es un piso
    nuevo y se salta. Pasa con "Pueblos Originarios", que ocupa las tres filas.
    """
    resultado = {}
    ya_leidas = set()

    for fila, nombre in zip(filas, nombres, strict=True):
        celda = mapa.get((fila, columna), (fila, columna))
        if celda in ya_leidas:
            continue
        ya_leidas.add(celda)
        resultado[nombre] = texto(hoja, fila, columna, mapa)

    return resultado




def buscar_secciones(hoja, mapa, columna=1, hasta=None):
    """Encuentra las secciones de una hoja y hasta donde llega cada una.

    Una seccion empieza donde dice "SECCION X:" y termina justo antes de la
    siguiente. La ultima llega hasta el final de la hoja.
    """
    hasta = hasta or hoja.max_row
    marcadores = []

    for fila in range(1, hasta + 1):
        t = texto(hoja, fila, columna, mapa)
        if t.upper().startswith("SECCI"):
            marcadores.append((fila, t))

    secciones = []
    for i, (fila, titulo) in enumerate(marcadores):
        siguiente = marcadores[i + 1][0] - 1 if i + 1 < len(marcadores) else hasta
        secciones.append({"fila_inicio": fila, "fila_fin": siguiente, "titulo": titulo})

    return secciones




def es_casilla_de_dato(hoja, fila, columna):
    """Dice si en esta casilla escribe una persona.

    El MINSAL protege las hojas del REM y deja desbloqueadas solo las casillas
    donde se anotan datos. Los TOTAL (formulas) y las casillas que no aplican,
    como una consulta obstetrica de un hombre, quedan bloqueadas.
    """
    celda = hoja.cell(row=fila, column=columna)
    return not celda.protection.locked


def casillas_de_seccion(
    hoja,
    mapa,
    primera_fila_dato,
    ultima_fila,
    filas_encabezado,
    niveles_encabezado,
    columna_etiquetas=1,
    dimensiones_de_fila=None,
):
    """Recorre una seccion y devuelve solo las casillas donde escribe una persona.

    Los parametros son los mismos datos que guarda la tabla seccion_rem:
    donde empiezan los datos, en que filas esta el encabezado y como se llama
    cada piso.

    columna_etiquetas es la columna del nombre de la fila, que es lo unico que
    necesitan las secciones donde una fila se llama de una sola manera.

    dimensiones_de_fila es para las que no: en A01 una fila no se identifica con
    un nombre sino con dos —el tipo de control y el profesional—, y los dos hay
    que conservarlos o la casilla pierde la mitad de su significado. Llega como
    {nombre del nivel: columna}, y de ahi sale la ruta_fila de cada casilla, que
    es para las filas lo que ruta_encabezado es para las columnas.
    """
    casillas = []

    for fila in range(primera_fila_dato, ultima_fila + 1):
        etiqueta = texto(hoja, fila, columna_etiquetas, mapa)

        ruta_fila = None
        if dimensiones_de_fila is not None:
            ruta_fila = {
                nombre: texto(hoja, fila, columna, mapa)
                for nombre, columna in dimensiones_de_fila.items()
            }

        for columna in range(1, hoja.max_column + 1):
            if not es_casilla_de_dato(hoja, fila, columna):
                continue

            casilla = {
                "fila": fila,
                "columna": columna,
                "etiqueta_fila": etiqueta,
                "encabezado": encabezado_de_columna(
                    hoja,
                    columna,
                    filas_encabezado,
                    niveles_encabezado,
                    mapa,
                ),
                "valor": hoja.cell(row=fila, column=columna).value,
            }

            if ruta_fila is not None:
                casilla["ruta_fila"] = ruta_fila

            casillas.append(casilla)

    return casillas


# Como se llaman las hojas de datos del REM: la letra de su serie y un numero, a veces
# con una letra mas —A01, A19a y A30AR en la serie A; P1 y P13 en la P—. NOMBRE, Control
# y MACROS no tienen numero y no cuentan.
_HOJA_DE_DATOS = re.compile(r"^([A-Z]+)\d+[A-Za-z]*$")


def serie_del_libro(nombres_de_hojas):
    """La serie del REM de un libro, por como se llaman sus hojas de datos, o None.

    Un libro de la serie A tiene hojas A01 a A34; uno de la P, P1 a P13. Si no tiene
    ninguna, o tiene de dos series, no es un libro REM que se pueda reconocer.
    """
    letras = {
        encontrada.group(1)
        for encontrada in (_HOJA_DE_DATOS.match(nombre) for nombre in nombres_de_hojas)
        if encontrada
    }
    return letras.pop() if len(letras) == 1 else None


def identidad_del_libro(libro):
    """Lee de la hoja NOMBRE de quien es el libro y de que mes."""
    hoja = libro["NOMBRE"]
    mapa = mapa_de_combinadas(hoja)

    # El codigo viene un digito por celda, de C3 a H3. Hay que juntarlos.
    codigo = ""
    for columna in range(3, 9):
        codigo += texto(hoja, 3, columna, mapa)

    return {
        "codigo_deis": codigo,
        "establecimiento": hoja["B3"].value,
        "mes": hoja["B6"].value,
        "anio": hoja["B7"].value,
    }
