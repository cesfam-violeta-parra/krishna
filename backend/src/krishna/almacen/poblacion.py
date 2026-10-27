# El SQL de la poblacion por sexo y edad: guardar un documento con sus tramos y leer el
# que rige. Que los tramos esten bien armados lo decide dominio/poblacion.py antes de
# llegar aqui.

from sqlalchemy import text

from krishna.dominio.poblacion import Tramo


def vigente(conexion, establecimiento_id, anio):
    """El documento que rige para ese establecimiento y año, con sus tramos, o None."""
    documento = conexion.execute(
        text(
            "SELECT id, establecimiento_id, anio, fuente, registrado_por, registrado_en"
            "  FROM nucleo.poblacion_por_tramos_vigente"
            " WHERE establecimiento_id = :establecimiento AND anio = :anio"
        ),
        {"establecimiento": establecimiento_id, "anio": anio},
    ).mappings().one_or_none()
    if documento is None:
        return None
    return {**documento, "tramos": tramos_de(conexion, documento["id"])}


def tramos_de(conexion, poblacion_id):
    """Los tramos de un documento, por sexo y edad."""
    filas = conexion.execute(
        text(
            "SELECT sexo, edad_desde, edad_hasta, cantidad FROM nucleo.tramo_de_poblacion"
            " WHERE poblacion_id = :id ORDER BY sexo, edad_desde"
        ),
        {"id": poblacion_id},
    ).all()
    return [Tramo(f.sexo, f.edad_desde, f.edad_hasta, f.cantidad) for f in filas]


def guardar(conexion, establecimiento_id, anio, tramos, fuente, registrado_por, anterior):
    """Guarda un documento con sus tramos y devuelve su id.

    anterior es el documento que este reemplaza, el que quien guarda vio como vigente, o
    None si vio que no habia ninguno. Igual que con las metas, se recibe y no se busca:
    si otro guardo uno entre medio, los dos dicen reemplazar al mismo y la base rechaza
    al segundo. Solo se acepta un anterior del mismo establecimiento y año.
    """
    nuevo = conexion.execute(
        text(
            "INSERT INTO nucleo.poblacion_por_tramos"
            "  (establecimiento_id, anio, fuente, registrado_por, reemplaza_a)"
            " VALUES (:establecimiento, :anio, :fuente, :registrado_por,"
            "   (SELECT id FROM nucleo.poblacion_por_tramos"
            "     WHERE id = :anterior AND establecimiento_id = :establecimiento"
            "       AND anio = :anio))"
            " RETURNING id"
        ),
        {
            "establecimiento": establecimiento_id,
            "anio": anio,
            "fuente": fuente,
            "registrado_por": registrado_por,
            "anterior": anterior,
        },
    ).scalar()
    conexion.execute(
        text(
            "INSERT INTO nucleo.tramo_de_poblacion"
            "  (poblacion_id, sexo, edad_desde, edad_hasta, cantidad)"
            " VALUES (:poblacion, :sexo, :desde, :hasta, :cantidad)"
        ),
        [
            {
                "poblacion": nuevo,
                "sexo": t.sexo,
                "desde": t.desde,
                "hasta": t.hasta,
                "cantidad": t.cantidad,
            }
            for t in tramos
        ],
    )
    return nuevo


def historial(conexion, establecimiento_id, anio):
    """Todos los documentos de ese establecimiento y año, del vigente al primero."""
    return conexion.execute(
        text(
            "SELECT p.id, p.fuente, p.registrado_por, p.registrado_en, p.reemplaza_a,"
            "       NOT EXISTS (SELECT 1 FROM nucleo.poblacion_por_tramos r"
            "                    WHERE r.reemplaza_a = p.id) AS vigente,"
            "       (SELECT sum(t.cantidad) FROM nucleo.tramo_de_poblacion t"
            "         WHERE t.poblacion_id = p.id) AS total"
            "  FROM nucleo.poblacion_por_tramos p"
            " WHERE p.establecimiento_id = :establecimiento AND p.anio = :anio"
            " ORDER BY p.id DESC"
        ),
        {"establecimiento": establecimiento_id, "anio": anio},
    ).mappings().all()


# ---------------------------------------------------------------------------
# La poblacion total: el numero que FONASA valida para el año, sin tramos. Tiene el mismo
# historial que los tramos: un documento nuevo reemplaza al anterior, y el anterior queda.
# ---------------------------------------------------------------------------

def total_vigente(conexion, establecimiento_id, anio):
    """La poblacion total que rige para ese establecimiento y año, o None."""
    return conexion.execute(
        text(
            "SELECT id, cantidad, fuente, registrado_por, registrado_en"
            "  FROM nucleo.poblacion_inscrita_vigente"
            " WHERE establecimiento_id = :establecimiento AND anio = :anio"
        ),
        {"establecimiento": establecimiento_id, "anio": anio},
    ).mappings().one_or_none()


def historial_del_total(conexion, establecimiento_id, anio):
    """Todas las poblaciones totales de ese establecimiento y año, de la vigente a la primera."""
    return conexion.execute(
        text(
            "SELECT p.id, p.cantidad, p.fuente, p.registrado_por, p.registrado_en, p.reemplaza_a,"
            "       NOT EXISTS (SELECT 1 FROM nucleo.poblacion_inscrita_validada r"
            "                    WHERE r.reemplaza_a = p.id) AS vigente"
            "  FROM nucleo.poblacion_inscrita_validada p"
            " WHERE p.establecimiento_id = :establecimiento AND p.anio = :anio"
            " ORDER BY p.id DESC"
        ),
        {"establecimiento": establecimiento_id, "anio": anio},
    ).mappings().all()


def guardar_total(conexion, establecimiento_id, anio, cantidad, fuente, registrado_por, anterior):
    """Guarda una poblacion total y devuelve su id.

    anterior es la que quien guarda vio como vigente, o None si vio que no habia. Igual
    que con los tramos: si otro guardo una entre medio, las dos dicen reemplazar a la
    misma y la base rechaza a la segunda. Solo se acepta una anterior del mismo
    establecimiento y año.
    """
    return conexion.execute(
        text(
            "INSERT INTO nucleo.poblacion_inscrita_validada"
            "  (establecimiento_id, anio, cantidad, fuente, registrado_por, reemplaza_a)"
            " VALUES (:establecimiento, :anio, :cantidad, :fuente, :registrado_por,"
            "   (SELECT id FROM nucleo.poblacion_inscrita_validada"
            "     WHERE id = :anterior AND establecimiento_id = :establecimiento"
            "       AND anio = :anio))"
            " RETURNING id"
        ),
        {
            "establecimiento": establecimiento_id,
            "anio": anio,
            "cantidad": cantidad,
            "fuente": fuente,
            "registrado_por": registrado_por,
            "anterior": anterior,
        },
    ).scalar()
