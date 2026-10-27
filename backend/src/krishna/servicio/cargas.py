# El paso a paso de una carga, en un solo lugar: registrar, guardar y validar las
# casillas, y calcular los indicadores.
#
# Aqui se abre la transaccion y se ordenan los pasos. La regla del indicador vive en
# dominio, el SQL en almacen y la lectura del Excel en ingesta. Lo llama el comando de
# terminal y lo va a llamar la pantalla: los dos hacen exactamente lo mismo.
#
# Cada paso queda en la bitacora de auditoria (RF15), al final de su misma transaccion:
# si el paso se deshace, su registro tambien. quien es el usuario que lo pidio; lo que
# hace la cola sola —procesar, rechazar— lo firma «sistema».

import itertools
import json
import logging
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from sqlalchemy.exc import IntegrityError

from krishna.almacen import auditoria
from krishna.almacen import poblacion as almacen_poblacion
from krishna.almacen import repositorios
from krishna.comun.errores import FuenteNoDisponible
from krishna.dominio import auditoria as acciones
from krishna.dominio.catalogo import (
    DENOMINADOR_DEL_REM,
    POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
    POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR,
)
from krishna.dominio.motor import (
    Definicion,
    ParteDelNumerador,
    ParteSinCasillas,
    calcular,
    corte_iaaps,
)
from krishna.dominio.poblacion import TramoPedido, poblacion_del_tramo
from krishna.dominio.puertos import Seccion, SeccionNoEncontrada
from krishna.ingesta.excel import nombre_de_celda
from krishna.ingesta.validar import es_numero, validar_casillas

MESES = [
    "ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO",
    "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE",
]


class LibroRechazado(Exception):
    """El libro no se puede cargar, por una razon que hay que contarle a quien lo subio."""


@dataclass(frozen=True)
class ResultadoDeCarga:
    """Todo lo que hay que contar despues de cargar un libro."""

    carga: dict
    casillas: int
    informe: list[str]
    mediciones: list[dict]


def registrar_carga(conexion, fuente, usuario, nombre_archivo=None):
    """Busca de quien es y de que mes lo que trae la fuente, y anota la carga.

    usuario queda anotado como responsable de la carga: "pantalla" cuando el libro
    llega por la web, y el usuario del sistema cuando lo sube el comando.
    """
    identidad = fuente.identidad()
    anio = identidad["anio"]
    nombre_mes = str(identidad["mes"] or "").strip().upper()
    if nombre_mes not in MESES:
        raise LibroRechazado(f"La hoja NOMBRE no dice un mes válido: {identidad['mes']!r}")
    mes = MESES.index(nombre_mes) + 1

    establecimiento_id = repositorios.establecimiento_por_deis(conexion, identidad["codigo_deis"])
    if establecimiento_id is None:
        raise LibroRechazado(f"No existe un establecimiento con código DEIS {identidad['codigo_deis']!r}")

    codigo_serie = identidad.get("serie")
    if codigo_serie is None:
        raise LibroRechazado(
            "No se reconoce de qué serie del REM es este libro: sus hojas no se llaman como las"
            " de la serie A (A01, A02…) ni como las de la P (P1, P2…)."
        )
    serie = repositorios.serie_del_anio(conexion, codigo_serie, anio)
    if serie is None:
        raise LibroRechazado(f"No hay formato de la serie {codigo_serie} registrado para {anio}")
    serie_id = serie["id"]

    # La serie P se informa a junio y a diciembre: un libro P de marzo no es un libro que
    # el Ministerio pida, y sus cifras se tomarian por las de un corte que no existe.
    if serie["meses"] and mes not in serie["meses"]:
        cuando = " y ".join(MESES[m - 1].lower() for m in sorted(serie["meses"]))
        raise LibroRechazado(
            f"La serie {codigo_serie} se informa en {cuando}, y este libro dice {nombre_mes.lower()}."
        )

    huella = fuente.huella()
    repetida = repositorios.carga_con_la_misma_huella(conexion, huella)
    if repetida is not None:
        archivada = repositorios.carga(conexion, repetida)["archivada_en"] is not None
        raise LibroRechazado(
            f"Este mismo archivo ya se cargó antes: es la carga {repetida}"
            + (", que está archivada. Para subirlo de nuevo hay que eliminarla definitivamente."
               if archivada else "")
        )

    periodo_id = repositorios.periodo(conexion, anio, mes)
    carga_id = repositorios.anotar_carga(
        conexion,
        establecimiento_id=establecimiento_id,
        serie_id=serie_id,
        periodo_id=periodo_id,
        ruta=fuente.origen(),
        huella=huella,
        usuario=usuario,
        version=str(identidad.get("version")),
        nombre_archivo=nombre_archivo,
    )

    return {
        "id": carga_id,
        "establecimiento_id": establecimiento_id,
        "serie_id": serie_id,
        "serie": codigo_serie,
        "periodo_id": periodo_id,
        "anio": anio,
        "mes": mes,
    }


def guardar_casillas(conexion, fuente, carga):
    """Guarda y valida las casillas de cada seccion registrada para la serie. Devuelve cuantas.

    Las casillas se le piden a la fuente, sea un libro Excel o cualquier otra cosa que
    cumpla el puerto. Cada casilla que incumple una regla deja una observacion, y al
    final la carga queda validada o en cuarentena.
    """
    guardadas = 0
    bloqueantes = 0
    for seccion in repositorios.secciones_de_la_serie(conexion, carga["serie_id"]):
        pedida = Seccion(
            hoja=seccion.hoja,
            fila_marcador=seccion.fila_marcador,
            filas_encabezado=seccion.filas_encabezado,
            niveles_encabezado=seccion.niveles_encabezado,
            columna_etiquetas=seccion.columna_etiquetas,
            primera_fila_dato=seccion.primera_fila_dato,
            dimensiones_de_fila=seccion.dimensiones_de_fila,
        )
        try:
            casillas = fuente.casillas_de(pedida)
        except SeccionNoEncontrada as falta:
            raise LibroRechazado(str(falta)) from falta

        observaciones = validar_casillas(casillas)

        # Lo que no es cifra se guarda como NULL, porque la columna es numerica: el
        # libro original no se toca (RN4) y la observacion conserva el valor tal cual.
        repositorios.guardar_celdas(conexion, [
            {
                "carga": carga["id"],
                "seccion": seccion.id,
                "fila": c["fila"],
                "columna": c["columna"],
                "etiqueta": c["etiqueta_fila"],
                "ruta_fila": (
                    json.dumps(c["ruta_fila"])
                    if c.get("ruta_fila") is not None
                    else None
                ),
                "encabezado": json.dumps(c["encabezado"]),
                "valor": c["valor"] if es_numero(c["valor"]) else None,
            }
            for c in casillas
        ])
        repositorios.guardar_observaciones(conexion, [
            {
                "carga": carga["id"],
                "seccion": seccion.id,
                "fila": casillas[o["posicion"]]["fila"],
                "columna": casillas[o["posicion"]]["columna"],
                "etiqueta": casillas[o["posicion"]]["etiqueta_fila"],
                "regla": o["regla"],
                "severidad": o["severidad"],
                "mensaje": o["mensaje"],
                "valor_encontrado": o["valor_encontrado"],
            }
            for o in observaciones
        ])

        guardadas += len(casillas)
        bloqueantes += sum(1 for o in observaciones if o["severidad"] == "bloqueante")

    repositorios.marcar_estado_de_carga(
        conexion, carga["id"], "en_cuarentena" if bloqueantes else "validada"
    )
    return guardadas


def cantidad(numero, singular, plural=None):
    """'1 advertencia', '3 advertencias'."""
    return f"{numero} {singular if numero == 1 else plural or singular + 's'}"


# Las cargas de antes del 14 de septiembre de 2026 se procesaron sin validar: el codigo
# de entonces guardaba las casillas y calculaba, pero no las revisaba. La migracion
# 7e3a9c1d4b52 cuenta como se reconocen.
SIN_VALIDAR = "sin_validar"

# Las que ya tienen casillas y mediciones, revisadas o no.
PROCESADAS = ("validada", "en_cuarentena", SIN_VALIDAR)


def informe_del_libro(conexion, carga_id, estado):
    """Lo que se puede decir de la revision de un libro, segun en que quedo.

    Antes de procesarlo no hay nada que decir: «sin observaciones» seria afirmar algo
    que nadie reviso. Por lo mismo, de uno sin validar se dice eso y no que salio limpio.
    """
    if estado == SIN_VALIDAR:
        return [
            "Sin validar: se cargó antes de que existiera la validación, así que nadie"
            " revisó sus casillas."
        ]
    if estado not in PROCESADAS:
        return []
    return informe_de_validacion(conexion, carga_id)


def informe_de_validacion(conexion, carga_id, maximo_por_seccion=10):
    """Las lineas del informe de observaciones de una carga, agrupadas por seccion."""
    filas = repositorios.observaciones_de_la_carga(conexion, carga_id)
    if not filas:
        return ["Validación: sin observaciones."]

    bloqueantes = sum(1 for f in filas if f.severidad == "bloqueante")
    if bloqueantes:
        lineas = [f"Validación: {cantidad(bloqueantes, 'bloqueante')} y"
                  f" {cantidad(len(filas) - bloqueantes, 'advertencia')}. La carga queda en cuarentena."]
    else:
        lineas = [f"Validación: {cantidad(len(filas), 'advertencia')}."]

    for (hoja, codigo), grupo in itertools.groupby(filas, key=lambda f: (f.hoja, f.codigo)):
        grupo = list(grupo)
        lineas.append(f"  {hoja} sección {codigo}: {cantidad(len(grupo), 'observación', 'observaciones')}")
        for f in grupo[:maximo_por_seccion]:
            lineas.append(
                f"    {nombre_de_celda(f.fila, f.columna)} ({f.etiqueta_fila}), {f.severidad}:"
                f" {f.mensaje} Dice {f.valor_encontrado!r}."
            )
        if len(grupo) > maximo_por_seccion:
            lineas.append(f"    y {len(grupo) - maximo_por_seccion} más")
    return lineas


def _poblacion_del_tramo(conexion, carga, pedido):
    """La poblacion del tramo que pide una receta, y si no se puede, por que.

    Es la del año anterior, igual que la poblacion total: la validada en el corte de
    FONASA de un año es la que rige al siguiente.
    """
    anio = carga["anio"] - 1
    documento = almacen_poblacion.vigente(conexion, carga["establecimiento_id"], anio)
    if documento is None:
        return None, f"No hay población por sexo y edad de {anio}."
    cantidad = poblacion_del_tramo(documento["tramos"], pedido)
    if cantidad is None:
        return None, (
            f"La población por sexo y edad de {anio} no permite separar el tramo de"
            f" {pedido.como_se_lee()}."
        )
    return Decimal(cantidad), None


def calcular_mediciones(conexion, carga, motivo=None):
    """Calcula cada indicador que usa secciones de esta serie, con su linaje.

    Si ya hay una medicion vigente del mismo indicador para el mismo CESFAM y
    periodo, la nueva la reemplaza y anota el motivo. La anterior no se toca.
    """
    # Las secciones con observaciones bloqueantes no se usan: sus indicadores no se
    # calculan, y la medicion vigente sigue publicada hasta que llegue un libro corregido.
    bloqueadas = repositorios.secciones_bloqueadas(conexion, carga["id"])

    resultados = []
    for receta in repositorios.recetas_de_la_serie(conexion, carga["serie_id"]):
        partes = repositorios.partes_del_numerador(conexion, receta.id)
        partes_denominador = repositorios.partes_del_denominador(
            conexion, receta.id
        )

        afectadas = [
            f"{p.hoja} {p.codigo}"
            for p in partes + partes_denominador
            if p.seccion_id in bloqueadas
        ]

        if afectadas:
            resultados.append({
                "codigo": receta.codigo,
                "omitida": True,
                "secciones": afectadas,
            })
            continue

        # Aca solo se buscan los datos necesarios para la receta.
        # Sumar el numerador y calcular el valor final es responsabilidad del dominio.
        casillas_por_parte = [
            ParteDelNumerador(
                parte.hoja,
                parte.codigo,
                repositorios.valores_de_la_parte(conexion, carga["id"], parte),
            )
            for parte in partes
        ]

        especificacion = receta.especificacion
        denominador = None
        por_que_falta = None
        fuente_denominador = especificacion.get("denominador_fuente")

        if fuente_denominador == POBLACION_INSCRITA_DEL_ANIO_ANTERIOR:
            denominador = repositorios.poblacion_inscrita_validada(
                conexion, carga["establecimiento_id"], carga["anio"] - 1
            )

        elif fuente_denominador == POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR:
            denominador, por_que_falta = _poblacion_del_tramo(
                conexion, carga, TramoPedido(**especificacion["tramo_de_poblacion"])
            )

        elif fuente_denominador == DENOMINADOR_DEL_REM:
            denominador = Decimal(0)


            for parte in partes_denominador:
                valores = repositorios.valores_de_la_parte(
                    conexion, carga["id"], parte
                )

                if not valores:
                    raise LibroRechazado(
                        f"La carga {carga['id']} no tiene casillas de "
                        f"{parte.hoja} sección {parte.codigo} para el "
                        f"denominador de {receta.codigo} versión {receta.version}."
                    )
                denominador += sum(
                    (valor for valor in valores if valor is not None),
                    Decimal(0),
                )

        definicion = Definicion(
            codigo=receta.codigo,
            version=receta.version,
            factor=receta.factor,
            denominador=especificacion["denominador"],
            advertencia=especificacion.get("advertencia"),
        )
        try:
            calculada = calcular(
                definicion, casillas_por_parte, denominador, carga["anio"] - 1, por_que_falta
            )
        except ParteSinCasillas as falta:
            # El dominio solo sabe que la parte llego vacia. Que eso pasa porque la
            # seccion se agrego al catalogo despues de guardar la carga es cosa de aca.
            raise LibroRechazado(
                f"La carga {carga['id']} no tiene casillas de {falta.hoja} sección {falta.seccion}"
                f" que coincidan con {receta.codigo} versión {receta.version}. Si la sección se"
                " agregó al catálogo después de guardar la carga, hay que cargar el libro de nuevo."
            ) from falta

        vigente = repositorios.medicion_vigente(
            conexion, receta.codigo, receta.anio_normativo,
            carga["establecimiento_id"], carga["periodo_id"],
        )
        motivo_reemplazo = None
        if vigente is not None:
            motivo_reemplazo = motivo or f"Nueva carga del periodo (carga {carga['id']})"

        medicion_id = repositorios.anotar_medicion(conexion, {
            "carga": carga["id"],
            "definicion": receta.id,
            "version": receta.version,
            "establecimiento": carga["establecimiento_id"],
            "periodo": carga["periodo_id"],
            "corte": corte_iaaps(carga["mes"]),
            "numerador": calculada.numerador,
            "denominador": calculada.denominador,
            "valor": calculada.valor,
            "no_calculable": calculada.no_calculable,
            "causa": calculada.causa_no_calculable,
            "reemplaza_a": vigente,
            "motivo_reemplazo": motivo_reemplazo,
        })

        anotadas_numerador = sum(
            repositorios.anotar_linaje(
                conexion,
                medicion_id,
                carga["id"],
                parte,
                "numerador",
            )
            for parte in partes
        )

        anotadas_denominador = 0

        if fuente_denominador == DENOMINADOR_DEL_REM:
            anotadas_denominador = sum(
                repositorios.anotar_linaje(
                    conexion,
                    medicion_id,
                    carga["id"],
                    parte,
                    "denominador",
                )
                for parte in partes_denominador
            )

        anotadas = anotadas_numerador + anotadas_denominador

        resultados.append({
            "codigo": receta.codigo,
            "medicion": medicion_id,
            "numerador": calculada.numerador,
            "denominador": calculada.denominador,
            "valor": calculada.valor,
            "linaje": anotadas,
            "reemplaza_a": vigente,
        })

    return resultados


# ---------------------------------------------------------------------------
# Guardar ahora, procesar despues.
# ---------------------------------------------------------------------------
#
# Subir un libro y procesarlo son dos pasos. Guardar abre solo la hoja NOMBRE —de
# quien es y de que mes—, revisa lo que se puede revisar sin leer casillas, y anota la
# carga como recibida: tarda menos de un segundo. Procesar lee las casillas, las
# valida y calcula los indicadores, y lo hace el servicio despues, de a uno y en orden
# de llegada, aunque quien subio el libro ya haya cerrado la pestaña.
#
# De a uno a proposito. La busqueda de la medicion vigente y el INSERT que la
# reemplaza no estan protegidos contra dos cargas simultaneas del mismo mes, que
# podrian dejar dos mediciones vigentes del mismo periodo. Un candado de la base
# asegura que haya un solo procesador.
#
# Este modulo sigue sin saber de que esta hecha la fuente (RNF08). Para volver a abrir
# un libro guardado, quien llama le pasa abrir_fuente: recibe donde quedo guardado y
# devuelve algo que cumpla el puerto FuenteDeCasillas.

log = logging.getLogger(__name__)

# El numero con que el procesador se reconoce en la base. Es arbitrario; lo que importa
# es que sea siempre el mismo.
CANDADO_DEL_PROCESADOR = 20261017


class ProcesadoRechazado(LibroRechazado):
    """El libro se guardo, pero no se pudo procesar.

    A diferencia de un rechazo al guardar, aqui el libro ya esta en disco y su carga
    queda anotada como rechazada, con el motivo. carga_id dice cual.
    """

    def __init__(self, carga_id, motivo):
        self.carga_id = carga_id
        super().__init__(motivo)


def guardar_libro(motor, fuente, usuario, nombre_archivo=None):
    """Anota la carga como recibida, sin leer ni una casilla. Devuelve la carga.

    Los rechazos que no necesitan leer casillas —mes invalido, establecimiento
    desconocido, formato de la serie que no existe, el mismo archivo otra vez— pasan
    aqui y no dejan nada, igual que antes.
    """
    try:
        with motor.begin() as conexion:
            carga = registrar_carga(conexion, fuente, usuario, nombre_archivo)
            auditoria.anotar(
                conexion, usuario, acciones.LIBRO_SUBIDO, f"carga:{carga['id']}",
                {**_del_mes(carga), "archivo": nombre_archivo},
            )
            return carga
    except IntegrityError as choque:
        # La base tiene una huella unica por carga. Si dos cargas del mismo archivo
        # llegan a la vez, la consulta previa no alcanza a ver a la otra y es la base
        # la que frena a la segunda.
        raise LibroRechazado("Este mismo archivo se está cargando o ya se cargó.") from choque


def _del_mes(carga):
    """El año, el mes y la serie de una carga, para el detalle de la bitacora."""
    return {"anio": carga["anio"], "mes": carga["mes"], "serie": carga["serie"]} if carga else {}


def _publicadas(resultados):
    """Las cifras que dejo publicadas un calculo, y las que no se calcularon."""
    return {
        "publicadas": [
            {"codigo": r["codigo"], "medicion": r["medicion"], "valor": r["valor"]}
            for r in resultados
            if not r.get("omitida")
        ],
        "omitidas": [r["codigo"] for r in resultados if r.get("omitida")],
    }


def _rechazar(motor, carga_id, motivo):
    with motor.begin() as conexion:
        repositorios.marcar_rechazada(conexion, carga_id, motivo)
        auditoria.anotar(
            conexion, acciones.SISTEMA, acciones.LIBRO_RECHAZADO, f"carga:{carga_id}",
            {**_del_mes(repositorios.carga(conexion, carga_id)), "motivo": motivo},
        )


def procesar_carga(motor, carga_id, abrir_fuente):
    """Lee, valida y calcula una carga guardada. Devuelve lo que paso.

    Todo va en una transaccion: si algo falla a la mitad no queda ninguna casilla ni
    medicion, y la carga queda rechazada con su motivo. El libro sigue en disco.

    Solo procesa una carga recibida o que se esta procesando. Procesar dos veces la
    misma intentaria guardar sus casillas de nuevo, y el choque la dejaria rechazada
    aunque estuviera bien.
    """
    with motor.connect() as conexion:
        carga = repositorios.carga(conexion, carga_id)
    if carga is None:
        raise LibroRechazado(f"No existe la carga {carga_id}.")
    if carga["estado"] not in ("recibida", "procesando"):
        raise LibroRechazado(f"La carga {carga_id} ya se procesó: está {carga['estado']}.")
    if carga["archivada_en"] is not None:
        raise LibroRechazado(f"La carga {carga_id} está archivada: no se procesa.")

    carga = dict(carga)
    try:
        fuente = abrir_fuente(carga["archivo_ruta"])
        with motor.begin() as conexion:
            casillas = guardar_casillas(conexion, fuente, carga)
            informe = informe_de_validacion(conexion, carga_id)
            mediciones = calcular_mediciones(conexion, carga)
            auditoria.anotar(
                conexion, acciones.SISTEMA, acciones.LIBRO_PROCESADO, f"carga:{carga_id}",
                {**_del_mes(carga), "casillas": casillas, **_publicadas(mediciones)},
            )
    except (LibroRechazado, FuenteNoDisponible) as motivo:
        _rechazar(motor, carga_id, str(motivo))
        raise ProcesadoRechazado(carga_id, str(motivo)) from motivo
    except Exception as falla:
        # Un error que nadie previo tambien termina en un rechazo con motivo, y no en
        # una carga que se reintenta para siempre. El detalle completo va al registro
        # del servicio, que es donde se busca.
        log.exception("No se pudo procesar la carga %s", carga_id)
        motivo = f"No se pudo leer el libro ({type(falla).__name__}: {falla})."
        _rechazar(motor, carga_id, motivo)
        raise ProcesadoRechazado(carga_id, motivo) from falla

    return ResultadoDeCarga(carga=carga, casillas=casillas, informe=informe, mediciones=mediciones)


def procesar_pendientes(motor, abrir_fuente):
    """Procesa las cargas recibidas, de la mas antigua a la mas nueva. Devuelve cuantas.

    Si otro procesador ya esta trabajando, sale sin hacer nada: ese va a recoger lo que
    se haya guardado mientras tanto, porque vuelve a buscar despues de cada una. Un
    libro rechazado no detiene la cola.
    """
    with motor.connect() as candado:
        if not repositorios.tomar_candado(candado, CANDADO_DEL_PROCESADOR):
            return 0
        try:
            hechas = 0
            while True:
                with motor.begin() as conexion:
                    carga_id = repositorios.tomar_la_siguiente(conexion)
                if carga_id is None:
                    return hechas
                try:
                    procesar_carga(motor, carga_id, abrir_fuente)
                except LibroRechazado:
                    pass  # quedo rechazada con su motivo; se sigue con la siguiente
                hechas += 1
        finally:
            repositorios.soltar_candado(candado, CANDADO_DEL_PROCESADOR)


def reintentar_carga(motor, carga_id, *, quien):
    """Devuelve una carga rechazada a la cola, para volver a procesarla.

    Sirve cuando la falla era del catalogo —una seccion que faltaba declarar— y ya se
    corrigio: el libro ya esta guardado y no hace falta volver a subirlo.
    """
    with motor.begin() as conexion:
        if not repositorios.volver_a_recibida(conexion, carga_id):
            raise LibroRechazado("Solo se puede reintentar un libro rechazado.")
        auditoria.anotar(
            conexion, quien, acciones.LIBRO_REINTENTADO, f"carga:{carga_id}",
            _del_mes(repositorios.carga(conexion, carga_id)),
        )


# ---------------------------------------------------------------------------
# Archivar y eliminar.
#
# Archivar saca un libro de la lista sin borrar nada: no se procesa, no se reintenta y
# sus cifras dejan de contar. Se puede sacar del archivo. Eliminar si borra —las
# casillas, las mediciones y el archivo— y solo se puede con un libro archivado: son
# dos pasos a proposito, para que nadie borre un mes de un solo clic.
# ---------------------------------------------------------------------------

def archivar_libro(motor, carga_id, *, quien):
    with motor.begin() as conexion:
        carga = repositorios.carga(conexion, carga_id)
        if carga is None:
            raise LibroRechazado(f"No existe la carga {carga_id}.")
        if carga["archivada_en"] is not None:
            raise LibroRechazado("Ese libro ya está archivado.")
        if not repositorios.archivar(conexion, carga_id):
            raise LibroRechazado("Ese libro se está procesando: se puede archivar cuando termine.")
        auditoria.anotar(conexion, quien, acciones.LIBRO_ARCHIVADO, f"carga:{carga_id}", _del_mes(carga))


def archivar_todos(motor, *, quien):
    """Archiva todos los libros de la lista. Devuelve cuantos.

    Los que se estan procesando se quedan: se pueden archivar cuando terminen.
    """
    with motor.begin() as conexion:
        cuantos = repositorios.archivar_todas(conexion)
        if cuantos:
            auditoria.anotar(conexion, quien, acciones.LIBROS_ARCHIVADOS, "libros", {"cuantos": cuantos})
        return cuantos


def sacar_libro_del_archivo(motor, carga_id, *, quien):
    """Devuelve un libro archivado a la lista. Si no se habia procesado, vuelve a la cola."""
    with motor.begin() as conexion:
        if not repositorios.sacar_del_archivo(conexion, carga_id):
            raise LibroRechazado("Solo se puede sacar del archivo un libro archivado.")
        auditoria.anotar(
            conexion, quien, acciones.LIBRO_DEVUELTO, f"carga:{carga_id}",
            _del_mes(repositorios.carga(conexion, carga_id)),
        )


def _borrar_archivo(ruta, carpeta):
    """Borra el archivo de un libro, solo si vive en la carpeta de los libros.

    Un libro cargado por terminal guarda la ruta del archivo original, que es del
    computador de quien lo cargo: ese no se toca. Uno anotado desde otro computador
    ni siquiera existe aqui.
    """
    archivo = Path(ruta).resolve()
    if carpeta.resolve() in archivo.parents and archivo.is_file():
        archivo.unlink()


def _eliminar(conexion, carga_id):
    """Elimina una carga archivada. Devuelve la ruta de su archivo y su mes, o None si no
    estaba archivada."""
    del_mes = _del_mes(repositorios.carga(conexion, carga_id))
    ruta = repositorios.eliminar(conexion, carga_id)
    return None if ruta is None else (ruta, del_mes)


def eliminar_libro(motor, carga_id, carpeta, *, quien):
    """Elimina definitivamente un libro archivado: sus cifras, sus casillas y su archivo."""
    with motor.begin() as conexion:
        eliminada = _eliminar(conexion, carga_id)
        if eliminada is not None:
            auditoria.anotar(conexion, quien, acciones.LIBRO_ELIMINADO, f"carga:{carga_id}", eliminada[1])
    if eliminada is None:
        raise LibroRechazado("Solo se puede eliminar un libro archivado.")
    _borrar_archivo(eliminada[0], carpeta)


def eliminar_archivados(motor, carpeta, *, quien):
    """Elimina definitivamente todos los libros archivados. Devuelve cuantos."""
    with motor.begin() as conexion:
        eliminadas = {carga_id: _eliminar(conexion, carga_id) for carga_id in repositorios.archivadas(conexion)}
        # La bitacora va despues de borrar todo: su candado queda tomado hasta el final
        # de la transaccion, y asi no lo retiene mientras todavia se esta borrando.
        for carga_id, (_ruta, del_mes) in eliminadas.items():
            auditoria.anotar(conexion, quien, acciones.LIBRO_ELIMINADO, f"carga:{carga_id}", del_mes)
    for ruta, _ in eliminadas.values():
        _borrar_archivo(ruta, carpeta)
    return len(eliminadas)


def soltar_al_arrancar(motor):
    """Devuelve a la cola las cargas que quedaron procesando si el servicio se cayo."""
    with motor.begin() as conexion:
        return repositorios.soltar_las_que_quedaron_procesando(conexion)


def cargar_libro(motor, fuente, usuario):
    """Guarda y procesa un libro de una vez, como lo hace el comando de terminal.

    Es lo mismo que hace el servicio, pero sin esperar turno: quien lo corre quiere ver
    el resultado ahi mismo. La fuente ya esta abierta, asi que se reusa.
    """
    carga = guardar_libro(motor, fuente, usuario)
    return procesar_carga(motor, carga["id"], lambda _ruta: fuente)


def recalcular_carga(motor, carga_id, motivo, *, quien):
    """Vuelve a calcular las mediciones de una carga ya guardada, sin leer el Excel.

    La transaccion se abre aqui, igual que en cargar_libro: si algo falla, no queda
    una medicion nueva sin su linaje. Cada medicion reemplaza a la vigente y deja
    anotado el motivo (RN3).
    """
    with motor.begin() as conexion:
        carga = repositorios.carga(conexion, carga_id)
        if carga is None:
            raise LibroRechazado(f"No existe la carga {carga_id}.")
        # Sus cifras nuevas quedarian tan escondidas como las de ahora.
        if carga["archivada_en"] is not None:
            raise LibroRechazado(f"La carga {carga_id} está archivada: sácala del archivo para recalcularla.")
        resultados = calcular_mediciones(conexion, dict(carga), motivo)
        auditoria.anotar(
            conexion, quien, acciones.MEDICIONES_RECALCULADAS, f"carga:{carga_id}",
            {**_del_mes(carga), "motivo": motivo, **_publicadas(resultados)},
        )
        return resultados


def describir(resultado):
    """Una linea que cuenta que paso con una medicion."""
    r = resultado
    if r.get("omitida"):
        return (
            f"  {r['codigo']}: no se calculó, hay observaciones bloqueantes en {', '.join(r['secciones'])}."
            " La medición vigente sigue publicada."
        )
    if r["valor"] is None:
        texto_valor = "no calculable"
    else:
        texto_valor = f"valor {r['valor']:.2f} ({r['numerador']} / {r['denominador']})"
    texto = f"  {r['codigo']}: medición {r['medicion']}, {texto_valor}, {r['linaje']} casillas de linaje"
    if r["reemplaza_a"] is not None:
        texto += f", reemplaza a la medición {r['reemplaza_a']}"
    return texto + "."
