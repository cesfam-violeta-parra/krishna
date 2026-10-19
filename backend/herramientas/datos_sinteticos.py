# Genera un libro de la serie A con datos inventados, para probar el lector sin datos
# reales: numeros al azar en las casillas de las hojas que usan los indicadores y una
# identidad ficticia en la hoja NOMBRE. Un REM de verdad del CESFAM nunca entra al repo.

import random
import sys
from pathlib import Path

import openpyxl

from krishna.servicio.cargas import MESES
from krishna.ingesta.excel import es_casilla_de_dato

# El formato en blanco de cada año. Cada libro se arma sobre el de su año: el año que
# dice la hoja NOMBRE viene ya escrito en el formato, y es lo que el sistema lee.
BACKEND = Path(__file__).parents[1]
FORMATOS = {
    2024: BACKEND.parent / "formatos-rem" / "2024" / "SA_24_V1.1.xlsm",
    2025: BACKEND.parent / "formatos-rem" / "2025" / "SA_25_V1.5.xlsm",
    2026: BACKEND.parent / "formatos-rem" / "2026" / "SA_26_V1.2(19.02.26).xlsm",
}

USO = "Uso: python herramientas/datos_sinteticos.py MES [AÑO]   (por ejemplo: ABRIL 2025; sin año, 2026)"
if len(sys.argv) not in (2, 3) or sys.argv[1].upper() not in MESES:
    sys.exit(USO)
if len(sys.argv) == 3 and (not sys.argv[2].isdigit() or int(sys.argv[2]) not in FORMATOS):
    sys.exit(f"{USO}. Los años con formato son: {', '.join(map(str, FORMATOS))}.")

MES = sys.argv[1].upper()
NUMERO_MES = MESES.index(MES) + 1
ANIO = int(sys.argv[2]) if len(sys.argv) == 3 else 2026

FORMATO = FORMATOS[ANIO]
SALIDA = BACKEND / "datos" / f"SA_{ANIO}_{NUMERO_MES:02d}_sintetico.xlsm"

libro = openpyxl.load_workbook(FORMATO, keep_vba=True)

# Las hojas de donde IAAPS-3 saca su numerador, y despues las que se fueron sumando.
# Cada una nueva va al final, para que los numeros de las anteriores sigan siendo los
# mismos.
HOJAS = ["A04", "A07", "A08", "A23", "A32", "A05", "A26", "A33", "A02", "A09", "A01"]

# Semilla fija: los numeros salen iguales en cada ejecucion. El archivo no, porque
# guarda la hora en que se grabo.
random.seed(ANIO * 100 + NUMERO_MES)

llenadas = 0
for nombre_hoja in HOJAS:
    hoja = libro[nombre_hoja]
    for fila in hoja.iter_rows():
        for celda in fila:
            if es_casilla_de_dato(hoja, celda.row, celda.column):
                celda.value = random.randint(0, 30)
                llenadas += 1

# En la seccion A de A05, las gestantes ingresadas antes de las 14 semanas (fila 13) son
# parte de las ingresadas (fila 11), y el extrasistema (Q13) no puede superarlas: con
# numeros sueltos el ingreso precoz de IAAPS-12 salia sobre 100 %. Columnas D a N, los
# rangos de edad.
a05 = libro["A05"]
for columna in range(4, 15):
    a05.cell(13, columna).value = random.randint(0, a05.cell(11, columna).value)
precoces = sum(a05.cell(13, columna).value for columna in range(4, 15))
a05["Q13"] = random.randint(0, min(3, precoces))

# La hoja NOMBRE dice de quien es el libro y de que mes.
nombre = libro["NOMBRE"]
nombre["B3"] = "CESFAM VIOLETA PARRA"
nombre["B6"] = MES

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
