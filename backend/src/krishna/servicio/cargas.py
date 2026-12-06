# El paso a paso de una carga, en un solo lugar: registrar, guardar y validar las
# casillas, y calcular los indicadores.
#
# Aqui se abren las transacciones, se ordenan los pasos y se juntan los datos de cada
# indicador: sus casillas y la poblacion por la que divide. El SQL vive en almacen, la
# lectura del Excel en ingesta y la cuenta —sumar, dividir y decir si no se puede
# calcular— en dominio (motor.calcular). El denominador se arma aqui: la poblacion del
# año anterior, con su prevalencia si la receta la pide, mas las partes del REM que lo
# componen (_poblacion, calcular_mediciones y calcular_cruzadas); motor.calcular lo
# recibe hecho. En los indicadores que juntan dos series, parte
# de la regla vive aqui y no en dominio: de que libro sale cada parte, como se lleva la
# foto de la serie P mes a mes y que pasa si falta un libro (_termino y calcular_cruzadas).
#
# La pantalla y la terminal no hacen lo mismo. La pantalla guarda el libro
# (guardar_libro) y la cola del servicio lo procesa despues, de a uno y con un candado
# de la base (procesar_pendientes). La terminal guarda y procesa de una vez
# (cargar_libro), sin esperar turno ni tomar ese candado.
#
# Cada paso queda en la bitacora de auditoria (RF15), al final de su misma transaccion:
# si el paso se deshace, su registro tambien. Lo que pide una persona —subir,
# reintentar, archivar, sacar del archivo, eliminar, recalcular— lo firma ella.
# Procesar y rechazar los firma «sistema», tambien cuando el libro se carga por terminal.

import itertools
import json
import logging
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from krishna.almacen import auditoria
from krishna.almacen import poblacion as almacen_poblacion
from krishna.almacen import repositorios
from krishna.comun.errores import ErrorDeDominio, FuenteNoDisponible
from krishna.dominio import auditoria as acciones
from krishna.dominio.catalogo import (
    DENOMINADOR_DEL_REM,
    POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
    POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR,
    RESTA,
)
from krishna.dominio.motor import (
    Definicion,
    Medicion,
    ParteDelNumerador,
    ParteSinCasillas,
    calcular,
    corte_iaaps,
    foto_del_mes,
    meses_desde_la_foto,
    sumar,
)
from krishna.dominio.poblacion import Prevalencia, TramoPedido, esperados, poblacion_del_tramo
from krishna.dominio.puertos import Seccion, SeccionNoEncontrada
from krishna.ingesta.excel import nombre_de_celda
from krishna.ingesta.validar import es_numero, validar_casillas

MESES = [
    "ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO",
    "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE",
]


class LibroRechazado(ErrorDeDominio):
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

    usuario queda anotado como responsable de la carga: el usuario con sesion cuando el
    libro llega por la pantalla, y quien corrio el comando cuando se carga por terminal
    (comandos/firma.py).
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


def _poblacion_del_tramo(conexion, establecimiento_id, anio, pedido):
    """La poblacion del tramo que pide una receta, y si no se puede, por que.

    Es la del año anterior, igual que la poblacion total: la validada en el corte de
    FONASA de un año es la que rige al siguiente.
    """
    anio = anio - 1
    documento = almacen_poblacion.vigente(conexion, establecimiento_id, anio)
    if documento is None:
        return None, f"No hay población por sexo y edad de {anio}."
    cantidad = poblacion_del_tramo(documento["tramos"], pedido)
    if cantidad is None:
        return None, (
            f"La población por sexo y edad de {anio} no permite separar el tramo de"
            f" {pedido.como_se_lee()}."
        )
    return Decimal(cantidad), None


def _esperados(conexion, establecimiento_id, anio, prevalencias):
    """Los casos que se esperan en la poblacion del año anterior, y si no se puede, por que."""
    anio = anio - 1
    documento = almacen_poblacion.vigente(conexion, establecimiento_id, anio)
    if documento is None:
        return None, f"No hay población por sexo y edad de {anio}."
    casos, falla = esperados(documento["tramos"], prevalencias)
    if casos is None:
        return None, (
            f"La población por sexo y edad de {anio} no permite separar el tramo de"
            f" {falla.tramo.como_se_lee()}."
        )
    return casos, None


def _poblacion(conexion, establecimiento_id, anio, receta):
    """La poblacion por la que divide una receta, o (None, por que falta).

    Puede ser la poblacion inscrita entera, o un tramo de ella, o los casos que se
    esperan en ella segun una prevalencia: IAAPS-9.1 divide por el 22 % de toda la
    poblacion, y IAAPS-14 por la poblacion de cada tramo de edad por su prevalencia de
    diabetes. None, None si la receta no divide por la poblacion.
    """
    especificacion = receta.especificacion
    fuente = especificacion.get("denominador_fuente")
    if fuente == POBLACION_INSCRITA_DEL_ANIO_ANTERIOR:
        total = repositorios.poblacion_inscrita_validada(conexion, establecimiento_id, anio - 1)
        if total is None:
            return None, None
        prevalencia = especificacion.get("prevalencia")
        return (Decimal(total) * Decimal(prevalencia) / 100 if prevalencia else Decimal(total)), None
    if fuente == POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR:
        if especificacion.get("prevalencia_por_tramo"):
            prevalencias = [
                Prevalencia(TramoPedido(**p["tramo"]), Decimal(p["por_ciento"]))
                for p in especificacion["prevalencia_por_tramo"]
            ]
            return _esperados(conexion, establecimiento_id, anio, prevalencias)
        return _poblacion_del_tramo(
            conexion, establecimiento_id, anio, TramoPedido(**especificacion["tramo_de_poblacion"])
        )
    return None, None


def _signo(parte):
    return -1 if parte.operador == RESTA else 1


def _definicion(receta):
    especificacion = receta.especificacion
    return Definicion(
        codigo=receta.codigo,
        version=receta.version,
        factor=receta.factor,
        denominador=especificacion["denominador"],
        advertencia=especificacion.get("advertencia"),
    )


def _anotar(conexion, receta, carga, medicion, linaje, vigente, motivo):
    """Guarda una medicion con su linaje. linaje son (carga, parte, rol) por anotar."""
    medicion_id = repositorios.anotar_medicion(conexion, {
        "carga": carga["id"],
        "definicion": receta.id,
        "version": receta.version,
        "establecimiento": carga["establecimiento_id"],
        "periodo": carga["periodo_id"],
        "corte": corte_iaaps(carga["mes"]),
        "numerador": medicion.numerador,
        "denominador": medicion.denominador,
        "valor": medicion.valor,
        "no_calculable": medicion.no_calculable,
        "causa": medicion.causa_no_calculable,
        "reemplaza_a": vigente,
        "motivo_reemplazo": motivo if vigente is not None else None,
    })
    anotadas = sum(
        repositorios.anotar_linaje(conexion, medicion_id, carga_id, parte, rol, _signo(parte))
        for carga_id, parte, rol in linaje
    )
    return medicion_id, anotadas


def calcular_mediciones(conexion, carga, motivo=None):
    """Calcula cada indicador que sale solo de esta serie, con su linaje.

    Si ya hay una medicion vigente del mismo indicador para el mismo CESFAM y
    periodo, la nueva la reemplaza y anota el motivo. La anterior no se toca.

    Los indicadores que juntan esta serie con otra no van aqui: los calcula
    calcular_cruzadas, que quien procesa la carga llama despues.
    """
    # Las secciones con observaciones bloqueantes no se usan: sus indicadores no se
    # calculan, y la medicion vigente sigue publicada hasta que llegue un libro corregido.
    bloqueadas = repositorios.secciones_bloqueadas(conexion, carga["id"])

    resultados = []
    for receta in repositorios.recetas_de_la_serie(conexion, carga["serie_id"]):
        partes = repositorios.partes_del_numerador(conexion, receta.id)
        partes_denominador = repositorios.partes_del_denominador(conexion, receta.id)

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
                _signo(parte),
            )
            for parte in partes
        ]

        fuente_denominador = receta.especificacion.get("denominador_fuente")
        denominador, por_que_falta = _poblacion(conexion, carga["establecimiento_id"], carga["anio"], receta)
        if partes_denominador and (fuente_denominador == DENOMINADOR_DEL_REM or denominador is not None):
            del_libro = [
                ParteDelNumerador(
                    parte.hoja, parte.codigo,
                    repositorios.valores_de_la_parte(conexion, carga["id"], parte), _signo(parte),
                )
                for parte in partes_denominador
            ]
            vacia = next((p for p in del_libro if not p.valores), None)
            if vacia is not None:
                raise LibroRechazado(
                    f"La carga {carga['id']} no tiene casillas de "
                    f"{vacia.hoja} sección {vacia.seccion} para el "
                    f"denominador de {receta.codigo} versión {receta.version}."
                )
            denominador = (denominador or Decimal(0)) + sumar(del_libro)

        try:
            calculada = calcular(
                _definicion(receta), casillas_por_parte, denominador, carga["anio"] - 1, por_que_falta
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
        linaje = [(carga["id"], parte, "numerador") for parte in partes]
        if partes_denominador and calculada.denominador is not None:
            linaje += [(carga["id"], parte, "denominador") for parte in partes_denominador]
        medicion_id, anotadas = _anotar(
            conexion, receta, carga, calculada, linaje, vigente,
            motivo or f"Nueva carga del periodo (carga {carga['id']})",
        )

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
# Los indicadores que juntan dos series.
# ---------------------------------------------------------------------------
#
# Un indicador como IAAPS-7 divide lo que se hizo en el mes —las evaluaciones del
# desarrollo psicomotor, en la serie A— por cuantos niños habia en control segun la foto
# de la serie P. Su medicion de cada mes sale de dos libros, y a veces de mas: la
# poblacion en control de salud mental de septiembre es la foto de junio mas los
# ingresos y menos los egresos de julio, agosto y septiembre, que estan en tres libros.
#
# Por eso no se calculan al procesar un libro sino despues de cualquier cambio en los
# libros del año —llego uno, se archivo otro, se elimino otro—, mes por mes y con los
# libros que estan a la vista en ese momento. Una medicion nueva se anota solo si algo
# cambio: la cifra, la receta o los libros de los que sale. Si no, la vigente sigue
# siendo la que vale, y el historial no se llena de copias.
#
# La medicion es del mes de la serie que se informa cada mes, y su carga es la de ese
# libro: si ese libro se archiva, la medicion deja de verse, como cualquier otra.


# El numero con que se reconoce el turno para rearmar las cruzadas. Arbitrario, como el del
# procesador, y distinto de el.
CANDADO_DE_LAS_CRUZADAS = 20261029


def _es_foto(parte):
    return not parte.se_suma


class SeccionBloqueada(ErrorDeDominio):
    """Una seccion de un libro del que sale la medicion tiene observaciones bloqueantes."""


def _termino(conexion, partes, foto_de, libros, ancla, anio, mes, nombre, bloqueadas):
    """Lo que suman unas partes en un mes, con su linaje, o el porque no se puede.

    Si ninguna parte es una foto, todas salen del libro del mes. Si alguna lo es, el
    termino cuenta personas a una fecha: las fotos salen del libro P que rige en el mes,
    y lo que se informa cada mes se suma desde despues de esa foto hasta el mes. Devuelve
    (partes con sus valores, linaje como (carga, parte), falta). bloqueadas dice, de una
    carga, que secciones tienen observaciones bloqueantes.
    """
    if not partes:
        return [], [], None
    a_una_fecha = any(_es_foto(p) for p in partes)
    calculadas, linaje = [], []
    for parte in partes:
        if _es_foto(parte):
            foto = foto_del_mes(tuple(parte.meses), anio, mes)
            libro = libros.get((foto[0], foto[1], parte.serie))
            if libro is None:
                return None, None, f"Falta el libro {parte.serie} de {MESES[foto[1] - 1].lower()} de {foto[0]} para {nombre}."
            fuentes = [(libro, foto)]
        elif a_una_fecha:
            foto = foto_de(anio, mes)
            fuentes = []
            for anio_k, mes_k in meses_desde_la_foto(foto, anio, mes):
                libro = ancla if (anio_k, mes_k) == (anio, mes) else libros.get((anio_k, mes_k, parte.serie))
                if libro is None:
                    return None, None, (
                        f"Falta el libro {parte.serie} de {MESES[mes_k - 1].lower()} de {anio_k}: {nombre}"
                        f" parte de la foto de {MESES[foto[1] - 1].lower()} y se lleva mes a mes con cada libro."
                    )
                fuentes.append((libro, (anio_k, mes_k)))
        else:
            fuentes = [(ancla, (anio, mes))]
        # En el mes de la foto no hay meses despues de ella: lo que se informa cada mes
        # todavia no la movio, y no aporta nada.
        if not fuentes:
            continue

        valores = []
        for libro, (anio_k, mes_k) in fuentes:
            en_su_serie = parte
            if libro["serie_id"] != parte.serie_id:
                seccion = repositorios.seccion_en_la_serie(conexion, parte.hoja, parte.codigo, libro["serie_id"])
                if seccion is None:
                    return None, None, (
                        f"El libro {parte.serie} de {MESES[mes_k - 1].lower()} de {anio_k} no tiene"
                        f" {parte.hoja} sección {parte.codigo}."
                    )
                en_su_serie = SimpleNamespace(**{**parte._asdict(), "seccion_id": seccion})
            if en_su_serie.seccion_id in bloqueadas(libro["id"]):
                raise SeccionBloqueada(f"{parte.hoja} {parte.codigo}")
            de_este = repositorios.valores_de_la_parte(conexion, libro["id"], en_su_serie)
            if not de_este:
                return None, None, (
                    f"El libro {parte.serie} de {MESES[mes_k - 1].lower()} de {anio_k} no tiene las casillas"
                    f" de {parte.hoja} sección {parte.codigo}: se guardó antes de que la receta las pidiera,"
                    " y hay que cargarlo de nuevo."
                )
            valores.extend(de_este)
            linaje.append((libro["id"], en_su_serie))
        calculadas.append(ParteDelNumerador(parte.hoja, parte.codigo, valores, _signo(parte)))
    return calculadas, linaje, None


def _ya_esta(conexion, vigente, receta, ancla, medicion, libros_usados):
    """Si la medicion vigente dice lo mismo que la que se acaba de armar."""
    if vigente is None:
        return False
    guardada = repositorios.medicion(conexion, vigente)
    return (
        guardada["definicion_id"] == receta.id
        and guardada["carga_id"] == ancla["id"]
        and guardada["numerador"] == medicion.numerador
        and guardada["denominador"] == medicion.denominador
        and guardada["valor"] == medicion.valor
        and guardada["no_calculable"] == medicion.no_calculable
        and guardada["causa_no_calculable"] == medicion.causa_no_calculable
        and repositorios.libros_del_linaje(conexion, vigente) == libros_usados
    )


def calcular_cruzadas(conexion, establecimiento_id, anio, motivo, carga_de_hoy=None, desde_mes=1):
    """Calcula, mes por mes, los indicadores del año que juntan dos series. Devuelve lo anotado.

    carga_de_hoy es la que se acaba de procesar o recalcular: su mes se anota siempre,
    aunque la cifra sea la misma, igual que las demas mediciones de esa carga. desde_mes
    deja fuera los meses que un libro no puede mover: el de julio no cambia mayo.
    """
    recetas = repositorios.recetas_cruzadas(conexion, anio)
    if not recetas:
        return []
    # Procesar un libro y archivar otro pueden querer rearmar el mismo mes a la vez, y
    # los dos reemplazarian a la misma medicion vigente. Uno espera al otro, y despues
    # parte de lo que el primero dejo.
    repositorios.esperar_turno(conexion, CANDADO_DE_LAS_CRUZADAS)
    libros = repositorios.libros_a_la_vista(conexion, establecimiento_id, (anio - 1, anio), PROCESADAS)
    hoy = carga_de_hoy["id"] if carga_de_hoy else None
    bloqueos = {}

    def bloqueadas(carga_id):
        if carga_id not in bloqueos:
            bloqueos[carga_id] = repositorios.secciones_bloqueadas(conexion, carga_id)
        return bloqueos[carga_id]

    resultados = []
    for receta in recetas:
        partes = repositorios.partes_del_numerador(conexion, receta.id)
        partes_denominador = repositorios.partes_del_denominador(conexion, receta.id)
        todas = partes + partes_denominador
        # La serie que se informa cada mes es la que da el mes de la medicion.
        mensuales = {p.serie for p in todas if not _es_foto(p) and not p.meses}
        fotos = [p for p in todas if _es_foto(p)]
        if len(mensuales) != 1 or not fotos:
            log.warning("%s junta series que no se saben calcular juntas: %s", receta.codigo, sorted(mensuales))
            continue
        serie_del_mes = mensuales.pop()
        meses_de_la_foto = tuple(fotos[0].meses)

        def foto_de(anio_, mes_, meses_de_la_foto=meses_de_la_foto):
            return foto_del_mes(meses_de_la_foto, anio_, mes_)

        for mes in range(desde_mes, 13):
            ancla = libros.get((anio, mes, serie_del_mes))
            if ancla is None:
                continue
            carga = repositorios.carga(conexion, ancla["id"])
            try:
                del_numerador, linaje_numerador, falta = _termino(
                    conexion, partes, foto_de, libros, ancla, anio, mes, "el numerador", bloqueadas
                )
                del_denominador, linaje_denominador, falta_abajo = ([], [], None)
                if falta is None:
                    del_denominador, linaje_denominador, falta_abajo = _termino(
                        conexion, partes_denominador, foto_de, libros, ancla, anio, mes, "el denominador",
                        bloqueadas,
                    )
            except SeccionBloqueada as bloqueada:
                # Igual que con un solo libro: la medicion vigente sigue publicada hasta que
                # llegue un libro corregido.
                resultados.append({"codigo": receta.codigo, "mes": mes, "omitida": True, "secciones": [str(bloqueada)]})
                continue

            if falta is not None:
                # Sin numerador no hay nada que contar en el mes.
                medicion = Medicion(None, None, None, True, falta)
                linaje = []
            elif falta_abajo is not None:
                # Lo que se hizo en el mes si se sabe, y entra en lo acumulado del corte; lo
                # que falta es la foto contra la que se divide.
                medicion = Medicion(sumar(del_numerador), None, None, True, falta_abajo)
                linaje = [(c, p, "numerador") for c, p in linaje_numerador]
            else:
                denominador, por_que_falta = _poblacion(conexion, establecimiento_id, anio, receta)
                if del_denominador and (receta.especificacion.get("denominador_fuente") == DENOMINADOR_DEL_REM
                                        or denominador is not None):
                    denominador = (denominador or Decimal(0)) + sumar(del_denominador)
                medicion = calcular(_definicion(receta), del_numerador, denominador, anio - 1, por_que_falta)
                linaje = [(c, p, "numerador") for c, p in linaje_numerador]
                if medicion.denominador is not None:
                    linaje += [(c, p, "denominador") for c, p in linaje_denominador]

            vigente = repositorios.medicion_vigente(
                conexion, receta.codigo, receta.anio_normativo, establecimiento_id, carga["periodo_id"],
            )
            libros_usados = {c for c, _, _ in linaje}
            if ancla["id"] != hoy and _ya_esta(conexion, vigente, receta, ancla, medicion, libros_usados):
                continue
            medicion_id, anotadas = _anotar(conexion, receta, carga, medicion, linaje, vigente, motivo)
            resultados.append({
                "codigo": receta.codigo,
                "mes": mes,
                "medicion": medicion_id,
                "numerador": medicion.numerador,
                "denominador": medicion.denominador,
                "valor": medicion.valor,
                "linaje": anotadas,
                "reemplaza_a": vigente,
            })
    return resultados


def _el_libro(carga):
    """Un libro dicho como lo dice la pantalla: el P de junio de 2026."""
    return f"{carga['serie']} de {MESES[carga['mes'] - 1].lower()} de {carga['anio']} (carga {carga['id']})"


def _cruzadas_por_un_libro(conexion, carga, motivo, carga_de_hoy=None):
    """Vuelve a armar las cruzadas que pueden salir de este libro.

    Las de su año desde su mes, y las del siguiente: la foto de diciembre rige de enero a
    mayo del año que viene.
    """
    return calcular_cruzadas(
        conexion, carga["establecimiento_id"], carga["anio"], motivo, carga_de_hoy, desde_mes=carga["mes"]
    ) + calcular_cruzadas(conexion, carga["establecimiento_id"], carga["anio"] + 1, motivo, carga_de_hoy)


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
# De a uno a proposito. Dos cargas del mismo mes procesadas a la vez buscarian la misma
# medicion vigente para reemplazarla. La base no deja que queden dos vigentes del mismo
# indicador, establecimiento y mes: reemplaza_a es UNIQUE y, desde la migracion
# a6c4e8f2d153, hay una sola primera (medicion_una_primera). La segunda carga chocaria y
# quedaria rechazada aunque su libro estuviera bien. Un candado de la base asegura que
# haya un solo procesador, y asi ninguna carga de la cola choca con otra. La carga por
# terminal no lo toma (cargar_libro), y recalcular tampoco (recalcular_carga).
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
    aqui y no dejan nada en la base.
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
    medicion, y la carga queda rechazada con su motivo. El libro sigue en disco. Si la
    base falla tambien al anotar el rechazo, ese error sale de aqui y la carga queda como
    estaba —procesando, si la tomo la cola—: vuelve a la cola cuando el servicio arranca.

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
            mediciones += _cruzadas_por_un_libro(
                conexion, carga, f"Llegó el libro {_el_libro(carga)}", carga_de_hoy=carga
            )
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
        # del servicio, que es donde se busca. El motivo se ve en la pantalla y queda en la
        # bitacora, y el texto de un error de la base trae la consulta: ese no sale del
        # registro.
        log.exception("No se pudo procesar la carga %s", carga_id)
        if isinstance(falla, SQLAlchemyError):
            motivo = "No se pudo guardar el libro por un problema con la base de datos."
        else:
            motivo = f"No se pudo leer el libro ({type(falla).__name__}: {falla})."
        _rechazar(motor, carga_id, motivo)
        raise ProcesadoRechazado(carga_id, motivo) from falla

    return ResultadoDeCarga(carga=carga, casillas=casillas, informe=informe, mediciones=mediciones)


def procesar_pendientes(motor, abrir_fuente):
    """Procesa las cargas recibidas, de la mas antigua a la mas nueva. Devuelve cuantas.

    Si otro procesador ya esta trabajando, sale sin hacer nada: ese va a recoger lo que
    se haya guardado mientras tanto, porque vuelve a buscar despues de cada una. Un
    libro rechazado no detiene la cola, y uno que ni siquiera se pudo rechazar tampoco.

    Lo que quedo procesando no se devuelve a la cola aqui sino al arrancar el servicio
    (soltar_al_arrancar). Aqui no se puede saber si alguien lo esta procesando todavia: si
    la base se reinicia a la mitad de un libro, suelta el candado sin que el procesador se
    entere, y otra vuelta podria tomar ese mismo libro y rechazarlo mientras el primero
    lo guarda.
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
                except Exception:
                    # No se alcanzo a anotar como termino y la carga sigue procesando: vuelve
                    # a la cola cuando el servicio arranca de nuevo. Mientras, se sigue con las
                    # demas, para que un libro que no se deja rechazar no detenga a los de atras.
                    log.exception("La carga %s quedó procesando: no se pudo anotar cómo terminó", carga_id)
                    continue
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
        _cruzadas_por_un_libro(conexion, carga, f"Se archivó el libro {_el_libro(carga)}")
        auditoria.anotar(conexion, quien, acciones.LIBRO_ARCHIVADO, f"carga:{carga_id}", _del_mes(carga))


def archivar_todos(motor, *, quien):
    """Archiva todos los libros de la lista. Devuelve cuantos.

    Los que se estan procesando se quedan: se pueden archivar cuando terminen. Las
    cruzadas no se rearman: sin ningun libro a la vista, ninguna tiene de donde salir.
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
        carga = repositorios.carga(conexion, carga_id)
        _cruzadas_por_un_libro(conexion, carga, f"Volvió del archivo el libro {_el_libro(carga)}")
        auditoria.anotar(conexion, quien, acciones.LIBRO_DEVUELTO, f"carga:{carga_id}", _del_mes(carga))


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
    estaba archivada.

    Si era el libro mas nuevo de su mes, el anterior vuelve a contar, y las cruzadas que
    salen de ese mes se rearman con el.
    """
    carga = repositorios.carga(conexion, carga_id)
    ruta = repositorios.eliminar(conexion, carga_id)
    if ruta is None:
        return None
    _cruzadas_por_un_libro(conexion, carga, f"Se eliminó el libro {_el_libro(carga)}")
    return ruta, _del_mes(carga)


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
    """Guarda y procesa un libro de una vez. Lo usa el comando de terminal.

    Son los dos pasos del servicio, pero sin esperar turno ni tomar el candado del
    procesador: quien lo corre quiere ver el resultado ahi mismo. La fuente ya esta
    abierta, asi que se reusa.

    No se usa con el servicio corriendo contra la misma base. Si su cola toma esta carga
    antes de que se guarden sus casillas, las dos la procesan a la vez: una choca con las
    casillas de la otra, y la carga queda rechazada con las cifras de la otra a la vista.
    """
    carga = guardar_libro(motor, fuente, usuario)
    return procesar_carga(motor, carga["id"], lambda _ruta: fuente)


def recalcular_carga(motor, carga_id, motivo, *, quien):
    """Vuelve a calcular las mediciones de una carga ya guardada, sin leer el Excel.

    Todo va en una sola transaccion, que se abre aqui: si algo falla, no queda una
    medicion nueva sin su linaje. Cada medicion reemplaza a la vigente y deja anotado
    el motivo (RN3).

    No toma el candado del procesador. Si la cola procesa a la vez otro libro del mismo
    mes y serie, uno de los dos choca: la carga de la cola queda rechazada, o el
    recalculo falla y la ruta responde 500.
    """
    with motor.begin() as conexion:
        carga = repositorios.carga(conexion, carga_id)
        if carga is None:
            raise LibroRechazado(f"No existe la carga {carga_id}.")
        # Sus cifras nuevas quedarian tan escondidas como las de ahora.
        if carga["archivada_en"] is not None:
            raise LibroRechazado(f"La carga {carga_id} está archivada: sácala del archivo para recalcularla.")
        resultados = calcular_mediciones(conexion, dict(carga), motivo)
        resultados += _cruzadas_por_un_libro(conexion, carga, motivo, carga_de_hoy=carga)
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
