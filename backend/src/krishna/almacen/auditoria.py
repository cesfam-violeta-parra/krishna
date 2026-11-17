# La bitacora de auditoria en la base: anotar, leer y revisar que nadie la haya tocado.
#
# La cadena de huellas la arma la base al insertar (la migracion d2f8b6a4c917 explica
# como); aqui solo se inserta lo que paso. Quien llama anota al final de su transaccion,
# para que el registro se confirme o se deshaga junto con lo que cuenta, y porque el
# candado de la cadena se queda tomado hasta que la transaccion termina.

import json
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import text


def _en_json(valor):
    """Lo que json no sabe escribir solo. Una cifra va como texto, para no perder decimales."""
    if isinstance(valor, Decimal):
        return str(valor)
    if isinstance(valor, (date, datetime)):
        return valor.isoformat()
    raise TypeError(f"No se puede anotar en la bitacora un {type(valor).__name__}")


def anotar(conexion, usuario, accion, objeto=None, detalle=None):
    """Agrega un registro a la bitacora, en la transaccion de quien llama."""
    conexion.execute(
        text(
            "INSERT INTO nucleo.registro_auditoria (usuario, accion, objeto, detalle)"
            " VALUES (:usuario, :accion, :objeto, CAST(:detalle AS jsonb))"
        ),
        {
            "usuario": usuario,
            "accion": accion,
            "objeto": objeto,
            "detalle": json.dumps(detalle or {}, default=_en_json, ensure_ascii=False),
        },
    )


def registros(conexion, accion=None, usuario=None, desde=None, hasta=None, antes_de=None, limite=100):
    """Los registros del mas nuevo al mas viejo, filtrados.

    desde y hasta son dias de Chile, los dos incluidos. antes_de es la posicion del
    ultimo registro que ya se mostro: asi se pide la pagina siguiente sin saltarse ni
    repetir ninguno aunque lleguen registros nuevos entre medio.
    """
    return conexion.execute(
        text(
            "SELECT id, posicion, ocurrido_en, usuario, accion, objeto, detalle"
            "  FROM nucleo.registro_auditoria"
            " WHERE (CAST(:accion AS text) IS NULL OR accion = :accion)"
            "   AND (CAST(:usuario AS text) IS NULL OR usuario = :usuario)"
            "   AND (CAST(:desde AS date) IS NULL"
            "        OR (ocurrido_en AT TIME ZONE 'America/Santiago')::date >= :desde)"
            "   AND (CAST(:hasta AS date) IS NULL"
            "        OR (ocurrido_en AT TIME ZONE 'America/Santiago')::date <= :hasta)"
            "   AND (CAST(:antes_de AS bigint) IS NULL OR posicion < :antes_de)"
            " ORDER BY posicion DESC"
            " LIMIT :limite"
        ),
        {
            "accion": accion,
            "usuario": usuario,
            "desde": desde,
            "hasta": hasta,
            "antes_de": antes_de,
            "limite": limite,
        },
    ).mappings().all()


def usuarios_de_la_bitacora(conexion):
    """Todos los que aparecen en la bitacora, para elegir por quien filtrar."""
    return conexion.execute(
        text("SELECT DISTINCT usuario FROM nucleo.registro_auditoria ORDER BY usuario")
    ).scalars().all()


# Si la bitacora sigue entera: cuantos registros hay y la posicion del primero alterado. La
# corre revisar_la_cadena, y tambien el simulacro de los respaldos, con el psql de la base
# restaurada (almacen/respaldos.py).
CADENA = (
    "SELECT count(*) AS registros, min(posicion) FILTER (WHERE alterado) AS primero_alterado"
    "  FROM ("
    "    SELECT posicion,"
    "           huella <> nucleo.huella_de_auditoria("
    "               huella_anterior, posicion, ocurrido_en, usuario, accion, objeto, detalle)"
    "           OR huella_anterior IS DISTINCT FROM lag(huella) OVER (ORDER BY posicion)"
    "           OR posicion <> coalesce(lag(posicion) OVER (ORDER BY posicion), 0) + 1"
    "           AS alterado"
    "      FROM nucleo.registro_auditoria"
    "  ) cadena"
)


def revisar_la_cadena(conexion):
    """Cuantos registros hay y la posicion del primero alterado, o None si ninguno.

    Un registro esta alterado si su huella no es la que da su contenido, si no cuelga de
    la huella del anterior, o si falta uno entre medio. La huella se recalcula con la
    misma funcion de la base que la escribio: hacerlo aqui de nuevo arriesgaria que las
    dos formas de escribir un detalle no coincidieran.
    """
    fila = conexion.execute(text(CADENA)).mappings().one()
    return {"registros": fila["registros"], "primero_alterado": fila["primero_alterado"]}


def acciones_de(conexion, usuario, salvo=()):
    """Cuantas veces aparece alguien haciendo algo en la bitacora, sin contar las acciones
    que se nombran en salvo."""
    return conexion.execute(
        text(
            "SELECT count(*) FROM nucleo.registro_auditoria"
            " WHERE usuario = :usuario AND NOT (accion = ANY(:salvo))"
        ),
        {"usuario": usuario, "salvo": list(salvo)},
    ).scalar()
