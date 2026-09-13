# Lee las casillas de una seccion del libro sintetico y las guarda en
# curada.celda_origen, colgando de una carga que ya existe.

import json
import os

from dotenv import load_dotenv

load_dotenv()

import openpyxl
from sqlalchemy import create_engine, text

from krishna.ingesta.excel import buscar_secciones, casillas_de_seccion, mapa_de_combinadas

LIBRO = "datos/SA_2026_03_sintetico.xlsm"
CARGA_ID = 1
SECCION_ID = 1

motor = create_engine(os.environ["KRISHNA_BD_URL"])

# 1. La ficha viene de la base: si el MINSAL cambia el formato, se corrige la
#    tabla y no este codigo.
with motor.connect() as conexion:
    seccion = conexion.execute(
        text(
            "SELECT hoja, fila_marcador, filas_encabezado, niveles_encabezado,"
            "       columna_etiquetas, primera_fila_dato"
            "  FROM curada.seccion_rem WHERE id = :id"
        ),
        {"id": SECCION_ID},
    ).one()

# 2. La ficha no guarda donde termina la seccion: termina justo antes de la
#    siguiente, y eso lo calcula buscar_secciones.
hoja = openpyxl.load_workbook(LIBRO, data_only=True)[seccion.hoja]
mapa = mapa_de_combinadas(hoja)

for s in buscar_secciones(hoja, mapa):
    if s["fila_inicio"] == seccion.fila_marcador:
        ultima_fila = s["fila_fin"]

# 3. Sacamos las casillas con los datos de la ficha.
casillas = casillas_de_seccion(
    hoja, mapa,
    seccion.primera_fila_dato, ultima_fila,
    seccion.filas_encabezado, seccion.niveles_encabezado,
    seccion.columna_etiquetas,
)

# 4. Todo va en una sola transaccion: si una casilla falla, no queda ninguna
#    guardada. Se usa CAST y no ::jsonb porque SQLAlchemy lee los dos puntos
#    como el comienzo de un parametro.
with motor.begin() as conexion:
    for c in casillas:
        conexion.execute(
            text(
                "INSERT INTO curada.celda_origen"
                "  (carga_id, seccion_id, fila, columna, etiqueta_fila, ruta_encabezado, valor)"
                " VALUES (:carga, :seccion, :fila, :columna, :etiqueta,"
                "         CAST(:encabezado AS jsonb), :valor)"
            ),
            {
                "carga": CARGA_ID,
                "seccion": SECCION_ID,
                "fila": c["fila"],
                "columna": c["columna"],
                "etiqueta": c["etiqueta_fila"],
                "encabezado": json.dumps(c["encabezado"]),
                "valor": c["valor"],
            },
        )

print(f"{len(casillas)} casillas de la hoja {seccion.hoja} guardadas en la carga {CARGA_ID}")