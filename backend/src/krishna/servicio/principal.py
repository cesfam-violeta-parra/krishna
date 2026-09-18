# El servicio de KRISHNA: atiende pedidos por la red y responde con datos.
#
# Aqui no hay SQL ni reglas de calculo. Cada ruta abre la conexion, le pide al almacen
# lo que necesita y arma la respuesta.

import os

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException
from openpyxl.utils import get_column_letter
from sqlalchemy import create_engine

from krishna.almacen import consultas

motor = create_engine(os.environ["KRISHNA_BD_URL"])

app = FastAPI(title="KRISHNA")


@app.get("/")
def estado():
    return {"sistema": "KRISHNA", "estado": "funcionando"}


@app.get("/mediciones")
def mediciones():
    """Las mediciones vigentes, de la mas reciente a la mas antigua."""
    with motor.connect() as conexion:
        filas = consultas.mediciones_vigentes(conexion)

    return [dict(fila) for fila in filas]


@app.get("/mediciones/{medicion_id}")
def medicion(medicion_id: int):
    """Una medicion con su indicador, su establecimiento y su periodo."""
    with motor.connect() as conexion:
        fila = consultas.ficha_de_medicion(conexion, medicion_id)

    if fila is None:
        raise HTTPException(status_code=404, detail="No existe esa medicion")

    return dict(fila)


@app.get("/mediciones/{medicion_id}/historial")
def historial(medicion_id: int):
    """Todas las versiones de una medicion, de la mas nueva a la mas antigua."""
    with motor.connect() as conexion:
        filas = consultas.versiones_de_medicion(conexion, medicion_id)

    if not filas:
        raise HTTPException(status_code=404, detail="No existe esa medicion")

    return [dict(fila) for fila in filas]


@app.get("/mediciones/{medicion_id}/linaje")
def linaje(medicion_id: int):
    """Las casillas de origen de una medicion: de donde salio cada numero."""
    with motor.connect() as conexion:
        filas = consultas.casillas_de_medicion(conexion, medicion_id)

    if not filas:
        raise HTTPException(status_code=404, detail="No existe esa medicion o no tiene linaje")

    casillas = []
    for fila in filas:
        casilla = dict(fila)
        casilla["celda"] = f"{get_column_letter(fila['columna'])}{fila['fila']}"
        casillas.append(casilla)

    return {"medicion": medicion_id, "total": len(casillas), "casillas": casillas}


@app.get("/mediciones/{medicion_id}/carga")
def carga_de_la_medicion(medicion_id: int):
    """La carga de donde salieron las casillas de una medicion, con sus observaciones."""
    with motor.connect() as conexion:
        carga = consultas.carga_de_medicion(conexion, medicion_id)
        if carga is None:
            raise HTTPException(status_code=404, detail="No existe esa medicion o no tiene linaje")
        observaciones = consultas.observaciones_de_carga(conexion, carga["id"])

    respuesta = dict(carga)
    respuesta["observaciones"] = []
    for fila in observaciones:
        observacion = dict(fila)
        observacion["celda"] = f"{get_column_letter(fila['columna'])}{fila['fila']}"
        respuesta["observaciones"].append(observacion)

    respuesta["medicion"] = medicion_id
    return respuesta
