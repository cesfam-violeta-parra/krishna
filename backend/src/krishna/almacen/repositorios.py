# El adaptador de almacenamiento para la carga de un libro y el calculo de sus
# indicadores: aqui vive el SQL, y en ninguna otra parte de ese camino.
#
# Cada funcion recibe la conexion ya abierta y devuelve datos simples. Quien las llama
# ordena los pasos sin escribir consultas, y el dia que cambie una tabla se cambia aca.

import calendar
import json
from datetime import date

from sqlalchemy import text


def establecimiento_por_deis(conexion, codigo_deis):
    """El id del establecimiento con ese codigo DEIS, o None."""
    return conexion.execute(
        text("SELECT id FROM nucleo.establecimiento WHERE codigo_deis = :codigo"),
        {"codigo": codigo_deis},
    ).scalar()


def serie_del_anio(conexion, codigo, anio):
    """El id del formato de una serie REM para ese año normativo, o None."""
    return conexion.execute(
        text("SELECT id FROM curada.serie_rem WHERE codigo = :codigo AND anio_normativo = :anio"),
        {"codigo": codigo, "anio": anio},
    ).scalar()


def carga_con_la_misma_huella(conexion, huella):
    """El id de la carga que ya trajo este mismo archivo, o None."""
    return conexion.execute(
        text("SELECT id FROM cruda.carga WHERE huella_sha256 = :huella"),
        {"huella": huella},
    ).scalar()


def periodo(conexion, anio, mes):
    """El id del mes de calendario. Si todavia no existe, lo crea."""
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
    return conexion.execute(
        text("SELECT id FROM nucleo.periodo WHERE anio = :anio AND mes = :mes"),
        {"anio": anio, "mes": mes},
    ).scalar()


def anotar_carga(conexion, establecimiento_id, serie_id, periodo_id, ruta, huella, usuario, version):
    """Anota la carga como recibida y devuelve su id."""
    return conexion.execute(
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
            "ruta": ruta,
            "huella": huella,
            "usuario": usuario,
            "version": version,
        },
    ).scalar()


def carga(conexion, carga_id):
    """Los datos de una carga ya guardada, o None."""
    return conexion.execute(
        text(
            "SELECT c.id, c.establecimiento_id, c.serie_id, c.periodo_id, p.anio, p.mes"
            "  FROM cruda.carga c JOIN nucleo.periodo p ON p.id = c.periodo_id"
            " WHERE c.id = :id"
        ),
        {"id": carga_id},
    ).mappings().one_or_none()


def marcar_estado_de_carga(conexion, carga_id, estado):
    """Deja la carga como validada o en cuarentena."""
    conexion.execute(
        text("UPDATE cruda.carga SET estado = :estado WHERE id = :id"),
        {"estado": estado, "id": carga_id},
    )


def secciones_de_la_serie(conexion, serie_id):
    """Las secciones del REM registradas para una serie: donde esta cada tabla."""
    return conexion.execute(
        text(
            "SELECT id, hoja, fila_marcador, filas_encabezado, niveles_encabezado,"
            "       columna_etiquetas, primera_fila_dato, dimensiones_de_fila"
            "  FROM curada.seccion_rem WHERE serie_id = :serie"
        ),
        {"serie": serie_id},
    ).all()


def guardar_celdas(conexion, celdas):
    """Guarda las casillas de una seccion en un solo envio.

    Cada casilla llega como diccionario con carga, seccion, fila, columna, etiqueta,
    ruta de fila, encabezado y valor. Una por una, cada insercion esperaria su respuesta,
    y con la base lejos un libro tardaria minutos.
    """
    if not celdas:
        return

    conexion.execute(
        text(
            "INSERT INTO curada.celda_origen"
            "  (carga_id, seccion_id, fila, columna, etiqueta_fila,"
            "   ruta_fila, ruta_encabezado, valor)"
            " VALUES (:carga, :seccion, :fila, :columna, :etiqueta,"
            "         CAST(:ruta_fila AS jsonb), CAST(:encabezado AS jsonb), :valor)"
        ),
        celdas,
    )


def guardar_observaciones(conexion, observaciones):
    """Guarda las observaciones de validacion de una seccion en un solo envio."""
    if not observaciones:
        return
    conexion.execute(
        text(
            "INSERT INTO cruda.observacion_validacion"
            "  (carga_id, seccion_id, fila, columna, etiqueta_fila, regla, severidad,"
            "   mensaje, valor_encontrado)"
            " VALUES (:carga, :seccion, :fila, :columna, :etiqueta, :regla, :severidad,"
            "         :mensaje, :valor_encontrado)"
        ),
        observaciones,
    )


def observaciones_de_la_carga(conexion, carga_id):
    """Las observaciones de una carga, ordenadas como se leen en el informe."""
    return conexion.execute(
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


def secciones_bloqueadas(conexion, carga_id):
    """Las secciones de esta carga que tienen alguna observacion bloqueante."""
    return set(conexion.execute(
        text(
            "SELECT DISTINCT seccion_id FROM cruda.observacion_validacion"
            " WHERE carga_id = :carga AND severidad = 'bloqueante'"
        ),
        {"carga": carga_id},
    ).scalars())


def recetas_de_la_serie(conexion, serie_id):
    """La version mas nueva de cada indicador que usa secciones de esta serie.

    Las versiones anteriores siguen en el catalogo porque las mediciones ya calculadas
    apuntan a ellas.
    """
    return conexion.execute(
        text(
            "SELECT DISTINCT ON (d.codigo, d.anio_normativo)"
            "       d.id, d.codigo, d.anio_normativo, d.version, d.factor, d.especificacion"
            "  FROM indicadores.definicion_indicador d"
            "  JOIN indicadores.componente_definicion k ON k.definicion_id = d.id"
            "  JOIN curada.seccion_rem s ON s.id = k.seccion_id"
            " WHERE s.serie_id = :serie"
            " ORDER BY d.codigo, d.anio_normativo, d.version DESC"
        ),
        {"serie": serie_id},
    ).all()


def partes_de_la_definicion(conexion, definicion_id, rol):
    """Las partes de un rol de la receta, con su seccion y su selector."""
    if rol not in ("numerador", "denominador"):
        raise ValueError(f"Rol de componente no valido: {rol}")

    return conexion.execute(
        text(
            "SELECT k.seccion_id, k.selector, k.filas, k.selector_fila,"
            " s.hoja, s.codigo"
            "  FROM indicadores.componente_definicion k"
            "  JOIN curada.seccion_rem s ON s.id = k.seccion_id"
            " WHERE k.definicion_id = :id AND k.rol = :rol"
            " ORDER BY k.id"
        ),
        {"id": definicion_id, "rol": rol},
    ).all()


def partes_del_numerador(conexion, definicion_id):
    """Las partes que suma el numerador de una receta."""
    return partes_de_la_definicion(conexion, definicion_id, "numerador")


def partes_del_denominador(conexion, definicion_id):
    """Las partes que forman el denominador de una receta."""
    return partes_de_la_definicion(conexion, definicion_id, "denominador")


def _casillas_de_la_parte(carga_id, parte):
    """Los valores con que se buscan las casillas de una parte de la receta."""
    return {
    "carga": carga_id,
    "seccion": parte.seccion_id,
    "selector": json.dumps(parte.selector),
    "filas": parte.filas,
    "selector_fila": (
        json.dumps(parte.selector_fila)
        if parte.selector_fila is not None
        else None
    ),
}


# El selector busca por significado: las columnas cuyo encabezado contiene lo que pide
# la receta, y solo las filas que nombra. Nunca dice "fila 15, columna E".
CONDICION_DE_LA_PARTE = (
    " WHERE carga_id = :carga AND seccion_id = :seccion"
    "   AND ruta_encabezado @> CAST(:selector AS jsonb)"
    "   AND (CAST(:filas AS text[]) IS NULL"
    "        OR etiqueta_fila = ANY(CAST(:filas AS text[])))"
    "   AND (CAST(:selector_fila AS jsonb) IS NULL"
    "        OR ruta_fila @> CAST(:selector_fila AS jsonb))"
)

def valores_de_la_parte(conexion, carga_id, parte):
    """Los valores de las casillas que esta parte aporta al numerador."""
    return list(conexion.execute(
        text("SELECT valor FROM curada.celda_origen" + CONDICION_DE_LA_PARTE),
        _casillas_de_la_parte(carga_id, parte),
    ).scalars())


def poblacion_inscrita_validada(conexion, establecimiento_id, anio):
    """La poblacion inscrita validada de un año, o None si no esta registrada."""
    return conexion.execute(
        text(
            "SELECT cantidad FROM nucleo.poblacion_inscrita_validada"
            " WHERE establecimiento_id = :establecimiento AND anio = :anio"
        ),
        {"establecimiento": establecimiento_id, "anio": anio},
    ).scalar()


def medicion_vigente(conexion, codigo, anio_normativo, establecimiento_id, periodo_id):
    """La medicion vigente de ese indicador, establecimiento y periodo, o None.

    Puede venir de una version anterior del mismo indicador: la medicion calculada con
    la receta nueva la reemplaza igual.
    """
    return conexion.execute(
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
            "codigo": codigo,
            "anio_normativo": anio_normativo,
            "establecimiento": establecimiento_id,
            "periodo": periodo_id,
        },
    ).scalar()


def anotar_medicion(conexion, medicion):
    """Guarda una medicion y devuelve su id. Las mediciones no se modifican (RN3)."""
    return conexion.execute(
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
        medicion,
    ).scalar()


def anotar_linaje(conexion, medicion_id, carga_id, parte, rol="numerador"):
    """Anota que casillas entraron en una medicion. Devuelve cuantas."""
    if rol not in ("numerador", "denominador"):
        raise ValueError(f"Rol de linaje no valido: {rol}")

    resultado = conexion.execute(
        text(
            "INSERT INTO indicadores.linaje_medicion "
            "(medicion_id, celda_origen_id, rol)"
            " SELECT :medicion, id, :rol FROM curada.celda_origen"
            + CONDICION_DE_LA_PARTE
        ),
        {
            "medicion": medicion_id,
            "rol": rol,
            **_casillas_de_la_parte(carga_id, parte),
        },
    )

    return resultado.rowcount
