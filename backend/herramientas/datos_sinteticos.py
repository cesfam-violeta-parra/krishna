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
from openpyxl.cell.cell import MergedCell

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
# Las que agregaron los indicadores que juntan la serie A con la P. Se llenan despues de
# todo lo anterior, ingreso precoz incluido, por la misma razon.
HOJAS_DE_DOS_SERIES = ["A03", "A06", "A19a"]

# Lo que en un CESFAM pasa pocas veces al mes, y con numeros de hasta 30 por casilla
# daria coberturas de mil por ciento: las evaluaciones del desarrollo psicomotor, los
# ingresos y egresos de salud mental, los controles de salud mental. Hoja, filas, el
# maximo por casilla y que tan seguido una casilla no queda en cero. Con un CESFAM de
# unos siete mil inscritos, dan cifras cerca de sus metas. Se escriben despues de todo
# lo demas, para no mover el azar de las hojas anteriores.
POCO_FRECUENTES = [
    ("A03", range(20, 42), 2, 0.6),       # evaluaciones del desarrollo psicomotor
    ("A05", (193,), 1, 0.15),             # ingresos al programa de salud mental
    ("A05", (245,), 1, 0.12),             # egresos del programa de salud mental
    ("A06", range(12, 27), 1, 0.3),       # controles de salud mental
    ("A06", (30, 31), 1, 0.1),            # casos revisados en consultorias
    ("A32", range(123, 152), 1, 0.03),    # acciones y controles remotos de salud mental
    ("A04", (24,), 1, 0.5),               # consultas medicas de salud mental
    ("A19a", range(108, 118), 2, 0.3),    # consejerias familiares
    ("A26", (30, 31, 38), 2, 0.3),        # visitas por salud mental y demencia
    ("A02", range(22, 26), 2, 0.8),       # examenes de medicina preventiva
]


def llenar_hojas(nombres):
    llenadas = 0
    for nombre_hoja in nombres:
        hoja = libro[nombre_hoja]
        for fila in hoja.iter_rows():
            for celda in fila:
                # Una celda que es parte de otra combinada no se escribe: Excel guarda su
                # valor en la primera. A19a tiene alguna desbloqueada asi.
                if es_casilla_de_dato(hoja, celda.row, celda.column) and not isinstance(celda, MergedCell):
                    celda.value = random.randint(0, 30)
                    llenadas += 1
    return llenadas


def llenar_serie_a():
    llenadas = llenar_hojas(HOJAS)

    # En la seccion A de A05, las gestantes ingresadas antes de las 14 semanas (fila 13)
    # son parte de las ingresadas (fila 11), y el extrasistema (Q13) no puede superarlas:
    # con numeros sueltos el ingreso precoz de IAAPS-12 salia sobre 100 %. Columnas D a N,
    # los rangos de edad.
    a05 = libro["A05"]
    for columna in range(4, 15):
        a05.cell(13, columna).value = random.randint(0, a05.cell(11, columna).value)
    precoces = sum(a05.cell(13, columna).value for columna in range(4, 15))
    a05["Q13"] = random.randint(0, min(3, precoces))

    llenadas += llenar_hojas(HOJAS_DE_DOS_SERIES)
    for nombre_hoja, filas, maximo, seguido in POCO_FRECUENTES:
        hoja = libro[nombre_hoja]
        for fila in filas:
            for columna in range(1, hoja.max_column + 1):
                celda = hoja.cell(fila, columna)
                if es_casilla_de_dato(hoja, fila, columna) and not isinstance(celda, MergedCell):
                    celda.value = random.randint(1, maximo) if random.random() < seguido else 0
    return llenadas


# En la seccion A de P2, cada niño en control tiene un solo estado nutricional —riesgo,
# desnutrido, sobrepeso, obeso, normal, desnutricion secundaria— o queda sin evaluar,
# como los recien nacidos. El total en control (fila 12) es la suma de todo eso: con
# numeros sueltos, los niños con estado normal podian ser mas que los niños en control.
ESTADOS_NUTRICIONALES = (32, 33, 34, 35, 36, 38)
SIN_EVALUACION = 40
TOTAL_EN_CONTROL = 12


# Las personas en control de las otras hojas de la serie P, con cifras de un CESFAM de
# unos siete mil inscritos: hoja, filas y el rango de cada casilla. Los metodos de
# regulacion de la fertilidad van de la fila 11 a la 24; debajo del total hay filas que no
# son metodos. En P4, la hipertension es la fila 16 y la diabetes la 17.
EN_CONTROL = [
    ("P1", range(11, 25), (5, 13)),    # metodos de regulacion de la fertilidad
    ("P1", range(44, 53), (0, 4)),     # gestantes en control
    ("P4", (16,), (25, 50)),           # hipertension arterial
    ("P4", (17,), (10, 25)),           # diabetes mellitus tipo 2
    ("P6", (13,), (5, 14)),            # programa de salud mental
]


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

    for nombre_hoja, filas, (minimo, maximo) in EN_CONTROL:
        hoja = libro[nombre_hoja]
        for fila in filas:
            for columna in range(1, hoja.max_column + 1):
                if es_casilla_de_dato(hoja, fila, columna):
                    hoja.cell(fila, columna).value = random.randint(minimo, maximo)
                    llenadas += 1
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
