# Calcula la medicion de un indicador para una carga, siguiendo su receta
# guardada en la base, y anota las casillas de las que salio.

import json
import os

from dotenv import load_dotenv

load_dotenv()

from sqlalchemy import create_engine, text

DEFINICION_ID = 1
CARGA_ID = 1

# Marzo cae en el primer corte IAAPS, que acumula de enero a mayo.
CORTE = 1

# La poblacion inscrita validada no viene en ningun REM y el sistema no tiene
# una fuente para ella. Por RN5 la medicion queda como no calculable.
CAUSA = (
    "Falta la poblacion inscrita validada 2025. "
    "El numerador solo incluye A04; faltan A07, A08, A23 y A32."
)

motor = create_engine(os.environ["KRISHNA_BD_URL"])

with motor.begin() as conexion:
    # 1. La receta y la carga.
    receta = conexion.execute(
        text("SELECT codigo, version FROM indicadores.definicion_indicador WHERE id = :id"),
        {"id": DEFINICION_ID},
    ).one()

    carga = conexion.execute(
        text("SELECT establecimiento_id, periodo_id FROM cruda.carga WHERE id = :id"),
        {"id": CARGA_ID},
    ).one()

    # 2. El numerador: por cada parte de la receta, la suma de las casillas
    #    de esa seccion cuyo encabezado contiene el selector.
    partes = conexion.execute(
        text(
            "SELECT seccion_id, selector FROM indicadores.componente_definicion"
            " WHERE definicion_id = :id AND rol = 'numerador'"
        ),
        {"id": DEFINICION_ID},
    ).all()

    numerador = 0
    for parte in partes:
        suma = conexion.execute(
            text(
                "SELECT sum(valor) FROM curada.celda_origen"
                " WHERE carga_id = :carga AND seccion_id = :seccion"
                "   AND ruta_encabezado @> CAST(:selector AS jsonb)"
            ),
            {"carga": CARGA_ID, "seccion": parte.seccion_id, "selector": json.dumps(parte.selector)},
        ).scalar()
        numerador += suma

    # 3. Sin denominador no hay valor: se guarda como no calculable.
    medicion_id = conexion.execute(
        text(
            "INSERT INTO indicadores.medicion"
            "  (definicion_id, version_definicion, establecimiento_id, periodo_id, corte,"
            "   numerador, no_calculable, causa_no_calculable)"
            " VALUES (:definicion, :version, :establecimiento, :periodo, :corte,"
            "         :numerador, true, :causa)"
            " RETURNING id"
        ),
        {
            "definicion": DEFINICION_ID,
            "version": receta.version,
            "establecimiento": carga.establecimiento_id,
            "periodo": carga.periodo_id,
            "corte": CORTE,
            "numerador": numerador,
            "causa": CAUSA,
        },
    ).scalar()

    # 4. El linaje: las casillas exactas que formaron el numerador. Va en la
    #    misma transaccion, asi que si falla, la medicion tampoco se guarda.
    casillas_anotadas = 0
    for parte in partes:
        resultado = conexion.execute(
            text(
                "INSERT INTO indicadores.linaje_medicion (medicion_id, celda_origen_id, rol)"
                " SELECT :medicion, id, 'numerador' FROM curada.celda_origen"
                " WHERE carga_id = :carga AND seccion_id = :seccion"
                "   AND ruta_encabezado @> CAST(:selector AS jsonb)"
            ),
            {
                "medicion": medicion_id,
                "carga": CARGA_ID,
                "seccion": parte.seccion_id,
                "selector": json.dumps(parte.selector),
            },
        )
        casillas_anotadas += resultado.rowcount

print(f"{receta.codigo}: numerador {numerador}, no calculable. "
      f"Medicion {medicion_id}, con {casillas_anotadas} casillas de linaje.")