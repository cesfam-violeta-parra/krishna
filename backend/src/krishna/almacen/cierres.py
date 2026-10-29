# El SQL de los cierres de corte: guardar uno con la ficha de cada indicador, y leer el
# que rige y los anteriores. Cuando se puede cerrar lo decide dominio/cierre.py; que un
# cierre no se cambie ni se borre lo asegura la base.

from sqlalchemy import text

# Las columnas de una ficha, en el orden en que se guardan. Son las mismas claves que
# trae cada indicador de servicio/en_el_corte.en_vivo, mas lo que se busca al cerrar.
COLUMNAS_DE_LA_FICHA = (
    "codigo", "enunciado", "familia", "factor", "sentido", "de_plantilla", "en_el_indice",
    "cumplimiento", "peso_en_el_indice",
    "valor", "numerador", "denominador", "meses", "meses_del_corte", "a_la_fecha",
    "estado", "estado_en_el_indice", "esperado", "cumplido", "peso_del_corte", "puntos",
    "por_que_no_se_evalua", "no_calculable_porque",
    "meta_id", "meta_clase", "meta_valor", "meta_fuente",
    "denominador_de", "poblacion_documento", "poblacion_fuente", "poblacion_anio",
    "version_de_la_receta", "ultima_medicion", "foto_anio", "foto_mes",
)


def vigente(conexion, establecimiento_id, anio, corte):
    """El cierre que rige para ese establecimiento, año y corte, o None si nadie lo cerro."""
    return conexion.execute(
        text(
            "SELECT c.*,"
            "       (SELECT count(*) FROM indicadores.cierre_de_corte a"
            "         WHERE a.establecimiento_id = c.establecimiento_id"
            "           AND a.anio = c.anio AND a.corte = c.corte) AS cierres"
            "  FROM indicadores.cierre_vigente c"
            " WHERE c.establecimiento_id = :establecimiento AND c.anio = :anio AND c.corte = :corte"
        ),
        {"establecimiento": establecimiento_id, "anio": anio, "corte": corte},
    ).mappings().one_or_none()


def historial(conexion, establecimiento_id, anio, corte):
    """Todos los cierres de un corte, del vigente al primero, con cuantas fichas tiene cada uno."""
    return conexion.execute(
        text(
            "SELECT c.id, c.cerrado_en, c.cerrado_por, c.motivo, c.reemplaza_a,"
            "       c.nota_minima, c.nota_maxima, c.tramo, c.rebaja,"
            "       NOT EXISTS (SELECT 1 FROM indicadores.cierre_de_corte r"
            "                    WHERE r.reemplaza_a = c.id) AS vigente,"
            "       (SELECT count(*) FROM indicadores.indicador_cerrado f"
            "         WHERE f.cierre_id = c.id) AS indicadores"
            "  FROM indicadores.cierre_de_corte c"
            " WHERE c.establecimiento_id = :establecimiento AND c.anio = :anio AND c.corte = :corte"
            " ORDER BY c.id DESC"
        ),
        {"establecimiento": establecimiento_id, "anio": anio, "corte": corte},
    ).mappings().all()


def fichas(conexion, cierre_id):
    """La ficha de cada indicador de un cierre, por codigo."""
    return conexion.execute(
        text(
            "SELECT " + ", ".join(COLUMNAS_DE_LA_FICHA)
            + " FROM indicadores.indicador_cerrado WHERE cierre_id = :cierre ORDER BY codigo"
        ),
        {"cierre": cierre_id},
    ).mappings().all()


def guardar(conexion, establecimiento_id, anio, corte, nota, fichas_del_cierre, cerrado_por, motivo, anterior):
    """Guarda un cierre con sus fichas y devuelve su id.

    anterior es el cierre que quien cierra vio como vigente, o None si vio que no habia.
    Igual que con las metas, se recibe y no se busca: si otro cerro entre medio, los dos
    dicen reemplazar al mismo y la base rechaza al segundo. Solo se acepta un anterior del
    mismo establecimiento, año y corte.
    """
    cierre_id = conexion.execute(
        text(
            "INSERT INTO indicadores.cierre_de_corte"
            "  (establecimiento_id, anio, corte, cerrado_por, motivo, reemplaza_a,"
            "   nota_minima, nota_maxima, tramo, rebaja)"
            " VALUES (:establecimiento, :anio, :corte, :cerrado_por, :motivo,"
            "   (SELECT id FROM indicadores.cierre_de_corte"
            "     WHERE id = :anterior AND establecimiento_id = :establecimiento"
            "       AND anio = :anio AND corte = :corte),"
            "   :minima, :maxima, :tramo, :rebaja)"
            " RETURNING id"
        ),
        {
            "establecimiento": establecimiento_id,
            "anio": anio,
            "corte": corte,
            "cerrado_por": cerrado_por,
            "motivo": motivo,
            "anterior": anterior,
            "minima": nota["minima"],
            "maxima": nota["maxima"],
            "tramo": nota["tramo"],
            "rebaja": nota["rebaja"],
        },
    ).scalar()
    conexion.execute(
        text(
            "INSERT INTO indicadores.indicador_cerrado (cierre_id, " + ", ".join(COLUMNAS_DE_LA_FICHA) + ")"
            " VALUES (:cierre_id, " + ", ".join(f":{columna}" for columna in COLUMNAS_DE_LA_FICHA) + ")"
        ),
        [{"cierre_id": cierre_id, **{columna: ficha[columna] for columna in COLUMNAS_DE_LA_FICHA}}
         for ficha in fichas_del_cierre],
    )
    return cierre_id
