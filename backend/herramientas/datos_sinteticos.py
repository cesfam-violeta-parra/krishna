# Genera un libro REM con datos inventados, para probar el lector sin datos reales:
# numeros al azar en las casillas de las hojas que usan los indicadores y una identidad
# ficticia en la hoja NOMBRE. Un REM de verdad del CESFAM nunca entra al repo.
#
# Arma libros de la serie A, de cualquier mes, y de la serie P, que se informa a junio y
# a diciembre.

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
    ("A", 2024): BACKEND.parent / "formatos-rem" / "2024" / "SA_24_V1.1.xlsm",
    ("A", 2025): BACKEND.parent / "formatos-rem" / "2025" / "SA_25_V1.5.xlsm",
    ("A", 2026): BACKEND.parent / "formatos-rem" / "2026" / "SA_26_V1.2(19.02.26).xlsm",
    ("P", 2026): BACKEND.parent / "formatos-rem" / "2026" / "SP_26_V1.2.xlsm",
}
# La serie P se informa a junio y a diciembre: un libro P de otro mes se rechaza al subirlo.
MESES_DE_LA_SERIE_P = ("JUNIO", "DICIEMBRE")

USO = (
    "Uso: python herramientas/datos_sinteticos.py MES [AÑO] [SERIE]"
    "   (por ejemplo: ABRIL 2025, o JUNIO 2026 P; sin año, 2026; sin serie, la A)"
)
argumentos = sys.argv[1:]
if not 1 <= len(argumentos) <= 3 or argumentos[0].upper() not in MESES:
    sys.exit(USO)
if len(argumentos) >= 2 and not argumentos[1].isdigit():
    sys.exit(USO)

MES = argumentos[0].upper()
NUMERO_MES = MESES.index(MES) + 1
ANIO = int(argumentos[1]) if len(argumentos) >= 2 else 2026
SERIE = argumentos[2].upper() if len(argumentos) == 3 else "A"

if (SERIE, ANIO) not in FORMATOS:
    con_formato = ", ".join(f"{serie} {anio}" for serie, anio in FORMATOS)
    sys.exit(f"{USO}. Las series con formato son: {con_formato}.")
if SERIE == "P" and MES not in MESES_DE_LA_SERIE_P:
    sys.exit("La serie P se informa en junio y diciembre.")

FORMATO = FORMATOS[(SERIE, ANIO)]
SALIDA = BACKEND / "datos" / f"S{SERIE}_{ANIO}_{NUMERO_MES:02d}_sintetico.xlsm"

libro = openpyxl.load_workbook(FORMATO, keep_vba=True)

# Las hojas de donde IAAPS-3 saca su numerador, y despues las que se fueron sumando.
# Cada una nueva va al final, para que los numeros de las anteriores sigan siendo los
# mismos.
HOJAS = ["A04", "A07", "A08", "A23", "A32", "A05", "A26", "A33", "A02", "A09", "A01"]


def llenar_serie_a():
    llenadas = 0
    for nombre_hoja in HOJAS:
        hoja = libro[nombre_hoja]
        for fila in hoja.iter_rows():
            for celda in fila:
                if es_casilla_de_dato(hoja, celda.row, celda.column):
                    celda.value = random.randint(0, 30)
                    llenadas += 1

    # En la seccion A de A05, las gestantes ingresadas antes de las 14 semanas (fila 13)
    # son parte de las ingresadas (fila 11), y el extrasistema (Q13) no puede superarlas:
    # con numeros sueltos el ingreso precoz de IAAPS-12 salia sobre 100 %. Columnas D a N,
    # los rangos de edad.
    a05 = libro["A05"]
    for columna in range(4, 15):
        a05.cell(13, columna).value = random.randint(0, a05.cell(11, columna).value)
    precoces = sum(a05.cell(13, columna).value for columna in range(4, 15))
    a05["Q13"] = random.randint(0, min(3, precoces))
    return llenadas


# En la seccion A de P2, cada niño en control tiene un solo estado nutricional —riesgo,
# desnutrido, sobrepeso, obeso, normal, desnutricion secundaria— o queda sin evaluar,
# como los recien nacidos. El total en control (fila 12) es la suma de todo eso: con
# numeros sueltos, los niños con estado normal podian ser mas que los niños en control.
ESTADOS_NUTRICIONALES = (32, 33, 34, 35, 36, 38)
SIN_EVALUACION = 40
TOTAL_EN_CONTROL = 12


def llenar_serie_p():
    p2 = libro["P2"]
    llenadas = 0
    for columna in range(1, p2.max_column + 1):
        if not es_casilla_de_dato(p2, TOTAL_EN_CONTROL, columna):
            continue
        total = 0
        for fila in ESTADOS_NUTRICIONALES:
            if es_casilla_de_dato(p2, fila, columna):
                # Casi todos con estado normal, que es lo que se ve en un CESFAM.
                valor = random.randint(20, 40) if fila == 36 else random.randint(0, 6)
                p2.cell(fila, columna).value = valor
                total += valor
                llenadas += 1
        sin_evaluar = random.randint(0, 3)
        p2.cell(SIN_EVALUACION, columna).value = sin_evaluar
        p2.cell(TOTAL_EN_CONTROL, columna).value = total + sin_evaluar
        llenadas += 2
    return llenadas


# Semilla fija: los numeros salen iguales en cada ejecucion. El archivo no, porque
# guarda la hora en que se grabo. La de la serie A es la de siempre, para que sus libros
# no cambien.
random.seed(ANIO * 100 + NUMERO_MES if SERIE == "A" else f"{SERIE}{ANIO}{NUMERO_MES}")

llenadas = llenar_serie_a() if SERIE == "A" else llenar_serie_p()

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
