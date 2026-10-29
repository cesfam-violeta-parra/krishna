# Donde quedan los compromisos de gestion y su seguimiento. Todo el SQL de eso esta aqui.
#
# El estado de un compromiso no se guarda en el compromiso: es el de su ultimo
# seguimiento, o pendiente si todavia no tiene ninguno. Asi un compromiso nunca se
# modifica, y la base lo impide (migracion e8b0d2f4a637).

from collections import defaultdict

from sqlalchemy import text

# Cada compromiso con su estado de hoy, y el enunciado y la unidad de su indicador, que
# salen de la version mas nueva de su definicion.
_COMPROMISOS = (
    "SELECT c.id, c.establecimiento_id, c.codigo, c.anio, c.corte, c.tipo, c.descripcion,"
    "       c.responsable, c.plazo, c.anotado_por, c.anotado_en,"
    "       CASE WHEN c.tipo = 'compromiso' THEN coalesce(s.estado, 'pendiente') END AS estado,"
    "       s.anotado_en AS seguido_en, d.enunciado, d.unidad_responsable AS unidad"
    "  FROM indicadores.compromiso c"
    "  LEFT JOIN LATERAL ("
    "      SELECT estado, anotado_en FROM indicadores.seguimiento_de_compromiso"
    "       WHERE compromiso_id = c.id ORDER BY id DESC LIMIT 1"
    "  ) s ON true"
    "  LEFT JOIN LATERAL ("
    "      SELECT enunciado, unidad_responsable FROM indicadores.definicion_indicador"
    "       WHERE codigo = c.codigo AND anio_normativo = c.anio ORDER BY version DESC LIMIT 1"
    "  ) d ON true"
)


def anotar(conexion, establecimiento_id, codigo, anio, corte, tipo, descripcion, responsable, plazo, anotado_por):
    """Guarda un compromiso o una observacion y devuelve su id."""
    return conexion.execute(
        text(
            "INSERT INTO indicadores.compromiso"
            "  (establecimiento_id, codigo, anio, corte, tipo, descripcion, responsable, plazo, anotado_por)"
            " VALUES (:establecimiento, :codigo, :anio, :corte, :tipo, :descripcion, :responsable, :plazo,"
            "         :anotado_por)"
            " RETURNING id"
        ),
        {
            "establecimiento": establecimiento_id,
            "codigo": codigo,
            "anio": anio,
            "corte": corte,
            "tipo": tipo,
            "descripcion": descripcion,
            "responsable": responsable,
            "plazo": plazo,
            "anotado_por": anotado_por,
        },
    ).scalar()


def anotar_seguimiento(conexion, compromiso_id, estado, nota, anotado_por):
    """Guarda lo que paso con un compromiso y devuelve el id del seguimiento."""
    return conexion.execute(
        text(
            "INSERT INTO indicadores.seguimiento_de_compromiso (compromiso_id, estado, nota, anotado_por)"
            " VALUES (:compromiso, :estado, :nota, :anotado_por) RETURNING id"
        ),
        {"compromiso": compromiso_id, "estado": estado, "nota": nota, "anotado_por": anotado_por},
    ).scalar()


def uno(conexion, compromiso_id):
    """Un compromiso con su estado de hoy, o None si no existe."""
    return conexion.execute(
        text(_COMPROMISOS + " WHERE c.id = :id"), {"id": compromiso_id}
    ).mappings().one_or_none()


def del_establecimiento(conexion, establecimiento_id, codigo=None):
    """Los compromisos de un establecimiento, del mas nuevo al mas viejo. Con codigo, los
    de ese indicador, de todos los años."""
    return conexion.execute(
        text(
            _COMPROMISOS
            + " WHERE c.establecimiento_id = :establecimiento"
            "   AND (CAST(:codigo AS text) IS NULL OR c.codigo = :codigo)"
            " ORDER BY c.anotado_en DESC, c.id DESC"
        ),
        {"establecimiento": establecimiento_id, "codigo": codigo},
    ).mappings().all()


def seguimientos(conexion, compromisos):
    """El seguimiento de cada compromiso, del primero al ultimo, por id de compromiso."""
    filas = conexion.execute(
        text(
            "SELECT id, compromiso_id, estado, nota, anotado_por, anotado_en"
            "  FROM indicadores.seguimiento_de_compromiso"
            " WHERE compromiso_id = ANY(:ids) ORDER BY id"
        ),
        {"ids": list(compromisos)},
    ).mappings().all()
    por_compromiso = defaultdict(list)
    for fila in filas:
        por_compromiso[fila["compromiso_id"]].append(dict(fila))
    return por_compromiso
