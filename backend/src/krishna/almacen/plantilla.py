# El SQL de las plantillas de estructura y proceso: guardar una anotacion con sus
# respuestas y leer la que rige. Que la anotacion este completa y sea de un corte que
# corresponde lo decide el servicio antes de llegar aqui.

from sqlalchemy import text


def _con_respuestas(conexion, registro):
    respuestas = dict(conexion.execute(
        text("SELECT clave, respuesta FROM cruda.respuesta_de_plantilla WHERE registro_id = :id"),
        {"id": registro["id"]},
    ).all())
    return {**registro, "respuestas": respuestas}


def vigente(conexion, establecimiento_id, codigo, anio, corte):
    """La anotacion que rige para ese establecimiento, indicador, año y corte, o None."""
    registro = conexion.execute(
        text(
            "SELECT r.id, r.codigo, r.anio, r.corte, r.fuente, r.fecha_del_documento,"
            "       r.registrado_por, r.registrado_en, r.definicion_id"
            "  FROM cruda.registro_de_plantilla r"
            " WHERE r.establecimiento_id = :establecimiento AND r.codigo = :codigo"
            "   AND r.anio = :anio AND r.corte = :corte"
            "   AND NOT EXISTS (SELECT 1 FROM cruda.registro_de_plantilla n WHERE n.reemplaza_a = r.id)"
        ),
        {"establecimiento": establecimiento_id, "codigo": codigo, "anio": anio, "corte": corte},
    ).mappings().one_or_none()
    return None if registro is None else _con_respuestas(conexion, registro)


def vigentes_del_anio(conexion, establecimiento_id, anio):
    """Las anotaciones que rigen en ese año, de todos los indicadores y cortes."""
    registros = conexion.execute(
        text(
            "SELECT r.id, r.codigo, r.anio, r.corte, r.fuente, r.fecha_del_documento,"
            "       r.registrado_por, r.registrado_en, r.definicion_id,"
            "       (SELECT count(*) FROM cruda.registro_de_plantilla a"
            "         WHERE a.establecimiento_id = r.establecimiento_id AND a.codigo = r.codigo"
            "           AND a.anio = r.anio AND a.corte = r.corte) - 1 AS anteriores"
            "  FROM cruda.registro_de_plantilla r"
            " WHERE r.establecimiento_id = :establecimiento AND r.anio = :anio"
            "   AND NOT EXISTS (SELECT 1 FROM cruda.registro_de_plantilla n WHERE n.reemplaza_a = r.id)"
            " ORDER BY r.codigo, r.corte"
        ),
        {"establecimiento": establecimiento_id, "anio": anio},
    ).mappings().all()
    return [_con_respuestas(conexion, r) for r in registros]


def guardar(conexion, establecimiento_id, codigo, definicion_id, anio, corte, fuente,
            fecha_del_documento, registrado_por, respuestas, anterior):
    """Guarda una anotacion con sus respuestas y devuelve su id.

    anterior es la anotacion que esta reemplaza, la que quien anota vio como vigente, o
    None si vio que no habia ninguna. Igual que con las metas, se recibe y no se busca:
    si otro anoto entre medio, la base rechaza al segundo. Solo se acepta una anterior
    del mismo establecimiento, indicador, año y corte.
    """
    nuevo = conexion.execute(
        text(
            "INSERT INTO cruda.registro_de_plantilla"
            "  (establecimiento_id, codigo, definicion_id, anio, corte, fuente,"
            "   fecha_del_documento, registrado_por, reemplaza_a)"
            " VALUES (:establecimiento, :codigo, :definicion, :anio, :corte, :fuente,"
            "         :fecha, :registrado_por,"
            "   (SELECT id FROM cruda.registro_de_plantilla"
            "     WHERE id = :anterior AND establecimiento_id = :establecimiento"
            "       AND codigo = :codigo AND anio = :anio AND corte = :corte))"
            " RETURNING id"
        ),
        {
            "establecimiento": establecimiento_id,
            "codigo": codigo,
            "definicion": definicion_id,
            "anio": anio,
            "corte": corte,
            "fuente": fuente,
            "fecha": fecha_del_documento,
            "registrado_por": registrado_por,
            "anterior": anterior,
        },
    ).scalar()
    conexion.execute(
        text(
            "INSERT INTO cruda.respuesta_de_plantilla (registro_id, clave, respuesta)"
            " VALUES (:registro, :clave, :respuesta)"
        ),
        [{"registro": nuevo, "clave": clave, "respuesta": respuesta} for clave, respuesta in respuestas.items()],
    )
    return nuevo


def historial(conexion, establecimiento_id, codigo, anio, corte):
    """Todas las anotaciones de ese indicador y corte, de la que rige a la primera."""
    return conexion.execute(
        text(
            "SELECT r.id, r.fuente, r.fecha_del_documento, r.registrado_por, r.registrado_en,"
            "       r.reemplaza_a,"
            "       NOT EXISTS (SELECT 1 FROM cruda.registro_de_plantilla n"
            "                    WHERE n.reemplaza_a = r.id) AS vigente"
            "  FROM cruda.registro_de_plantilla r"
            " WHERE r.establecimiento_id = :establecimiento AND r.codigo = :codigo"
            "   AND r.anio = :anio AND r.corte = :corte"
            " ORDER BY r.id DESC"
        ),
        {"establecimiento": establecimiento_id, "codigo": codigo, "anio": anio, "corte": corte},
    ).mappings().all()


def registro(conexion, registro_id):
    """Una anotacion cualquiera, vigente o no, con sus respuestas, o None."""
    fila = conexion.execute(
        text(
            "SELECT r.id, r.codigo, r.anio, r.corte, r.fuente, r.fecha_del_documento,"
            "       r.registrado_por, r.registrado_en, r.definicion_id"
            "  FROM cruda.registro_de_plantilla r WHERE r.id = :id"
        ),
        {"id": registro_id},
    ).mappings().one_or_none()
    return None if fila is None else _con_respuestas(conexion, fila)
