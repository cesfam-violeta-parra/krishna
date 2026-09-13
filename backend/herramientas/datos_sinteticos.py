# Genera un libro de la serie A con datos inventados, para probar el lector sin datos
# reales: numeros al azar en las casillas de la hoja A04 y una identidad ficticia en
# la hoja NOMBRE. Un REM de verdad del CESFAM nunca entra al repo.

import random
from pathlib import Path

import openpyxl

from krishna.ingesta.excel import es_casilla_de_dato

BACKEND = Path(__file__).parents[1]
FORMATO = BACKEND.parent / "formatos-rem" / "2026" / "SA_26_V1.2(19.02.26).xlsm"
SALIDA = BACKEND / "datos" / "SA_2026_03_sintetico.xlsm"

libro = openpyxl.load_workbook(FORMATO, keep_vba=True)
hoja = libro["A04"]

# Semilla fija: los numeros salen iguales en cada ejecucion. El archivo no, porque
# guarda la hora en que se grabo.
random.seed(2026)

llenadas = 0
for fila in hoja.iter_rows():
    for celda in fila:
        if es_casilla_de_dato(hoja, celda.row, celda.column):
            celda.value = random.randint(0, 30)
            llenadas += 1

# La hoja NOMBRE dice de quien es el libro y de que mes.
nombre = libro["NOMBRE"]
nombre["B3"] = "CESFAM VIOLETA PARRA"
nombre["B6"] = "MARZO"

# Codigo DEIS ficticio, un digito por celda de C3 a H3. Obviamente falso para que
# nadie lo confunda con uno real.
codigo = "123456"
columna = 3
for digito in codigo:
    nombre.cell(row=3, column=columna).value = digito
    columna += 1



SALIDA.parent.mkdir(exist_ok=True)
libro.save(SALIDA)
print(f"{llenadas} casillas llenadas en {SALIDA}")