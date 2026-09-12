# Llena una copia del formato de la serie A con numeros inventados, para tener
# con que probar el lector. Un REM de verdad del CESFAM nunca entra al repo.

import random
from pathlib import Path

import openpyxl

from krishna.ingesta.excel import es_casilla_de_dato

BACKEND = Path(__file__).parents[1]
FORMATO = BACKEND.parent / "formatos-rem" / "2026" / "SA_26_V1.2(19.02.26).xlsm"
SALIDA = BACKEND / "datos" / "SA_2026_03_sintetico.xlsm"

libro = openpyxl.load_workbook(FORMATO, keep_vba=True)
hoja = libro["A04"]

# Semilla fija: el libro sale identico todas las veces que corras esto.
random.seed(2026)

llenadas = 0
for fila in hoja.iter_rows():
    for celda in fila:
        if es_casilla_de_dato(hoja, celda.row, celda.column):
            celda.value = random.randint(0, 30)
            llenadas += 1

SALIDA.parent.mkdir(exist_ok=True)
libro.save(SALIDA)
print(f"{llenadas} casillas llenadas en {SALIDA}")