# El servicio de KRISHNA: atiende pedidos por la red y responde con datos.

import os

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException
from openpyxl.utils import get_column_letter
from sqlalchemy import create_engine, text

motor = create_engine(os.environ["KRISHNA_BD_URL"])

app = FastAPI(title="KRISHNA")


@app.get("/")
def estado():
    return {"sistema": "KRISHNA", "estado": "funcionando"}


@app.get("/mediciones")
def mediciones():
    """Las mediciones vigentes, de la mas reciente a la mas antigua."""
    with motor.connect() as conexion:
        filas = conexion.execute(
            text(
                "SELECT m.id, d.codigo, d.familia, d.enunciado, e.nombre AS establecimiento,"
                "       p.anio, p.mes, m.corte, m.valor, m.no_calculable"
                "  FROM indicadores.medicion m"
                "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
                "  JOIN nucleo.establecimiento e ON e.id = m.establecimiento_id"
                "  JOIN nucleo.periodo p ON p.id = m.periodo_id"
                " WHERE NOT EXISTS (SELECT 1 FROM indicadores.medicion r WHERE r.reemplaza_a = m.id)"
                " ORDER BY p.anio DESC, p.mes DESC, m.id DESC"
            )
        ).mappings().all()

    return [dict(fila) for fila in filas]


@app.get("/mediciones/{medicion_id}")
def medicion(medicion_id: int):
    """Una medicion con su indicador, su establecimiento y su periodo."""
    with motor.connect() as conexion:
        fila = conexion.execute(
            text(
                "SELECT m.id, d.codigo, d.enunciado, m.version_definicion,"
                "       e.nombre AS establecimiento, p.anio, p.mes, m.corte,"
                "       m.numerador, m.denominador, m.valor,"
                "       m.no_calculable, m.causa_no_calculable, m.calculado_en,"
                "       d.especificacion->>'advertencia' AS advertencia,"
                "       d.especificacion->>'numerador' AS numerador_descripcion,"
                "       d.especificacion->>'denominador' AS denominador_descripcion,"
                "       pob.fuente AS fuente_denominador,"
                "       pob.anio AS anio_poblacion,"
                "       m.reemplaza_a, m.motivo_reemplazo,"
                "       (SELECT r.id FROM indicadores.medicion r WHERE r.reemplaza_a = m.id) AS reemplazada_por"
                "  FROM indicadores.medicion m"
                "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
                "  JOIN nucleo.establecimiento e ON e.id = m.establecimiento_id"
                "  JOIN nucleo.periodo p ON p.id = m.periodo_id"
                "  LEFT JOIN nucleo.poblacion_inscrita_validada pob"
                "         ON m.denominador IS NOT NULL"
                "        AND pob.establecimiento_id = m.establecimiento_id"
                "        AND pob.anio = p.anio - 1"
                " WHERE m.id = :id"
            ),
            {"id": medicion_id},
        ).mappings().one_or_none()

    if fila is None:
        raise HTTPException(status_code=404, detail="No existe esa medicion")

    return dict(fila)


@app.get("/mediciones/{medicion_id}/historial")
def historial(medicion_id: int):
    """Todas las versiones de una medicion, de la mas nueva a la mas antigua.

    Sigue las flechas de reemplazo hacia atras y hacia adelante desde la medicion
    pedida, asi da lo mismo cual version se consulte: la fila sale completa.
    """
    with motor.connect() as conexion:
        filas = conexion.execute(
            text(
                "WITH RECURSIVE"
                "  atras AS ("
                "    SELECT id, reemplaza_a FROM indicadores.medicion WHERE id = :id"
                "    UNION ALL"
                "    SELECT m.id, m.reemplaza_a FROM indicadores.medicion m JOIN atras a ON m.id = a.reemplaza_a"
                "  ),"
                "  adelante AS ("
                "    SELECT id FROM indicadores.medicion WHERE id = :id"
                "    UNION ALL"
                "    SELECT m.id FROM indicadores.medicion m JOIN adelante a ON m.reemplaza_a = a.id"
                "  )"
                " SELECT m.id, m.calculado_en, m.valor, m.no_calculable, m.motivo_reemplazo,"
                "        NOT EXISTS (SELECT 1 FROM indicadores.medicion r WHERE r.reemplaza_a = m.id) AS vigente"
                "   FROM indicadores.medicion m"
                "  WHERE m.id IN (SELECT id FROM atras UNION SELECT id FROM adelante)"
                "  ORDER BY m.id DESC"
            ),
            {"id": medicion_id},
        ).mappings().all()

    if not filas:
        raise HTTPException(status_code=404, detail="No existe esa medicion")

    return [dict(fila) for fila in filas]


@app.get("/mediciones/{medicion_id}/linaje")
def linaje(medicion_id: int):
    """Las casillas de origen de una medicion: de donde salio cada numero."""
    with motor.connect() as conexion:
        filas = conexion.execute(
            text(
                "SELECT l.rol, s.hoja, s.codigo AS seccion, o.fila, o.columna,"
                "       o.etiqueta_fila, o.ruta_encabezado AS encabezado,"
                "       s.niveles_encabezado AS niveles, o.valor"
                "  FROM indicadores.linaje_medicion l"
                "  JOIN curada.celda_origen o ON o.id = l.celda_origen_id"
                "  JOIN curada.seccion_rem s ON s.id = o.seccion_id"
                " WHERE l.medicion_id = :id"
                " ORDER BY s.hoja, o.fila, o.columna"
            ),
            {"id": medicion_id},
        ).mappings().all()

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
        carga = conexion.execute(
            text(
                "SELECT DISTINCT c.id, c.cargado_en, c.cargado_por, c.estado, p.anio, p.mes"
                "  FROM indicadores.linaje_medicion l"
                "  JOIN curada.celda_origen o ON o.id = l.celda_origen_id"
                "  JOIN cruda.carga c ON c.id = o.carga_id"
                "  JOIN nucleo.periodo p ON p.id = c.periodo_id"
                " WHERE l.medicion_id = :id"
            ),
            {"id": medicion_id},
        ).mappings().one_or_none()

        if carga is None:
            raise HTTPException(status_code=404, detail="No existe esa medicion o no tiene linaje")

        observaciones = conexion.execute(
            text(
                "SELECT s.hoja, s.codigo AS seccion, obs.fila, obs.columna, obs.etiqueta_fila,"
                "       obs.severidad, obs.mensaje, obs.valor_encontrado"
                "  FROM cruda.observacion_validacion obs"
                "  JOIN curada.seccion_rem s ON s.id = obs.seccion_id"
                " WHERE obs.carga_id = :carga"
                " ORDER BY s.hoja, s.codigo, obs.fila, obs.columna"
            ),
            {"carga": carga["id"]},
        ).mappings().all()

    respuesta = dict(carga)
    respuesta["observaciones"] = []
    for fila in observaciones:
        observacion = dict(fila)
        observacion["celda"] = f"{get_column_letter(fila['columna'])}{fila['fila']}"
        respuesta["observaciones"].append(observacion)

    respuesta["medicion"] = medicion_id
    return respuesta

