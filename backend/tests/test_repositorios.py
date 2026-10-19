from sqlalchemy import text
from decimal import Decimal
from krishna.almacen import repositorios

from krishna.almacen.repositorios import (
    partes_del_denominador,
    partes_del_numerador,
)


def test_separa_componentes_de_numerador_y_denominador(conexion, catalogo):
    """Cada rol de la receta devuelve solamente sus propios componentes."""

    seccion_id = conexion.execute(
        text(
            "SELECT seccion_id"
            " FROM indicadores.componente_definicion"
            " WHERE definicion_id = :definicion AND rol = 'numerador'"
        ),
        {"definicion": catalogo["definicion_id"]},
    ).scalar_one()

    conexion.execute(
        text(
            "INSERT INTO indicadores.componente_definicion"
            " (definicion_id, rol, seccion_id, selector)"
            " VALUES (:definicion, 'denominador', :seccion,"
            " CAST(:selector AS jsonb))"
        ),
        {
            "definicion": catalogo["definicion_id"],
            "seccion": seccion_id,
            "selector": '{"grupo": "DENOMINADOR DE PRUEBA"}',
        },
    )

    numerador = partes_del_numerador(
        conexion,
        catalogo["definicion_id"],
    )
    denominador = partes_del_denominador(
        conexion,
        catalogo["definicion_id"],
    )

    assert len(numerador) == 1
    assert len(denominador) == 1

    assert numerador[0].selector == {
        "grupo": "RANGO ETARIO Y SEXO"
    }
    assert denominador[0].selector == {
        "grupo": "DENOMINADOR DE PRUEBA"
    }

def test_anotar_linaje_permite_indicar_el_rol(
    conexion, catalogo, libro_de_prueba
):
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    fuente = LibroREM(libro_de_prueba("MAYO", variante="linaje-rol"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)

    [parte] = repositorios.partes_del_numerador(
        conexion,
        catalogo["definicion_id"],
    )

    medicion_id = repositorios.anotar_medicion(
        conexion,
        {
            "definicion": catalogo["definicion_id"],
            "version": 1,
            "establecimiento": catalogo["establecimiento_id"],
            "periodo": carga["periodo_id"],
            "carga": carga["id"],
            "corte": 1,
            "numerador": Decimal(379),
            "denominador": Decimal(379),
            "valor": Decimal(1),
            "no_calculable": False,
            "causa": None,
            "reemplaza_a": None,
            "motivo_reemplazo": None,
        },
    )

    repositorios.anotar_linaje(
        conexion,
        medicion_id,
        carga["id"],
        parte,
        "denominador",
    )

    roles = conexion.execute(
        text(
            "SELECT DISTINCT rol"
            " FROM indicadores.linaje_medicion"
            " WHERE medicion_id = :medicion"
        ),
        {"medicion": medicion_id},
    ).scalars().all()

    assert roles == ["denominador"]

def test_selector_fila_filtra_por_ruta_semantica(
    conexion, catalogo, libro_de_prueba
):
    """El selector de fila distingue filas con varias dimensiones."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    seccion_a01 = conexion.execute(
        text(
            "INSERT INTO curada.seccion_rem"
            " (serie_id, hoja, codigo, nombre, fila_marcador,"
            "  filas_encabezado, niveles_encabezado,"
            "  columna_etiquetas, primera_fila_dato,"
            "  dimensiones_de_fila)"
            " VALUES (:serie, 'A01', 'A',"
            "  'CONTROLES DE SALUD SEXUAL Y REPRODUCTIVA', 8,"
            "  ARRAY[9, 10], ARRAY['grupo', 'rango_etario'],"
            "  1, 11, CAST(:columnas_etiquetas AS jsonb))"
            " RETURNING id"
        ),
        {
            "serie": catalogo["serie_id"],
            "columnas_etiquetas": (
                '{"tipo_control": 1, "profesional": 2}'
            ),
        },
    ).scalar_one()

    componente_id = conexion.execute(
        text(
            "INSERT INTO indicadores.componente_definicion"
            " (definicion_id, rol, seccion_id, selector,"
            "  selector_fila)"
            " VALUES (:definicion, 'denominador', :seccion,"
            "  CAST(:selector AS jsonb),"
            "  CAST(:selector_fila AS jsonb))"
            " RETURNING id"
        ),
        {
            "definicion": catalogo["definicion_id"],
            "seccion": seccion_a01,
            "selector": '{"grupo": "RANGO ETARIO"}',
            "selector_fila": (
                '{"tipo_control": "Preconcepcional",'
                ' "profesional": "Médico/a"}'
            ),
        },
    ).scalar_one()

    fuente = LibroREM(
        libro_de_prueba("JUNIO", variante="selector-fila")
    )
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)

    partes = repositorios.partes_del_denominador(
        conexion,
        catalogo["definicion_id"],
    )

    parte = next(
        parte
        for parte in partes
        if parte.seccion_id == seccion_a01
    )

    valores = repositorios.valores_de_la_parte(
        conexion,
        carga["id"],
        parte,
    )

    assert parte.selector_fila == {
        "tipo_control": "Preconcepcional",
        "profesional": "Médico/a",
    }

    assert len(valores) > 0


def test_catalogo_iaaps_4_crea_definicion_y_secciones(
    conexion,
    agregar_iaaps_4,
):
    definicion_id = agregar_iaaps_4()

    assert definicion_id is not None

    definicion = conexion.execute(
        text(
            """
            SELECT
                codigo,
                familia,
                anio_normativo,
                version,
                enunciado,
                factor,
                especificacion
            FROM indicadores.definicion_indicador
            WHERE id = :id
            """
        ),
        {"id": definicion_id},
    ).mappings().one()

    assert definicion["codigo"] == "IAAPS-4"
    assert definicion["familia"] == "IAAPS"
    assert definicion["anio_normativo"] == 2026
    assert definicion["version"] == 1
    assert definicion["factor"] == 100
    assert definicion["especificacion"]["denominador_fuente"] == "rem"

    secciones = conexion.execute(
        text(
            """
            SELECT hoja, codigo
            FROM curada.seccion_rem
            WHERE serie_id = (
                SELECT id
                FROM curada.serie_rem
                WHERE codigo = 'A'
                  AND anio_normativo = 2026
            )
            ORDER BY hoja, codigo
            """
        )
    ).all()

    existentes = set(secciones)

    esperadas = {
        ("A01", "A"),
        ("A01", "B"),
        ("A01", "C"),
        ("A04", "A"),
        ("A06", "A.1"),
        ("A23", "E"),
        ("A32", "F2"),
    }

    assert esperadas <= existentes

    numeradores = conexion.execute(
        text(
            """
            SELECT
                c.rol,
                s.hoja,
                s.codigo,
                c.selector,
                c.filas,
                c.selector_fila
            FROM indicadores.componente_definicion c
            JOIN curada.seccion_rem s
              ON s.id = c.seccion_id
            WHERE c.definicion_id = :definicion
              AND c.rol = 'numerador'
            """
        ),
        {"definicion": definicion_id},
    ).mappings().all()

    assert len(numeradores) == 1

    numerador = numeradores[0]

    assert numerador["rol"] == "numerador"
    assert numerador["hoja"] == "A07"
    assert numerador["codigo"] == "A.1"
    assert numerador["selector"] == {
        "atributo": (
            "Total Interconsultas generadas en APS "
            "para derivación Especialidad"
        )
    }
    assert numerador["filas"] is None
    assert numerador["selector_fila"] is None

def test_numerador_iaaps_4_selecciona_110_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """El numerador de IAAPS-4 selecciona las 110 celdas editables de A07/A.1."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("JULIO", variante="iaaps-4-numerador")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_numerador(
        conexion,
        definicion_id,
    )

    assert len(partes) == 1

    parte = partes[0]

    valores = repositorios.valores_de_la_parte(
        conexion,
        carga["id"],
        parte,
    )

    assert parte.selector == {
        "atributo": (
            "Total Interconsultas generadas en APS "
            "para derivación Especialidad"
        )
    }

    assert parte.filas is None
    assert parte.selector_fila is None

    assert len(valores) == 110

def test_denominador_iaaps_4_a01_a_selecciona_91_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """A01/A aporta 91 celdas editables al denominador de IAAPS-4."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("AGOSTO", variante="iaaps-4-a01-a")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_denominador(
        conexion,
        definicion_id,
    )

    partes_a01_a = [
        parte
        for parte in partes
        if parte.hoja == "A01"
        and parte.codigo == "A"
    ]

    assert len(partes_a01_a) == 11

    valores = []

    for parte in partes_a01_a:
        valores.extend(
            repositorios.valores_de_la_parte(
                conexion,
                carga["id"],
                parte,
            )
        )

    assert len(valores) == 91


def test_denominador_iaaps_4_a01_a_selecciona_91_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """A01/A aporta 91 celdas editables al denominador de IAAPS-4."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("AGOSTO", variante="iaaps-4-a01-a")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_denominador(
        conexion,
        definicion_id,
    )

    partes_a01_a = [
        parte
        for parte in partes
        if parte.hoja == "A01"
        and parte.codigo == "A"
    ]

    assert len(partes_a01_a) == 11

    valores = []

    for parte in partes_a01_a:
        valores.extend(
            repositorios.valores_de_la_parte(
                conexion,
                carga["id"],
                parte,
            )
        )

    assert len(valores) == 91


def test_denominador_iaaps_4_a01_b_selecciona_29_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """A01/B aporta 29 celdas editables al denominador de IAAPS-4."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("SEPTIEMBRE", variante="iaaps-4-a01-b")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_denominador(
        conexion,
        definicion_id,
    )

    partes_a01_b = [
        parte
        for parte in partes
        if parte.hoja == "A01"
        and parte.codigo == "B"
    ]

    assert len(partes_a01_b) == 1

    valores = repositorios.valores_de_la_parte(
        conexion,
        carga["id"],
        partes_a01_b[0],
    )

    assert partes_a01_b[0].selector == {
        "grupo": "RANGO ETARIO"
    }

    assert partes_a01_b[0].selector_fila == {
        "tipo_control": "De salud",
        "profesional": "Médico/a",
    }

    assert len(valores) == 29

def test_denominador_iaaps_4_a01_c_selecciona_120_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """A01/C aporta 120 celdas editables al denominador de IAAPS-4."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("OCTUBRE", variante="iaaps-4-a01-c")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_denominador(
        conexion,
        definicion_id,
    )

    partes_a01_c = [
        parte
        for parte in partes
        if parte.hoja == "A01"
        and parte.codigo == "C"
    ]

    assert len(partes_a01_c) == 6

    valores = []

    for parte in partes_a01_c:
        valores.extend(
            repositorios.valores_de_la_parte(
                conexion,
                carga["id"],
                parte,
            )
        )

    assert len(valores) == 120

def test_denominador_iaaps_4_a04_a_selecciona_379_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """A04/A aporta 379 celdas editables al denominador de IAAPS-4."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("NOVIEMBRE", variante="iaaps-4-a04-a")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_denominador(
        conexion,
        definicion_id,
    )

    partes_a04_a = [
        parte
        for parte in partes
        if parte.hoja == "A04"
        and parte.codigo == "A"
    ]

    assert len(partes_a04_a) == 1

    parte = partes_a04_a[0]

    assert parte.selector == {
        "grupo": "RANGO ETARIO Y SEXO"
    }
    assert parte.filas is None
    assert parte.selector_fila is None

    valores = repositorios.valores_de_la_parte(
        conexion,
        carga["id"],
        parte,
    )

    assert len(valores) == 379

def test_denominador_iaaps_4_a06_a1_selecciona_34_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """A06/A.1 aporta 34 celdas editables al denominador de IAAPS-4."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("DICIEMBRE", variante="iaaps-4-a06-a1")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_denominador(
        conexion,
        definicion_id,
    )

    partes_a06_a1 = [
        parte
        for parte in partes
        if parte.hoja == "A06"
        and parte.codigo == "A.1"
    ]

    assert len(partes_a06_a1) == 1

    parte = partes_a06_a1[0]

    assert parte.selector == {
        "grupo": "RANGO ETARIO Y SEXO"
    }

    assert parte.selector_fila == {
        "actividad": "Controles Salud Mental",
        "profesional": "Médico/a",
    }

    valores = repositorios.valores_de_la_parte(
        conexion,
        carga["id"],
        parte,
    )

    assert len(valores) == 34

def test_denominador_iaaps_4_a07_a1_selecciona_2_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """A07/A.1 aporta 2 celdas editables al denominador de IAAPS-4."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("ENERO", variante="iaaps-4-a07-a1-denominador")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_denominador(
        conexion,
        definicion_id,
    )

    partes_a07_a1 = [
        parte
        for parte in partes
        if parte.hoja == "A07"
        and parte.codigo == "A.1"
    ]

    assert len(partes_a07_a1) == 1

    parte = partes_a07_a1[0]

    assert parte.selector == {
        "atributo": (
            "Consultas realizadas en APS e informadas "
            "(contenidas en sección A)"
        )
    }

    assert parte.filas == ["Medicina Familiar"]
    assert parte.selector_fila is None

    valores = repositorios.valores_de_la_parte(
        conexion,
        carga["id"],
        parte,
    )

    assert len(valores) == 2

def test_denominador_iaaps_4_a08_a4_selecciona_34_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """A08/A.4 aporta 34 celdas editables al denominador de IAAPS-4."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("FEBRERO", variante="iaaps-4-a08-a4")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_denominador(
        conexion,
        definicion_id,
    )

    partes_a08_a4 = [
        parte
        for parte in partes
        if parte.hoja == "A08"
        and parte.codigo == "A.4"
    ]

    assert len(partes_a08_a4) == 1

    parte = partes_a08_a4[0]

    assert parte.selector == {
        "grupo": "RANGO ETARIO Y SEXO"
    }
    assert parte.filas == ["Médico"]
    assert parte.selector_fila is None

    valores = repositorios.valores_de_la_parte(
        conexion,
        carga["id"],
        parte,
    )

    assert len(valores) == 34

def test_denominador_iaaps_4_a23_d_e_selecciona_72_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """A23/D y A23/E aportan 36 celdas editables cada una."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("MARZO", variante="iaaps-4-a23-d-e")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_denominador(
        conexion,
        definicion_id,
    )

    partes_a23 = [
        parte
        for parte in partes
        if parte.hoja == "A23"
        and parte.codigo in ("D", "E")
    ]

    assert len(partes_a23) == 2

    cantidades = {}

    for parte in partes_a23:
        assert parte.selector == {
            "grupo": "RANGO ETARIO Y SEXO"
        }
        assert parte.filas == ["Médico/a"]
        assert parte.selector_fila is None

        valores = repositorios.valores_de_la_parte(
            conexion,
            carga["id"],
            parte,
        )

        cantidades[parte.codigo] = len(valores)

    assert cantidades["D"] == 36
    assert cantidades["E"] == 36
    assert sum(cantidades.values()) == 72

def test_denominador_iaaps_4_a32_c_selecciona_34_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """A32/C aporta 34 celdas editables al denominador de IAAPS-4."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("ABRIL", variante="iaaps-4-a32-c")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_denominador(
        conexion,
        definicion_id,
    )

    partes_a32_c = [
        parte
        for parte in partes
        if parte.hoja == "A32"
        and parte.codigo == "C"
    ]

    assert len(partes_a32_c) == 1

    parte = partes_a32_c[0]

    assert parte.selector == {
        "grupo": "RANGO ETARIO"
    }

    assert parte.filas == [
        "Medicina General",
        "Atención remota de morbilidad (Plataforma Telesalud)",
    ]

    assert parte.selector_fila is None

    valores = repositorios.valores_de_la_parte(
        conexion,
        carga["id"],
        parte,
    )

    assert len(valores) == 34

def test_denominador_iaaps_4_a32_f2_selecciona_68_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """A32/F2 aporta 68 celdas editables al denominador de IAAPS-4."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("MAYO", variante="iaaps-4-a32-f2")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_denominador(
        conexion,
        definicion_id,
    )

    partes_a32_f2 = [
        parte
        for parte in partes
        if parte.hoja == "A32"
        and parte.codigo == "F2"
    ]

    assert len(partes_a32_f2) == 2

    cantidades = []

    for parte in partes_a32_f2:
        assert parte.selector == {
            "grupo": "RANGO ETARIO Y SEXO"
        }

        assert parte.selector_fila["profesional"] == "Médico/a"

        valores = repositorios.valores_de_la_parte(
            conexion,
            carga["id"],
            parte,
        )

        cantidades.append(len(valores))

    assert sorted(cantidades) == [34, 34]
    assert sum(cantidades) == 68

def test_denominador_completo_iaaps_4_selecciona_863_celdas(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """El denominador completo de IAAPS-4 reúne 863 celdas editables."""
    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import registrar_carga, guardar_casillas

    definicion_id = agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("JUNIO", variante="iaaps-4-denominador-completo")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    partes = repositorios.partes_del_denominador(
        conexion,
        definicion_id,
    )

    # Nuestra receta completa debe contener 27 componentes.
    assert len(partes) == 27

    total_celdas = 0

    for parte in partes:
        valores = repositorios.valores_de_la_parte(
            conexion,
            carga["id"],
            parte,
        )
        total_celdas += len(valores)

    assert total_celdas == 863

def test_iaaps_4_calcula_medicion_completa_desde_rem(
    conexion,
    catalogo,
    agregar_iaaps_4,
    libro_de_prueba,
):
    """IAAPS-4 calcula numerador, denominador y valor usando REM."""
    from decimal import Decimal

    from krishna.ingesta.fuente_excel import LibroREM
    from krishna.servicio.cargas import (
        calcular_mediciones,
        guardar_casillas,
        registrar_carga,
    )

    agregar_iaaps_4()

    fuente = LibroREM(
        libro_de_prueba("JULIO", variante="iaaps-4-integracion")
    )

    carga = registrar_carga(
        conexion,
        fuente,
        "pytest",
    )

    guardar_casillas(
        conexion,
        fuente,
        carga,
    )

    resultados = calcular_mediciones(
        conexion,
        carga,
    )

    iaaps_4 = [
        resultado
        for resultado in resultados
        if resultado["codigo"] == "IAAPS-4"
    ]

    assert len(iaaps_4) == 1

    resultado = iaaps_4[0]

    assert resultado["numerador"] == Decimal("110")
    assert resultado["denominador"] == Decimal("863")

    assert resultado["valor"] == (
        Decimal("110")
        * Decimal("100")
        / Decimal("863")
    )

    assert resultado["linaje"] == 973
