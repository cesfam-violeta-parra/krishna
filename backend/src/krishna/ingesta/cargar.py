# Carga un libro REM de la serie A: registra la carga, guarda sus casillas y
# calcula sus indicadores, todo en una sola transaccion.
#
# Uso:  python -m krishna.ingesta.cargar RUTA_DEL_LIBRO

import calendar
import hashlib
import itertools
import json
import os
import sys
from datetime import date
from getpass import getuser
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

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

    establecimiento_id = conexion.execute(
        text("SELECT id FROM nucleo.establecimiento WHERE codigo_deis = :codigo"),
        {"codigo": identidad["codigo_deis"]},
    ).scalar()
    if establecimiento_id is None:
        raise LibroRechazado(f"No existe un establecimiento con codigo DEIS {identidad['codigo_deis']!r}")

    serie_id = conexion.execute(
        text("SELECT id FROM curada.serie_rem WHERE codigo = 'A' AND anio_normativo = :anio"),
        {"anio": anio},
    ).scalar()
    if serie_id is None:
        raise LibroRechazado(f"No hay formato de la serie A registrado para {anio}")

    huella = huella_del_archivo(ruta)
    repetida = conexion.execute(
        text("SELECT id FROM cruda.carga WHERE huella_sha256 = :huella"),
        {"huella": huella},
    ).scalar()
    if repetida is not None:
        raise LibroRechazado(f"Este mismo archivo ya se cargo antes: es la carga {repetida}")

    # El periodo es un mes del calendario: si todavia no existe, se crea.
    conexion.execute(
        text(
            "INSERT INTO nucleo.periodo (anio, mes, inicio, fin)"
            " VALUES (:anio, :mes, :inicio, :fin)"
            " ON CONFLICT (anio, mes) DO NOTHING"
        ),
        {
            "anio": anio,
            "mes": mes,
            "inicio": date(anio, mes, 1),
            "fin": date(anio, mes, calendar.monthrange(anio, mes)[1]),
        },
    )
    periodo_id = conexion.execute(
        text("SELECT id FROM nucleo.periodo WHERE anio = :anio AND mes = :mes"),
        {"anio": anio, "mes": mes},
    ).scalar()

    carga_id = conexion.execute(
        text(
            "INSERT INTO cruda.carga"
            "  (establecimiento_id, serie_id, periodo_id, archivo_ruta,"
            "   huella_sha256, cargado_por, version_esquema, estado)"
            " VALUES (:establecimiento, :serie, :periodo, :ruta,"
            "         :huella, :usuario, :version, 'recibida')"
            " RETURNING id"
        ),
        {
            "establecimiento": establecimiento_id,
            "serie": serie_id,
            "periodo": periodo_id,
            "ruta": str(ruta.resolve()),
            "huella": huella,
            "usuario": getuser(),
            "version": str(libro["NOMBRE"]["A9"].value),
        },
    ).scalar()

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
    secciones = conexion.execute(
        text(
            "SELECT id, hoja, fila_marcador, filas_encabezado, niveles_encabezado,"
            "       columna_etiquetas, primera_fila_dato"
            "  FROM curada.seccion_rem WHERE serie_id = :serie"
        ),
        {"serie": carga["serie_id"]},
    ).all()

    guardadas = 0
    bloqueantes = 0
    for seccion in secciones:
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

        # Todas las casillas de la seccion van en un solo envio. Una por una, cada
        # insercion espera su respuesta, y con la base lejos un libro tarda minutos.
        # Lo que no es cifra se guarda como NULL, porque la columna es numerica: el
        # libro original no se toca (RN4) y la observacion conserva el valor tal cual.
        if casillas:
            conexion.execute(
                text(
                    "INSERT INTO curada.celda_origen"
                    "  (carga_id, seccion_id, fila, columna, etiqueta_fila, ruta_encabezado, valor)"
                    " VALUES (:carga, :seccion, :fila, :columna, :etiqueta,"
                    "         CAST(:encabezado AS jsonb), :valor)"
                ),
                [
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
                ],
            )
        if observaciones:
            conexion.execute(
                text(
                    "INSERT INTO cruda.observacion_validacion"
                    "  (carga_id, seccion_id, fila, columna, etiqueta_fila, regla, severidad,"
                    "   mensaje, valor_encontrado)"
                    " VALUES (:carga, :seccion, :fila, :columna, :etiqueta, :regla, :severidad,"
                    "         :mensaje, :valor_encontrado)"
                ),
                [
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
                ],
            )

        guardadas += len(casillas)
        bloqueantes += sum(1 for o in observaciones if o["severidad"] == "bloqueante")

    conexion.execute(
        text("UPDATE cruda.carga SET estado = :estado WHERE id = :id"),
        {"estado": "en_cuarentena" if bloqueantes else "validada", "id": carga["id"]},
    )
    return guardadas


def cantidad(numero, singular, plural=None):
    """'1 advertencia', '3 advertencias'."""
    return f"{numero} {singular if numero == 1 else plural or singular + 's'}"


def informe_de_validacion(conexion, carga_id, maximo_por_seccion=10):
    """Las lineas del informe de observaciones de una carga, agrupadas por seccion."""
    filas = conexion.execute(
        text(
            "SELECT s.hoja, s.codigo, o.fila, o.columna, o.etiqueta_fila, o.severidad,"
            "       o.mensaje, o.valor_encontrado"
            "  FROM cruda.observacion_validacion o"
            "  JOIN curada.seccion_rem s ON s.id = o.seccion_id"
            " WHERE o.carga_id = :carga"
            " ORDER BY s.hoja, s.codigo, o.fila, o.columna"
        ),
        {"carga": carga_id},
    ).all()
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


def parametros_de_parte(carga, parte):
    """Los valores con que se buscan las casillas de una parte de la receta."""
    return {
        "carga": carga["id"],
        "seccion": parte.seccion_id,
        "selector": json.dumps(parte.selector),
        "filas": parte.filas,
    }


def calcular_mediciones(conexion, carga, motivo=None):
    """Calcula cada indicador que usa secciones de esta serie, con su linaje.

    Si ya hay una medicion vigente del mismo indicador para el mismo CESFAM y
    periodo, la nueva la reemplaza y anota el motivo. La anterior no se toca.
    """
    # De cada indicador se usa su version mas nueva. Las anteriores siguen en el
    # catalogo porque las mediciones ya calculadas apuntan a ellas.
    recetas = conexion.execute(
        text(
            "SELECT DISTINCT ON (d.codigo, d.anio_normativo)"
            "       d.id, d.codigo, d.anio_normativo, d.version, d.factor, d.especificacion"
            "  FROM indicadores.definicion_indicador d"
            "  JOIN indicadores.componente_definicion k ON k.definicion_id = d.id"
            "  JOIN curada.seccion_rem s ON s.id = k.seccion_id"
            " WHERE s.serie_id = :serie"
            " ORDER BY d.codigo, d.anio_normativo, d.version DESC"
        ),
        {"serie": carga["serie_id"]},
    ).all()

    # Las secciones con observaciones bloqueantes no se usan: sus indicadores no se
    # calculan, y la medicion vigente sigue publicada hasta que llegue un libro corregido.
    bloqueadas = set(conexion.execute(
        text(
            "SELECT DISTINCT seccion_id FROM cruda.observacion_validacion"
            " WHERE carga_id = :carga AND severidad = 'bloqueante'"
        ),
        {"carga": carga["id"]},
    ).scalars())

    resultados = []
    for receta in recetas:
        partes = conexion.execute(
            text(
                "SELECT k.seccion_id, k.selector, k.filas, s.hoja, s.codigo"
                "  FROM indicadores.componente_definicion k"
                "  JOIN curada.seccion_rem s ON s.id = k.seccion_id"
                " WHERE k.definicion_id = :id AND k.rol = 'numerador'"
                " ORDER BY k.id"
            ),
            {"id": receta.id},
        ).all()

        afectadas = [f"{p.hoja} {p.codigo}" for p in partes if p.seccion_id in bloqueadas]
        if afectadas:
            resultados.append({"codigo": receta.codigo, "omitida": True, "secciones": afectadas})
            continue

        # Esta parte solo busca datos: las casillas de cada parte del numerador y el
        # denominador. Sumar y dividir es cosa del dominio.
        casillas_por_parte = [
            ParteDelNumerador(
                parte.hoja,
                parte.codigo,
                list(conexion.execute(
                    text(
                        "SELECT valor FROM curada.celda_origen"
                        " WHERE carga_id = :carga AND seccion_id = :seccion"
                        "   AND ruta_encabezado @> CAST(:selector AS jsonb)"
                        "   AND (CAST(:filas AS text[]) IS NULL OR etiqueta_fila = ANY(CAST(:filas AS text[])))"
                    ),
                    parametros_de_parte(carga, parte),
                ).scalars()),
            )
            for parte in partes
        ]

        # El denominador no viene en el REM. La receta dice de donde sacarlo.
        especificacion = receta.especificacion
        denominador = None
        if especificacion.get("denominador_fuente") == "poblacion_inscrita_validada_anio_anterior":
            denominador = conexion.execute(
                text(
                    "SELECT cantidad FROM nucleo.poblacion_inscrita_validada"
                    " WHERE establecimiento_id = :establecimiento AND anio = :anio"
                ),
                {"establecimiento": carga["establecimiento_id"], "anio": carga["anio"] - 1},
            ).scalar()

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

        # La vigente puede venir de una version anterior del mismo indicador: la
        # medicion calculada con la receta nueva la reemplaza igual.
        vigente = conexion.execute(
            text(
                "SELECT m.id FROM indicadores.medicion m"
                "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
                " WHERE d.codigo = :codigo AND d.anio_normativo = :anio_normativo"
                "   AND m.establecimiento_id = :establecimiento"
                "   AND m.periodo_id = :periodo"
                "   AND NOT EXISTS (SELECT 1 FROM indicadores.medicion r WHERE r.reemplaza_a = m.id)"
                " ORDER BY m.id DESC LIMIT 1"
            ),
            {
                "codigo": receta.codigo,
                "anio_normativo": receta.anio_normativo,
                "establecimiento": carga["establecimiento_id"],
                "periodo": carga["periodo_id"],
            },
        ).scalar()
        motivo_reemplazo = None
        if vigente is not None:
            motivo_reemplazo = motivo or f"Nueva carga del periodo (carga {carga['id']})"

        medicion_id = conexion.execute(
            text(
                "INSERT INTO indicadores.medicion"
                "  (definicion_id, version_definicion, establecimiento_id, periodo_id, corte,"
                "   numerador, denominador, valor, no_calculable, causa_no_calculable,"
                "   reemplaza_a, motivo_reemplazo)"
                " VALUES (:definicion, :version, :establecimiento, :periodo, :corte,"
                "         :numerador, :denominador, :valor, :no_calculable, :causa,"
                "         :reemplaza_a, :motivo_reemplazo)"
                " RETURNING id"
            ),
            {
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
            },
        ).scalar()

        anotadas = 0
        for parte in partes:
            resultado = conexion.execute(
                text(
                    "INSERT INTO indicadores.linaje_medicion (medicion_id, celda_origen_id, rol)"
                    " SELECT :medicion, id, 'numerador' FROM curada.celda_origen"
                    " WHERE carga_id = :carga AND seccion_id = :seccion"
                    "   AND ruta_encabezado @> CAST(:selector AS jsonb)"
                    "   AND (CAST(:filas AS text[]) IS NULL OR etiqueta_fila = ANY(CAST(:filas AS text[])))"
                ),
                {"medicion": medicion_id, **parametros_de_parte(carga, parte)},
            )
            anotadas += resultado.rowcount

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
