# Carga un libro REM de la serie A: registra la carga, guarda y valida sus casillas y
# calcula sus indicadores, todo en una sola transaccion.
#
# Este archivo ordena los pasos. La regla del indicador vive en dominio, el SQL en
# almacen, y la lectura del Excel y sus reglas de validacion en los otros archivos de
# ingesta.
#
# Uso:  python -m krishna.ingesta.cargar RUTA_DEL_LIBRO

import hashlib
import itertools
import json
import os
import sys
from getpass import getuser
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter
from dotenv import load_dotenv
from sqlalchemy import create_engine

from krishna.almacen import repositorios
from krishna.dominio.motor import Definicion, ParteDelNumerador, ParteSinCasillas, calcular
from krishna.ingesta.excel import (
    buscar_secciones,
    casillas_de_seccion,
    identidad_del_libro,
    mapa_de_combinadas,
)
from krishna.ingesta.validar import es_numero, validar_casillas

MESES = [
    "ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO",
    "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE",
]


class LibroRechazado(Exception):
    """El libro no se puede cargar, por una razon que hay que contarle a quien lo subio."""


def huella_del_archivo(ruta):
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def registrar_carga(conexion, ruta, libro):
    """Busca de quien es y de que mes, y anota la carga. Devuelve sus datos."""
    identidad = identidad_del_libro(libro)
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

    huella = huella_del_archivo(ruta)
    repetida = repositorios.carga_con_la_misma_huella(conexion, huella)
    if repetida is not None:
        raise LibroRechazado(f"Este mismo archivo ya se cargo antes: es la carga {repetida}")

    periodo_id = repositorios.periodo(conexion, anio, mes)
    carga_id = repositorios.anotar_carga(
        conexion,
        establecimiento_id=establecimiento_id,
        serie_id=serie_id,
        periodo_id=periodo_id,
        ruta=str(ruta.resolve()),
        huella=huella,
        usuario=getuser(),
        version=str(libro["NOMBRE"]["A9"].value),
    )

    return {
        "id": carga_id,
        "establecimiento_id": establecimiento_id,
        "serie_id": serie_id,
        "periodo_id": periodo_id,
        "anio": anio,
        "mes": mes,
    }


def guardar_casillas(conexion, libro, carga):
    """Guarda y valida las casillas de cada seccion registrada para la serie. Devuelve cuantas.

    Cada casilla que incumple una regla deja una observacion. Al final la carga queda
    validada, o en cuarentena si alguna observacion es bloqueante.
    """
    guardadas = 0
    bloqueantes = 0
    for seccion in repositorios.secciones_de_la_serie(conexion, carga["serie_id"]):
        hoja = libro[seccion.hoja]
        mapa = mapa_de_combinadas(hoja)

        ultima_fila = None
        for s in buscar_secciones(hoja, mapa):
            if s["fila_inicio"] == seccion.fila_marcador:
                ultima_fila = s["fila_fin"]
        if ultima_fila is None:
            raise LibroRechazado(
                f"En la hoja {seccion.hoja} no hay una seccion en la fila {seccion.fila_marcador}"
            )

        casillas = casillas_de_seccion(
            hoja, mapa,
            seccion.primera_fila_dato, ultima_fila,
            seccion.filas_encabezado, seccion.niveles_encabezado,
            seccion.columna_etiquetas,
        )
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
                f"    {get_column_letter(f.columna)}{f.fila} ({f.etiqueta_fila}), {f.severidad}:"
                f" {f.mensaje} Dice {f.valor_encontrado!r}."
            )
        if len(grupo) > maximo_por_seccion:
            lineas.append(f"    y {len(grupo) - maximo_por_seccion} mas")
    return lineas


def corte_iaaps(mes):
    # Los cortes IAAPS acumulan de enero a mayo, julio, septiembre y diciembre.
    if mes <= 5:
        return 1
    if mes <= 7:
        return 2
    if mes <= 9:
        return 3
    return 4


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

        afectadas = [f"{p.hoja} {p.codigo}" for p in partes if p.seccion_id in bloqueadas]
        if afectadas:
            resultados.append({"codigo": receta.codigo, "omitida": True, "secciones": afectadas})
            continue

        # Aca solo se buscan datos: las casillas de cada parte y el denominador, que no
        # viene en el REM. Sumar y dividir es cosa del dominio.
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
        if especificacion.get("denominador_fuente") == "poblacion_inscrita_validada_anio_anterior":
            denominador = repositorios.poblacion_inscrita_validada(
                conexion, carga["establecimiento_id"], carga["anio"] - 1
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

        anotadas = sum(
            repositorios.anotar_linaje(conexion, medicion_id, carga["id"], parte)
            for parte in partes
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


def main():
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m krishna.ingesta.cargar RUTA_DEL_LIBRO")

    ruta = Path(sys.argv[1])
    if not ruta.is_file():
        sys.exit(f"No existe el archivo {ruta}")

    load_dotenv()
    motor = create_engine(os.environ["KRISHNA_BD_URL"])
    libro = openpyxl.load_workbook(ruta, data_only=True)

    # begin() confirma todo junto al final. Si algo falla a la mitad, deshace lo
    # que alcanzo a guardar: nunca queda una carga sin sus casillas o sin su medicion.
    try:
        with motor.begin() as conexion:
            carga = registrar_carga(conexion, ruta, libro)
            casillas = guardar_casillas(conexion, libro, carga)
            informe = informe_de_validacion(conexion, carga["id"])
            resultados = calcular_mediciones(conexion, carga)
    except LibroRechazado as motivo:
        sys.exit(f"Libro rechazado, no se guardo nada: {motivo}")

    print(f"Carga {carga['id']}: {carga['mes']}/{carga['anio']}, {casillas} casillas guardadas.")
    for linea in informe:
        print(linea)
    for r in resultados:
        print(describir(r))


if __name__ == "__main__":
    main()
