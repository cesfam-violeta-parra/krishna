# Las consultas que responden las pantallas: aqui vive el SQL de lectura del servicio.
#
# Cada funcion recibe la conexion abierta y devuelve filas tal como salen de la base.
# Traducirlas a JSON, o responder 404 cuando no hay nada, es cosa del servicio.

from sqlalchemy import text

from krishna.dominio.catalogo import (
    POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
    POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR,
)


def mediciones_vigentes(conexion, codigo=None, pares=None):
    """Las mediciones vigentes, de la mas reciente a la mas antigua.

    Vigente es la que nadie reemplazo todavia (RN3), y de una carga que no esta
    archivada: eso es medicion_a_la_vista. Con codigo, solo las de ese indicador, de
    cualquier año; ese parametro hoy lo usan solo las pruebas. La pantalla pide los
    meses de un indicador con pares (servicio/catalogo.historia), que trae tambien los
    años en que tenia otro codigo.

    pares son (año, codigo): las de esos indicadores de esos años. Asi se pide la
    historia de un indicador que la orientacion tecnica renumero, como la caries, que
    es IAAPS-16 en 2025 y IAAPS-17 en 2026. Cada fila trae su propio codigo y año.
    """
    anios = [anio for anio, _ in pares] if pares is not None else None
    codigos = [c for _, c in pares] if pares is not None else None
    return conexion.execute(
        text(
            "SELECT m.id, d.codigo, d.familia, d.anio_normativo, d.enunciado, e.nombre AS establecimiento,"
            "       d.unidad_responsable AS unidad,"
            "       p.anio, p.mes, m.corte, m.valor, m.no_calculable,"
            # El numerador y el denominador van en la lista porque la pantalla del
            # indicador dibuja la serie de las consultas, no solo la de la tasa.
            "       m.numerador, m.denominador,"
            # La meta y hacia donde se cumple viajan con la medicion: sin las dos, la
            # pantalla no puede decir si el numero alcanza, y mostrar un numero sin
            # referencia invita a que cada uno le ponga la suya.
            "       d.especificacion->>'sentido' AS sentido,"
            "       mt.clase AS meta_clase, mt.valor AS meta_valor, mt.fuente AS meta_fuente"
            "  FROM indicadores.medicion_a_la_vista m"
            "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
            "  JOIN nucleo.establecimiento e ON e.id = m.establecimiento_id"
            "  JOIN nucleo.periodo p ON p.id = m.periodo_id"
            "  LEFT JOIN indicadores.meta_vigente mt"
            "         ON mt.codigo = d.codigo"
            "        AND mt.anio_normativo = d.anio_normativo"
            "        AND mt.establecimiento_id = m.establecimiento_id"
            " WHERE (CAST(:codigo AS text) IS NULL OR d.codigo = :codigo)"
            "   AND (CAST(:codigos AS text[]) IS NULL OR (d.anio_normativo, d.codigo) IN ("
            "        SELECT * FROM unnest(CAST(:anios AS int[]), CAST(:codigos AS text[]))))"
            " ORDER BY p.anio DESC, p.mes DESC, m.id DESC"
        ),
        {"codigo": codigo, "anios": anios, "codigos": codigos},
    ).mappings().all()


def unidad_de_la_medicion(conexion, medicion_id):
    """La unidad del indicador de una medicion, o None si la medicion no existe."""
    return conexion.execute(
        text(
            "SELECT d.unidad_responsable AS unidad"
            "  FROM indicadores.medicion m"
            "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
            " WHERE m.id = :id"
        ),
        {"id": medicion_id},
    ).mappings().one_or_none()


def ficha_de_medicion(conexion, medicion_id):
    """Una medicion con su indicador, su establecimiento, su periodo y su denominador."""
    return conexion.execute(
        text(
            "SELECT m.id, d.codigo, d.enunciado, m.version_definicion,"
            "       d.unidad_responsable AS unidad,"
            "       e.nombre AS establecimiento, p.anio, p.mes, m.corte,"
            "       m.numerador, m.denominador, m.valor,"
            "       m.no_calculable, m.causa_no_calculable, m.calculado_en,"
            "       d.especificacion->>'advertencia' AS advertencia,"
            "       d.especificacion->>'numerador' AS numerador_descripcion,"
            "       d.especificacion->>'denominador' AS denominador_descripcion,"
            "       COALESCE(pob.fuente, ptr.fuente) AS fuente_denominador,"
            "       COALESCE(pob.anio, ptr.anio) AS anio_poblacion,"
            "       COALESCE(pob.id, ptr.id) AS documento_de_poblacion,"
            "       d.especificacion->>'sentido' AS sentido,"
            "       d.especificacion->>'meta_nacional' AS meta_nacional,"
            "       d.especificacion->>'no_calculable_porque' AS no_calculable_porque,"
            # Una medicion de plantilla dice de que anotacion salio, y su cifra ya es la
            # del corte: no se acumula desde enero.
            "       (d.especificacion ? 'plantilla') AS de_plantilla, m.registro_de_plantilla_id,"
            # Una medicion de la serie P es una foto: cuantas personas habia en control a
            # esa fecha. Tampoco se acumula: su cifra ya es la del corte que la mira. Si
            # ademas lleva partes de la serie A, es la foto llevada mes a mes, y dice los
            # meses de su foto.
            "       coalesce(foto.a_una_fecha, false) AS a_una_fecha,"
            "       CASE WHEN foto.se_lleva THEN foto.meses END AS meses_de_la_foto,"
            "       coalesce(abajo.a_una_fecha, false) AS denominador_a_una_fecha,"
            # Lo que hace falta para armar la cifra del corte: de donde sale el
            # denominador decide si se suma o no, y el resto identifica la serie.
            "       d.anio_normativo, d.factor,"
            "       d.especificacion->>'denominador_fuente' AS denominador_fuente,"
            "       m.establecimiento_id,"
            "       mt.clase AS meta_clase, mt.valor AS meta_valor, mt.fuente AS meta_fuente,"
            "       m.reemplaza_a, m.motivo_reemplazo,"
            "       (SELECT r.id FROM indicadores.medicion r WHERE r.reemplaza_a = m.id) AS reemplazada_por"
            "  FROM indicadores.medicion m"
            "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
            "  JOIN nucleo.establecimiento e ON e.id = m.establecimiento_id"
            "  JOIN nucleo.periodo p ON p.id = m.periodo_id"
            "  LEFT JOIN indicadores.meta_vigente mt"
            "         ON mt.codigo = d.codigo"
            "        AND mt.anio_normativo = d.anio_normativo"
            "        AND mt.establecimiento_id = m.establecimiento_id"
            # Es una foto cuando algo de su numerador sale de una serie que no se suma,
            # igual que en almacen/catalogo.meses_de_las_fotos. Y el denominador, lo mismo:
            # los niños en control de IAAPS-7 no se suman de un mes a otro.
            "  LEFT JOIN LATERAL ("
            "      SELECT bool_or(NOT sr.se_suma) AS a_una_fecha,"
            "             bool_or(NOT sr.se_suma) AND bool_or(sr.meses IS NULL) AS se_lleva,"
            "             min(sr.meses) AS meses"
            "        FROM indicadores.componente_definicion k"
            "        JOIN curada.seccion_rem sc ON sc.id = k.seccion_id"
            "        JOIN curada.serie_rem sr ON sr.id = sc.serie_id"
            "       WHERE k.definicion_id = d.id AND k.rol = 'numerador'"
            "  ) foto ON true"
            "  LEFT JOIN LATERAL ("
            "      SELECT bool_or(NOT sr.se_suma) AS a_una_fecha"
            "        FROM indicadores.componente_definicion k"
            "        JOIN curada.seccion_rem sc ON sc.id = k.seccion_id"
            "        JOIN curada.serie_rem sr ON sr.id = sc.serie_id"
            "       WHERE k.definicion_id = d.id AND k.rol = 'denominador'"
            "  ) abajo ON true"
            # La poblacion se pega solo cuando el denominador sale de ella. IAAPS-4
            # divide por consultas del mismo libro, y pegarle la poblacion hacia que la
            # pantalla dijera que su denominador era la poblacion inscrita de FONASA.
            # Tiene historial: se nombra la que regia cuando se calculo la medicion, no la
            # de hoy, que pudo llegar despues y dar otro numero.
            "  LEFT JOIN LATERAL ("
            "      SELECT t.id, t.fuente, t.anio FROM nucleo.poblacion_inscrita_validada t"
            "       WHERE t.establecimiento_id = m.establecimiento_id"
            "         AND t.anio = p.anio - 1"
            "         AND t.registrado_en <= m.calculado_en"
            "       ORDER BY t.id DESC LIMIT 1"
            "  ) pob ON m.denominador IS NOT NULL"
            "       AND d.especificacion->>'denominador_fuente' = :de_la_poblacion"
            # La poblacion por sexo y edad tiene historial: se nombra el documento que
            # regia cuando se calculo la medicion, no el de hoy, que pudo llegar despues
            # y dar otro numero.
            "  LEFT JOIN LATERAL ("
            "      SELECT t.id, t.fuente, t.anio FROM nucleo.poblacion_por_tramos t"
            "       WHERE t.establecimiento_id = m.establecimiento_id"
            "         AND t.anio = p.anio - 1"
            "         AND t.registrado_en <= m.calculado_en"
            "       ORDER BY t.id DESC LIMIT 1"
            "  ) ptr ON m.denominador IS NOT NULL"
            "       AND d.especificacion->>'denominador_fuente' = :del_tramo"
            " WHERE m.id = :id"
        ),
        {
            "id": medicion_id,
            "de_la_poblacion": POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
            "del_tramo": POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR,
        },
    ).mappings().one_or_none()


def versiones_de_medicion(conexion, medicion_id):
    """Todas las versiones de una medicion, de la mas nueva a la mas antigua.

    Sigue las flechas de reemplazo hacia atras y hacia adelante desde la medicion
    pedida, asi da lo mismo cual version se consulte: la fila sale completa.
    """
    return conexion.execute(
        text(
            "WITH RECURSIVE"
            "  atras AS ("
            "    SELECT id, reemplaza_a FROM indicadores.medicion WHERE id = :id"
            "    UNION ALL"
            "    SELECT m.id, m.reemplaza_a FROM indicadores.medicion m JOIN atras a ON m.id = a.reemplaza_a"
            "  ),"
            "  adelante AS ("
            "    SELECT id FROM indicadores.medicion WHERE id = :id"
            "    UNION ALL"
            "    SELECT m.id FROM indicadores.medicion m JOIN adelante a ON m.reemplaza_a = a.id"
            "  )"
            " SELECT m.id, m.calculado_en, m.valor, m.no_calculable, m.motivo_reemplazo,"
            "        NOT EXISTS (SELECT 1 FROM indicadores.medicion r WHERE r.reemplaza_a = m.id) AS vigente"
            "   FROM indicadores.medicion m"
            "  WHERE m.id IN (SELECT id FROM atras UNION SELECT id FROM adelante)"
            "  ORDER BY m.id DESC"
        ),
        {"id": medicion_id},
    ).mappings().all()


def casillas_de_medicion(conexion, medicion_id):
    """Las casillas de origen de una medicion: de donde salio cada numero.

    Cada una dice de que libro es y si sumo o resto: una medicion que junta la serie A
    con la P tiene casillas de varios libros, y la misma casilla de dos meses distintos.
    """
    return conexion.execute(
        text(
            "SELECT l.rol, l.signo, s.hoja, s.codigo AS seccion, o.fila, o.columna,"
            "       o.etiqueta_fila, o.ruta_fila, s.dimensiones_de_fila,"
            "       o.ruta_encabezado AS encabezado,"
            "       s.niveles_encabezado AS niveles, o.valor,"
            "       o.carga_id AS carga, sr.codigo AS serie, p.anio, p.mes"
            "  FROM indicadores.linaje_medicion l"
            "  JOIN curada.celda_origen o ON o.id = l.celda_origen_id"
            "  JOIN curada.seccion_rem s ON s.id = o.seccion_id"
            "  JOIN cruda.carga c ON c.id = o.carga_id"
            "  JOIN curada.serie_rem sr ON sr.id = c.serie_id"
            "  JOIN nucleo.periodo p ON p.id = c.periodo_id"
            " WHERE l.medicion_id = :id"
            " ORDER BY p.anio, p.mes, s.hoja, o.fila, o.columna"
        ),
        {"id": medicion_id},
    ).mappings().all()


def carga_de_medicion(conexion, medicion_id):
    """El libro de una medicion, y los otros libros de los que tambien salio.

    Es el libro del mes de la medicion. Si sus casillas vienen de mas de uno —la foto de
    la serie P, los meses entre la foto y el mes—, los otros van en otros_libros. None si
    la medicion no tiene casillas.
    """
    libros = conexion.execute(
        text(
            "SELECT DISTINCT c.id, c.cargado_en, c.cargado_por, c.estado, c.archivada_en,"
            "       p.anio, p.mes, s.codigo AS serie, (c.id = m.carga_id) AS es_el_del_mes"
            "  FROM indicadores.linaje_medicion l"
            "  JOIN indicadores.medicion m ON m.id = l.medicion_id"
            "  JOIN curada.celda_origen o ON o.id = l.celda_origen_id"
            "  JOIN cruda.carga c ON c.id = o.carga_id"
            "  JOIN nucleo.periodo p ON p.id = c.periodo_id"
            "  JOIN curada.serie_rem s ON s.id = c.serie_id"
            " WHERE l.medicion_id = :id"
            " ORDER BY p.anio, p.mes, s.codigo"
        ),
        {"id": medicion_id},
    ).mappings().all()
    if not libros:
        return None
    del_mes = next((libro for libro in libros if libro["es_el_del_mes"]), libros[0])
    otros = [
        {"id": libro["id"], "serie": libro["serie"], "anio": libro["anio"], "mes": libro["mes"]}
        for libro in libros
        if libro["id"] != del_mes["id"]
    ]
    return {**{k: v for k, v in del_mes.items() if k != "es_el_del_mes"}, "otros_libros": otros}


def observaciones_de_carga(conexion, carga_id):
    """Las observaciones de validacion de una carga, con su hoja y su seccion."""
    return conexion.execute(
        text(
            "SELECT s.hoja, s.codigo AS seccion, obs.fila, obs.columna, obs.etiqueta_fila,"
            "       obs.severidad, obs.mensaje, obs.valor_encontrado"
            "  FROM cruda.observacion_validacion obs"
            "  JOIN curada.seccion_rem s ON s.id = obs.seccion_id"
            " WHERE obs.carga_id = :carga"
            " ORDER BY s.hoja, s.codigo, obs.fila, obs.columna"
        ),
        {"carga": carga_id},
    ).mappings().all()


def identidades_del_catalogo(conexion):
    """Cada indicador de cada año, en su version mas nueva, con sus codigos anteriores."""
    return conexion.execute(
        text(
            "SELECT DISTINCT ON (anio_normativo, codigo)"
            "       anio_normativo, codigo, especificacion->'codigos_anteriores' AS codigos_anteriores"
            "  FROM indicadores.definicion_indicador"
            " ORDER BY anio_normativo, codigo, version DESC"
        )
    ).mappings().all()


def catalogo_con_su_ultima_medicion(conexion, anio_normativo, miembros):
    """Cada indicador del catalogo de un año, con la ultima medicion que tenga, si tiene.

    Las otras consultas parten de las mediciones, y por eso un indicador que todavia no
    se puede calcular no aparece en ninguna parte: no tiene ninguna. Esta parte del
    catalogo y la medicion es lo opcional, que es lo que hace falta para mostrar una
    familia entera diciendo que le falta a cada uno.

    De cada indicador va la version mas nueva de su receta, y su medicion vigente mas
    reciente (RN3) de cualquier año en que existio. miembros son (año, codigo, clave):
    clave es el codigo de ese mismo indicador en anio_normativo, que puede ser otro
    —la caries de 2025 es IAAPS-16 y en 2026 es IAAPS-17—. La meta es la del año de la
    medicion, que es contra la que se la juzga.
    """
    return conexion.execute(
        text(
            "WITH miembros AS ("
            "    SELECT * FROM unnest(CAST(:anios AS int[]), CAST(:codigos AS text[]), CAST(:claves AS text[]))"
            "        AS x(anio, codigo, clave)"
            ")"
            "SELECT DISTINCT ON (d.codigo, d.anio_normativo)"
            "       d.codigo, d.familia, d.anio_normativo, d.enunciado, d.version, d.factor,"
            "       d.unidad_responsable AS unidad,"
            "       d.especificacion->>'no_calculable_porque' AS no_calculable_porque,"
            "       (d.especificacion ? 'plantilla') AS de_plantilla,"
            "       d.especificacion->>'sentido' AS sentido,"
            "       d.especificacion->>'meta_nacional' AS meta_nacional,"
            "       u.id AS medicion, u.anio, u.mes, u.corte, u.valor, u.no_calculable,"
            "       u.numerador, u.denominador, u.meses,"
            "       mt.clase AS meta_clase, mt.valor AS meta_valor, mt.fuente AS meta_fuente"
            "  FROM indicadores.definicion_indicador d"
            # La medicion mas reciente de ese indicador en cualquiera de sus años, y de
            # paso cuantos meses tiene en todos.
            "  LEFT JOIN LATERAL ("
            "      SELECT m.id, m.corte, m.valor, m.no_calculable, m.numerador, m.denominador,"
            "             m.establecimiento_id, p.anio, p.mes,"
            "             v.codigo AS codigo_medido, v.anio_normativo AS anio_medido,"
            "             count(*) OVER () AS meses"
            "        FROM indicadores.medicion_a_la_vista m"
            "        JOIN indicadores.definicion_indicador v ON v.id = m.definicion_id"
            "        JOIN nucleo.periodo p ON p.id = m.periodo_id"
            "        JOIN miembros x ON x.anio = v.anio_normativo AND x.codigo = v.codigo"
            "       WHERE x.clave = d.codigo"
            "       ORDER BY p.anio DESC, p.mes DESC, m.id DESC"
            "       LIMIT 1"
            "  ) u ON true"
            "  LEFT JOIN indicadores.meta_vigente mt"
            "         ON mt.codigo = u.codigo_medido"
            "        AND mt.anio_normativo = u.anio_medido"
            "        AND mt.establecimiento_id = u.establecimiento_id"
            " WHERE d.anio_normativo = :anio"
            " ORDER BY d.codigo, d.anio_normativo, d.version DESC"
        ),
        {
            "anio": anio_normativo,
            "anios": [anio for anio, _, _ in miembros],
            "codigos": [codigo for _, codigo, _ in miembros],
            "claves": [clave for _, _, clave in miembros],
        },
    ).mappings().all()


def acumulado_del_corte(conexion, anio_normativo, establecimiento_id, anio, hasta_mes,
                        desde_mes=1, codigo=None):
    """Lo que cada indicador lleva sumado entre dos meses de un año, uno por fila.

    Suma los numeradores y los denominadores por separado y cuenta los meses; que el
    denominador corresponda sumarlo o no lo decide quien llama, segun de donde salga.
    Con codigo, solo ese indicador. desde_mes es enero salvo para una plantilla, que se
    anota en el ultimo mes de cada corte y no se acumula: su cifra ya es la del corte.

    Solo entran las mediciones vigentes, y de esas las que tienen numerador: un mes sin
    numerador no aporta un cero al acumulado, porque eso seria inventar que ese mes no
    hubo actividad. Por eso se devuelven tambien los meses que si entraron, para poder
    decir sobre cuantos esta hecha la cifra.

    Un mes que no se pudo calcular por su denominador si entra. Su libro esta y dice lo
    que se hizo: si el denominador dio cero —ningun ingreso prenatal en marzo—, eso es
    un dato; y si falta —la foto de la serie P de diciembre del año anterior, contra la
    que se dividen los meses de enero a mayo—, lo que se hizo en esos meses igual es
    parte del corte de julio, que se divide por la foto de junio.
    """
    return conexion.execute(
        text(
            "SELECT d.codigo, count(*) AS meses,"
            "       coalesce(sum(m.numerador), 0) AS numerador,"
            "       sum(m.denominador) AS suma_denominadores,"
            # La poblacion no se suma: se usa la del mes mas reciente del corte, que es
            # la que rige. Si a mitad de año se corrigio a la baja, la mayor seria la
            # vieja.
            "       (array_agg(m.denominador ORDER BY p.mes DESC))[1] AS denominador_del_ultimo_mes,"
            "       max(p.mes) AS ultimo_mes,"
            # La medicion mas nueva del corte: la que dice con que receta y que poblacion
            # se armo la cifra, para cuando el corte se cierra.
            "       (array_agg(m.id ORDER BY p.mes DESC, m.id DESC))[1] AS ultima_medicion"
            "  FROM indicadores.medicion_a_la_vista m"
            "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
            "  JOIN nucleo.periodo p ON p.id = m.periodo_id"
            " WHERE d.anio_normativo = :anio_normativo"
            "   AND (CAST(:codigo AS text) IS NULL OR d.codigo = :codigo)"
            "   AND m.establecimiento_id = :establecimiento"
            "   AND p.anio = :anio AND p.mes BETWEEN :desde AND :hasta"
            "   AND m.numerador IS NOT NULL"
            " GROUP BY d.codigo"
        ),
        {
            "codigo": codigo,
            "anio_normativo": anio_normativo,
            "establecimiento": establecimiento_id,
            "anio": anio,
            "desde": desde_mes,
            "hasta": hasta_mes,
        },
    ).mappings().all()


def ultima_cifra_del_anio(conexion, establecimiento_id, anio, hasta_mes):
    """De cada indicador del catalogo de un año, su medicion vigente mas reciente hasta un mes.

    Es para los indicadores que no entran al indice —IAAPS-10, el GES—, que la sintesis
    lee por su ultima cifra. Trae la meta y el sentido para que el servicio diga si
    alcanza, igual que en mediciones_vigentes.
    """
    return conexion.execute(
        text(
            "SELECT DISTINCT ON (d.codigo)"
            "       d.codigo, p.mes, m.id AS medicion, m.valor, m.numerador, m.denominador,"
            "       d.especificacion->>'sentido' AS sentido,"
            "       mt.id AS meta_id, mt.clase AS meta_clase, mt.valor AS meta_valor, mt.fuente AS meta_fuente"
            "  FROM indicadores.medicion_a_la_vista m"
            "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
            "  JOIN nucleo.periodo p ON p.id = m.periodo_id"
            "  LEFT JOIN indicadores.meta_vigente mt"
            "         ON mt.codigo = d.codigo"
            "        AND mt.anio_normativo = d.anio_normativo"
            "        AND mt.establecimiento_id = m.establecimiento_id"
            " WHERE m.establecimiento_id = :establecimiento"
            "   AND d.anio_normativo = :anio AND p.anio = :anio AND p.mes <= :hasta"
            " ORDER BY d.codigo, p.mes DESC, m.id DESC"
        ),
        {"establecimiento": establecimiento_id, "anio": anio, "hasta": hasta_mes},
    ).mappings().all()


def ultimo_calculo(conexion, establecimiento_id):
    """Cuando se calculo la medicion vigente mas reciente de un establecimiento, o None."""
    return conexion.execute(
        text(
            "SELECT max(calculado_en) FROM indicadores.medicion_a_la_vista"
            " WHERE establecimiento_id = :establecimiento"
        ),
        {"establecimiento": establecimiento_id},
    ).scalar()


def establecimientos(conexion):
    """Los establecimientos que la base conoce, por nombre."""
    return conexion.execute(
        text("SELECT id, codigo_deis, nombre FROM nucleo.establecimiento ORDER BY nombre, id")
    ).mappings().all()


def metas_del_establecimiento(conexion, establecimiento_id):
    """Cada indicador del catalogo con la meta que hoy le rige a un establecimiento.

    Parte del catalogo y no de las metas, igual que la familia: un indicador sin meta
    tiene que aparecer, porque es justo al que hay que ponersela. anteriores cuenta
    las metas que esa reemplazo, para que la pantalla sepa si hay historial que
    mostrar.
    """
    return conexion.execute(
        text(
            "SELECT DISTINCT ON (d.codigo, d.anio_normativo)"
            "       d.codigo, d.familia, d.anio_normativo, d.enunciado,"
            "       d.unidad_responsable AS unidad,"
            "       d.especificacion->>'sentido' AS sentido,"
            "       d.especificacion->>'meta_nacional' AS meta_nacional,"
            "       mt.id AS meta_id, mt.clase AS meta_clase, mt.valor AS meta_valor,"
            "       mt.fuente AS meta_fuente, mt.origen AS meta_origen,"
            "       mt.registrado_en AS meta_registrada_en, mt.registrado_por AS meta_registrada_por,"
            "       (SELECT greatest(count(*) - 1, 0) FROM indicadores.meta_indicador a"
            "         WHERE a.codigo = d.codigo AND a.anio_normativo = d.anio_normativo"
            "           AND a.establecimiento_id = :establecimiento) AS anteriores"
            "  FROM indicadores.definicion_indicador d"
            "  LEFT JOIN indicadores.meta_vigente mt"
            "         ON mt.codigo = d.codigo"
            "        AND mt.anio_normativo = d.anio_normativo"
            "        AND mt.establecimiento_id = :establecimiento"
            " ORDER BY d.codigo, d.anio_normativo, d.version DESC"
        ),
        {"establecimiento": establecimiento_id},
    ).mappings().all()


def historial_de_meta(conexion, establecimiento_id, codigo, anio_normativo):
    """Todas las metas que tuvo un indicador en un establecimiento y un año.

    De la mas nueva a la mas antigua. Las metas solo se agregan, nunca se cambian, asi
    que el orden de llegada es el de reemplazo.
    """
    return conexion.execute(
        text(
            "SELECT mt.id, mt.clase, mt.valor, mt.fuente, mt.origen, mt.registrado_en, mt.registrado_por,"
            "       mt.reemplaza_a,"
            "       NOT EXISTS (SELECT 1 FROM indicadores.meta_indicador r"
            "                    WHERE r.reemplaza_a = mt.id) AS vigente"
            "  FROM indicadores.meta_indicador mt"
            " WHERE mt.establecimiento_id = :establecimiento"
            "   AND mt.codigo = :codigo AND mt.anio_normativo = :anio"
            " ORDER BY mt.id DESC"
        ),
        {"establecimiento": establecimiento_id, "codigo": codigo, "anio": anio_normativo},
    ).mappings().all()


def indicadores_con_plantilla(conexion, anio_normativo):
    """Los indicadores de ese año que se anotan en una plantilla, en su version mas nueva."""
    return conexion.execute(
        text(
            "SELECT DISTINCT ON (d.codigo) d.id, d.codigo, d.enunciado, d.especificacion"
            "  FROM indicadores.definicion_indicador d"
            " WHERE d.anio_normativo = :anio AND d.especificacion ? 'plantilla'"
            " ORDER BY d.codigo, d.version DESC"
        ),
        {"anio": anio_normativo},
    ).mappings().all()
