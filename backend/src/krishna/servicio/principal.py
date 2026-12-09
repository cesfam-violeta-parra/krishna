# El servicio de KRISHNA: atiende pedidos por la red y responde con datos.
#
# Aqui no hay SQL ni reglas de calculo. Cada ruta abre la conexion, le pide al almacen
# lo que necesita y arma la respuesta.

import gc
import logging
import os
import threading
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv()

from fastapi import BackgroundTasks, Body, Cookie, Depends, FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import DataError

from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import consultas, repositorios
from krishna.almacen import compromisos as almacen_compromisos
from krishna.almacen import plantilla as almacen_plantilla
from krishna.almacen import poblacion as almacen_poblacion
from krishna.almacen.conexion import motor_de_la_base
from krishna.comun.errores import FuenteNoDisponible
from krishna.comun.tiempo import hoy_en_chile
from krishna.dominio.acceso import (
    ANOTAR_COMPROMISOS,
    ANOTAR_PLANTILLAS,
    CERRAR_CORTES,
    DURACION_DE_LA_SESION,
    MANEJAR_LIBROS,
    PONER_METAS,
    PONER_POBLACION,
    VER_INDICADORES,
    VER_AUDITORIA,
    VER_COMPROMISOS,
    VER_INDICE,
    VER_SINTESIS,
    puede,
)
from krishna.dominio.compromisos import CompromisoPedido
from krishna.dominio.motor import foto_del_mes
from krishna.dominio.poblacion import Tramo
from krishna.ingesta.excel import nombre_de_celda
from krishna.ingesta.fuente_excel import LibroREM
from krishna.dominio.puertos import CorreoNoEnviado
from krishna.salida.correo import correo_configurado
from krishna.servicio.acceso import (
    CodigoSinConfirmar,
    EnlaceQueNoSirve,
    Usuario,
    UsuarioRechazado,
    anotar_envio,
    cerrar_sesion,
    confirmar_codigo,
    enlace_para_cambiarla,
    iniciar_sesion,
    mensaje_del_enlace,
    pedir_enlace,
    poner_clave_con_enlace,
    revisar_enlace,
    usuario_de_la_sesion,
)
from krishna.servicio.cargas import (
    PROCESADAS,
    LibroRechazado,
    archivar_libro,
    archivar_todos,
    eliminar_archivados,
    eliminar_libro,
    sacar_libro_del_archivo,
    describir,
    guardar_libro,
    informe_del_libro,
    procesar_pendientes,
    recalcular_carga,
    reintentar_carga,
    soltar_al_arrancar,
)
from krishna.servicio.catalogo import (
    acumulado_del_corte,
    catalogo_de_hoy,
    codigo_de_hoy,
    con_su_estado,
    historia,
)
from krishna.servicio.cierres import (
    CierreQueCambio,
    CierreRechazado,
    cerrar_corte,
    historial_de_cierres,
    indice_como_se_ve,
)
from krishna.servicio.cierres import NoExiste as NoExisteParaCerrar
from krishna.servicio.comparacion import ComparacionRechazada, comparar
from krishna.servicio.compromisos import NoExiste as NoExisteElCompromiso
from krishna.servicio.compromisos import (
    CompromisoRechazado,
    anotar_compromiso,
    compromisos_del_establecimiento,
    seguir_compromiso,
)
from krishna.servicio.metas import (
    MetaQueCambio,
    MetaRechazada,
    NoExiste,
    como_se_responde,
    poner_meta,
)
from krishna.servicio.plantillas import NoExiste as NoExisteParaLaPlantilla
from krishna.servicio.plantillas import (
    PlantillaQueCambio,
    PlantillaRechazada,
    anotar,
    plantillas_del_anio,
)
from krishna.servicio.poblacion import NoExiste as NoExisteElEstablecimiento
from krishna.servicio.poblacion import (
    PoblacionQueCambio,
    PoblacionRechazada,
    poner_poblacion,
    poner_poblacion_total,
)
from krishna.servicio.auditoria import bitacora, integridad
from krishna.servicio.exportaciones import NadaQueExportar, exportar_indicador, exportar_sintesis
from krishna.servicio.alcance import (
    DE_OTRA_UNIDAD,
    los_suyos,
    puede_ver,
    puede_ver_la_medicion,
    unidad_de_cada_indicador,
    ve_todo,
)
from krishna.servicio.proyeccion import proyeccion_del_anio
from krishna.servicio.sintesis import anio_a_mirar, estado_en_el_corte, sintesis

log = logging.getLogger(__name__)

# El mismo motor de los comandos de terminal. Sus opciones, y por que lleva cada una, estan en
# almacen/conexion.py.
motor = motor_de_la_base()


def abrir_libro_guardado(ruta):
    """Como se vuelve a abrir un libro que ya esta en disco, para procesarlo."""
    return LibroREM(Path(ruta))


def procesar_lo_pendiente():
    procesar_pendientes(motor, abrir_libro_guardado)


@asynccontextmanager
async def al_arrancar(_app):
    """Retoma lo que quedo sin procesar si el servicio se reinicio.

    Las que quedaron procesando cuando se cayo vuelven a la cola, y la cola se procesa
    en un hilo aparte para no demorar el arranque. Si algo de esto falla, el servicio
    arranca igual: leer lo que ya esta calculado no depende de esto, y el detalle queda
    en el registro.
    """
    try:
        sueltas = soltar_al_arrancar(motor)
        if sueltas:
            log.warning("%s libros quedaron a medio procesar y vuelven a la cola", sueltas)
        threading.Thread(target=procesar_lo_pendiente, daemon=True).start()
    except Exception:
        log.exception("No se pudo retomar la cola de libros al arrancar")
    yield

# Donde quedan guardados los libros que llegan por la pantalla. En parra es un volumen
# aparte de la base; en el computador de quien programa, lo que diga KRISHNA_LIBROS.
CARPETA_DE_LIBROS = Path(os.environ.get("KRISHNA_LIBROS", "/libros"))
EXTENSIONES_DE_LIBRO = {".xlsm", ".xlsx"}
TAMANO_MAXIMO = 25 * 1024 * 1024

# La documentacion automatica de la API (/docs, /redoc y /openapi.json) responde sin
# sesion: entrega el mapa de todas las rutas a cualquiera que llegue a la pantalla. Solo
# se abre si se pide, en el computador de quien programa.
DOCUMENTACION = os.environ.get("KRISHNA_DOCUMENTACION") == "1"

app = FastAPI(
    title="KRISHNA",
    lifespan=al_arrancar,
    docs_url="/docs" if DOCUMENTACION else None,
    redoc_url="/redoc" if DOCUMENTACION else None,
    openapi_url="/openapi.json" if DOCUMENTACION else None,
)


@app.exception_handler(DataError)
def dato_que_la_base_no_admite(_pedido: Request, _error: DataError):
    """Un numero que no cabe en su columna, o un dato de otro tipo: es un pedido mal
    hecho, no una falla del servidor. Las reglas de cada pantalla los atajan antes; esto
    es la red por si alguno se escapa."""
    return JSONResponse(status_code=422, content={"detail": "Un dato del pedido está fuera de lo que se puede guardar."})


# ---------------------------------------------------------------------------
# Quien esta adentro y que puede hacer (RF14, RNF02).
# ---------------------------------------------------------------------------

# La cookie de la sesion. La pagina no la puede leer (HttpOnly) y el navegador no la manda
# en pedidos que nacen en otro sitio (SameSite=Strict). Pero para el navegador el sitio es
# ubiobio.cl, no parra.chillan.ubiobio.cl: una pagina de cualquier otro subdominio de
# ubiobio.cl es el mismo sitio, y sus pedidos a KRISHNA llevan la cookie. De esas paginas
# SameSite no protege. Revisar de donde viene cada pedido que cambia algo (los encabezados
# Origin y Sec-Fetch-Site) queda como trabajo futuro (docs/TRABAJO-FUTURO.md).
#
# Con KRISHNA_COOKIE_SEGURA=1 viaja ademas solo cifrada (Secure) y solo hacia la carpeta de
# KRISHNA_URL, que en parra es /cvp: asi no les llega a las otras aplicaciones que la
# universidad publica con el mismo nombre, en otra carpeta o en otra puerta. Las dos cosas
# van juntas porque las dos dejan afuera a quien entra por http://...:8006: el navegador no
# guarda una cookie Secure que llega sin cifrar, y la de /cvp no la manda a /api/. Sin la
# variable, la cookie es para todo el servidor y viaja tambien sin cifrar: asi funcionan la
# 8006 y el Mac mientras se programa.
COOKIE_DE_SESION = "krishna_sesion"


def ruta_de_la_cookie(segura, direccion):
    """La carpeta de la direccion de KRISHNA si la cookie es segura; si no, /. Va sin la
    barra final: /cvp vale para /cvp y para todo lo que va bajo /cvp/, y no para /cvp2."""
    if not segura:
        return "/"
    return urlsplit(direccion).path.rstrip("/") or "/"


COOKIE_SEGURA = os.environ.get("KRISHNA_COOKIE_SEGURA") == "1"
RUTA_DE_LA_COOKIE = ruta_de_la_cookie(COOKIE_SEGURA, os.environ.get("KRISHNA_URL", ""))


def _borrar_la_de_ruta_raiz(respuesta):
    """Con la cookie en una carpeta, borra tambien la de ruta / que pudo quedar de cuando la
    llave estaba apagada. Si quedara, el navegador mandaria las dos con el mismo nombre, la
    de ruta mas larga primero, y Starlette se queda con la ultima: quien saliera y volviera
    a entrar seguiria con la vieja, ya cerrada, y rebotaria en la entrada hasta que venza."""
    if RUTA_DE_LA_COOKIE != "/":
        respuesta.delete_cookie(COOKIE_DE_SESION, path="/", httponly=True, samesite="strict", secure=COOKIE_SEGURA)


def usuario_conectado(sesion: str | None = Cookie(default=None, alias=COOKIE_DE_SESION)) -> Usuario:
    """Quien hace el pedido. Sin una sesion abierta, 401."""
    with motor.connect() as conexion:
        usuario = usuario_de_la_sesion(conexion, sesion)
    if usuario is None:
        raise HTTPException(status_code=401, detail="Hay que iniciar sesión.")
    return usuario


def exigir(permiso):
    """Lo que una ruta pide antes de atender: una sesion (401) con ese permiso (403)."""

    def revisar(usuario: Usuario = Depends(usuario_conectado)) -> Usuario:
        if not puede(usuario.rol, permiso):
            raise HTTPException(status_code=403, detail="Tu rol no permite hacer esto.")
        return usuario

    # Las pruebas leen de aqui que permiso pide cada ruta, para revisar que ninguna quede
    # sin el suyo.
    revisar.permiso = permiso
    return revisar


PARA_VER = [Depends(exigir(VER_INDICADORES))]
PARA_EL_INDICE = [Depends(exigir(VER_INDICE))]
PARA_LA_SINTESIS = [Depends(exigir(VER_SINTESIS))]
PARA_LOS_LIBROS = [Depends(exigir(MANEJAR_LIBROS))]
PARA_LA_AUDITORIA = [Depends(exigir(VER_AUDITORIA))]


# El alcance por unidad (RN7): un referente ve los indicadores de su unidad. Lo que
# no existe responde 404 antes de mirar la unidad, para no decir de quien es algo que no
# hay; lo de otra unidad responde 403.

def _medicion_a_su_alcance(conexion, quien, medicion_id):
    ve = puede_ver_la_medicion(conexion, quien, medicion_id)
    if ve is None:
        raise HTTPException(status_code=404, detail="No existe esa medición")
    if not ve:
        raise HTTPException(status_code=403, detail=DE_OTRA_UNIDAD)


def _indicador_a_su_alcance(conexion, quien, codigo, anio):
    unidades = unidad_de_cada_indicador(conexion, anio)
    if codigo not in unidades:
        raise HTTPException(status_code=404, detail=f"El catálogo de {anio} no tiene un indicador {codigo}.")
    if not puede_ver(quien, unidades[codigo]):
        raise HTTPException(status_code=403, detail=DE_OTRA_UNIDAD)


def _codigos_a_su_alcance(conexion, quien, anio):
    """Los codigos de un año que esa persona ve, o None si ve todos."""
    if ve_todo(quien):
        return None
    return {codigo for codigo, unidad in unidad_de_cada_indicador(conexion, anio).items() if puede_ver(quien, unidad)}


class EntradaPedida(BaseModel):
    usuario: str = Field(max_length=100)
    clave: str = Field(max_length=200)
    # El de la app de autenticacion, para quien ya la configuro.
    codigo: str | None = Field(default=None, max_length=20)


@app.post("/sesion")
def entrar(pedido: EntradaPedida, respuesta: Response):
    """Abre una sesion. El intento fallido queda anotado aunque se rechace.

    Si la contraseña coincide y la persona configuro la app, sin codigo responde
    {"falta_codigo": true} y no abre nada: la pantalla pide el codigo y vuelve a enviar
    todo junto.
    """
    with motor.begin() as conexion:
        entrada = iniciar_sesion(conexion, pedido.usuario, pedido.clave, codigo=pedido.codigo)
    if entrada.rechazo:
        raise HTTPException(status_code=401, detail=entrada.rechazo)
    if entrada.falta_codigo:
        return {"falta_codigo": True}
    _borrar_la_de_ruta_raiz(respuesta)
    respuesta.set_cookie(
        COOKIE_DE_SESION,
        entrada.token,
        max_age=int(DURACION_DE_LA_SESION.total_seconds()),
        path=RUTA_DE_LA_COOKIE,
        httponly=True,
        samesite="strict",
        secure=COOKIE_SEGURA,
    )
    return entrada.usuario.como_se_responde()


@app.get("/sesion")
def quien_soy(usuario: Usuario = Depends(usuario_conectado)):
    """Quien esta adentro, con su rol, sus permisos y donde entra."""
    return usuario.como_se_responde()


@app.delete("/sesion")
def salir(respuesta: Response, sesion: str | None = Cookie(default=None, alias=COOKIE_DE_SESION)):
    """Cierra la sesion. Sin sesion no hay nada que cerrar, y tampoco es un error."""
    with motor.begin() as conexion:
        cerrar_sesion(conexion, sesion)
    _borrar_la_de_ruta_raiz(respuesta)
    respuesta.delete_cookie(
        COOKIE_DE_SESION, path=RUTA_DE_LA_COOKIE, httponly=True, samesite="strict", secure=COOKIE_SEGURA
    )
    return {"sesion": "cerrada"}


# ---------------------------------------------------------------------------
# La contraseña de cada uno: pedir un enlace por correo, y ponerla con el.
# ---------------------------------------------------------------------------

# Por donde salen los correos, segun el entorno; None si KRISHNA no tiene como mandarlos.
correo = correo_configurado()
SIN_CORREO = (
    "KRISHNA todavía no tiene cómo mandar correos. Pídele al administrador del sistema un enlace "
    "para poner tu contraseña."
)


def _mandar(enlace):
    """Manda el enlace a su correo y anota que se mando. Corre despues de responder."""
    try:
        correo.enviar(mensaje_del_enlace(enlace))
    except CorreoNoEnviado:
        log.exception("No salió el correo con el enlace de %s", enlace.usuario)
        return
    with motor.begin() as conexion:
        anotar_envio(conexion, enlace)


def _pedir_y_mandar(usuario_o_correo):
    """Busca la cuenta, abre el enlace y lo manda, si hay a quien. Corre despues de
    responder, con su propia transaccion. Si falla, queda en el registro: la respuesta ya
    salio."""
    try:
        with motor.begin() as conexion:
            enlace = pedir_enlace(conexion, usuario_o_correo)
    except Exception:
        log.exception("No se pudo atender un pedido de «¿Olvidaste tu contraseña?»")
        return
    if enlace is not None:
        _mandar(enlace)


class EnlacePedido(BaseModel):
    # Sin el caracter NUL, que la base no admite en un texto. La cuenta se busca despues de
    # responder: con un NUL, la busqueda fallaria ahi y dejaria su traceback en el registro, y
    # cualquiera puede mandar estos pedidos sin sesion. Se rechaza aqui, con un 422 que
    # depende solo de lo escrito y no dice si la cuenta existe.
    usuario: str = Field(max_length=254, pattern=r"^[^\x00]*$")


@app.post("/clave/olvido", status_code=202)
def olvide_la_clave(pedido: EnlacePedido, en_segundo_plano: BackgroundTasks):
    """Manda un enlace para poner una contraseña nueva, si hay a quien mandarselo.

    Responde antes de buscar la cuenta: buscarla, abrir el enlace y mandarlo van despues de
    responder, en segundo plano. Asi la respuesta es la misma exista o no la cuenta, en lo
    que dice y en lo que tarda.
    """
    if correo is None:
        raise HTTPException(status_code=503, detail=SIN_CORREO)
    en_segundo_plano.add_task(_pedir_y_mandar, pedido.usuario)
    return {"pedido": "recibido"}


class EnlaceRevisado(BaseModel):
    token: str = Field(max_length=200)


@app.post("/clave/enlace")
def de_quien_es_el_enlace(pedido: EnlaceRevisado):
    """De quien es un enlace, si todavia sirve, y el codigo QR de la app si toca
    configurarla. Es POST para que el token vaya en el cuerpo: los registros guardan la
    direccion de cada pedido, pero no lo que lleva."""
    try:
        with motor.begin() as conexion:
            return revisar_enlace(conexion, pedido.token)
    except EnlaceQueNoSirve as motivo:
        raise HTTPException(status_code=410, detail=str(motivo)) from motivo


class CodigoConEnlace(BaseModel):
    token: str = Field(max_length=200)
    # El codigo de seis digitos de la app de autenticacion.
    codigo: str = Field(max_length=20)


@app.post("/clave/codigo")
def confirmar_el_codigo(pedido: CodigoConEnlace):
    """El primer paso del enlace: el codigo de la app. Si coincide, la pantalla pasa a la
    contraseña. Un codigo equivocado responde 422, y el quinto, 410: el enlace dejo de servir.
    """
    try:
        with motor.begin() as conexion:
            resultado = confirmar_codigo(conexion, pedido.token, pedido.codigo)
    except EnlaceQueNoSirve as motivo:
        raise HTTPException(status_code=410, detail=str(motivo)) from motivo
    except UsuarioRechazado as motivo:
        raise HTTPException(status_code=422, detail=str(motivo)) from motivo
    if resultado.rechazo:
        raise HTTPException(status_code=410 if resultado.enlace_cerrado else 422, detail=resultado.rechazo)
    return {"codigo": "confirmado"}


class ClaveConEnlace(BaseModel):
    token: str = Field(max_length=200)
    clave: str = Field(max_length=200)


@app.post("/clave/nueva")
def poner_la_clave(pedido: ClaveConEnlace):
    """El segundo paso del enlace: la contraseña. Despues se entra con ella y con la app.

    Sin el codigo confirmado antes, o si paso mas de diez minutos, responde 409: la pantalla
    vuelve a pedir el codigo.
    """
    try:
        with motor.begin() as conexion:
            usuario = poner_clave_con_enlace(conexion, pedido.token, pedido.clave)
    except EnlaceQueNoSirve as motivo:
        raise HTTPException(status_code=410, detail=str(motivo)) from motivo
    except CodigoSinConfirmar as motivo:
        raise HTTPException(status_code=409, detail=str(motivo)) from motivo
    except UsuarioRechazado as motivo:
        raise HTTPException(status_code=422, detail=str(motivo)) from motivo
    return {"usuario": usuario}


@app.post("/clave/cambio", status_code=202)
def cambiar_mi_clave(en_segundo_plano: BackgroundTasks, quien: Usuario = Depends(usuario_conectado)):
    """Manda a quien esta adentro un enlace para cambiar su contraseña, a su correo."""
    if correo is None:
        raise HTTPException(status_code=503, detail=SIN_CORREO)
    try:
        with motor.begin() as conexion:
            enlace = enlace_para_cambiarla(conexion, quien)
    except UsuarioRechazado as motivo:
        raise HTTPException(status_code=409, detail=str(motivo)) from motivo
    en_segundo_plano.add_task(_mandar, enlace)
    return {"correo": enlace.correo, "vence_en": enlace.vence_en}


@app.get("/")
def estado():
    return {"sistema": "KRISHNA", "estado": "funcionando"}


@app.get("/mediciones")
def mediciones(codigo: str | None = None, quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """Las mediciones vigentes, de la mas reciente a la mas antigua.

    Con ?codigo=IAAPS-17, las de ese indicador del catalogo de hoy en todos los años en
    que existio, aunque entonces tuviera otro codigo: la caries de 2025 era IAAPS-16.
    """
    with motor.connect() as conexion:
        if codigo is None:
            filas = consultas.mediciones_vigentes(conexion)
        else:
            filas = historia(conexion, codigo)

    return [con_su_estado(fila) for fila in los_suyos(quien, filas)]


@app.get("/indicadores")
def indicadores(quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """El catalogo de hoy, con la ultima medicion de cada indicador si la tiene.

    /mediciones parte de lo calculado, asi que un indicador que todavia no se puede
    calcular no sale ahi. Esta ruta parte del catalogo, y por eso una familia se puede
    mostrar completa: los que tienen cifra con su cifra, y los que no, con la razon
    por la que todavia no la tienen. Es el catalogo del año mas nuevo; la ultima
    medicion puede ser de un año anterior.
    """
    with motor.connect() as conexion:
        filas = catalogo_de_hoy(conexion)

    return [con_su_estado(fila) for fila in los_suyos(quien, filas)]


@app.get("/mediciones/{medicion_id}")
def medicion(medicion_id: int, quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """Una medicion con su indicador, su establecimiento y su periodo."""
    with motor.connect() as conexion:
        fila = consultas.ficha_de_medicion(conexion, medicion_id)
        if fila is None:
            raise HTTPException(status_code=404, detail="No existe esa medición")
        if not puede_ver(quien, fila["unidad"]):
            raise HTTPException(status_code=403, detail=DE_OTRA_UNIDAD)
        # La cifra del corte se arma con la misma conexion: son varias mediciones del
        # mismo año y no tiene sentido abrir otra.
        # La cifra de una plantilla ya es la de su corte: no hay acumulado desde enero. La
        # de una foto de la serie P, tambien.
        corte = None if fila["de_plantilla"] or fila["a_una_fecha"] else acumulado_del_corte(conexion, fila)
        # Con que codigo se lo conoce hoy: la caries de 2025 era IAAPS-16 y hoy es
        # IAAPS-17, y la pantalla la busca por el de hoy.
        de_hoy = codigo_de_hoy(conexion, fila["anio_normativo"], fila["codigo"])

    respuesta = con_su_estado(fila)
    respuesta["codigo_actual"] = de_hoy
    # De una foto que se lleva mes a mes, la foto de la que parte este mes.
    meses_de_la_foto = respuesta.pop("meses_de_la_foto", None)
    desde = foto_del_mes(tuple(meses_de_la_foto), fila["anio"], fila["mes"]) if meses_de_la_foto else None
    respuesta["desde_la_foto"] = None if desde is None else {"anio": desde[0], "mes": desde[1]}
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
def historial(medicion_id: int, quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """Todas las versiones de una medicion, de la mas nueva a la mas antigua."""
    with motor.connect() as conexion:
        _medicion_a_su_alcance(conexion, quien, medicion_id)
        filas = consultas.versiones_de_medicion(conexion, medicion_id)

    if not filas:
        raise HTTPException(status_code=404, detail="No existe esa medición")

    return [dict(fila) for fila in filas]


def _nombre_de_la_fila(casilla):
    """Lo que identifica la fila de una casilla, en el orden de sus columnas.

    En P2 la fila no es «Estado nutricional» sino «Estado nutricional · Normal», y en
    A01 no es «Preconcepcional» sino «Preconcepcional · Médico/a». Una fila que se nombra
    de una sola manera queda con su etiqueta.
    """
    ruta, dimensiones = casilla["ruta_fila"], casilla["dimensiones_de_fila"]
    if not ruta or not dimensiones:
        return casilla["etiqueta_fila"]
    partes = []
    for nivel in sorted(dimensiones, key=dimensiones.get):
        texto = ruta.get(nivel)
        if texto and texto not in partes:
            partes.append(texto)
    return " · ".join(partes) or casilla["etiqueta_fila"]


@app.get("/mediciones/{medicion_id}/linaje")
def linaje(medicion_id: int, quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """Las casillas de origen de una medicion: de donde salio cada numero."""
    with motor.connect() as conexion:
        _medicion_a_su_alcance(conexion, quien, medicion_id)
        filas = consultas.casillas_de_medicion(conexion, medicion_id)

    if not filas:
        raise HTTPException(status_code=404, detail="No existe esa medición o no tiene linaje")

    casillas = []
    for fila in filas:
        casilla = dict(fila)
        casilla["celda"] = nombre_de_celda(fila["fila"], fila["columna"])
        casilla["nombre_de_la_fila"] = _nombre_de_la_fila(casilla)
        del casilla["ruta_fila"], casilla["dimensiones_de_fila"]
        casillas.append(casilla)

    return {"medicion": medicion_id, "total": len(casillas), "casillas": casillas}


@app.get("/mediciones/{medicion_id}/carga")
def carga_de_la_medicion(medicion_id: int, quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """La carga de donde salieron las casillas de una medicion, con sus observaciones."""
    with motor.connect() as conexion:
        _medicion_a_su_alcance(conexion, quien, medicion_id)
        carga = consultas.carga_de_medicion(conexion, medicion_id)
        if carga is None:
            raise HTTPException(status_code=404, detail="No existe esa medición o no tiene linaje")
        observaciones = consultas.observaciones_de_carga(conexion, carga["id"])

    respuesta = dict(carga)
    respuesta["observaciones"] = []
    for fila in observaciones:
        observacion = dict(fila)
        observacion["celda"] = nombre_de_celda(fila["fila"], fila["columna"])
        respuesta["observaciones"].append(observacion)

    respuesta["medicion"] = medicion_id
    return respuesta


# ---------------------------------------------------------------------------
# Los libros: se guardan al subirlos y se procesan despues, en segundo plano.
# ---------------------------------------------------------------------------

# Abrir un libro y anotar su carga va de a una subida a la vez. Para saber de quien y de que
# mes es, guardar_libro lee entera a memoria la hoja NOMBRE, y un libro armado para eso
# ocupa en memoria mucho mas de lo que pesa: con varias subidas a la vez, esa memoria se
# suma una vez por cada una. Y la lee con la transaccion abierta: mientras tanto cada subida
# tiene tomada una de las quince conexiones del pool, y con muchas a la vez las demas rutas
# se quedarian esperando una libre hasta fallar. Solo eso va de a uno: recibir el archivo y
# guardarlo en el disco no, y las demas rutas no piden el candado. La subida que espera si
# ocupa uno de los cuarenta hilos con que FastAPI atiende las rutas def, asi que las demas
# rutas lo notarian recien con decenas de subidas a la vez. La pantalla ya manda los
# archivos de a uno: solo espera la subida que coincide con la de otra persona.
_UN_LIBRO_A_LA_VEZ = threading.Lock()


# Va con def y no con async def, como las demas rutas: abrir el libro y anotar la carga
# bloquean, y FastAPI corre una ruta def en un hilo aparte. Asi, mientras se abre un libro,
# el servicio sigue atendiendo a los demas.
@app.post("/libros", status_code=201)
def subir_libro(
    archivo: UploadFile,
    en_segundo_plano: BackgroundTasks,
    quien: Usuario = Depends(exigir(MANEJAR_LIBROS)),
):
    """Guarda un libro REM tal cual y lo deja en la cola para procesarlo.

    Responde apenas lo guarda, en menos de un segundo. Leer sus casillas, validarlas y
    calcular los indicadores lo hace el servicio despues, de a uno y en orden de
    llegada. Si se rechaza al guardar —repetido, sin mes, de un establecimiento
    desconocido— no queda nada, ni en la base ni en el disco.
    """
    nombre = Path(archivo.filename or "").name
    if Path(nombre).suffix.lower() not in EXTENSIONES_DE_LIBRO:
        raise HTTPException(status_code=400, detail="El archivo tiene que ser un libro REM .xlsm o .xlsx")

    # Un byte mas que el tope basta para saber si se paso, sin leer el resto.
    contenido = archivo.file.read(TAMANO_MAXIMO + 1)
    if len(contenido) > TAMANO_MAXIMO:
        raise HTTPException(status_code=413, detail=f"El archivo pesa más de {TAMANO_MAXIMO // (1024 * 1024)} MB")

    # El original se guarda tal cual y no se toca nunca mas (RN4). La fecha y la hora,
    # hasta el microsegundo, evitan que dos libros que se llaman igual se pisen; y se
    # crea en modo exclusivo, que falla en vez de sobrescribir si igual chocaran. Con
    # subidas en lote dos archivos de carpetas distintas pueden llamarse igual, y
    # sobrescribir uno dejaria a su carga apuntando al contenido del otro.
    CARPETA_DE_LIBROS.mkdir(parents=True, exist_ok=True)
    ruta = CARPETA_DE_LIBROS / f"{datetime.now(UTC).strftime('%Y%m%d-%H%M%S-%f')}-{nombre}"
    with ruta.open("xb") as destino:
        destino.write(contenido)

    rechazo = None
    try:
        with _UN_LIBRO_A_LA_VEZ:
            try:
                carga = guardar_libro(motor, LibroREM(ruta), quien.usuario, nombre_archivo=nombre)
            except (LibroRechazado, FuenteNoDisponible) as motivo:
                # FuenteNoDisponible: no es un libro de Excel que se pueda leer, no tiene la hoja
                # NOMBRE (no es un REM) o descomprimido pesa demasiado. Se guarda solo el texto:
                # si se guardara la excepcion, su traceback retendria el libro, y el
                # gc.collect() de abajo no lo soltaria.
                rechazo = str(motivo)
            # openpyxl deja ciclos de referencias entre el libro y sus hojas, y su memoria
            # vuelve recien cuando pasa el recolector de ciclos. Se le llama aqui, con el
            # candado tomado, para que la subida siguiente no abra su libro con este todavia
            # en memoria.
            gc.collect()
    except Exception:
        ruta.unlink(missing_ok=True)
        raise
    if rechazo is not None:
        ruta.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail=rechazo)

    en_segundo_plano.add_task(procesar_lo_pendiente)
    return {"carga": carga["id"], "anio": carga["anio"], "mes": carga["mes"], "estado": "recibida"}


@app.get("/libros", dependencies=PARA_LOS_LIBROS)
def libros():
    """Los libros subidos, del mas nuevo al mas viejo, con su estado."""
    with motor.connect() as conexion:
        return [dict(fila) for fila in repositorios.libros_guardados(conexion)]


# Las rutas de todos van antes que las de uno: si no, «archivados» se leeria como el
# numero de un libro.

@app.post("/libros/archivar-todos")
def archivar_todos_los_libros(quien: Usuario = Depends(exigir(MANEJAR_LIBROS))):
    """Archiva todos los libros de la lista, salvo los que se estan procesando."""
    return {"archivados": archivar_todos(motor, quien=quien.usuario)}


@app.delete("/libros/archivados")
def eliminar_los_archivados(quien: Usuario = Depends(exigir(MANEJAR_LIBROS))):
    """Elimina definitivamente todos los libros archivados, con sus cifras y sus archivos."""
    return {"eliminados": eliminar_archivados(motor, CARPETA_DE_LIBROS, quien=quien.usuario)}


@app.get("/libros/{carga_id}", dependencies=PARA_LOS_LIBROS)
def libro(carga_id: int):
    """Un libro con el detalle de lo que paso al procesarlo.

    Las mediciones solo existen una vez procesado, y el informe dice lo que se reviso:
    nada antes de procesarlo, y que nadie lo reviso si es de antes de la validacion.
    """
    with motor.connect() as conexion:
        filas = repositorios.libros_guardados(conexion, carga_id)
        if not filas:
            raise HTTPException(status_code=404, detail="No existe ese libro")
        respuesta = dict(filas[0])
        procesado = respuesta["estado"] in PROCESADAS
        respuesta["informe"] = informe_del_libro(conexion, carga_id, respuesta["estado"])
        respuesta["mediciones"] = (
            [dict(m) for m in repositorios.mediciones_de_la_carga(conexion, carga_id)]
            if procesado
            else []
        )
    return respuesta


@app.post("/libros/{carga_id}/reintentar")
def reintentar(carga_id: int, en_segundo_plano: BackgroundTasks, quien: Usuario = Depends(exigir(MANEJAR_LIBROS))):
    """Vuelve a poner en la cola un libro rechazado, sin tener que subirlo de nuevo."""
    try:
        reintentar_carga(motor, carga_id, quien=quien.usuario)
    except LibroRechazado as motivo:
        raise HTTPException(status_code=409, detail=str(motivo)) from motivo
    en_segundo_plano.add_task(procesar_lo_pendiente)
    return {"carga": carga_id, "estado": "recibida"}


@app.post("/libros/{carga_id}/archivar")
def archivar(carga_id: int, quien: Usuario = Depends(exigir(MANEJAR_LIBROS))):
    """Saca un libro de la lista sin borrar nada: no se procesa y sus cifras no cuentan."""
    try:
        archivar_libro(motor, carga_id, quien=quien.usuario)
    except LibroRechazado as motivo:
        raise HTTPException(status_code=409, detail=str(motivo)) from motivo
    return {"carga": carga_id, "archivada": True}


@app.post("/libros/{carga_id}/sacar-del-archivo")
def sacar_del_archivo(carga_id: int, en_segundo_plano: BackgroundTasks, quien: Usuario = Depends(exigir(MANEJAR_LIBROS))):
    """Devuelve un libro archivado a la lista. Si no se habia procesado, se procesa."""
    try:
        sacar_libro_del_archivo(motor, carga_id, quien=quien.usuario)
    except LibroRechazado as motivo:
        raise HTTPException(status_code=409, detail=str(motivo)) from motivo
    en_segundo_plano.add_task(procesar_lo_pendiente)
    return {"carga": carga_id, "archivada": False}


@app.delete("/libros/{carga_id}")
def eliminar(carga_id: int, quien: Usuario = Depends(exigir(MANEJAR_LIBROS))):
    """Elimina definitivamente un libro archivado: sus cifras, sus casillas y su archivo."""
    try:
        eliminar_libro(motor, carga_id, CARPETA_DE_LIBROS, quien=quien.usuario)
    except LibroRechazado as motivo:
        raise HTTPException(status_code=409, detail=str(motivo)) from motivo
    return {"eliminada": carga_id}


@app.post("/cargas/{carga_id}/recalcular")
def recalcular(carga_id: int, motivo: str = Body(embed=True), quien: Usuario = Depends(exigir(MANEJAR_LIBROS))):
    """Vuelve a calcular los indicadores de una carga, sin leer de nuevo el libro.

    Sirve cuando cambia la definicion o llega el denominador que faltaba. La medicion
    nueva no pisa a la anterior: la reemplaza dejando anotado el motivo (RN3), y las
    dos quedan en el historial.
    """
    if not motivo.strip():
        raise HTTPException(status_code=400, detail="Hay que decir por qué se recalcula")

    try:
        resultados = recalcular_carga(motor, carga_id, motivo.strip(), quien=quien.usuario)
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


# ---------------------------------------------------------------------------
# Las metas: las del catalogo llegan solas; estas rutas son para ponerlas a mano.
# ---------------------------------------------------------------------------

class MetaPedida(BaseModel):
    anio_normativo: int
    clase: str
    valor: Decimal | None = None
    fuente: str = Field(max_length=300)
    # La meta que quien edita veia como vigente, o nada si no habia ninguna.
    en_lugar_de: int | None = None


@app.get("/establecimientos", dependencies=PARA_VER)
def establecimientos():
    with motor.connect() as conexion:
        return [dict(fila) for fila in consultas.establecimientos(conexion)]


@app.get("/establecimientos/{establecimiento_id}/metas")
def metas(establecimiento_id: int, quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """Cada indicador del catalogo con la meta que hoy le rige a ese establecimiento."""
    with motor.connect() as conexion:
        if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
            raise HTTPException(status_code=404, detail="No existe ese establecimiento")
        filas = consultas.metas_del_establecimiento(conexion, establecimiento_id)

    return [como_se_responde(fila) for fila in los_suyos(quien, filas)]


@app.get("/establecimientos/{establecimiento_id}/metas/{codigo}")
def historial_de_la_meta(establecimiento_id: int, codigo: str, anio: int, quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """Todas las metas que tuvo un indicador, de la que rige a la primera."""
    with motor.connect() as conexion:
        _indicador_a_su_alcance(conexion, quien, codigo, anio)
        filas = consultas.historial_de_meta(conexion, establecimiento_id, codigo, anio)

    return [dict(fila) for fila in filas]


@app.post("/establecimientos/{establecimiento_id}/metas/{codigo}", status_code=201)
def poner_una_meta(
    establecimiento_id: int,
    codigo: str,
    pedido: MetaPedida,
    quien: Usuario = Depends(exigir(PONER_METAS)),
):
    """Pone una meta a mano. No pisa la anterior: la reemplaza, y la anterior queda."""
    try:
        with motor.begin() as conexion:
            # Como toda ruta que escribe sobre un indicador. Hoy ningun rol que ve solo su
            # unidad pone metas, pero si alguno llegara a tenerlo, no pondria las de otra.
            _indicador_a_su_alcance(conexion, quien, codigo, pedido.anio_normativo)
            nueva = poner_meta(
                conexion, establecimiento_id, codigo, pedido.anio_normativo,
                pedido.clase, pedido.valor, pedido.fuente, pedido.en_lugar_de,
                registrado_por=quien.usuario,
            )
    except NoExiste as motivo:
        raise HTTPException(status_code=404, detail=str(motivo)) from motivo
    except MetaQueCambio as motivo:
        raise HTTPException(status_code=409, detail=str(motivo)) from motivo
    except MetaRechazada as motivo:
        raise HTTPException(status_code=422, detail=str(motivo)) from motivo

    return {"meta": nueva}


# ---------------------------------------------------------------------------
# La poblacion por sexo y edad, que se escribe desde la pantalla.
# ---------------------------------------------------------------------------

class TramoEscrito(BaseModel):
    sexo: str
    desde: int
    # Sin hasta es «y mas».
    hasta: int | None = None
    cantidad: int


class PoblacionPedida(BaseModel):
    anio: int
    fuente: str = Field(max_length=300)
    tramos: list[TramoEscrito] = Field(max_length=400)
    # El documento que quien edita veia como vigente, o nada si no habia ninguno.
    en_lugar_de: int | None = None


@app.get("/establecimientos/{establecimiento_id}/poblacion", dependencies=PARA_VER)
def poblacion(establecimiento_id: int, anio: int):
    """La poblacion por sexo y edad que rige ese año, sus anteriores y la total.

    La total va al lado para compararla: si los tramos no suman lo mismo, puede faltar
    un tramo o sobrar un digito, y conviene verlo antes de que divida algo.
    """
    with motor.connect() as conexion:
        if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
            raise HTTPException(status_code=404, detail="No existe ese establecimiento")
        vigente = almacen_poblacion.vigente(conexion, establecimiento_id, anio)
        total = almacen_poblacion.total_vigente(conexion, establecimiento_id, anio)
        historial = almacen_poblacion.historial(conexion, establecimiento_id, anio)
        historial_del_total = almacen_poblacion.historial_del_total(conexion, establecimiento_id, anio)

    return {
        "anio": anio,
        "total_registrado": total["cantidad"] if total else None,
        # La total con su documento y su historial, que se pone aparte de los tramos.
        "total": None if total is None else dict(total),
        "historial_del_total": [dict(fila) for fila in historial_del_total],
        "vigente": None if vigente is None else {
            "id": vigente["id"],
            "fuente": vigente["fuente"],
            "registrado_por": vigente["registrado_por"],
            "registrado_en": vigente["registrado_en"],
            "tramos": [asdict(t) for t in vigente["tramos"]],
        },
        "historial": [dict(fila) for fila in historial],
    }


@app.post("/establecimientos/{establecimiento_id}/poblacion", status_code=201)
def poner_una_poblacion(
    establecimiento_id: int,
    pedido: PoblacionPedida,
    quien: Usuario = Depends(exigir(PONER_POBLACION)),
):
    """Guarda la poblacion por sexo y edad de un año. No pisa la anterior: la reemplaza."""
    tramos = [Tramo(t.sexo, t.desde, t.hasta, t.cantidad) for t in pedido.tramos]
    try:
        with motor.begin() as conexion:
            nuevo = poner_poblacion(
                conexion, establecimiento_id, pedido.anio, tramos, pedido.fuente,
                pedido.en_lugar_de, registrado_por=quien.usuario,
            )
    except NoExisteElEstablecimiento as motivo:
        raise HTTPException(status_code=404, detail=str(motivo)) from motivo
    except PoblacionQueCambio as motivo:
        raise HTTPException(status_code=409, detail=str(motivo)) from motivo
    except PoblacionRechazada as motivo:
        raise HTTPException(status_code=422, detail=str(motivo)) from motivo

    return {"poblacion": nuevo}


class PoblacionTotalPedida(BaseModel):
    anio: int
    cantidad: int
    fuente: str = Field(max_length=300)
    # La que quien la pone veia como vigente, o nada si no habia ninguna.
    en_lugar_de: int | None = None


@app.post("/establecimientos/{establecimiento_id}/poblacion-total", status_code=201)
def poner_la_poblacion_total(
    establecimiento_id: int,
    pedido: PoblacionTotalPedida,
    quien: Usuario = Depends(exigir(PONER_POBLACION)),
):
    """Guarda la poblacion total de un año. No pisa la anterior: la reemplaza."""
    try:
        with motor.begin() as conexion:
            nueva = poner_poblacion_total(
                conexion, establecimiento_id, pedido.anio, pedido.cantidad, pedido.fuente,
                pedido.en_lugar_de, registrado_por=quien.usuario,
            )
    except NoExisteElEstablecimiento as motivo:
        raise HTTPException(status_code=404, detail=str(motivo)) from motivo
    except PoblacionQueCambio as motivo:
        raise HTTPException(status_code=409, detail=str(motivo)) from motivo
    except PoblacionRechazada as motivo:
        raise HTTPException(status_code=422, detail=str(motivo)) from motivo

    return {"poblacion_total": nueva}


# ---------------------------------------------------------------------------
# Las plantillas de estructura y proceso: IAAPS-1, 2.1 y 2.2, anotadas por corte.
# ---------------------------------------------------------------------------

class AnotacionPedida(BaseModel):
    anio: int
    corte: int
    respuestas: dict[str, bool] = Field(max_length=200)
    fuente: str = Field(max_length=300)
    fecha_del_documento: date | None = None
    # La anotacion que quien anota veia como vigente, o nada si no habia ninguna.
    en_lugar_de: int | None = None


@app.get("/establecimientos/{establecimiento_id}/plantillas")
def plantillas(establecimiento_id: int, anio: int, quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """Cada indicador de plantilla del año, con su plantilla y lo anotado en cada corte."""
    with motor.connect() as conexion:
        if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
            raise HTTPException(status_code=404, detail="No existe ese establecimiento")
        visibles = _codigos_a_su_alcance(conexion, quien, anio)
        todas = plantillas_del_anio(conexion, establecimiento_id, anio)
    return todas if visibles is None else [p for p in todas if p["codigo"] in visibles]


@app.get("/establecimientos/{establecimiento_id}/indice", dependencies=PARA_EL_INDICE)
def indice(establecimiento_id: int, anio: int):
    """La nota IAAPS de cada corte del año, con lo que aporto cada indicador.

    Un corte cerrado viene como quedo al cerrarlo, con lo que cambio desde entonces; uno
    sin cerrar, con lo de hoy.
    """
    with motor.connect() as conexion:
        if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
            raise HTTPException(status_code=404, detail="No existe ese establecimiento")
        return indice_como_se_ve(conexion, establecimiento_id, anio, hoy_en_chile())


@app.get("/establecimientos/{establecimiento_id}/indice/{anio}/comparacion", dependencies=PARA_EL_INDICE)
def comparar_dos_anios(establecimiento_id: int, anio: int, con: int):
    """El indice de un año al lado del de otro, corte por corte (RF16).

    De cada indicador, su cifra en los dos años, si la receta era la misma y los
    compromisos que tuvo entre uno y otro.
    """
    with motor.connect() as conexion:
        if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
            raise HTTPException(status_code=404, detail="No existe ese establecimiento")
        try:
            return comparar(conexion, establecimiento_id, anio, con, hoy_en_chile())
        except ComparacionRechazada as motivo:
            raise HTTPException(status_code=422, detail=str(motivo)) from motivo


class CierrePedido(BaseModel):
    # Por que se cierra de nuevo. El primer cierre no lo lleva.
    motivo: str | None = Field(default=None, max_length=500)
    # El cierre que quien cierra veia como vigente, o nada si nadie lo habia cerrado.
    en_lugar_de: int | None = None


@app.post("/establecimientos/{establecimiento_id}/indice/{anio}/cortes/{corte}/cierre", status_code=201)
def cerrar_un_corte(
    establecimiento_id: int,
    anio: int,
    corte: int,
    pedido: CierrePedido,
    quien: Usuario = Depends(exigir(CERRAR_CORTES)),
):
    """Cierra un corte: deja fija la ficha de cada indicador con lo que se uso para juzgarlo."""
    try:
        with motor.begin() as conexion:
            cierre = cerrar_corte(
                conexion, establecimiento_id, anio, corte, hoy_en_chile(),
                quien=quien.usuario, motivo=pedido.motivo, en_lugar_de=pedido.en_lugar_de,
            )
    except NoExisteParaCerrar as motivo:
        raise HTTPException(status_code=404, detail=str(motivo)) from motivo
    except CierreQueCambio as motivo:
        raise HTTPException(status_code=409, detail=str(motivo)) from motivo
    except CierreRechazado as motivo:
        raise HTTPException(status_code=422, detail=str(motivo)) from motivo
    return {"cierre": cierre}


@app.get("/establecimientos/{establecimiento_id}/indice/{anio}/cortes/{corte}/cierres",
         dependencies=PARA_EL_INDICE)
def cierres_de_un_corte(establecimiento_id: int, anio: int, corte: int):
    """Los cierres de un corte, del vigente al primero."""
    with motor.connect() as conexion:
        if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
            raise HTTPException(status_code=404, detail="No existe ese establecimiento")
        return historial_de_cierres(conexion, establecimiento_id, anio, corte)


@app.get("/establecimientos/{establecimiento_id}/proyeccion")
def proyeccion(establecimiento_id: int, quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """Hacia donde va el año que corre: la cifra estimada al cierre de cada indicador.

    Es una estimacion, con el supuesto de que cada indicador sigue al ritmo que lleva. El
    veredicto sigue siendo el del ultimo corte terminado, en /estado-del-corte.
    """
    with motor.connect() as conexion:
        if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
            raise HTTPException(status_code=404, detail="No existe ese establecimiento")
        proyectada = proyeccion_del_anio(conexion, establecimiento_id, hoy_en_chile())
        if proyectada is None:
            return None
        visibles = _codigos_a_su_alcance(conexion, quien, proyectada["anio"])
    if visibles is not None:
        proyectada["indicadores"] = [i for i in proyectada["indicadores"] if i["codigo"] in visibles]
    return proyectada


@app.get("/establecimientos/{establecimiento_id}/estado-del-corte")
def estado_del_corte(establecimiento_id: int, anio: int | None = None, quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """Cada indicador del año con su estado en el ultimo corte terminado.

    Es el veredicto que muestran la lista de una familia y la ficha de un indicador, el
    mismo del cuadro sintesis y del indice. Sin anio, el año que corre.
    """
    with motor.connect() as conexion:
        if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
            raise HTTPException(status_code=404, detail="No existe ese establecimiento")
        estado = estado_en_el_corte(conexion, establecimiento_id, hoy_en_chile(), anio)
        if estado is None:
            raise HTTPException(status_code=404, detail="El catálogo todavía no tiene ningún año cargado")
        visibles = _codigos_a_su_alcance(conexion, quien, estado["anio"])
    if visibles is not None:
        estado["indicadores"] = [i for i in estado["indicadores"] if i["codigo"] in visibles]
        # Lo que cambio desde el cierre, tambien solo de lo suyo.
        if estado["cierre"]:
            estado["cierre"] = {
                **estado["cierre"],
                "cambios": [c for c in estado["cierre"]["cambios"] if c["codigo"] in visibles],
            }
    return estado


@app.get("/establecimientos/{establecimiento_id}/sintesis", dependencies=PARA_LA_SINTESIS)
def cuadro_sintesis(establecimiento_id: int, anio: int | None = None):
    """Cuantos indicadores de cada familia estan en cada estado, y las brechas mayores.

    Sin anio, el año que corre. No hay una cifra que resuma al establecimiento: eso es
    a proposito, y lo explica dominio/sintesis.py.
    """
    with motor.connect() as conexion:
        if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
            raise HTTPException(status_code=404, detail="No existe ese establecimiento")
        cuadro = sintesis(conexion, establecimiento_id, hoy_en_chile(), anio)
        if cuadro is None:
            raise HTTPException(status_code=404, detail="El catálogo todavía no tiene ningún año cargado")
        return cuadro


@app.get("/establecimientos/{establecimiento_id}/plantillas/{codigo}/{corte}")
def historial_de_la_plantilla(establecimiento_id: int, codigo: str, corte: int, anio: int, quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """Todas las anotaciones de un indicador en un corte, de la que rige a la primera."""
    with motor.connect() as conexion:
        _indicador_a_su_alcance(conexion, quien, codigo, anio)
        return [dict(fila) for fila in almacen_plantilla.historial(conexion, establecimiento_id, codigo, anio, corte)]


@app.post("/establecimientos/{establecimiento_id}/plantillas/{codigo}", status_code=201)
def anotar_una_plantilla(
    establecimiento_id: int,
    codigo: str,
    pedido: AnotacionPedida,
    quien: Usuario = Depends(exigir(ANOTAR_PLANTILLAS)),
):
    """Anota lo que dice un documento para un corte. No pisa la anotacion anterior."""
    try:
        with motor.begin() as conexion:
            _indicador_a_su_alcance(conexion, quien, codigo, pedido.anio)
            return anotar(
                conexion, establecimiento_id, codigo, pedido.anio, pedido.corte,
                pedido.respuestas, pedido.fuente, pedido.fecha_del_documento, pedido.en_lugar_de,
                registrado_por=quien.usuario,
            )
    except NoExisteParaLaPlantilla as motivo:
        raise HTTPException(status_code=404, detail=str(motivo)) from motivo
    except PlantillaQueCambio as motivo:
        raise HTTPException(status_code=409, detail=str(motivo)) from motivo
    except PlantillaRechazada as motivo:
        raise HTTPException(status_code=422, detail=str(motivo)) from motivo


@app.get("/mediciones/{medicion_id}/plantilla")
def plantilla_de_la_medicion(medicion_id: int, quien: Usuario = Depends(exigir(VER_INDICADORES))):
    """La anotacion de la que salio una medicion de plantilla, con lo que se respondio."""
    with motor.connect() as conexion:
        fila = consultas.ficha_de_medicion(conexion, medicion_id)
        if fila is None or fila["registro_de_plantilla_id"] is None:
            raise HTTPException(status_code=404, detail="Esa medición no sale de una plantilla")
        if not puede_ver(quien, fila["unidad"]):
            raise HTTPException(status_code=403, detail=DE_OTRA_UNIDAD)
        registro = almacen_plantilla.registro(conexion, fila["registro_de_plantilla_id"])
        # Con la receta con que se anoto: si la lista cambio despues, se lee con la suya.
        receta = almacen_catalogo.indicador_de_la_version(conexion, registro["definicion_id"])[1]
    puntos = {p.clave: p for p in receta.plantilla.los_puntos()}
    return {
        "medicion": medicion_id,
        "fuente": registro["fuente"],
        "fecha_del_documento": registro["fecha_del_documento"],
        "registrado_en": registro["registrado_en"],
        "pregunta": receta.plantilla.pregunta,
        "respuestas": [
            {
                "nombre": puntos[clave].nombre if clave in puntos else clave,
                "grupo": puntos[clave].grupo if clave in puntos else None,
                "cuenta": puntos[clave].cuenta if clave in puntos else False,
                "respuesta": respuesta,
            }
            for clave, respuesta in registro["respuestas"].items()
        ],
    }


# ---------------------------------------------------------------------------
# Compromisos de gestion y observaciones (RF12).
#
# Los ve la unidad del indicador y Dirección; un referente, solo los de su unidad, igual
# que sus indicadores. Los anota Gestión Estratégica.
# ---------------------------------------------------------------------------

class CompromisoPedidoEnLaRuta(BaseModel):
    codigo: str = Field(max_length=40)
    anio: int
    corte: int
    tipo: str = Field(max_length=20)
    # Un poco mas de lo que acepta el dominio, para que el que se pasa lea por que.
    descripcion: str = Field(max_length=4000)
    responsable: str | None = Field(default=None, max_length=400)
    plazo: date | None = None


class SeguimientoPedido(BaseModel):
    estado: str = Field(max_length=20)
    nota: str | None = Field(default=None, max_length=2000)


@app.get("/establecimientos/{establecimiento_id}/compromisos")
def compromisos(establecimiento_id: int, codigo: str | None = None, quien: Usuario = Depends(exigir(VER_COMPROMISOS))):
    """Los compromisos y observaciones del establecimiento, del mas nuevo al mas viejo.

    Con codigo, los de ese indicador. Cada uno con su seguimiento y si esta vencido.
    """
    with motor.connect() as conexion:
        if not almacen_catalogo.establecimiento_existe(conexion, establecimiento_id):
            raise HTTPException(status_code=404, detail="No existe ese establecimiento")
        filas = compromisos_del_establecimiento(conexion, establecimiento_id, hoy_en_chile(), codigo)
    return los_suyos(quien, filas)


@app.post("/establecimientos/{establecimiento_id}/compromisos", status_code=201)
def anotar_un_compromiso(
    establecimiento_id: int,
    pedido: CompromisoPedidoEnLaRuta,
    quien: Usuario = Depends(exigir(ANOTAR_COMPROMISOS)),
):
    """Anota un compromiso o una observacion sobre un indicador en un corte."""
    try:
        with motor.begin() as conexion:
            _indicador_a_su_alcance(conexion, quien, pedido.codigo, pedido.anio)
            compromiso_id = anotar_compromiso(
                conexion, establecimiento_id, pedido.codigo, pedido.anio, pedido.corte,
                CompromisoPedido(pedido.tipo, pedido.descripcion, pedido.responsable, pedido.plazo),
                hoy_en_chile(), quien=quien.usuario,
            )
    except NoExisteElCompromiso as motivo:
        raise HTTPException(status_code=404, detail=str(motivo)) from motivo
    except CompromisoRechazado as motivo:
        raise HTTPException(status_code=422, detail=str(motivo)) from motivo
    return {"id": compromiso_id}


@app.post("/compromisos/{compromiso_id}/seguimiento", status_code=201)
def seguir_un_compromiso(
    compromiso_id: int,
    pedido: SeguimientoPedido,
    quien: Usuario = Depends(exigir(ANOTAR_COMPROMISOS)),
):
    """Anota lo que paso con un compromiso. No cambia el compromiso: le suma un seguimiento."""
    try:
        with motor.begin() as conexion:
            compromiso = almacen_compromisos.uno(conexion, compromiso_id)
            if compromiso is None:
                raise HTTPException(status_code=404, detail="No existe ese compromiso")
            if not puede_ver(quien, compromiso["unidad"]):
                raise HTTPException(status_code=403, detail=DE_OTRA_UNIDAD)
            seguimiento_id = seguir_compromiso(conexion, compromiso_id, pedido.estado, pedido.nota, quien=quien.usuario)
    except NoExisteElCompromiso as motivo:
        raise HTTPException(status_code=404, detail=str(motivo)) from motivo
    except CompromisoRechazado as motivo:
        raise HTTPException(status_code=422, detail=str(motivo)) from motivo
    return {"id": seguimiento_id}


# ---------------------------------------------------------------------------
# Exportaciones (RF13) y bitacora de auditoria (RF15).
# ---------------------------------------------------------------------------

def _como_descarga(exportacion):
    return Response(
        content=exportacion.contenido,
        media_type=exportacion.tipo,
        headers={"Content-Disposition": f'attachment; filename="{exportacion.nombre}"'},
    )


@app.get("/establecimientos/{establecimiento_id}/sintesis/exportar")
def exportar_el_cuadro_sintesis(
    establecimiento_id: int,
    formato: Literal["xlsx", "csv"] = "xlsx",
    quien: Usuario = Depends(exigir(VER_SINTESIS)),
):
    """El cuadro sintesis como planilla. Queda en la bitacora quien lo exporto (RN9)."""
    try:
        with motor.begin() as conexion:
            exportacion = exportar_sintesis(conexion, establecimiento_id, hoy_en_chile(), formato, quien=quien.usuario)
    except NadaQueExportar as motivo:
        raise HTTPException(status_code=404, detail=str(motivo)) from motivo
    return _como_descarga(exportacion)


@app.get("/indicadores/{codigo}/exportar")
def exportar_un_indicador(
    codigo: str,
    establecimiento: int,
    formato: Literal["xlsx", "csv"] = "xlsx",
    quien: Usuario = Depends(exigir(VER_INDICADORES)),
):
    """Un indicador con su definicion, su estado en el corte y sus meses, como planilla."""
    try:
        with motor.begin() as conexion:
            anio = anio_a_mirar(conexion, hoy_en_chile())
            if anio is not None:
                _indicador_a_su_alcance(conexion, quien, codigo, anio)
            exportacion = exportar_indicador(
                conexion, codigo, establecimiento, hoy_en_chile(), formato, quien=quien.usuario
            )
    except NadaQueExportar as motivo:
        raise HTTPException(status_code=404, detail=str(motivo)) from motivo
    return _como_descarga(exportacion)


@app.get("/auditoria", dependencies=PARA_LA_AUDITORIA)
def la_bitacora(
    accion: str | None = None,
    usuario: str | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    antes_de: int | None = None,
):
    """Una pagina de la bitacora de auditoria, de lo mas nuevo a lo mas viejo."""
    with motor.connect() as conexion:
        return bitacora(conexion, accion, usuario, desde, hasta, antes_de)


@app.get("/auditoria/integridad", dependencies=PARA_LA_AUDITORIA)
def integridad_de_la_bitacora():
    """Si la bitacora sigue como se escribio: cuantos registros y el primero alterado."""
    with motor.connect() as conexion:
        return integridad(conexion)
