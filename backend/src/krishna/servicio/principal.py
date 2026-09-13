# El servicio de KRISHNA: atiende pedidos por la red y responde con datos.

import os

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException
from sqlalchemy import create_engine, text

motor = create_engine(os.environ["KRISHNA_BD_URL"])

app = FastAPI(title="KRISHNA")


@app.get("/")
def estado():
    return {"sistema": "KRISHNA", "estado": "funcionando"}


@app.get("/mediciones/{medicion_id}")
def medicion(medicion_id: int):
    """Una medicion con su indicador, su establecimiento y su periodo."""
    with motor.connect() as conexion:
        fila = conexion.execute(
            text(
                "SELECT m.id, d.codigo, d.enunciado, m.version_definicion,"
                "       e.nombre AS establecimiento, p.anio, p.mes, m.corte,"
                "       m.numerador, m.denominador, m.valor,"
                "       m.no_calculable, m.causa_no_calculable, m.calculado_en"
                "  FROM indicadores.medicion m"
                "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
                "  JOIN nucleo.establecimiento e ON e.id = m.establecimiento_id"
                "  JOIN nucleo.periodo p ON p.id = m.periodo_id"
                " WHERE m.id = :id"
            ),
            {"id": medicion_id},
        ).mappings().one_or_none()

    if fila is None:
        raise HTTPException(status_code=404, detail="No existe esa medicion")

    return dict(fila)
