# El SQL del catalogo: leer lo que la base ya tiene y guardar lo que el archivo declara.
#
# Si una receta cambio, si hace falta una version nueva o si solo hay que arreglar un
# texto, lo decide dominio/catalogo.py; el paso a paso lo ordena servicio/catalogo.py.
# Esto es el adaptador: recibe la conexion abierta, escribe, y devuelve datos simples.
# Hay una excepcion: que indicador cuenta personas a una fecha —una foto, en el
# numerador o en el denominador— y en que meses tiene cifra se decide aqui, en las
# consultas de _fotos y denominadores_a_una_fecha y en meses_de_las_fotos.
#
# Lo que se lee vuelve armado como IndicadorDeclarado y SeccionDeclarada, los mismos
# tipos que salen del archivo. Asi comparar lo escrito con lo guardado es comparar dos
# cosas iguales y no una traduccion contra otra.

import json
from decimal import Decimal

from sqlalchemy import text

from krishna.dominio.catalogo import IndicadorDeclarado, ParteDeclarada, SeccionDeclarada
from krishna.dominio.plantilla import PlantillaDeclarada, PuntoDePlantilla
from krishna.dominio.poblacion import Prevalencia, TramoPedido


def serie_guardada(conexion, codigo, anio_normativo):
    """Lo que la base tiene de una serie de un año —nombre, meses y si se suma—, o None."""
    fila = conexion.execute(
        text(
            "SELECT nombre, meses, se_suma FROM curada.serie_rem"
            " WHERE codigo = :codigo AND anio_normativo = :anio"
        ),
        {"codigo": codigo, "anio": anio_normativo},
    ).mappings().one_or_none()
    if fila is None:
        return None
    return {
        "nombre": fila["nombre"],
        "meses": tuple(fila["meses"]) if fila["meses"] else None,
        "se_suma": fila["se_suma"],
    }


def guardar_serie(conexion, serie):
    """Registra el formato de una serie para un año, o lo deja como lo declara el archivo.

    Devuelve su id.
    """
    return conexion.execute(
        text(
            "INSERT INTO curada.serie_rem (codigo, nombre, anio_normativo, meses, se_suma)"
            " VALUES (:codigo, :nombre, :anio, CAST(:meses AS smallint[]), :se_suma)"
            " ON CONFLICT (codigo, anio_normativo) DO UPDATE"
            "   SET nombre = EXCLUDED.nombre, meses = EXCLUDED.meses, se_suma = EXCLUDED.se_suma"
            " RETURNING id"
        ),
        {
            "codigo": serie.codigo,
            "nombre": serie.nombre,
            "anio": serie.anio_normativo,
            "meses": list(serie.meses) if serie.meses else None,
            "se_suma": serie.se_suma,
        },
    ).scalar()


def secciones_guardadas(conexion, serie_id):
    """Las secciones que la base tiene de una serie, por hoja y codigo."""
    filas = conexion.execute(
        text(
            "SELECT id, hoja, codigo, nombre, fila_marcador, filas_encabezado,"
            "       niveles_encabezado, columna_etiquetas, primera_fila_dato, dimensiones_de_fila"
            "  FROM curada.seccion_rem WHERE serie_id = :serie"
        ),
        {"serie": serie_id},
    ).mappings().all()

    return {
        (f["hoja"], f["codigo"]): (
            f["id"],
            SeccionDeclarada(
                hoja=f["hoja"],
                codigo=f["codigo"],
                nombre=f["nombre"],
                fila_marcador=f["fila_marcador"],
                filas_encabezado=tuple(f["filas_encabezado"]),
                niveles_encabezado=tuple(f["niveles_encabezado"]),
                columna_etiquetas=f["columna_etiquetas"],
                primera_fila_dato=f["primera_fila_dato"],
                dimensiones_de_fila=f["dimensiones_de_fila"],
            ),
        )
        for f in filas
    }


def _valores_de_seccion(seccion):
    return {
        "hoja": seccion.hoja,
        "codigo": seccion.codigo,
        "nombre": seccion.nombre,
        "marcador": seccion.fila_marcador,
        "filas_encabezado": list(seccion.filas_encabezado),
        "niveles": list(seccion.niveles_encabezado),
        "columna_etiquetas": seccion.columna_etiquetas,
        "primera_fila": seccion.primera_fila_dato,
        "dimensiones": (
            json.dumps(seccion.dimensiones_de_fila) if seccion.dimensiones_de_fila else None
        ),
    }


def insertar_seccion(conexion, serie_id, seccion):
    """Agrega una seccion al formato de una serie. Devuelve su id."""
    return conexion.execute(
        text(
            "INSERT INTO curada.seccion_rem (serie_id, hoja, codigo, nombre, fila_marcador,"
            "   filas_encabezado, niveles_encabezado, columna_etiquetas, primera_fila_dato,"
            "   dimensiones_de_fila)"
            " VALUES (:serie, :hoja, :codigo, :nombre, :marcador,"
            "   CAST(:filas_encabezado AS int[]), CAST(:niveles AS text[]), :columna_etiquetas,"
            "   :primera_fila, CAST(:dimensiones AS jsonb))"
            " RETURNING id"
        ),
        {"serie": serie_id, **_valores_de_seccion(seccion)},
    ).scalar()


def actualizar_seccion(conexion, seccion_id, seccion):
    """Deja una seccion como la declara el archivo."""
    conexion.execute(
        text(
            "UPDATE curada.seccion_rem"
            "   SET nombre = :nombre,"
            "       fila_marcador = :marcador,"
            "       filas_encabezado = CAST(:filas_encabezado AS int[]),"
            "       niveles_encabezado = CAST(:niveles AS text[]),"
            "       columna_etiquetas = :columna_etiquetas,"
            "       primera_fila_dato = :primera_fila,"
            "       dimensiones_de_fila = CAST(:dimensiones AS jsonb)"
            " WHERE id = :id"
        ),
        {"id": seccion_id, **_valores_de_seccion(seccion)},
    )


def casillas_leidas_con(conexion, seccion_id):
    """Cuantas casillas se leyeron con esta seccion.

    Si la posicion de una seccion cambia y ya hay casillas guardadas, esas se leyeron
    con la posicion anterior: hay que avisarlo, porque corregir el formato no corrige
    lo que ya se leyo con el formato equivocado.
    """
    return conexion.execute(
        text("SELECT count(*) FROM curada.celda_origen WHERE seccion_id = :seccion"),
        {"seccion": seccion_id},
    ).scalar()


_COLUMNAS_DE_LA_DEFINICION = (
    "SELECT id, codigo, familia, anio_normativo, version, enunciado, unidad_responsable,"
    "       factor, especificacion, vigente_desde, vigente_hasta"
    "  FROM indicadores.definicion_indicador"
)


def indicador_vigente(conexion, codigo, anio_normativo):
    """La version mas nueva de un indicador, armada como la declara un archivo.

    Devuelve el id de esa version y la receta, o None si el indicador no esta.
    """
    fila = conexion.execute(
        text(
            _COLUMNAS_DE_LA_DEFINICION
            + " WHERE codigo = :codigo AND anio_normativo = :anio ORDER BY version DESC LIMIT 1"
        ),
        {"codigo": codigo, "anio": anio_normativo},
    ).mappings().one_or_none()
    return None if fila is None else _armar_indicador(conexion, fila)


def unidades_con_indicadores(conexion):
    """Las unidades a las que el catalogo les atribuye algun indicador, por nombre.

    Son las que se le pueden asignar a una persona: una unidad sin indicadores no le
    mostraria nada.
    """
    return list(conexion.execute(
        text(
            "SELECT DISTINCT unidad_responsable FROM indicadores.definicion_indicador"
            " WHERE unidad_responsable IS NOT NULL ORDER BY unidad_responsable"
        )
    ).scalars())


def meses_de_las_fotos(conexion, anio_normativo):
    """De cada indicador de un año cuyo numerador es una foto, los meses en que tiene cifra.

    Una foto es lo que sale de una serie que no se suma, como la P: cuenta cuantas
    personas hay en control a una fecha. Basta una parte asi para que el numerador lo
    sea: la poblacion en control de salud mental de IAAPS-9.1 es la foto de junio mas los
    ingresos y menos los egresos de los meses siguientes, y sigue contando personas a una
    fecha. Si todo el numerador sale de la serie P, tiene cifra en sus meses —junio y
    diciembre—; si lleva partes de la serie A, tiene cifra cada mes. Mira la version mas
    nueva de cada indicador.
    """
    # Una foto que tiene cifra cada mes mira el ultimo mes del corte.
    return {f["codigo"]: tuple(range(1, 13) if f["cada_mes"] else f["meses"]) for f in _fotos(conexion, anio_normativo)}


def fotos_que_se_llevan(conexion, anio_normativo):
    """De cada indicador que lleva una foto mes a mes, los meses de su foto.

    Es IAAPS-9.1: su cifra de septiembre es la foto de junio mas los ingresos y menos los
    egresos de julio a septiembre. La pantalla lo dice asi, y no «el libro P de
    septiembre», que no existe.
    """
    return {f["codigo"]: tuple(f["meses"]) for f in _fotos(conexion, anio_normativo) if f["cada_mes"]}


def _fotos(conexion, anio_normativo):
    """Los indicadores con alguna foto en su numerador, con los meses de la foto y si
    ademas llevan partes que se informan cada mes."""
    return conexion.execute(
        text(
            "WITH vigentes AS ("
            "    SELECT DISTINCT ON (codigo) id, codigo FROM indicadores.definicion_indicador"
            "     WHERE anio_normativo = :anio ORDER BY codigo, version DESC"
            ")"
            "SELECT v.codigo, min(sr.meses) AS meses, bool_or(sr.meses IS NULL) AS cada_mes"
            "  FROM vigentes v"
            "  JOIN indicadores.componente_definicion k ON k.definicion_id = v.id AND k.rol = 'numerador'"
            "  JOIN curada.seccion_rem sc ON sc.id = k.seccion_id"
            "  JOIN curada.serie_rem sr ON sr.id = sc.serie_id"
            " GROUP BY v.codigo"
            " HAVING bool_or(NOT sr.se_suma)"
        ),
        {"anio": anio_normativo},
    ).mappings().all()


def denominadores_a_una_fecha(conexion, anio_normativo):
    """Los indicadores de un año cuyo denominador del REM cuenta personas a una fecha.

    Lo que sale del REM se suma de un mes a otro, salvo que sea una foto: los niños en
    control de IAAPS-7 son los del libro P que rige, y sumarlos mes a mes multiplicaria
    el denominador por los meses del corte. Esos, como la poblacion, van con el del mes
    mas reciente.
    """
    return set(conexion.execute(
        text(
            "WITH vigentes AS ("
            "    SELECT DISTINCT ON (codigo) id, codigo FROM indicadores.definicion_indicador"
            "     WHERE anio_normativo = :anio ORDER BY codigo, version DESC"
            ")"
            "SELECT v.codigo"
            "  FROM vigentes v"
            "  JOIN indicadores.componente_definicion k ON k.definicion_id = v.id AND k.rol = 'denominador'"
            "  JOIN curada.seccion_rem sc ON sc.id = k.seccion_id"
            "  JOIN curada.serie_rem sr ON sr.id = sc.serie_id"
            " GROUP BY v.codigo"
            " HAVING bool_or(NOT sr.se_suma)"
        ),
        {"anio": anio_normativo},
    ).scalars())


def indicadores_vigentes(conexion, anio_normativo):
    """La version mas nueva de cada indicador de un año, armada como en indicador_vigente.

    Las partes de todas las recetas se traen en una sola consulta: una por indicador
    serian decenas por cada pedido del indice, y mas con cada familia que se agregue.
    """
    filas = conexion.execute(
        text(
            "SELECT DISTINCT ON (codigo) * FROM (" + _COLUMNAS_DE_LA_DEFINICION + ") d"
            " WHERE anio_normativo = :anio ORDER BY codigo, version DESC"
        ),
        {"anio": anio_normativo},
    ).mappings().all()
    partes = _partes_de(conexion, [fila["id"] for fila in filas])
    return [_armar_indicador(conexion, fila, partes.get(fila["id"], [])) for fila in filas]


def indicador_de_la_version(conexion, definicion_id):
    """Una version cualquiera de un indicador, la vigente o una anterior, o None.

    Sirve para leer algo con la receta con que se hizo: una anotacion vieja de una
    plantilla se lee con la lista de puntos de su version, aunque despues haya cambiado.
    """
    fila = conexion.execute(
        text(_COLUMNAS_DE_LA_DEFINICION + " WHERE id = :id"), {"id": definicion_id}
    ).mappings().one_or_none()
    return None if fila is None else _armar_indicador(conexion, fila)


def _partes_de(conexion, definiciones):
    """Las partes de varias recetas a la vez, por id de definicion, en el orden escrito."""
    filas = conexion.execute(
        text(
            "SELECT k.definicion_id, s.hoja, s.codigo, k.rol, k.selector, k.filas,"
            "       k.selector_fila, k.operador"
            "  FROM indicadores.componente_definicion k"
            "  JOIN curada.seccion_rem s ON s.id = k.seccion_id"
            " WHERE k.definicion_id = ANY(:ids)"
            " ORDER BY k.id"
        ),
        {"ids": list(definiciones)},
    ).mappings().all()
    partes = {}
    for fila in filas:
        partes.setdefault(fila["definicion_id"], []).append(fila)
    return partes


def _armar_indicador(conexion, fila, partes=None):
    """Una fila de definicion_indicador vuelta receta, con sus partes. Devuelve (id, receta).

    partes son las de esa receta si ya se trajeron; si no, se piden aqui.
    """
    if partes is None:
        partes = _partes_de(conexion, [fila["id"]]).get(fila["id"], [])

    def armar(rol):
        return tuple(
            ParteDeclarada(
                hoja=p["hoja"],
                seccion=p["codigo"],
                columnas=dict(p["selector"] or {}),
                filas=tuple(p["filas"]) if p["filas"] else None,
                filas_por=dict(p["selector_fila"]) if p["selector_fila"] else None,
                operador=p["operador"],
            )
            for p in partes
            if p["rol"] == rol
        )

    especificacion = fila["especificacion"] or {}
    return fila["id"], IndicadorDeclarado(
        codigo=fila["codigo"],
        familia=fila["familia"],
        anio_normativo=fila["anio_normativo"],
        enunciado=fila["enunciado"],
        factor=Decimal(str(fila["factor"])),
        denominador_fuente=especificacion.get("denominador_fuente"),
        partes_del_numerador=armar("numerador"),
        partes_del_denominador=armar("denominador"),
        tramo_de_poblacion=(
            TramoPedido(**especificacion["tramo_de_poblacion"])
            if especificacion.get("tramo_de_poblacion")
            else None
        ),
        prevalencia=(
            Decimal(especificacion["prevalencia"]) if especificacion.get("prevalencia") is not None else None
        ),
        prevalencia_por_tramo=tuple(
            Prevalencia(TramoPedido(**p["tramo"]), Decimal(p["por_ciento"]))
            for p in especificacion.get("prevalencia_por_tramo") or []
        ),
        plantilla=_plantilla_guardada(especificacion.get("plantilla")),
        numerador_dicho=especificacion.get("numerador"),
        denominador_dicho=especificacion.get("denominador"),
        medio_de_verificacion=especificacion.get("medio_de_verificacion"),
        advertencia=especificacion.get("advertencia"),
        no_calculable_porque=especificacion.get("no_calculable_porque"),
        sentido=especificacion.get("sentido"),
        meta_nacional=especificacion.get("meta_nacional"),
        importancia_relativa=especificacion.get("importancia_relativa"),
        peso_en_el_indice=(
            Decimal(especificacion["peso_en_el_indice"])
            if especificacion.get("peso_en_el_indice") is not None
            else None
        ),
        cumplimiento=especificacion.get("cumplimiento"),
        # En JSON las claves son texto; los años vuelven a ser numeros.
        codigos_anteriores=(
            {int(anio): codigo for anio, codigo in especificacion["codigos_anteriores"].items()}
            if especificacion.get("codigos_anteriores")
            else None
        ),
        cortes=tuple(especificacion.get("cortes") or ()),
        unidad_responsable=fila["unidad_responsable"],
        vigente_desde=fila["vigente_desde"],
        vigente_hasta=fila["vigente_hasta"],
        version=fila["version"],
    )


def _plantilla_guardada(guardada):
    """La plantilla tal como la guarda el jsonb, vuelta a armar, o None."""
    if not guardada:
        return None
    return PlantillaDeclarada(
        tipo=guardada["tipo"],
        pregunta=guardada["pregunta"],
        puntos=tuple(PuntoDePlantilla(**punto) for punto in guardada.get("puntos", [])),
    )


def _especificacion(indicador):
    """El jsonb de la definicion: lo que explica la receta en palabras.

    Solo van las claves que tienen algo escrito, para que una definicion sin
    advertencia no guarde una advertencia vacia.
    """
    escrito = {
        "numerador": indicador.numerador_dicho,
        "denominador": indicador.denominador_dicho,
        "denominador_fuente": indicador.denominador_fuente,
        # El tramo va como objeto y no como texto: el calculo lo vuelve a armar.
        "tramo_de_poblacion": (
            {
                "sexo": indicador.tramo_de_poblacion.sexo,
                "desde": indicador.tramo_de_poblacion.desde,
                "hasta": indicador.tramo_de_poblacion.hasta,
            }
            if indicador.tramo_de_poblacion is not None
            else None
        ),
        # La prevalencia va como texto, igual que el peso: como numero de coma flotante
        # 1,8 podria volver distinto y parecer otra receta en cada carga.
        "prevalencia": str(indicador.prevalencia) if indicador.prevalencia is not None else None,
        "prevalencia_por_tramo": [
            {
                "tramo": {"sexo": p.tramo.sexo, "desde": p.tramo.desde, "hasta": p.tramo.hasta},
                "por_ciento": str(p.por_ciento),
            }
            for p in indicador.prevalencia_por_tramo
        ] or None,
        # La plantilla va entera: es la receta de esos indicadores, y la pantalla la usa
        # para armar lo que se anota.
        "plantilla": (
            {
                "tipo": indicador.plantilla.tipo,
                "pregunta": indicador.plantilla.pregunta,
                "puntos": [
                    {"clave": p.clave, "nombre": p.nombre, "grupo": p.grupo, "cuenta": p.cuenta}
                    for p in indicador.plantilla.puntos
                ],
            }
            if indicador.plantilla is not None
            else None
        ),
        "medio_de_verificacion": indicador.medio_de_verificacion,
        "advertencia": indicador.advertencia,
        "no_calculable_porque": indicador.no_calculable_porque,
        "sentido": indicador.sentido,
        "meta_nacional": indicador.meta_nacional,
        "importancia_relativa": indicador.importancia_relativa,
        # El peso va como texto: el jsonb no guarda un Decimal, y como numero de coma
        # flotante 5,5 podria volver distinto y parecer un cambio en cada carga.
        "peso_en_el_indice": (
            str(indicador.peso_en_el_indice) if indicador.peso_en_el_indice is not None else None
        ),
        "cumplimiento": indicador.cumplimiento,
        "codigos_anteriores": (
            {str(anio): codigo for anio, codigo in indicador.codigos_anteriores.items()}
            if indicador.codigos_anteriores
            else None
        ),
        # Los cortes van como lista y no como texto, porque la proyeccion los recorre.
        "cortes": list(indicador.cortes) or None,
    }
    return {clave: valor for clave, valor in escrito.items() if valor is not None}


def insertar_indicador(conexion, indicador, version):
    """Guarda una version de un indicador, sin sus partes. Devuelve su id."""
    return conexion.execute(
        text(
            "INSERT INTO indicadores.definicion_indicador (codigo, familia, anio_normativo,"
            "   version, enunciado, unidad_responsable, factor, especificacion, vigente_desde,"
            "   vigente_hasta)"
            " VALUES (:codigo, :familia, :anio, :version, :enunciado, :unidad, :factor,"
            "   CAST(:especificacion AS jsonb), :vigente_desde, :vigente_hasta)"
            " RETURNING id"
        ),
        {
            "codigo": indicador.codigo,
            "familia": indicador.familia,
            "anio": indicador.anio_normativo,
            "version": version,
            "enunciado": indicador.enunciado,
            "unidad": indicador.unidad_responsable,
            "factor": indicador.factor,
            "especificacion": json.dumps(_especificacion(indicador), ensure_ascii=False),
            "vigente_desde": indicador.vigente_desde,
            "vigente_hasta": indicador.vigente_hasta,
        },
    ).scalar()


def insertar_partes(conexion, definicion_id, indicador, seccion_de):
    """Guarda las partes de una version, las del numerador y las del denominador.

    seccion_de dice el id de la seccion de cada (hoja, codigo). Lo arma quien llama,
    que es el que acaba de guardar las secciones.
    """
    por_rol = (
        ("numerador", indicador.partes_del_numerador),
        ("denominador", indicador.partes_del_denominador),
    )
    for rol, partes in por_rol:
        for parte in partes:
            conexion.execute(
                text(
                    "INSERT INTO indicadores.componente_definicion"
                    "  (definicion_id, rol, seccion_id, selector, operador, filas, selector_fila)"
                    " VALUES (:definicion, :rol, :seccion, CAST(:selector AS jsonb),"
                    "   :operador, CAST(:filas AS text[]), CAST(:selector_fila AS jsonb))"
                ),
                {
                    "definicion": definicion_id,
                    "rol": rol,
                    "seccion": seccion_de[(parte.hoja, parte.seccion)],
                    "selector": json.dumps(parte.columnas, ensure_ascii=False),
                    "operador": parte.operador,
                    "filas": list(parte.filas) if parte.filas else None,
                    "selector_fila": (
                        json.dumps(parte.filas_por, ensure_ascii=False)
                        if parte.filas_por
                        else None
                    ),
                },
            )


def corregir_texto(conexion, definicion_id, indicador):
    """Deja al dia lo que la definicion dice en palabras, sin tocar su receta.

    Se usa cuando el archivo solo cambio como se lee el indicador: el numero que
    produce es el mismo, asi que una version nueva diria que hubo un cambio de regla
    que no hubo.
    """
    conexion.execute(
        text(
            "UPDATE indicadores.definicion_indicador"
            "   SET familia = :familia,"
            "       enunciado = :enunciado,"
            "       unidad_responsable = :unidad,"
            "       especificacion = CAST(:especificacion AS jsonb),"
            "       vigente_desde = :vigente_desde,"
            "       vigente_hasta = :vigente_hasta"
            " WHERE id = :id"
        ),
        {
            "id": definicion_id,
            "familia": indicador.familia,
            "enunciado": indicador.enunciado,
            "unidad": indicador.unidad_responsable,
            "especificacion": json.dumps(_especificacion(indicador), ensure_ascii=False),
            "vigente_desde": indicador.vigente_desde,
            "vigente_hasta": indicador.vigente_hasta,
        },
    )


def mediciones_de(conexion, definicion_id):
    """Cuantas mediciones se calcularon con una version de la receta."""
    return conexion.execute(
        text("SELECT count(*) FROM indicadores.medicion WHERE definicion_id = :id"),
        {"id": definicion_id},
    ).scalar()


def establecimiento_por_deis(conexion, deis):
    """El id del establecimiento con ese codigo DEIS, o None."""
    return conexion.execute(
        text("SELECT id FROM nucleo.establecimiento WHERE codigo_deis = :deis"),
        {"deis": deis},
    ).scalar()


def establecimiento_existe(conexion, establecimiento_id):
    """Si la base conoce ese establecimiento."""
    return conexion.execute(
        text("SELECT EXISTS (SELECT 1 FROM nucleo.establecimiento WHERE id = :id)"),
        {"id": establecimiento_id},
    ).scalar()


def indicador_de_la_meta(conexion, codigo, anio_normativo):
    """El indicador al que apunta una meta, con hacia donde se cumple y su factor, o None.

    Va la version mas nueva de la receta, que es la que dice el sentido vigente.
    """
    return conexion.execute(
        text(
            "SELECT codigo, especificacion->>'sentido' AS sentido, factor"
            "  FROM indicadores.definicion_indicador"
            " WHERE codigo = :codigo AND anio_normativo = :anio"
            " ORDER BY version DESC LIMIT 1"
        ),
        {"codigo": codigo, "anio": anio_normativo},
    ).mappings().one_or_none()


def indicadores_que_existen(conexion, anio_normativo):
    """Los codigos de indicador que la base conoce para ese año.

    Una meta apunta a un indicador, no a una version de su receta, asi que basta el
    codigo. Sirve para separar las metas que se pueden guardar de las que todavia
    esperan a que su indicador exista.
    """
    return set(conexion.execute(
        text(
            "SELECT DISTINCT codigo FROM indicadores.definicion_indicador"
            " WHERE anio_normativo = :anio"
        ),
        {"anio": anio_normativo},
    ).scalars())


def metas_guardadas(conexion, establecimiento_id, anio_normativo):
    """Las metas vigentes de un establecimiento y un año, por codigo."""
    filas = conexion.execute(
        text(
            "SELECT id, codigo, clase, valor, fuente, origen FROM indicadores.meta_vigente"
            " WHERE establecimiento_id = :establecimiento AND anio_normativo = :anio"
        ),
        {"establecimiento": establecimiento_id, "anio": anio_normativo},
    ).mappings().all()
    return {f["codigo"]: f for f in filas}


def guardar_meta(conexion, meta, establecimiento_id, origen, anterior, registrado_por=None):
    """Guarda una meta nueva y devuelve su id.

    registrado_por es el usuario que la puso en la pantalla; las del catalogo no lo
    llevan, porque las puso un oficio y no una persona.

    anterior es el id de la meta que la nueva reemplaza: la que quien guarda vio como
    vigente, o None si vio que no habia ninguna. La anterior no se toca, queda en el
    historial.

    Si mientras tanto otro guardo una, la base rechaza esta: o las dos reemplazan a la
    misma anterior y choca el UNIQUE de reemplaza_a, o las dos son la primera y choca
    el indice parcial. Por eso la anterior se recibe y no se busca aqui: buscarla
    encontraria la del otro y la reemplazaria sin que nadie la hubiera visto. Solo se
    acepta una anterior del mismo indicador, año y establecimiento; cualquier otra
    cuenta como ninguna, y si ya hay una primera choca con ella.
    """
    return conexion.execute(
        text(
            "INSERT INTO indicadores.meta_indicador"
            "  (codigo, anio_normativo, establecimiento_id, clase, valor, fuente, origen,"
            "   registrado_por, reemplaza_a)"
            " VALUES (:codigo, :anio, :establecimiento, :clase, :valor, :fuente, :origen,"
            "   :registrado_por,"
            "   (SELECT id FROM indicadores.meta_indicador"
            "     WHERE id = :anterior AND codigo = :codigo AND anio_normativo = :anio"
            "       AND establecimiento_id = :establecimiento))"
            " RETURNING id"
        ),
        {
            "codigo": meta.codigo,
            "anio": meta.anio_normativo,
            "establecimiento": establecimiento_id,
            "clase": meta.clase,
            "valor": meta.valor,
            "fuente": meta.fuente,
            "origen": origen,
            "registrado_por": registrado_por,
            "anterior": anterior,
        },
    ).scalar()
