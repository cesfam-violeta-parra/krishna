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
    """El formato de una serie REM para ese año normativo —su id y los meses en que se
    informa, o None si es todos—, o None si no esta registrado."""
    return conexion.execute(
        text("SELECT id, meses FROM curada.serie_rem WHERE codigo = :codigo AND anio_normativo = :anio"),
        {"codigo": codigo, "anio": anio},
    ).mappings().one_or_none()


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


def anotar_carga(
    conexion, establecimiento_id, serie_id, periodo_id, ruta, huella, usuario, version,
    nombre_archivo=None,
):
    """Anota la carga como recibida y devuelve su id."""
    return conexion.execute(
        text(
            "INSERT INTO cruda.carga"
            "  (establecimiento_id, serie_id, periodo_id, archivo_ruta, nombre_archivo,"
            "   huella_sha256, cargado_por, version_esquema, estado)"
            " VALUES (:establecimiento, :serie, :periodo, :ruta, :nombre,"
            "         :huella, :usuario, :version, 'recibida')"
            " RETURNING id"
        ),
        {
            "establecimiento": establecimiento_id,
            "serie": serie_id,
            "periodo": periodo_id,
            "ruta": ruta,
            "nombre": nombre_archivo,
            "huella": huella,
            "usuario": usuario,
            "version": version,
        },
    ).scalar()


def carga(conexion, carga_id):
    """Los datos de una carga ya guardada, o None."""
    return conexion.execute(
        text(
            "SELECT c.id, c.establecimiento_id, c.serie_id, s.codigo AS serie, c.periodo_id,"
            "       p.anio, p.mes, c.archivo_ruta, c.estado, c.archivada_en"
            "  FROM cruda.carga c"
            "  JOIN nucleo.periodo p ON p.id = c.periodo_id"
            "  JOIN curada.serie_rem s ON s.id = c.serie_id"
            " WHERE c.id = :id"
        ),
        {"id": carga_id},
    ).mappings().one_or_none()


def marcar_estado_de_carga(conexion, carga_id, estado):
    """Deja la carga como validada o en cuarentena, y anota cuando termino de procesarse."""
    conexion.execute(
        text(
            "UPDATE cruda.carga SET estado = :estado, procesada_en = now(), motivo_rechazo = NULL"
            " WHERE id = :id"
        ),
        {"estado": estado, "id": carga_id},
    )


# ---------------------------------------------------------------------------
# Guardar ahora, procesar despues.
# ---------------------------------------------------------------------------
#
# Subir un libro lo deja recibido; el servicio lo procesa despues, de a uno. Estas son
# las consultas de esa cola. La cola no es una tabla aparte: son las cargas en estado
# recibida, de la mas antigua a la mas nueva.

def tomar_la_siguiente(conexion):
    """Toma la carga recibida mas antigua, la marca procesando y devuelve su id, o None.

    Tomarla y marcarla van en una sola sentencia, y la que esta tomada por otro se
    salta (SKIP LOCKED): aunque dos procesadores corrieran a la vez, nunca tomarian la
    misma carga. Una archivada no se toma: espera en el archivo.
    """
    return conexion.execute(
        text(
            "UPDATE cruda.carga SET estado = 'procesando'"
            " WHERE id = ("
            "   SELECT id FROM cruda.carga WHERE estado = 'recibida' AND archivada_en IS NULL"
            "    ORDER BY cargado_en, id LIMIT 1 FOR UPDATE SKIP LOCKED"
            " )"
            " RETURNING id"
        )
    ).scalar()


def marcar_rechazada(conexion, carga_id, motivo):
    """Deja la carga rechazada con su motivo. El libro sigue guardado en disco."""
    conexion.execute(
        text(
            "UPDATE cruda.carga"
            "   SET estado = 'rechazada', motivo_rechazo = :motivo, procesada_en = now()"
            " WHERE id = :id"
        ),
        {"motivo": motivo, "id": carga_id},
    )


def volver_a_recibida(conexion, carga_id):
    """Devuelve una carga rechazada a la cola. Devuelve si estaba rechazada.

    Una archivada no vuelve: primero hay que sacarla del archivo.
    """
    return conexion.execute(
        text(
            "UPDATE cruda.carga"
            "   SET estado = 'recibida', motivo_rechazo = NULL, procesada_en = NULL"
            " WHERE id = :id AND estado = 'rechazada' AND archivada_en IS NULL"
            " RETURNING id"
        ),
        {"id": carga_id},
    ).scalar() is not None


def archivar(conexion, carga_id):
    """Archiva una carga. Devuelve si se archivo.

    No se archiva una que ya lo esta, ni una que se esta procesando: su transaccion
    todavia esta abierta, y archivarla a la mitad dejaria sus cifras a la vista.
    """
    return conexion.execute(
        text(
            "UPDATE cruda.carga SET archivada_en = now()"
            " WHERE id = :id AND archivada_en IS NULL AND estado <> 'procesando'"
            " RETURNING id"
        ),
        {"id": carga_id},
    ).scalar() is not None


def archivar_todas(conexion):
    """Archiva todas las que no estan archivadas ni procesandose. Devuelve cuantas."""
    return conexion.execute(
        text(
            "UPDATE cruda.carga SET archivada_en = now()"
            " WHERE archivada_en IS NULL AND estado <> 'procesando'"
        )
    ).rowcount


def sacar_del_archivo(conexion, carga_id):
    """Devuelve una carga archivada a la lista. Devuelve si estaba archivada."""
    return conexion.execute(
        text(
            "UPDATE cruda.carga SET archivada_en = NULL"
            " WHERE id = :id AND archivada_en IS NOT NULL"
            " RETURNING id"
        ),
        {"id": carga_id},
    ).scalar() is not None


def archivadas(conexion):
    """Los ids de las cargas archivadas, de la mas vieja a la mas nueva."""
    return conexion.execute(
        text("SELECT id FROM cruda.carga WHERE archivada_en IS NOT NULL ORDER BY id")
    ).scalars().all()


def eliminar(conexion, carga_id):
    """Borra una carga archivada con todo lo que dejo, y anota que se borro.

    Devuelve donde estaba guardado su archivo, para que quien llama lo borre del disco
    despues de confirmar la transaccion; o None si la carga no existe o no esta
    archivada, que es lo unico que se puede eliminar.

    Si una medicion de otra carga reemplazaba a una de esta —un libro mas nuevo del
    mismo mes—, no puede quedar apuntando a algo que ya no existe. Pasa a reemplazar a
    la anterior de la cadena que no sea de esta carga, o a nada si no hay: es lo que
    habria reemplazado si esta carga nunca se hubiera subido.
    """
    carga = conexion.execute(
        text(
            "SELECT c.id, c.establecimiento_id, p.anio, p.mes, c.nombre_archivo,"
            "       c.huella_sha256, c.cargado_en, c.archivada_en, c.archivo_ruta"
            "  FROM cruda.carga c JOIN nucleo.periodo p ON p.id = c.periodo_id"
            " WHERE c.id = :id AND c.archivada_en IS NOT NULL"
            " FOR UPDATE OF c"
        ),
        {"id": carga_id},
    ).mappings().one_or_none()
    if carga is None:
        return None

    # Mientras se reengancha una cadena puede haber por un momento dos primeras: la de
    # esta carga, que se va a borrar, y la que pasa a ocupar su lugar. La base lo revisa
    # al confirmar, cuando la de esta carga ya no esta.
    conexion.execute(text("SET CONSTRAINTS indicadores.medicion_una_primera DEFERRED"))

    anterior_de = dict(conexion.execute(
        text("SELECT id, reemplaza_a FROM indicadores.medicion WHERE carga_id = :id"),
        {"id": carga_id},
    ).all())
    suyas = list(anterior_de)
    ajenas = conexion.execute(
        text(
            "SELECT id, reemplaza_a FROM indicadores.medicion"
            " WHERE reemplaza_a = ANY(:suyas) AND carga_id IS DISTINCT FROM :id"
        ),
        {"suyas": suyas, "id": carga_id},
    ).all()

    # Primero las de esta carga sueltan a su anterior: si no, la ajena que pasa a
    # apuntar a esa misma chocaria con el UNIQUE de reemplaza_a.
    conexion.execute(
        text(
            "UPDATE indicadores.medicion SET reemplaza_a = NULL, motivo_reemplazo = NULL"
            " WHERE carga_id = :id"
        ),
        {"id": carga_id},
    )
    for ajena in ajenas:
        anterior = anterior_de.get(ajena.reemplaza_a)
        while anterior in anterior_de:
            anterior = anterior_de[anterior]
        conexion.execute(
            text(
                "UPDATE indicadores.medicion"
                "   SET reemplaza_a = :anterior,"
                "       motivo_reemplazo = CASE WHEN CAST(:anterior AS bigint) IS NULL THEN NULL"
                "                               ELSE motivo_reemplazo END"
                " WHERE id = :id"
            ),
            {"anterior": anterior, "id": ajena.id},
        )

    for orden in (
        "DELETE FROM indicadores.linaje_medicion"
        " WHERE medicion_id = ANY(:suyas)"
        "    OR celda_origen_id IN (SELECT id FROM curada.celda_origen WHERE carga_id = :id)",
        "DELETE FROM indicadores.medicion WHERE carga_id = :id",
        "DELETE FROM cruda.observacion_validacion WHERE carga_id = :id",
        "DELETE FROM curada.celda_origen WHERE carga_id = :id",
    ):
        conexion.execute(text(orden), {"suyas": suyas, "id": carga_id})

    conexion.execute(
        text(
            "INSERT INTO cruda.carga_eliminada"
            "  (carga_id, establecimiento_id, anio, mes, nombre_archivo, huella,"
            "   cargada_en, archivada_en)"
            " VALUES (:id, :establecimiento_id, :anio, :mes, :nombre_archivo, :huella_sha256,"
            "         :cargado_en, :archivada_en)"
        ),
        dict(carga),
    )
    conexion.execute(text("DELETE FROM cruda.carga WHERE id = :id"), {"id": carga_id})
    return carga["archivo_ruta"]


def soltar_las_que_quedaron_procesando(conexion):
    """Las que quedaron procesando sin nadie que las procese vuelven a la cola.

    Quedan asi si el servicio se cae a la mitad de un libro, o si la base falla mientras
    se procesa y falla otra vez al anotar el rechazo. Su transaccion se deshizo, asi que
    no dejaron nada a medias: basta con volver a ponerlas en recibida. Devuelve cuantas.

    Se llama solo al arrancar el servicio, antes de procesar nada: ahi nadie las esta
    procesando. Supone una sola instancia del servicio, que es como corre en parra
    (compose.yaml): con dos, al reiniciarse una devolveria a la cola lo que la otra esta
    procesando, y ese libro se procesaria dos veces.
    """
    return conexion.execute(
        text("UPDATE cruda.carga SET estado = 'recibida' WHERE estado = 'procesando'")
    ).rowcount


def libros_guardados(conexion, carga_id=None):
    """Los libros subidos, del mas nuevo al mas viejo, con su estado y sus casillas.

    Con carga_id, solo ese.
    """
    return conexion.execute(
        text(
            "SELECT c.id, c.nombre_archivo, c.estado, c.motivo_rechazo,"
            "       c.cargado_en, c.procesada_en, c.cargado_por, c.archivada_en,"
            "       e.nombre AS establecimiento, p.anio, p.mes,"
            "       s.codigo AS serie, s.meses AS meses_de_la_serie,"
            "       (SELECT count(*) FROM curada.celda_origen o WHERE o.carga_id = c.id) AS casillas,"
            "       (SELECT count(*) FROM cruda.observacion_validacion v"
            "         WHERE v.carga_id = c.id AND v.severidad = 'bloqueante') AS bloqueantes,"
            "       (SELECT count(*) FROM cruda.observacion_validacion v"
            "         WHERE v.carga_id = c.id AND v.severidad = 'advertencia') AS advertencias"
            "  FROM cruda.carga c"
            "  JOIN nucleo.establecimiento e ON e.id = c.establecimiento_id"
            "  JOIN nucleo.periodo p ON p.id = c.periodo_id"
            "  JOIN curada.serie_rem s ON s.id = c.serie_id"
            " WHERE CAST(:carga AS bigint) IS NULL OR c.id = :carga"
            " ORDER BY c.cargado_en DESC, c.id DESC"
        ),
        {"carga": carga_id},
    ).mappings().all()


def mediciones_de_la_carga(conexion, carga_id):
    """Las mediciones que se calcularon con casillas de esta carga.

    Se buscan por el linaje y no por el periodo: una medicion del mismo mes calculada
    con otro libro no es de este.
    """
    return conexion.execute(
        text(
            "SELECT DISTINCT m.id, d.codigo, m.valor, m.no_calculable"
            "  FROM indicadores.linaje_medicion l"
            "  JOIN curada.celda_origen o ON o.id = l.celda_origen_id"
            "  JOIN indicadores.medicion m ON m.id = l.medicion_id"
            "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
            " WHERE o.carga_id = :carga"
            " ORDER BY d.codigo"
        ),
        {"carga": carga_id},
    ).mappings().all()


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


# La version mas nueva de cada indicador, con cuantas series distintas usan sus partes.
_RECETAS_VIGENTES = (
    "SELECT d.*,"
    "       (SELECT count(DISTINCT s.serie_id)"
    "          FROM indicadores.componente_definicion k"
    "          JOIN curada.seccion_rem s ON s.id = k.seccion_id"
    "         WHERE k.definicion_id = d.id) AS series"
    "  FROM (SELECT DISTINCT ON (codigo, anio_normativo)"
    "               id, codigo, anio_normativo, version, factor, especificacion"
    "          FROM indicadores.definicion_indicador"
    "         ORDER BY codigo, anio_normativo, version DESC) d"
)


def recetas_de_la_serie(conexion, serie_id):
    """La version mas nueva de cada indicador que sale solo de esta serie.

    Las versiones anteriores siguen en el catalogo porque las mediciones ya calculadas
    apuntan a ellas. Los que juntan esta serie con otra no van: necesitan libros de las
    dos, y los calcula servicio/cargas.calcular_cruzadas.
    """
    return conexion.execute(
        text(
            "SELECT * FROM (" + _RECETAS_VIGENTES + ") d"
            " WHERE d.series = 1"
            "   AND EXISTS (SELECT 1 FROM indicadores.componente_definicion k"
            "                 JOIN curada.seccion_rem s ON s.id = k.seccion_id"
            "                WHERE k.definicion_id = d.id AND s.serie_id = :serie)"
        ),
        {"serie": serie_id},
    ).all()


def recetas_cruzadas(conexion, anio_normativo):
    """La version mas nueva de cada indicador de un año que junta partes de mas de una serie."""
    return conexion.execute(
        text("SELECT * FROM (" + _RECETAS_VIGENTES + ") d WHERE d.series > 1 AND d.anio_normativo = :anio"),
        {"anio": anio_normativo},
    ).all()


def libros_a_la_vista(conexion, establecimiento_id, anios, procesadas):
    """El libro del que salen, en cada mes y serie, los indicadores que juntan dos series
    (calcular_cruzadas), como {(año, mes, serie): carga}.

    Es el ultimo que se subio de los que ya se procesaron —el de id mas alto entre los
    que estan en un estado de procesadas—, aunque otro haya terminado de procesarse
    despues. Los indicadores de una sola serie no lo miran: para ellos vale la medicion
    del ultimo libro procesado o recalculado. Los dos solo difieren si se reintenta o
    recalcula un libro viejo cuando ya hay uno nuevo. Si este libro esta archivado, el
    mes no tiene libro y no hay cruzados de ese mes.
    """
    filas = conexion.execute(
        text(
            "SELECT DISTINCT ON (p.anio, p.mes, s.codigo)"
            "       c.id, c.serie_id, s.codigo AS serie, p.anio, p.mes, c.archivada_en"
            "  FROM cruda.carga c"
            "  JOIN nucleo.periodo p ON p.id = c.periodo_id"
            "  JOIN curada.serie_rem s ON s.id = c.serie_id"
            " WHERE c.establecimiento_id = :establecimiento"
            "   AND p.anio = ANY(:anios) AND c.estado = ANY(:procesadas)"
            " ORDER BY p.anio, p.mes, s.codigo, c.id DESC"
        ),
        {"establecimiento": establecimiento_id, "anios": list(anios), "procesadas": list(procesadas)},
    ).mappings().all()
    return {(f["anio"], f["mes"], f["serie"]): dict(f) for f in filas if f["archivada_en"] is None}


def seccion_en_la_serie(conexion, hoja, codigo, serie_id):
    """La misma seccion —la misma hoja y el mismo codigo— en el formato de otro año, o None.

    La foto de diciembre de 2026 rige en enero de 2027, y su libro se leyo con el
    formato de 2026: la receta de 2027 la busca por su nombre.
    """
    return conexion.execute(
        text("SELECT id FROM curada.seccion_rem WHERE serie_id = :serie AND hoja = :hoja AND codigo = :codigo"),
        {"serie": serie_id, "hoja": hoja, "codigo": codigo},
    ).scalar()


def partes_de_la_definicion(conexion, definicion_id, rol):
    """Las partes de un rol de la receta, con su seccion y su selector."""
    if rol not in ("numerador", "denominador"):
        raise ValueError(f"Rol de componente no valido: {rol}")

    return conexion.execute(
        text(
            "SELECT k.seccion_id, k.selector, k.filas, k.selector_fila, k.operador,"
            " s.hoja, s.codigo, s.serie_id, sr.codigo AS serie, sr.se_suma, sr.meses"
            "  FROM indicadores.componente_definicion k"
            "  JOIN curada.seccion_rem s ON s.id = k.seccion_id"
            "  JOIN curada.serie_rem sr ON sr.id = s.serie_id"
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
    """La poblacion inscrita validada que rige para un año, o None si no esta registrada."""
    return conexion.execute(
        text(
            "SELECT cantidad FROM nucleo.poblacion_inscrita_vigente"
            " WHERE establecimiento_id = :establecimiento AND anio = :anio"
        ),
        {"establecimiento": establecimiento_id, "anio": anio},
    ).scalar()


def medicion_vigente(conexion, codigo, anio_normativo, establecimiento_id, periodo_id):
    """La medicion vigente de ese indicador, establecimiento y periodo, o None.

    Puede venir de una version anterior del mismo indicador: la medicion calculada con
    la receta nueva la reemplaza igual. Y puede ser de una carga archivada: aunque ya no
    se muestre, sigue siendo la ultima de la cadena, y la nueva la reemplaza a ella.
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
    """Guarda una medicion y devuelve su id. Las mediciones no se modifican (RN3).

    Sale de una carga —un libro— o de una anotacion de plantilla; la que no viene, va
    vacia.
    """
    medicion = {"carga": None, "registro_de_plantilla": None, **medicion}
    return conexion.execute(
        text(
            # El codigo y el año se copian de la definicion: con ellos la base revisa que
            # haya una sola medicion vigente por indicador y mes (medicion_una_primera).
            "INSERT INTO indicadores.medicion"
            "  (definicion_id, codigo, anio_normativo, version_definicion, establecimiento_id,"
            "   periodo_id, corte, numerador, denominador, valor, no_calculable,"
            "   causa_no_calculable, reemplaza_a, motivo_reemplazo, carga_id,"
            "   registro_de_plantilla_id)"
            " SELECT :definicion, d.codigo, d.anio_normativo, :version, :establecimiento,"
            "        :periodo, :corte, :numerador, :denominador, :valor, :no_calculable,"
            "        :causa, :reemplaza_a, :motivo_reemplazo, :carga, :registro_de_plantilla"
            "   FROM indicadores.definicion_indicador d WHERE d.id = :definicion"
            " RETURNING id"
        ),
        medicion,
    ).scalar()


def anotar_linaje(conexion, medicion_id, carga_id, parte, rol="numerador", signo=1):
    """Anota que casillas entraron en una medicion, y si sumaron o restaron. Devuelve cuantas."""
    if rol not in ("numerador", "denominador"):
        raise ValueError(f"Rol de linaje no valido: {rol}")

    resultado = conexion.execute(
        text(
            "INSERT INTO indicadores.linaje_medicion "
            "(medicion_id, celda_origen_id, rol, signo)"
            " SELECT :medicion, id, :rol, :signo FROM curada.celda_origen"
            + CONDICION_DE_LA_PARTE
        ),
        {
            "medicion": medicion_id,
            "rol": rol,
            "signo": signo,
            **_casillas_de_la_parte(carga_id, parte),
        },
    )

    return resultado.rowcount


def libros_del_linaje(conexion, medicion_id):
    """De que cargas salieron las casillas de una medicion."""
    return set(conexion.execute(
        text(
            "SELECT DISTINCT o.carga_id FROM indicadores.linaje_medicion l"
            "  JOIN curada.celda_origen o ON o.id = l.celda_origen_id"
            " WHERE l.medicion_id = :id"
        ),
        {"id": medicion_id},
    ).scalars())


def medicion(conexion, medicion_id):
    """Lo que dice una medicion: con que receta y que carga se hizo, y su cifra."""
    return conexion.execute(
        text(
            "SELECT id, definicion_id, carga_id, numerador, denominador, valor, no_calculable,"
            "       causa_no_calculable"
            "  FROM indicadores.medicion WHERE id = :id"
        ),
        {"id": medicion_id},
    ).mappings().one_or_none()


def tomar_candado(conexion, clave):
    """Toma el candado del procesador, si esta libre. Devuelve si lo tomo.

    Es un candado de la sesion: dura mientras la conexion siga abierta, y si el servicio
    se cae la base lo suelta sola.
    """
    return conexion.execute(text("SELECT pg_try_advisory_lock(:clave)"), {"clave": clave}).scalar()


def esperar_turno(conexion, clave):
    """Espera un candado que dura lo que la transaccion: se suelta solo al confirmarla.

    Mientras otra transaccion lo tenga, esta espera, y despues ve lo que la otra dejo.
    """
    conexion.execute(text("SELECT pg_advisory_xact_lock(:clave)"), {"clave": clave})


def soltar_candado(conexion, clave):
    conexion.execute(text("SELECT pg_advisory_unlock(:clave)"), {"clave": clave})
