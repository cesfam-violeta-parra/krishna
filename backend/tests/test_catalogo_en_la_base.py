# El catalogo declarado en archivos, cargado a la base.
#
# Estas pruebas necesitan la base de pruebas y por eso viven aparte de las de
# test_catalogo.py, que revisan la forma de los archivos y corren en un segundo.
#
# Las dos que importan son la ultima y la de cargar dos veces: que el catalogo escrito
# calcule el mismo numero que calculaba la receta escrita a mano en una migracion, y
# que volver a cargarlo no invente cambios. Sin esa segunda propiedad el comando no se
# podria correr en cada despliegue.

import shutil
from dataclasses import replace
from decimal import Decimal

import pytest
import yaml
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import poblacion as almacen_poblacion
from krishna.almacen import consultas, repositorios
from krishna.dominio.catalogo import MetaDeclarada
from krishna.dominio.poblacion import Tramo
from krishna.ingesta.catalogo_yaml import leer_catalogo
from krishna.ingesta.fuente_excel import LibroREM
from krishna.servicio.cargas import calcular_mediciones, guardar_casillas, registrar_carga
from krishna.servicio.catalogo import (
    acumulado_del_corte,
    aplicar_catalogo,
    catalogo_de_hoy,
    codigo_de_hoy,
    con_su_estado,
    describir,
    historia,
)
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino. escribir es una fixture y se importa para poder pedirla aqui.
from test_catalogo import CATALOGO, INDICADORES, con_cambios, escribir  # noqa: F401


def cargar(conexion, carpeta):
    return aplicar_catalogo(conexion, *leer_catalogo(carpeta))


def serie_del_proyecto():
    """El formato de la serie A tal como lo declara el proyecto, para poder retocarlo."""
    return yaml.safe_load((CATALOGO / "series" / "a-2026.yaml").read_text("utf-8"))


@pytest.fixture
def cesfam(conexion):
    """El establecimiento del libro de prueba. El catalogo no lo crea: no es catalogo."""
    return conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('123456', 'CESFAM DE PRUEBA', 'Servicio de Salud de prueba') RETURNING id"
    )).scalar()


def test_el_catalogo_se_carga_en_una_base_vacia(
    conexion, escribir  # noqa: F811
):
    resultado = cargar(conexion, escribir())

    acciones = {(c.nombre, c.accion) for c in resultado.cambios}
    assert ("A04 seccion A", "agregada") in acciones
    assert ("IAAPS-X", "agregado") in acciones
    assert resultado.avisos == []

    guardado = conexion.execute(text(
        "SELECT version, factor, enunciado, especificacion"
        "  FROM indicadores.definicion_indicador WHERE codigo = 'IAAPS-X'"
    )).mappings().one()
    partes = conexion.execute(text(
        "SELECT count(*) FROM indicadores.componente_definicion k"
        "  JOIN indicadores.definicion_indicador d ON d.id = k.definicion_id"
        " WHERE d.codigo = 'IAAPS-X'"
    )).scalar()

    assert guardado["version"] == 1
    assert guardado["factor"] == 100
    assert guardado["especificacion"]["denominador"] == "Población inscrita validada FONASA"
    assert partes == 1


# Sin esto el comando no se podria correr en cada despliegue: cada corrida dejaria una
# version nueva de cada indicador.

def test_cargar_dos_veces_el_mismo_catalogo_no_cambia_nada(
    conexion, escribir  # noqa: F811
):
    carpeta = escribir()
    cargar(conexion, carpeta)
    segunda = cargar(conexion, carpeta)

    assert segunda.cambios == []
    assert "IAAPS-X version 1" in segunda.sin_cambios
    assert describir(segunda) == ["  Sin cambios: la base ya dice lo mismo que los archivos."]


# Arreglar como esta escrito un enunciado no cambia ninguna cifra: una version nueva
# diria que hubo un cambio de regla donde no lo hubo.

def test_corregir_el_texto_no_crea_una_version_nueva(
    conexion, escribir  # noqa: F811
):
    cargar(conexion, escribir())
    corregido = con_cambios({"enunciado": "Indicador de prueba, bien escrito"})

    resultado = cargar(conexion, escribir(indicadores=corregido))

    [cambio] = resultado.cambios
    assert cambio.accion == "texto_corregido"
    assert cambio.detalle == "enunciado"
    assert cambio.version == 1

    versiones = conexion.execute(text(
        "SELECT version, enunciado FROM indicadores.definicion_indicador"
        " WHERE codigo = 'IAAPS-X' ORDER BY version"
    )).mappings().all()
    assert [v["version"] for v in versiones] == [1]
    assert versiones[0]["enunciado"] == "Indicador de prueba, bien escrito"


def test_cambiar_las_partes_del_numerador_crea_una_version_nueva(
    conexion, escribir  # noqa: F811
):
    cargar(conexion, escribir())
    otra_receta = con_cambios({
        "partes_del_numerador": [
            {
                "hoja": "A04",
                "seccion": "A",
                "columnas": {"grupo": "RANGO ETARIO Y SEXO"},
                "filas": ["Médico"],
            }
        ]
    })

    resultado = cargar(conexion, escribir(indicadores=otra_receta))

    [cambio] = resultado.cambios
    assert cambio.accion == "version_nueva"
    assert cambio.detalle == "partes_del_numerador"
    assert cambio.version == 2

    versiones = conexion.execute(text(
        "SELECT version FROM indicadores.definicion_indicador"
        " WHERE codigo = 'IAAPS-X' ORDER BY version"
    )).scalars().all()
    assert versiones == [1, 2]


def test_la_version_anterior_queda_entera_con_sus_partes(
    conexion, escribir  # noqa: F811
):
    """RN2: la receta vieja sigue en el catalogo porque sus mediciones apuntan a ella."""
    cargar(conexion, escribir())
    cargar(conexion, escribir(indicadores=con_cambios({"factor": 1})))

    partes = conexion.execute(text(
        "SELECT d.version, count(k.id) AS partes"
        "  FROM indicadores.definicion_indicador d"
        "  JOIN indicadores.componente_definicion k ON k.definicion_id = d.id"
        " WHERE d.codigo = 'IAAPS-X' GROUP BY d.version ORDER BY d.version"
    )).mappings().all()

    assert [(p["version"], p["partes"]) for p in partes] == [(1, 1), (2, 1)]


def test_una_medicion_ya_calculada_deja_aviso_al_cambiar_la_receta(
    conexion, cesfam, escribir, libro_de_prueba  # noqa: F811
):
    cargar(conexion, CATALOGO)
    fuente = LibroREM(libro_de_prueba("MARZO"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)
    calcular_mediciones(conexion, carga)

    catalogo = yaml.safe_load((CATALOGO / "indicadores" / "iaaps-2026.yaml").read_text("utf-8"))
    [iaaps_3] = [i for i in catalogo["indicadores"] if i["codigo"] == "IAAPS-3"]
    iaaps_3["factor"] = 1000
    carpeta = escribir(serie=serie_del_proyecto(), indicadores=catalogo)
    # El archivo de 2026 entero trae IAAPS-18, que sale de la serie P: sin su formato al
    # lado, el catalogo no se podria leer.
    shutil.copy(CATALOGO / "series" / "p-2026.yaml", carpeta / "series")
    resultado = cargar(conexion, carpeta)

    [aviso] = resultado.avisos
    assert "IAAPS-3 tiene 1 mediciones calculadas con la version 1" in aviso
    assert "hay que recalcular sus cargas" in aviso


def test_mover_una_seccion_ya_leida_deja_aviso(
    conexion, cesfam, escribir, libro_de_prueba  # noqa: F811
):
    """Corregir el formato no corrige lo que ya se leyo con el formato equivocado."""
    cargar(conexion, CATALOGO)
    fuente = LibroREM(libro_de_prueba("MARZO"))
    guardar_casillas(conexion, fuente, registrar_carga(conexion, fuente, "pytest"))

    movida = serie_del_proyecto()
    movida["secciones"][0]["primera_fila_dato"] = 13
    resultado = cargar(conexion, escribir(serie=movida, indicadores=INDICADORES))

    [aviso] = resultado.avisos
    assert "A04 seccion A cambio de posicion" in aviso
    assert "442 casillas leidas con la anterior" in aviso


# La condicion de salida del cambio entero. En parra el catalogo ya existe: IAAPS-3
# esta en su version 2, escrita a mano en la migracion d48a2c6e1f37. Si el archivo no
# reprodujera esa receta, cargarlo dejaria una version 3 que nadie pidio y las
# mediciones siguientes se calcularian con ella.
#
# Aqui se arma ese mismo estado —la version 1 del catalogo de pruebas y la 2 de la
# migracion— y se carga el catalogo del proyecto encima. Lo que no puede pasar es que
# aparezca una version nueva.

def test_sobre_el_catalogo_que_ya_existe_no_nace_una_version_nueva(conexion, agregar_version_2):
    agregar_version_2()

    resultado = cargar(conexion, CATALOGO)

    versiones_nuevas = [c for c in resultado.cambios if c.accion == "version_nueva"]
    assert versiones_nuevas == []

    version = conexion.execute(text(
        "SELECT max(version) FROM indicadores.definicion_indicador WHERE codigo = 'IAAPS-3'"
    )).scalar()
    assert version == 2


def test_los_nombres_de_las_secciones_se_corrigen_con_sus_tildes(conexion, agregar_version_2):
    """En la base se escribieron sin tildes; el archivo los copia del formato."""
    agregar_version_2()

    resultado = cargar(conexion, CATALOGO)

    cambiadas = {c.nombre: c.detalle for c in resultado.cambios if c.accion == "actualizada"}
    assert cambiadas["A04 seccion A"] == "nombre"
    # Cambiar como se llama una seccion no mueve donde se lee, asi que no hay que
    # recargar ningun libro. El aviso de las metas es otra cosa y aqui no importa.
    assert not [a for a in resultado.avisos if "cambio de posicion" in a]

    nombre = conexion.execute(text(
        "SELECT nombre FROM curada.seccion_rem WHERE hoja = 'A04' AND codigo = 'A'"
    )).scalar()
    assert nombre == "CONSULTAS MÉDICAS"


# Un indicador sin receta se guarda igual, con su causa escrita, y no produce ninguna
# medicion: no hay de donde sacar el numero y no se inventa uno.

def test_un_indicador_sin_receta_se_guarda_con_su_causa(conexion):
    cargar(conexion, CATALOGO)

    guardado = conexion.execute(text(
        "SELECT especificacion FROM indicadores.definicion_indicador WHERE codigo = 'IAAPS-11'"
    )).scalar()
    partes = conexion.execute(text(
        "SELECT count(*) FROM indicadores.componente_definicion k"
        "  JOIN indicadores.definicion_indicador d ON d.id = k.definicion_id"
        " WHERE d.codigo = 'IAAPS-11'"
    )).scalar()

    assert partes == 0
    assert "Registro Nacional de Inmunizaciones" in guardado["no_calculable_porque"]


def test_un_indicador_sin_receta_no_produce_medicion(conexion, cesfam, libro_de_prueba):
    cargar(conexion, CATALOGO)
    fuente = LibroREM(libro_de_prueba("MARZO"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)

    resultados = calcular_mediciones(conexion, carga)

    # Las del año del libro: un codigo puede ser otro indicador en otro año.
    _, declarados, _ = leer_catalogo(CATALOGO)
    sin_receta = {i.codigo for i in declarados if not i.partes_del_numerador and i.anio_normativo == 2026}
    calculados = {r["codigo"] for r in resultados}

    assert calculados.isdisjoint(sin_receta)
    assert "IAAPS-3" in calculados


# La prueba que importa: con el catalogo cargado desde los archivos, un libro tiene que
# dar el mismo numerador que daba con la receta escrita a mano en la migracion. Todas
# las casillas del libro de prueba valen 1, y las cinco partes suman 485.

def test_el_catalogo_de_los_archivos_calcula_igual_que_la_receta_a_mano(
    conexion, cesfam, libro_de_prueba
):
    cargar(conexion, CATALOGO)

    fuente = LibroREM(libro_de_prueba("JUNIO"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)
    resultados = {r["codigo"]: r for r in calcular_mediciones(conexion, carga)}

    # Las cinco secciones de IAAPS-3, con las casillas que cada una aporta. Va por
    # seccion y no sobre el total porque el total crece cada vez que un indicador nuevo
    # trae secciones suyas, y eso no dice nada de esta receta.
    leidas = dict(conexion.execute(text(
        "SELECT s.hoja || ' ' || s.codigo, count(*)"
        "  FROM curada.celda_origen c JOIN curada.seccion_rem s ON s.id = c.seccion_id"
        " WHERE c.carga_id = :carga GROUP BY 1"
    ), {"carga": carga["id"]}).all())
    assert leidas["A04 A"] == 442
    assert leidas["A07 A.1"] == 1650
    assert leidas["A08 A.4"] == 222
    assert leidas["A23 D"] == 37
    assert leidas["A32 C"] == 46

    assert resultados["IAAPS-3"]["numerador"] == 485
    assert resultados["IAAPS-3"]["linaje"] == 485


# ---------------------------------------------------------------------------
# Las metas del Ord. N°255.
# ---------------------------------------------------------------------------

def test_las_metas_se_guardan_para_el_cesfam(conexion):
    conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('117301', 'CESFAM Violeta Parra', 'Servicio de Salud Ñuble')"
    ))

    resultado = cargar(conexion, CATALOGO)

    guardadas = conexion.execute(text(
        "SELECT codigo, clase, valor FROM indicadores.meta_indicador ORDER BY codigo"
    )).mappings().all()
    por_codigo = {g["codigo"]: g for g in guardadas}

    assert por_codigo["IAAPS-3"]["valor"] == Decimal("1.00")
    assert por_codigo["IAAPS-11"]["clase"] == "no_aplica"
    assert por_codigo["IAAPS-11"]["valor"] is None
    assert por_codigo["IAAPS-16"]["clase"] == "linea_base"
    # Con IAAPS-1, 2.1 y 2.2 declarados como plantillas, el oficio entero tiene donde caer.
    assert por_codigo["IAAPS-1"]["valor"] == Decimal("100")
    assert not any("esperan a que su indicador exista" in a for a in resultado.avisos)


def test_sin_el_establecimiento_las_metas_no_se_guardan_y_se_avisa(conexion):
    """El oficio es de un CESFAM: sin ese CESFAM en la base no hay a quien exigirle."""
    resultado = cargar(conexion, CATALOGO)

    assert conexion.execute(text("SELECT count(*) FROM indicadores.meta_indicador")).scalar() == 0
    assert any("codigo DEIS 117301" in a for a in resultado.avisos)


def test_cargar_las_metas_dos_veces_no_cambia_nada(conexion):
    conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('117301', 'CESFAM Violeta Parra', 'Servicio de Salud Ñuble')"
    ))
    cargar(conexion, CATALOGO)

    segunda = cargar(conexion, CATALOGO)

    assert [c for c in segunda.cambios if c.que == "meta"] == []


def test_una_meta_cambiada_reemplaza_a_la_anterior_sin_borrarla(conexion):
    """Despues de cambiar una meta tiene que poder saberse cual habia antes."""
    conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('117301', 'CESFAM Violeta Parra', 'Servicio de Salud Ñuble')"
    ))
    series, indicadores, metas = leer_catalogo(CATALOGO)
    aplicar_catalogo(conexion, series, indicadores, metas)
    corregidas = [
        replace(m, valor=Decimal("0.90")) if m.codigo == "IAAPS-3" else m for m in metas
    ]

    resultado = aplicar_catalogo(conexion, series, indicadores, corregidas)

    historial = conexion.execute(text(
        "SELECT id, valor, reemplaza_a FROM indicadores.meta_indicador"
        " WHERE codigo = 'IAAPS-3' ORDER BY id"
    )).mappings().all()
    assert [h["valor"] for h in historial] == [Decimal("1.00"), Decimal("0.90")]
    assert historial[1]["reemplaza_a"] == historial[0]["id"]
    assert conexion.execute(text(
        "SELECT valor FROM indicadores.meta_vigente WHERE codigo = 'IAAPS-3'"
    )).scalars().all() == [Decimal("0.90")]
    assert ("meta de IAAPS-3", "actualizada") in {(c.nombre, c.accion) for c in resultado.cambios}


def test_el_catalogo_no_pisa_una_meta_puesta_a_mano(conexion):
    """El despliegue carga el catalogo sin que nadie lo mire: no puede deshacer a nadie."""
    cesfam_id = conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('117301', 'CESFAM Violeta Parra', 'Servicio de Salud Ñuble') RETURNING id"
    )).scalar()
    series, indicadores, metas = leer_catalogo(CATALOGO)
    aplicar_catalogo(conexion, series, indicadores, metas)
    [del_oficio] = [m for m in metas if m.codigo == "IAAPS-3"]
    [vigente] = conexion.execute(text(
        "SELECT id FROM indicadores.meta_vigente WHERE codigo = 'IAAPS-3'"
    )).scalars()
    a_mano = replace(del_oficio, valor=Decimal("1.50"), fuente="Ord. N°312")
    almacen_catalogo.guardar_meta(conexion, a_mano, cesfam_id, "pantalla", vigente)

    resultado = aplicar_catalogo(conexion, series, indicadores, metas)

    assert conexion.execute(text(
        "SELECT valor FROM indicadores.meta_vigente WHERE codigo = 'IAAPS-3'"
    )).scalar() == Decimal("1.50")
    assert [c for c in resultado.cambios if c.que == "meta"] == []
    [aviso] = [a for a in resultado.avisos if "a mano" in a]
    assert "IAAPS-3" in aviso and "(1.50, Ord. N°312)" in aviso and "dice 1.0." in aviso


def test_nunca_hay_dos_metas_vigentes_para_lo_mismo(conexion, cesfam):
    """Dos que guardan a la vez, habiendo visto lo mismo: la base deja pasar a uno.

    Ni dos primeras, ni dos que reemplacen a la misma, ni una que diga reemplazar a la
    meta de otro indicador.
    """
    meta = MetaDeclarada("IAAPS-3", 2026, "123456", "numero", Decimal("1.00"), "una prueba")
    otro_indicador = replace(meta, codigo="IAAPS-4")
    primera = almacen_catalogo.guardar_meta(conexion, meta, cesfam, "catalogo", None)
    almacen_catalogo.guardar_meta(conexion, meta, cesfam, "pantalla", primera)
    almacen_catalogo.guardar_meta(conexion, otro_indicador, cesfam, "catalogo", None)

    with pytest.raises(IntegrityError, match="meta_una_primera"), conexion.begin_nested():
        almacen_catalogo.guardar_meta(conexion, meta, cesfam, "pantalla", None)
    with pytest.raises(IntegrityError, match="meta_indicador_reemplaza_a_key"), conexion.begin_nested():
        almacen_catalogo.guardar_meta(conexion, meta, cesfam, "pantalla", primera)
    # La anterior de otro indicador cuenta como ninguna: choca con la primera de IAAPS-4.
    with pytest.raises(IntegrityError, match="meta_una_primera"), conexion.begin_nested():
        almacen_catalogo.guardar_meta(conexion, otro_indicador, cesfam, "pantalla", primera)


def test_la_medicion_se_compara_con_la_meta_vigente(conexion, cesfam, libro_de_prueba):
    """Con historial hay varias metas para lo mismo, y la medicion sale una sola vez."""
    medir(conexion, cesfam, libro_de_prueba, poblacion=400, meta=Decimal("1.00"))
    nueva = MetaDeclarada("IAAPS-3", 2026, "123456", "numero", Decimal("1.50"), "otra prueba")
    [vieja] = conexion.execute(text("SELECT id FROM indicadores.meta_vigente")).scalars()
    almacen_catalogo.guardar_meta(conexion, nueva, cesfam, "pantalla", vieja)

    [fila] = consultas.mediciones_vigentes(conexion, "IAAPS-3")
    medicion = con_su_estado(fila)

    assert medicion["meta"]["valor"] == Decimal("1.50")
    assert medicion["estado"] == "bajo_lo_esperado"


# ---------------------------------------------------------------------------
# Lo que el servicio responde: la medicion con su meta y su estado.
# ---------------------------------------------------------------------------

def con_poblacion(conexion, cesfam, cantidad):
    conexion.execute(text(
        "INSERT INTO nucleo.poblacion_inscrita_validada"
        "  (establecimiento_id, anio, cantidad, fuente, registrado_por)"
        " VALUES (:cesfam, 2025, :cantidad, 'una prueba', 'pytest')"
    ), {"cesfam": cesfam, "cantidad": cantidad})


def con_meta(conexion, cesfam, valor):
    conexion.execute(text(
        "INSERT INTO indicadores.meta_indicador"
        "  (codigo, anio_normativo, establecimiento_id, clase, valor, fuente, origen)"
        " VALUES ('IAAPS-3', 2026, :cesfam, 'numero', :valor, 'una prueba', 'catalogo')"
    ), {"cesfam": cesfam, "valor": valor})


def medir(conexion, cesfam, libro_de_prueba, poblacion, meta, mes="MARZO"):
    """Deja una medicion de IAAPS-3 calculada, con su poblacion y su meta."""
    cargar(conexion, CATALOGO)
    con_poblacion(conexion, cesfam, poblacion)
    con_meta(conexion, cesfam, meta)
    fuente = LibroREM(libro_de_prueba(mes))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)
    calcular_mediciones(conexion, carga)
    [fila] = [f for f in consultas.mediciones_vigentes(conexion) if f["codigo"] == "IAAPS-3"]
    return con_su_estado(fila)


# El libro de prueba da un numerador de 485. Con 400 inscritos la tasa es 1,21 y con
# 600 es 0,81: a un lado y al otro de una meta de 1,00.

def test_una_medicion_que_alcanza_la_meta_queda_en_rango(conexion, cesfam, libro_de_prueba):
    medicion = medir(conexion, cesfam, libro_de_prueba, poblacion=400, meta=Decimal("1.00"))

    assert medicion["estado"] == "en_rango"
    assert medicion["meta"]["valor"] == Decimal("1.00")


def test_una_medicion_que_no_alcanza_queda_bajo_lo_esperado(conexion, cesfam, libro_de_prueba):
    medicion = medir(conexion, cesfam, libro_de_prueba, poblacion=600, meta=Decimal("1.00"))

    assert medicion["estado"] == "bajo_lo_esperado"


def test_sin_meta_el_servicio_devuelve_el_numero_sin_veredicto(conexion, cesfam, libro_de_prueba):
    """La medicion se muestra igual; lo que no hay es con que compararla."""
    cargar(conexion, CATALOGO)
    con_poblacion(conexion, cesfam, 400)
    fuente = LibroREM(libro_de_prueba("ABRIL"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)
    calcular_mediciones(conexion, carga)

    [fila] = [f for f in consultas.mediciones_vigentes(conexion) if f["codigo"] == "IAAPS-3"]
    medicion = con_su_estado(fila)

    assert medicion["meta"] is None
    assert medicion["estado"] == "sin_meta"
    assert medicion["valor"] is not None


def test_sin_denominador_no_hay_estado_que_dar(conexion, cesfam, libro_de_prueba):
    cargar(conexion, CATALOGO)
    con_meta(conexion, cesfam, Decimal("1.00"))
    fuente = LibroREM(libro_de_prueba("MAYO"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)
    calcular_mediciones(conexion, carga)

    [fila] = [f for f in consultas.mediciones_vigentes(conexion) if f["codigo"] == "IAAPS-3"]

    assert con_su_estado(fila)["estado"] == "no_calculable"


def test_cargar_el_catalogo_del_proyecto_dos_veces_no_reporta_nada(conexion):
    """Con el catalogo de verdad, no con uno de juguete.

    Esta prueba existe porque ya paso una vez: se agregaron campos al archivo y al
    lector y se olvido guardarlos, asi que el cargador los veia distintos en cada
    corrida y los «corregia» para siempre. Con el catalogo chico de las otras pruebas
    no se notaba, porque ese no los usa.
    """
    conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('117301', 'CESFAM Violeta Parra', 'Servicio de Salud Ñuble')"
    ))
    cargar(conexion, CATALOGO)

    segunda = cargar(conexion, CATALOGO)

    assert segunda.cambios == []


# ---------------------------------------------------------------------------
# La familia entera, no solo lo que se alcanzo a calcular.
# ---------------------------------------------------------------------------

def test_iaaps_12_suma_el_extrasistema_y_divide_por_las_ingresadas(
    conexion, cesfam, libro_de_prueba
):
    """Con todo en 1: once rangos de edad antes de las 14 semanas, mas el extrasistema.

    El total de la fila es una formula y no entra: se suman sus casillas. Por eso el
    denominador es 11 y no 12, y el numerador es 12 y no 11 ni 13.
    """
    cargar(conexion, CATALOGO)
    fuente = LibroREM(libro_de_prueba("MARZO"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)

    resultados = {r["codigo"]: r for r in calcular_mediciones(conexion, carga)}

    assert resultados["IAAPS-12"]["numerador"] == 12
    assert resultados["IAAPS-12"]["denominador"] == 11


def test_sin_extrasistema_el_ingreso_precoz_es_solo_la_fila_de_las_14_semanas(
    conexion, cesfam, libro_de_prueba
):
    cargar(conexion, CATALOGO)
    fuente = LibroREM(libro_de_prueba("MARZO", cambios={"A05!Q13": 0}))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)

    resultados = {r["codigo"]: r for r in calcular_mediciones(conexion, carga)}

    assert resultados["IAAPS-12"]["numerador"] == 11


def test_un_mes_sin_gestantes_ingresadas_no_tumba_el_libro(conexion, cesfam, libro_de_prueba):
    """Con cero ingresadas, IAAPS-12 no tiene valor; los demas indicadores si."""
    sin_ingresos = {
        f"A05!{columna}{fila}": 0 for columna in "DEFGHIJKLMN" for fila in (11, 13)
    }
    sin_ingresos["A05!Q13"] = 0
    cargar(conexion, CATALOGO)
    fuente = LibroREM(libro_de_prueba("MARZO", cambios=sin_ingresos))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)

    resultados = {r["codigo"]: r for r in calcular_mediciones(conexion, carga)}

    guardada = consultas.ficha_de_medicion(conexion, resultados["IAAPS-12"]["medicion"])
    assert guardada["valor"] is None
    assert guardada["causa_no_calculable"].startswith("El denominador es cero")
    assert resultados["IAAPS-4"]["valor"] is not None


def test_iaaps_5_cuenta_las_visitas_de_tres_tablas_y_las_divide_por_las_familias(
    conexion, cesfam, libro_de_prueba
):
    """Con todo en 1 y 3.300 inscritos, que son 1.000 familias.

    A26 A aporta 26 filas por 3 columnas, 78; A26 A.1 tres filas por 4 columnas, 12, y
    no las cinco filas por edad, que son las mismas visitas; A33 B dos filas por 30
    casillas de edad y sexo, 60. En total 150 visitas, que entre 1.000 familias dan 0,15.
    """
    cargar(conexion, CATALOGO)
    con_poblacion(conexion, cesfam, 3300)
    fuente = LibroREM(libro_de_prueba("MARZO"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)

    resultados = {r["codigo"]: r for r in calcular_mediciones(conexion, carga)}

    assert resultados["IAAPS-5"]["numerador"] == 150
    assert resultados["IAAPS-5"]["denominador"] == 3300
    assert resultados["IAAPS-5"]["valor"] == Decimal("0.15")


# ---------------------------------------------------------------------------
# Un denominador que es una parte de la poblacion: los hombres de 20 a 64 años.
# ---------------------------------------------------------------------------

DE_HOMBRES_20_A_64 = {
    "denominador": "Población de hombres de 20 a 64 años inscrita validada",
    "denominador_fuente": "poblacion_por_tramo_anio_anterior",
    "tramo_de_poblacion": {"sexo": "hombres", "desde": 20, "hasta": 64},
}


def con_padron(conexion, cesfam, tramos, fuente="FONASA, corte de prueba", anterior=None):
    return almacen_poblacion.guardar(conexion, cesfam, 2025, tramos, fuente, "pytest", anterior)


def medir_por_tramo(
    conexion, cesfam, escribir, libro_de_prueba, mes="MARZO"  # noqa: F811
):
    cargar(conexion, escribir(indicadores=con_cambios(DE_HOMBRES_20_A_64)))
    fuente = LibroREM(libro_de_prueba(mes))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)
    [resultado] = calcular_mediciones(conexion, carga)
    return consultas.ficha_de_medicion(conexion, resultado["medicion"])


def test_la_receta_divide_por_los_tramos_que_pide(
    conexion, cesfam, escribir, libro_de_prueba  # noqa: F811
):
    con_padron(conexion, cesfam, [
        Tramo("hombres", 0, 19, 900),
        Tramo("hombres", 20, 39, 1000),
        Tramo("hombres", 40, 64, 1500),
        Tramo("hombres", 65, None, 400),
        Tramo("mujeres", 20, 64, 9999),
    ])

    ficha = medir_por_tramo(conexion, cesfam, escribir, libro_de_prueba)

    assert ficha["denominador"] == 2500
    assert ficha["fuente_denominador"] == "FONASA, corte de prueba"
    assert ficha["anio_poblacion"] == 2025


def test_sin_poblacion_por_sexo_y_edad_no_se_calcula_y_dice_por_que(
    conexion, cesfam, escribir, libro_de_prueba  # noqa: F811
):
    ficha = medir_por_tramo(conexion, cesfam, escribir, libro_de_prueba)

    assert ficha["valor"] is None
    assert "No hay población por sexo y edad de 2025." in ficha["causa_no_calculable"]


def test_unos_tramos_que_no_se_pueden_cortar_no_dan_denominador(
    conexion, cesfam, escribir, libro_de_prueba  # noqa: F811
):
    """De 0 a 29 y de 30 a 69: los hombres de 20 a 64 quedan partidos en los dos."""
    con_padron(conexion, cesfam, [Tramo("hombres", 0, 29, 2000), Tramo("hombres", 30, 69, 2000)])

    ficha = medir_por_tramo(conexion, cesfam, escribir, libro_de_prueba)

    assert ficha["valor"] is None
    assert "no permite separar el tramo de hombres de 20 a 64 años" in ficha["causa_no_calculable"]


def test_la_ficha_nombra_la_poblacion_con_que_se_calculo_y_no_la_de_hoy(
    conexion, cesfam, escribir, libro_de_prueba  # noqa: F811
):
    """Si despues llega otro documento, la medicion vieja sigue diciendo de cual salio."""
    primero = con_padron(conexion, cesfam, [Tramo("hombres", 20, 64, 2500)], fuente="corte de junio")
    ficha = medir_por_tramo(conexion, cesfam, escribir, libro_de_prueba)
    segundo = con_padron(conexion, cesfam, [Tramo("hombres", 20, 64, 2600)],
                         fuente="corte de agosto", anterior=primero)
    # Dentro de la transaccion de la prueba now() es el mismo instante para todo; el
    # segundo documento se corre al dia siguiente, que es cuando habria llegado.
    conexion.execute(text(
        "UPDATE nucleo.poblacion_por_tramos SET registrado_en = registrado_en + interval '1 day'"
        " WHERE id = :id"
    ), {"id": segundo})

    despues = consultas.ficha_de_medicion(conexion, ficha["id"])

    assert despues["denominador"] == 2500
    assert despues["fuente_denominador"] == "corte de junio"


def test_iaaps_6_2_cuenta_los_emp_de_65_y_mas_y_divide_por_esa_poblacion(
    conexion, cesfam, libro_de_prueba
):
    """Con todo en 1: cuatro filas de estado nutricional, cuatro tramos de edad, dos sexos.

    Son 32 examenes. La poblacion de 65 y mas es la suma de los tramos abiertos de los
    dos sexos, 800; los de menos edad no entran.
    """
    cargar(conexion, CATALOGO)
    con_padron(conexion, cesfam, [
        Tramo("hombres", 0, 64, 3000), Tramo("hombres", 65, None, 300),
        Tramo("mujeres", 0, 64, 3100), Tramo("mujeres", 65, None, 500),
    ])
    fuente = LibroREM(libro_de_prueba("MARZO"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)

    resultados = {r["codigo"]: r for r in calcular_mediciones(conexion, carga)}

    assert resultados["IAAPS-6.2"]["numerador"] == 32
    assert resultados["IAAPS-6.2"]["denominador"] == 800
    assert resultados["IAAPS-6.2"]["valor"] == Decimal("4")


def test_iaaps_6_1_b_cuenta_solo_a_los_hombres_de_20_a_64(conexion, cesfam, libro_de_prueba):
    """Con todo en 1: cuatro filas por nueve tramos de edad, solo hombres. Son 36."""
    cargar(conexion, CATALOGO)
    con_padron(conexion, cesfam, [
        Tramo("hombres", 0, 19, 1000), Tramo("hombres", 20, 64, 2400),
        Tramo("hombres", 65, None, 300), Tramo("mujeres", 20, 64, 9999),
    ])
    fuente = LibroREM(libro_de_prueba("MARZO"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)

    resultados = {r["codigo"]: r for r in calcular_mediciones(conexion, carga)}

    assert resultados["IAAPS-6.1.B"]["numerador"] == 36
    assert resultados["IAAPS-6.1.B"]["denominador"] == 2400
    assert resultados["IAAPS-6.1.B"]["valor"] == Decimal("1.5")


def test_iaaps_8_cuenta_los_controles_de_adolescentes_de_los_dos_sexos(
    conexion, cesfam, libro_de_prueba
):
    """Con todo en 1: cuatro filas de lugar por dos tramos y dos sexos. Son 16.

    Los adolescentes de 10 a 19 caben en dos tramos de cada sexo, que suman 1.600.
    """
    cargar(conexion, CATALOGO)
    con_padron(conexion, cesfam, [
        Tramo("hombres", 10, 14, 400), Tramo("hombres", 15, 19, 380),
        Tramo("mujeres", 10, 14, 420), Tramo("mujeres", 15, 19, 400),
    ])
    fuente = LibroREM(libro_de_prueba("MARZO"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)

    resultados = {r["codigo"]: r for r in calcular_mediciones(conexion, carga)}

    assert resultados["IAAPS-8"]["numerador"] == 16
    assert resultados["IAAPS-8"]["denominador"] == 1600
    assert resultados["IAAPS-8"]["valor"] == Decimal("1")


def test_iaaps_17_cuenta_solo_la_fila_del_ceod_cero_de_los_menores_de_3(
    conexion, cesfam, libro_de_prueba
):
    """Con todo en 1: una sola fila, tres tramos de edad y dos sexos. Son 6.

    La tabla tiene otra fila cuyo valor tambien es «0», la del numero de dientes; si la
    receta nombrara solo el valor, contaria las dos y daria 12.
    """
    cargar(conexion, CATALOGO)
    con_padron(conexion, cesfam, [
        Tramo(sexo, edad, edad, 100) for sexo in ("hombres", "mujeres") for edad in (0, 1, 2)
    ])
    fuente = LibroREM(libro_de_prueba("MARZO"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)

    resultados = {r["codigo"]: r for r in calcular_mediciones(conexion, carga)}

    assert resultados["IAAPS-17"]["numerador"] == 6
    assert resultados["IAAPS-17"]["denominador"] == 600
    assert resultados["IAAPS-17"]["valor"] == Decimal("1")


def test_el_catalogo_se_lista_completo_aunque_no_haya_mediciones(conexion):
    """Un cuadro que muestra uno de catorce deja creyendo que la familia tiene uno."""
    _, todos, _ = leer_catalogo(CATALOGO)
    declarados = [i for i in todos if i.anio_normativo == 2026]
    cargar(conexion, CATALOGO)

    # Sin año, el mas nuevo del catalogo; y un año a la vez, sin codigos repetidos.
    filas = catalogo_de_hoy(conexion)

    assert sorted(f["codigo"] for f in filas) == sorted(i.codigo for i in declarados)
    assert all(f["medicion"] is None for f in filas)
    assert {f["codigo"] for f in filas if f["no_calculable_porque"]} == {
        i.codigo for i in declarados if not i.partes_del_numerador and i.plantilla is None
    }


def medir_a_mano(conexion, cesfam, codigo, anio, mes, valor):
    """Una medicion como la dejaria un libro, sin pasar por el libro."""
    definicion_id = conexion.execute(text(
        "SELECT id FROM indicadores.definicion_indicador"
        " WHERE codigo = :codigo AND anio_normativo = :anio ORDER BY version DESC LIMIT 1"
    ), {"codigo": codigo, "anio": anio}).scalar()
    return repositorios.anotar_medicion(conexion, {
        "definicion": definicion_id, "version": 1, "establecimiento": cesfam,
        "periodo": repositorios.periodo(conexion, anio, mes), "corte": 1,
        "numerador": Decimal(valor), "denominador": Decimal(100), "valor": Decimal(valor),
        "no_calculable": False, "causa": None, "reemplaza_a": None, "motivo_reemplazo": None,
    })


def test_la_caries_de_2025_es_parte_de_la_historia_de_la_de_2026(conexion, cesfam):
    """En 2025 la caries es IAAPS-16; en 2026 es IAAPS-17, e IAAPS-16 es otra cosa."""
    cargar(conexion, CATALOGO)
    de_2025 = medir_a_mano(conexion, cesfam, "IAAPS-16", 2025, 12, 55)
    de_2026 = medir_a_mano(conexion, cesfam, "IAAPS-17", 2026, 3, 61)

    caries = historia(conexion, "IAAPS-17")

    assert [(m["id"], m["codigo"], m["anio_normativo"]) for m in caries] == [
        (de_2026, "IAAPS-17", 2026), (de_2025, "IAAPS-16", 2025),
    ]
    # La IAAPS-16 de hoy, la utilizacion de servicios, no hereda la caries de 2025.
    assert historia(conexion, "IAAPS-16") == []
    assert codigo_de_hoy(conexion, 2025, "IAAPS-16") == "IAAPS-17"
    assert codigo_de_hoy(conexion, 2025, "IAAPS-3") == "IAAPS-3"


def test_el_catalogo_de_hoy_trae_la_ultima_medicion_de_cualquier_año(conexion, cesfam):
    """Antes de cargar el primer libro del año, el indicador igual muestra el anterior."""
    cargar(conexion, CATALOGO)
    medir_a_mano(conexion, cesfam, "IAAPS-16", 2025, 12, 55)

    filas = {f["codigo"]: f for f in catalogo_de_hoy(conexion)}

    assert "caries" in filas["IAAPS-17"]["enunciado"]
    assert (filas["IAAPS-17"]["anio"], filas["IAAPS-17"]["mes"], filas["IAAPS-17"]["meses"]) == (2025, 12, 1)
    assert filas["IAAPS-16"]["medicion"] is None


def test_cada_indicador_trae_su_ultima_medicion_y_cuantas_tiene(
    conexion, cesfam, libro_de_prueba
):
    cargar(conexion, CATALOGO)
    con_poblacion(conexion, cesfam, 7200)
    for mes in ("MARZO", "ABRIL"):
        fuente = LibroREM(libro_de_prueba(mes))
        carga = registrar_carga(conexion, fuente, "pytest")
        guardar_casillas(conexion, fuente, carga)
        calcular_mediciones(conexion, carga)

    filas = {f["codigo"]: f for f in catalogo_de_hoy(conexion)}

    assert filas["IAAPS-3"]["mes"] == 4          # la mas reciente de las dos
    assert filas["IAAPS-3"]["meses"] == 2
    assert filas["IAAPS-7"]["medicion"] is None  # declarado, sin receta


def test_un_indicador_sin_medicion_se_lista_como_no_calculable(conexion):
    cargar(conexion, CATALOGO)

    filas = {f["codigo"]: f for f in catalogo_de_hoy(conexion)}
    once = con_su_estado(filas["IAAPS-11"])

    assert once["estado"] == "no_calculable"
    assert "Registro Nacional de Inmunizaciones" in once["no_calculable_porque"]


# ---------------------------------------------------------------------------
# La cifra del corte, que es la que se informa al Servicio de Salud.
# ---------------------------------------------------------------------------

def test_el_corte_suma_los_meses_y_no_repite_la_poblacion(conexion, cesfam, libro_de_prueba):
    """Dos meses de 485 suman 970; la poblacion es la misma y no se duplica."""
    cargar(conexion, CATALOGO)
    con_poblacion(conexion, cesfam, 7200)
    for mes in ("MARZO", "ABRIL"):
        fuente = LibroREM(libro_de_prueba(mes))
        carga = registrar_carga(conexion, fuente, "pytest")
        guardar_casillas(conexion, fuente, carga)
        calcular_mediciones(conexion, carga)

    # La lista viene de la mas nueva a la mas antigua: la primera es abril.
    fila = next(f for f in consultas.mediciones_vigentes(conexion) if f["codigo"] == "IAAPS-3")
    ficha = consultas.ficha_de_medicion(conexion, fila["id"])
    acumulado = acumulado_del_corte(conexion, ficha)

    assert acumulado.corte == 1
    assert acumulado.meses == 2
    assert acumulado.meses_del_corte == 5
    assert not acumulado.completo
    assert acumulado.numerador == 970
    assert acumulado.denominador == 7200


def test_un_mes_sin_denominador_igual_aporta_lo_que_se_hizo(conexion, cesfam, libro_de_prueba):
    """Marzo se calculo sin poblacion, pero sus consultas ocurrieron: son parte del corte.

    Dejarlo fuera haria parecer que en marzo no hubo actividad. El corte se divide por la
    poblacion del mes mas reciente, que abril ya tiene.
    """
    cargar(conexion, CATALOGO)
    fuente = LibroREM(libro_de_prueba("MARZO"))
    sin_poblacion = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, sin_poblacion)
    calcular_mediciones(conexion, sin_poblacion)

    con_poblacion(conexion, cesfam, 7200)
    fuente = LibroREM(libro_de_prueba("ABRIL"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)
    calcular_mediciones(conexion, carga)

    [fila] = [
        f for f in consultas.mediciones_vigentes(conexion)
        if f["codigo"] == "IAAPS-3" and f["mes"] == 4
    ]
    acumulado = acumulado_del_corte(conexion, consultas.ficha_de_medicion(conexion, fila["id"]))

    assert acumulado.meses == 2
    assert (acumulado.numerador, acumulado.denominador) == (970, 7200)


# ---------------------------------------------------------------------------
# De donde dice la ficha que salio el denominador.
# ---------------------------------------------------------------------------

def test_la_ficha_dice_de_donde_salio_cada_denominador(conexion, cesfam, libro_de_prueba):
    """La poblacion se pega solo al indicador que divide por ella.

    IAAPS-4 divide por consultas del mismo libro. Antes la ficha le pegaba la poblacion
    inscrita igual, y la pantalla decia que su denominador era la poblacion de FONASA.
    """
    cargar(conexion, CATALOGO)
    con_poblacion(conexion, cesfam, 7200)
    fuente = LibroREM(libro_de_prueba("MARZO"))
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)
    calculadas = {r["codigo"]: r["medicion"] for r in calcular_mediciones(conexion, carga)}

    tres = consultas.ficha_de_medicion(conexion, calculadas["IAAPS-3"])
    cuatro = consultas.ficha_de_medicion(conexion, calculadas["IAAPS-4"])

    assert tres["denominador_fuente"] == "poblacion_inscrita_validada_anio_anterior"
    assert tres["anio_poblacion"] == 2025
    assert tres["fuente_denominador"] == "una prueba"

    assert cuatro["denominador_fuente"] == "rem"
    assert cuatro["denominador"] is not None
    assert cuatro["anio_poblacion"] is None
    assert cuatro["fuente_denominador"] is None


# ---------------------------------------------------------------------------
# Los meses de un indicador, pedidos solos.
# ---------------------------------------------------------------------------

def test_las_mediciones_se_pueden_pedir_de_un_solo_indicador(conexion, cesfam, libro_de_prueba):
    """La pantalla pide los meses de un indicador cuando se abre, no todos al empezar."""
    cargar(conexion, CATALOGO)
    con_poblacion(conexion, cesfam, 7200)
    for mes in ("MARZO", "ABRIL"):
        fuente = LibroREM(libro_de_prueba(mes))
        carga = registrar_carga(conexion, fuente, "pytest")
        guardar_casillas(conexion, fuente, carga)
        calcular_mediciones(conexion, carga)

    todas = consultas.mediciones_vigentes(conexion)
    del_tres = consultas.mediciones_vigentes(conexion, codigo="IAAPS-3")

    assert {m["codigo"] for m in todas} == {"IAAPS-3", "IAAPS-4", "IAAPS-5", "IAAPS-6.1.B", "IAAPS-6.2", "IAAPS-8", "IAAPS-12", "IAAPS-17"}
    assert {m["codigo"] for m in del_tres} == {"IAAPS-3"}
    assert [m["mes"] for m in del_tres] == [4, 3]   # la mas reciente primero, como siempre
    assert consultas.mediciones_vigentes(conexion, codigo="IAAPS-99") == []
    # Y por año y codigo: los libros de prueba son de 2026, asi que en 2025 no hay nada.
    assert len(consultas.mediciones_vigentes(conexion, pares=[(2026, "IAAPS-3")])) == 2
    assert consultas.mediciones_vigentes(conexion, pares=[(2025, "IAAPS-3")]) == []



def test_el_corte_divide_por_la_poblacion_del_ultimo_mes(conexion, cesfam):
    """Si la poblacion se corrigio a la baja en marzo, el corte no sigue con la vieja."""
    cargar(conexion, CATALOGO)
    definicion = conexion.execute(text(
        "SELECT id FROM indicadores.definicion_indicador"
        " WHERE codigo = 'IAAPS-3' AND anio_normativo = 2026 ORDER BY version DESC LIMIT 1"
    )).scalar()
    for mes, poblacion in ((1, 7200), (2, 7200), (3, 7000)):
        repositorios.anotar_medicion(conexion, {
            "definicion": definicion, "version": 1, "establecimiento": cesfam,
            "periodo": repositorios.periodo(conexion, 2026, mes), "corte": 1,
            "numerador": Decimal(700), "denominador": Decimal(poblacion),
            "valor": Decimal(700) / poblacion, "no_calculable": False, "causa": None,
            "reemplaza_a": None, "motivo_reemplazo": None,
        })

    [sumado] = consultas.acumulado_del_corte(conexion, 2026, cesfam, 2026, 5, codigo="IAAPS-3")

    assert sumado["denominador_del_ultimo_mes"] == 7000
    assert sumado["numerador"] == 2100
