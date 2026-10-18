# El paso a paso de una carga, en un solo lugar: registrar, guardar y validar las
# casillas, y calcular los indicadores.
#
# Aqui se abre la transaccion y se ordenan los pasos. La regla del indicador vive en
# dominio, el SQL en almacen y la lectura del Excel en ingesta. Lo llama el comando de
# terminal y lo va a llamar la pantalla: los dos hacen exactamente lo mismo.

import itertools
import json
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy.exc import IntegrityError

from krishna.almacen import repositorios
from krishna.dominio.catalogo import (
    DENOMINADOR_DEL_REM,
    POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
)
from krishna.dominio.motor import (
    Definicion,
    ParteDelNumerador,
    ParteSinCasillas,
    calcular,
    corte_iaaps,
)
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


def registrar_carga(conexion, fuente, usuario):
    """Busca de quien es y de que mes lo que trae la fuente, y anota la carga.

    usuario queda anotado como responsable de la carga: "pantalla" cuando el libro
    llega por la web, y el usuario del sistema cuando lo sube el comando.
    """
    identidad = fuente.identidad()
    anio = identidad["anio"]
    nombre_mes = str(identidad["mes"] or "").strip().upper()
    if nombre_mes not in MESES:
        raise LibroRechazado(f"La hoja NOMBRE no dice un mes valido: {identidad['mes']!r}")
    mes = MESES.index(nombre_mes) + 1

    establecimiento_id = repositorios.establecimiento_por_deis(conexion, identidad["codigo_deis"])
    if establecimiento_id is None:
        raise LibroRechazado(f"No existe un establecimiento con codigo DEIS {identidad['codigo_deis']!r}")

    serie_id = repositorios.serie_del_anio(conexion, "A", anio)
    if serie_id is None:
        raise LibroRechazado(f"No hay formato de la serie A registrado para {anio}")

    huella = fuente.huella()
    repetida = repositorios.carga_con_la_misma_huella(conexion, huella)
    if repetida is not None:
        raise LibroRechazado(f"Este mismo archivo ya se cargo antes: es la carga {repetida}")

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
    )

    return {
        "id": carga_id,
        "establecimiento_id": establecimiento_id,
        "serie_id": serie_id,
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


def informe_de_validacion(conexion, carga_id, maximo_por_seccion=10):
    """Las lineas del informe de observaciones de una carga, agrupadas por seccion."""
    filas = repositorios.observaciones_de_la_carga(conexion, carga_id)
    if not filas:
        return ["Validacion: sin observaciones."]

    bloqueantes = sum(1 for f in filas if f.severidad == "bloqueante")
    if bloqueantes:
        lineas = [f"Validacion: {cantidad(bloqueantes, 'bloqueante')} y"
                  f" {cantidad(len(filas) - bloqueantes, 'advertencia')}. La carga queda en cuarentena."]
    else:
        lineas = [f"Validacion: {cantidad(len(filas), 'advertencia')}."]

    for (hoja, codigo), grupo in itertools.groupby(filas, key=lambda f: (f.hoja, f.codigo)):
        grupo = list(grupo)
        lineas.append(f"  {hoja} seccion {codigo}: {cantidad(len(grupo), 'observacion', 'observaciones')}")
        for f in grupo[:maximo_por_seccion]:
            lineas.append(
                f"    {nombre_de_celda(f.fila, f.columna)} ({f.etiqueta_fila}), {f.severidad}:"
                f" {f.mensaje} Dice {f.valor_encontrado!r}."
            )
        if len(grupo) > maximo_por_seccion:
            lineas.append(f"    y {len(grupo) - maximo_por_seccion} mas")
    return lineas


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
        fuente_denominador = especificacion.get("denominador_fuente")

        if fuente_denominador == POBLACION_INSCRITA_DEL_ANIO_ANTERIOR:
            denominador = repositorios.poblacion_inscrita_validada(
                conexion, carga["establecimiento_id"], carga["anio"] - 1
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
                        f"{parte.hoja} seccion {parte.codigo} para el "
                        f"denominador de {receta.codigo} version {receta.version}."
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
            calculada = calcular(definicion, casillas_por_parte, denominador, carga["anio"] - 1)
        except ParteSinCasillas as falta:
            # El dominio solo sabe que la parte llego vacia. Que eso pasa porque la
            # seccion se agrego al catalogo despues de guardar la carga es cosa de aca.
            raise LibroRechazado(
                f"La carga {carga['id']} no tiene casillas de {falta.hoja} seccion {falta.seccion}"
                f" que coincidan con {receta.codigo} version {receta.version}. Si la seccion se"
                " agrego al catalogo despues de guardar la carga, hay que cargar el libro de nuevo."
            ) from falta

        vigente = repositorios.medicion_vigente(
            conexion, receta.codigo, receta.anio_normativo,
            carga["establecimiento_id"], carga["periodo_id"],
        )
        motivo_reemplazo = None
        if vigente is not None:
            motivo_reemplazo = motivo or f"Nueva carga del periodo (carga {carga['id']})"

        medicion_id = repositorios.anotar_medicion(conexion, {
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


def cargar_libro(motor, fuente, usuario):
    """Carga entera lo que trae una fuente, y devuelve lo que paso.

    begin() confirma todo junto al final. Si algo falla a la mitad, deshace lo que
    alcanzo a guardar: nunca queda una carga sin sus casillas o sin su medicion.
    """
    try:
        with motor.begin() as conexion:
            carga = registrar_carga(conexion, fuente, usuario)
            casillas = guardar_casillas(conexion, fuente, carga)
            informe = informe_de_validacion(conexion, carga["id"])
            mediciones = calcular_mediciones(conexion, carga)
    except IntegrityError as choque:
        # La base tiene una huella unica por carga. Si dos cargas del mismo archivo
        # llegan a la vez, la consulta previa no alcanza a ver a la otra y es la base
        # la que frena a la segunda.
        raise LibroRechazado("Este mismo archivo se esta cargando o ya se cargo.") from choque

    return ResultadoDeCarga(carga=carga, casillas=casillas, informe=informe, mediciones=mediciones)


def recalcular_carga(motor, carga_id, motivo):
    """Vuelve a calcular las mediciones de una carga ya guardada, sin leer el Excel.

    La transaccion se abre aqui, igual que en cargar_libro: si algo falla, no queda
    una medicion nueva sin su linaje. Cada medicion reemplaza a la vigente y deja
    anotado el motivo (RN3).
    """
    with motor.begin() as conexion:
        carga = repositorios.carga(conexion, carga_id)
        if carga is None:
            raise LibroRechazado(f"No existe la carga {carga_id}.")
        return calcular_mediciones(conexion, dict(carga), motivo)


def describir(resultado):
    """Una linea que cuenta que paso con una medicion."""
    r = resultado
    if r.get("omitida"):
        return (
            f"  {r['codigo']}: no se calculo, hay observaciones bloqueantes en {', '.join(r['secciones'])}."
            " La medicion vigente sigue publicada."
        )
    if r["valor"] is None:
        texto_valor = "no calculable"
    else:
        texto_valor = f"valor {r['valor']:.2f} ({r['numerador']} / {r['denominador']})"
    texto = f"  {r['codigo']}: medicion {r['medicion']}, {texto_valor}, {r['linaje']} casillas de linaje"
    if r["reemplaza_a"] is not None:
        texto += f", reemplaza a la medicion {r['reemplaza_a']}"
    return texto + "."
