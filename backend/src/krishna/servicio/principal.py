# El servicio de KRISHNA: atiende pedidos por la red y responde con datos.
#
# Aqui no hay SQL ni reglas de calculo. Cada ruta abre la conexion, le pide al almacen
# lo que necesita y arma la respuesta.

import os
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import Body, FastAPI, HTTPException, UploadFile
from sqlalchemy import create_engine

from krishna.almacen import consultas
from krishna.ingesta.excel import nombre_de_celda
from krishna.ingesta.fuente_excel import LibroREM
from krishna.servicio.cargas import LibroRechazado, cargar_libro, describir, recalcular_carga
from krishna.servicio.catalogo import acumulado_del_corte, con_su_estado

motor = create_engine(os.environ["KRISHNA_BD_URL"])

# Donde quedan guardados los libros que llegan por la pantalla. En parra es un volumen
# aparte de la base; en el computador de quien programa, lo que diga KRISHNA_LIBROS.
CARPETA_DE_LIBROS = Path(os.environ.get("KRISHNA_LIBROS", "/libros"))
EXTENSIONES_DE_LIBRO = {".xlsm", ".xlsx"}
TAMANO_MAXIMO = 25 * 1024 * 1024

app = FastAPI(title="KRISHNA")


@app.get("/")
def estado():
    return {"sistema": "KRISHNA", "estado": "funcionando"}


@app.get("/mediciones")
def mediciones():
    """Las mediciones vigentes, de la mas reciente a la mas antigua."""
    with motor.connect() as conexion:
        filas = consultas.mediciones_vigentes(conexion)

    return [con_su_estado(fila) for fila in filas]


@app.get("/indicadores")
def indicadores():
    """El catalogo entero, con la ultima medicion de cada indicador si la tiene.

    /mediciones parte de lo calculado, asi que un indicador que todavia no se puede
    calcular no sale ahi. Esta ruta parte del catalogo, y por eso una familia se puede
    mostrar completa: los que tienen cifra con su cifra, y los que no, con la razon
    por la que todavia no la tienen.
    """
    with motor.connect() as conexion:
        filas = consultas.catalogo_con_su_ultima_medicion(conexion)

    return [con_su_estado(fila) for fila in filas]


@app.get("/mediciones/{medicion_id}")
def medicion(medicion_id: int):
    """Una medicion con su indicador, su establecimiento y su periodo."""
    with motor.connect() as conexion:
        fila = consultas.ficha_de_medicion(conexion, medicion_id)
        if fila is None:
            raise HTTPException(status_code=404, detail="No existe esa medicion")
        # La cifra del corte se arma con la misma conexion: son varias mediciones del
        # mismo año y no tiene sentido abrir otra.
        corte = acumulado_del_corte(conexion, fila)

    respuesta = con_su_estado(fila)
    respuesta["acumulado"] = None if corte is None else {
        "corte": corte.corte,
        "meses": corte.meses,
        "meses_del_corte": corte.meses_del_corte,
        "completo": corte.completo,
        "numerador": corte.numerador,
        "denominador": corte.denominador,
        "valor": corte.valor,
    }
    return respuesta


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
        casilla["celda"] = nombre_de_celda(fila["fila"], fila["columna"])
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
        observacion["celda"] = nombre_de_celda(fila["fila"], fila["columna"])
        respuesta["observaciones"].append(observacion)

    respuesta["medicion"] = medicion_id
    return respuesta


@app.post("/cargas", status_code=201)
async def cargar(archivo: UploadFile):
    """Recibe un libro REM, lo guarda tal cual y lo carga.

    Es el mismo camino del comando de terminal: registrar, validar y calcular en una
    sola transaccion. Si el libro se rechaza no queda nada guardado, ni en la base ni
    en el disco.
    """
    nombre = Path(archivo.filename or "").name
    if Path(nombre).suffix.lower() not in EXTENSIONES_DE_LIBRO:
        raise HTTPException(status_code=400, detail="El archivo tiene que ser un libro REM .xlsm o .xlsx")

    contenido = await archivo.read(TAMANO_MAXIMO + 1)
    if len(contenido) > TAMANO_MAXIMO:
        raise HTTPException(status_code=413, detail="El archivo pesa mas de 25 MB")

    # El original se guarda tal cual y no se toca nunca mas (RN4). La fecha y la hora
    # en el nombre evitan que dos libros que se llaman igual se pisen.
    CARPETA_DE_LIBROS.mkdir(parents=True, exist_ok=True)
    ruta = CARPETA_DE_LIBROS / f"{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{nombre}"
    ruta.write_bytes(contenido)

    try:
        # Mientras no haya inicio de sesion, una carga hecha desde la web queda a
        # nombre de la pantalla y no del usuario del contenedor, que seria root.
        resultado = cargar_libro(motor, LibroREM(ruta), "pantalla")
    except LibroRechazado as motivo:
        ruta.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail=str(motivo)) from motivo
    except Exception:
        ruta.unlink(missing_ok=True)
        raise

    return {
        "carga": resultado.carga["id"],
        "anio": resultado.carga["anio"],
        "mes": resultado.carga["mes"],
        "casillas": resultado.casillas,
        "informe": resultado.informe,
        "mediciones": [describir(m).strip() for m in resultado.mediciones],
    }


@app.post("/cargas/{carga_id}/recalcular")
def recalcular(carga_id: int, motivo: str = Body(embed=True)):
    """Vuelve a calcular los indicadores de una carga, sin leer de nuevo el libro.

    Sirve cuando cambia la definicion o llega el denominador que faltaba. La medicion
    nueva no pisa a la anterior: la reemplaza dejando anotado el motivo (RN3), y las
    dos quedan en el historial.
    """
    if not motivo.strip():
        raise HTTPException(status_code=400, detail="Hay que decir por que se recalcula")

    try:
        resultados = recalcular_carga(motor, carga_id, motivo.strip())
    except LibroRechazado as rechazo:
        raise HTTPException(status_code=409, detail=str(rechazo)) from rechazo

    # Una seccion en cuarentena no se recalcula: esa queda sin medicion nueva y la
    # anterior sigue publicada. Por eso el identificador puede venir vacio.
    return {
        "carga": carga_id,
        "motivo": motivo.strip(),
        "mediciones": [
            {
                "codigo": r["codigo"],
                "medicion": r.get("medicion"),
                "resumen": describir(r).strip(),
            }
            for r in resultados
        ],
    }
