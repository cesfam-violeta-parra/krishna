# Utilidades para leer un libro de Excel sin pelear con las celdas combinadas.
#
# El problema: cuando una celda es parte de un rango combinado, openpyxl devuelve
# el valor solo en la esquina de arriba a la izquierda y None en el resto. En la
# hoja A04 del REM eso afecta a 1.023 celdas, asi que hay que resolverlo antes de
# leer cualquier cosa.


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