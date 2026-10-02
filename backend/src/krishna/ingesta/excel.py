# Lectura de los libros REM con openpyxl: celdas combinadas, secciones, casillas
# de dato y la hoja NOMBRE.
#
# Las celdas combinadas son el primer obstaculo: openpyxl devuelve el valor solo en
# la esquina de arriba a la izquierda y None en el resto. En la hoja A04 eso afecta
# a 1.023 celdas.

import openpyxl
from openpyxl.utils import get_column_letter


def abrir_libro(ruta):
    """Abre un libro REM ya calculado: de las formulas interesa su resultado."""
    return openpyxl.load_workbook(ruta, data_only=True)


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

    for fila, nombre in zip(filas, nombres):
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