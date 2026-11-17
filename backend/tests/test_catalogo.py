# El catalogo se declara en archivos. Lo que se prueba aqui es que lo escrito se lea
# tal cual, que lo mal escrito no pase, y que la regla de cuando una receta es una
# receta nueva diga lo que tiene que decir.
#
# Nada de esto necesita base de datos: revisar un catalogo es lo que se corre mientras
# se escribe una receta, y conviene que sea barato.

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

from krishna.dominio.catalogo import (
    BAJO_LO_ESPERADO,
    EN_RANGO,
    HACIA_ABAJO,
    HACIA_ARRIBA,
    NO_CALCULABLE,
    SIN_META,
    IndicadorDeclarado,
    MetaDeclarada,
    ParteDeclarada,
    cambio_de_receta,
    cambio_de_texto,
    estado,
    mismo_indicador,
    problema_de_la_meta,
)
from krishna.dominio.poblacion import TramoPedido
from krishna.ingesta.catalogo_yaml import CatalogoInvalido, leer_catalogo

CATALOGO = Path(__file__).parents[2] / "catalogo"


def recetas_del(anio):
    """Las recetas del catalogo del proyecto de un año. Un codigo no basta para buscar
    una: IAAPS-3 esta en 2025 y en 2026, y IAAPS-16 es otro indicador en cada año."""
    _, indicadores, _ = leer_catalogo(CATALOGO)
    return [i for i in indicadores if i.anio_normativo == anio]

SERIE = {
    "serie": {"codigo": "A", "nombre": "Serie A", "anio_normativo": 2026},
    "secciones": [
        {
            "hoja": "A04",
            "codigo": "A",
            "nombre": "CONSULTAS MÉDICAS",
            "fila_marcador": 8,
            "filas_encabezado": [9, 10, 11],
            "niveles_encabezado": ["grupo", "rango_etario", "sexo"],
            "columna_etiquetas": 1,
            "primera_fila_dato": 12,
        }
    ],
}

# La fecha va escrita como texto a proposito: el catalogo del proyecto la escribe sin
# comillas y el YAML la convierte en fecha, pero entre comillas llega como texto. Las
# dos formas tienen que terminar en la misma fecha, o el cargador veria un cambio en
# cada corrida y corregiria el mismo texto para siempre.
INDICADORES = {
    "familia": "IAAPS",
    "anio_normativo": 2026,
    "vigente_desde": "2026-01-01",
    "indicadores": [
        {
            "codigo": "IAAPS-X",
            "enunciado": "Indicador de prueba",
            "factor": 100,
            "numerador": "N° de cosas contadas",
            "denominador": "Población inscrita validada FONASA",
            "denominador_fuente": "poblacion_inscrita_validada_anio_anterior",
            "partes_del_numerador": [
                {"hoja": "A04", "seccion": "A", "columnas": {"grupo": "RANGO ETARIO Y SEXO"}}
            ],
        }
    ],
}


@pytest.fixture
def escribir(tmp_path):
    """Escribe un catalogo en una carpeta temporal y devuelve donde quedo.

    Recibe las dos piezas ya armadas, para que cada prueba rompa solo la que le
    interesa y el resto quede valido.
    """

    def armar(serie=None, indicadores=None):
        (tmp_path / "series").mkdir(exist_ok=True)
        (tmp_path / "indicadores").mkdir(exist_ok=True)
        (tmp_path / "series" / "a-2026.yaml").write_text(
            yaml.safe_dump(serie if serie is not None else SERIE, allow_unicode=True),
            encoding="utf-8",
        )
        (tmp_path / "indicadores" / "iaaps-2026.yaml").write_text(
            yaml.safe_dump(
                indicadores if indicadores is not None else INDICADORES, allow_unicode=True
            ),
            encoding="utf-8",
        )
        return tmp_path

    return armar


def con_cambios(cambios):
    """Una copia de los indicadores de prueba con algo distinto."""
    copia = yaml.safe_load(yaml.safe_dump(INDICADORES))
    copia["indicadores"][0].update(cambios)
    return copia


# El catalogo del proyecto, el que se va a cargar en parra, tiene que poder leerse
# siempre. Esta es la prueba que avisa si una receta nueva quedo mal escrita.

def test_el_catalogo_del_proyecto_se_lee():
    series, _, _ = leer_catalogo(CATALOGO)
    [serie_a] = [s for s in series if s.codigo == "A" and s.anio_normativo == 2026]
    [iaaps_3] = [i for i in recetas_del(2026) if i.codigo == "IAAPS-3"]

    # Las cinco de IAAPS-3 tienen que estar; el formato crece con cada indicador nuevo,
    # asi que se pide que esten y no que sean las unicas.
    assert {("A04", "A"), ("A07", "A.1"), ("A08", "A.4"), ("A23", "D"), ("A32", "C")} <= {
        (s.hoja, s.codigo) for s in serie_a.secciones
    }
    assert iaaps_3.factor == Decimal(1)
    assert iaaps_3.vigente_desde == date(2026, 1, 1)
    assert iaaps_3.denominador_fuente == "poblacion_inscrita_validada_anio_anterior"
    assert len(iaaps_3.partes_del_numerador) == 5


def test_el_catalogo_del_proyecto_dice_las_cinco_partes_de_la_meta_3():
    """Las cinco hojas de la orientacion tecnica, con las filas que nombra cada una."""
    indicadores = recetas_del(2026)
    [iaaps_3] = [i for i in indicadores if i.codigo == "IAAPS-3"]

    partes = {(p.hoja, p.seccion): p for p in iaaps_3.partes_del_numerador}

    assert set(partes) == {("A04", "A"), ("A07", "A.1"), ("A08", "A.4"), ("A23", "D"), ("A32", "C")}
    assert partes[("A04", "A")].filas is None
    assert partes[("A08", "A.4")].filas == ("Médico",)
    assert partes[("A23", "D")].filas == ("Médico/a",)
    assert partes[("A32", "C")].columnas == {"grupo": "RANGO ETARIO"}


def test_sobra_un_piso_de_encabezado_sin_nombre(escribir):
    serie = yaml.safe_load(yaml.safe_dump(SERIE))
    serie["secciones"][0]["niveles_encabezado"] = ["grupo", "rango_etario"]

    with pytest.raises(CatalogoInvalido, match="un nombre por fila de encabezado"):
        leer_catalogo(escribir(serie=serie))


def test_los_datos_no_pueden_empezar_antes_del_encabezado(escribir):
    serie = yaml.safe_load(yaml.safe_dump(SERIE))
    serie["secciones"][0]["primera_fila_dato"] = 10

    with pytest.raises(CatalogoInvalido, match="el marcador va antes del encabezado"):
        leer_catalogo(escribir(serie=serie))


def test_una_receta_no_puede_pedir_un_nivel_que_la_seccion_no_declara(escribir):
    indicadores = con_cambios({
        "partes_del_numerador": [{"hoja": "A04", "seccion": "A", "columnas": {"edad": "RANGO ETARIO Y SEXO"}}]
    })

    with pytest.raises(CatalogoInvalido, match="pide las columnas de A04 seccion A por edad"):
        leer_catalogo(escribir(indicadores=indicadores))


def test_una_receta_no_puede_apuntar_a_una_seccion_que_no_existe(escribir):
    indicadores = con_cambios({
        "partes_del_numerador": [{"hoja": "A99", "seccion": "Z", "columnas": {"grupo": "RANGO ETARIO Y SEXO"}}]
    })

    with pytest.raises(CatalogoInvalido, match="que no esta declarada para 2026"):
        leer_catalogo(escribir(indicadores=indicadores))


def test_un_denominador_que_el_sistema_no_sabe_pedir_se_rechaza(escribir):
    with pytest.raises(CatalogoInvalido, match="una fuente que el sistema no conoce"):
        leer_catalogo(escribir(indicadores=con_cambios({"denominador_fuente": "poblacion_del_censo"})))


# Un indicador o dice de donde sale su numerador, o dice por que todavia no se puede
# calcular. Las dos cosas se contradicen; ninguna de las dos no dice nada.

def test_un_indicador_sin_receta_y_sin_razon_se_rechaza(escribir):
    with pytest.raises(CatalogoInvalido, match="nunca las dos cosas y nunca ninguna"):
        leer_catalogo(escribir(indicadores=con_cambios({"partes_del_numerador": []})))


def test_un_indicador_con_receta_y_con_razon_se_rechaza(escribir):
    """Calcular algo que el propio catalogo da por imposible no tiene sentido."""
    contradictorio = con_cambios({"no_calculable_porque": "falta la serie P"})

    with pytest.raises(CatalogoInvalido, match="nunca las dos cosas y nunca ninguna"):
        leer_catalogo(escribir(indicadores=contradictorio))


def test_un_indicador_sin_receta_pero_con_razon_se_acepta(escribir):
    sin_receta = con_cambios({"partes_del_numerador": [], "no_calculable_porque": "falta la serie P"})

    _, indicadores, _ = leer_catalogo(escribir(indicadores=sin_receta))

    [uno] = indicadores
    assert uno.partes_del_numerador == ()
    assert uno.no_calculable_porque == "falta la serie P"


# Los indicadores que no se pueden calcular estan declarados a proposito: un cuadro con
# once de veinticuatro deja creyendo que la familia es mas chica de lo que es.

def test_el_catalogo_declara_los_indicadores_que_todavia_no_se_pueden_calcular():
    indicadores = recetas_del(2026)
    sin_receta = [i for i in indicadores if not i.partes_del_numerador and i.plantilla is None]

    # Eran 13. IAAPS-18 tiene receta desde que se lee la serie P, y otros ocho desde que
    # un indicador puede juntar la serie A con la P. Quedan los que salen de registros
    # que no son el REM.
    assert {i.codigo for i in sin_receta} == {"IAAPS-10", "IAAPS-11", "IAAPS-16", "IAAPS-19"}
    assert all(i.no_calculable_porque for i in sin_receta)

    porque = {i.codigo: i.no_calculable_porque for i in sin_receta}
    assert "Registro Nacional de Inmunizaciones" in porque["IAAPS-11"]
    assert "egresos hospitalarios del DEIS" in porque["IAAPS-19"]


def test_los_indicadores_sin_receta_igual_dicen_que_miden():
    """Sin numerador ni denominador escritos, la pantalla no podria explicar que falta."""
    indicadores = recetas_del(2026)

    for indicador in (i for i in indicadores if not i.partes_del_numerador):
        assert indicador.enunciado
        assert indicador.numerador_dicho
        assert indicador.denominador_dicho
        assert indicador.medio_de_verificacion


def test_un_factor_que_no_es_numero_se_rechaza(escribir):
    with pytest.raises(CatalogoInvalido, match="mayor que cero"):
        leer_catalogo(escribir(indicadores=con_cambios({"factor": "cien"})))


def test_una_vigencia_que_no_es_fecha_se_rechaza(escribir):
    with pytest.raises(CatalogoInvalido, match="no es una fecha"):
        leer_catalogo(escribir(indicadores=con_cambios({"vigente_desde": "enero de 2026"})))


def test_una_vigencia_que_termina_antes_de_empezar_se_rechaza(escribir):
    indicadores = con_cambios({"vigente_desde": "2026-06-01", "vigente_hasta": "2026-01-31"})

    with pytest.raises(CatalogoInvalido, match="termina antes de empezar"):
        leer_catalogo(escribir(indicadores=indicadores))


def test_una_carpeta_que_no_existe_se_dice_con_esas_palabras():
    with pytest.raises(CatalogoInvalido, match="no existe esa carpeta"):
        leer_catalogo(Path("/no/existe/ningun/catalogo"))


# La regla de RN2: lo que cambia el numero pide una version nueva, lo que cambia como
# se lee se corrige donde esta.

def receta(**cambios):
    base = {
        "codigo": "IAAPS-X",
        "familia": "IAAPS",
        "anio_normativo": 2026,
        "enunciado": "Indicador de prueba",
        "factor": Decimal(100),
        "denominador_fuente": "poblacion_inscrita_validada_anio_anterior",
        "partes_del_numerador": (
            ParteDeclarada("A04", "A", {"grupo": "RANGO ETARIO Y SEXO"}),
            ParteDeclarada("A08", "A.4", {"grupo": "RANGO ETARIO Y SEXO"}, ("Médico",)),
        ),
    }
    return IndicadorDeclarado(**(base | cambios))


def test_la_misma_receta_escrita_igual_no_cambio_nada():
    assert cambio_de_receta(receta(), receta()) == {}
    assert cambio_de_texto(receta(), receta()) == {}


def test_cambiar_el_factor_cambia_la_receta():
    cambiado = cambio_de_receta(receta(factor=Decimal(1)), receta())

    assert set(cambiado) == {"factor"}
    assert cambiado["factor"] == (Decimal(100), Decimal(1))


def test_quitarle_una_parte_al_numerador_cambia_la_receta():
    sin_urgencia = receta(partes_del_numerador=(ParteDeclarada("A04", "A", {"grupo": "RANGO ETARIO Y SEXO"}),))

    assert set(cambio_de_receta(sin_urgencia, receta())) == {"partes_del_numerador"}


def test_pedir_otras_filas_cambia_la_receta():
    otra_fila = receta(partes_del_numerador=(
        ParteDeclarada("A04", "A", {"grupo": "RANGO ETARIO Y SEXO"}),
        ParteDeclarada("A08", "A.4", {"grupo": "RANGO ETARIO Y SEXO"}, ("Médico/a",)),
    ))

    assert set(cambio_de_receta(otra_fila, receta())) == {"partes_del_numerador"}


def test_el_orden_en_que_se_escriben_las_partes_no_es_parte_de_la_receta():
    """Sumar A04 y despues A08 da el mismo numero que al reves."""
    al_reves = receta(partes_del_numerador=tuple(reversed(receta().partes_del_numerador)))

    assert cambio_de_receta(al_reves, receta()) == {}


def test_arreglar_el_enunciado_no_cambia_la_receta():
    """El caso de la migracion c4b8e2d1a930: «ano» pasa a «año» y el numero es el mismo."""
    corregido = receta(enunciado="Indicador de prueba, bien escrito")

    assert cambio_de_receta(corregido, receta()) == {}
    assert set(cambio_de_texto(corregido, receta())) == {"enunciado"}


def test_el_medio_de_verificacion_es_texto_y_no_receta():
    citado = receta(medio_de_verificacion="REM A04 sección A")

    assert cambio_de_receta(citado, receta()) == {}
    assert set(cambio_de_texto(citado, receta())) == {"medio_de_verificacion"}


# ---------------------------------------------------------------------------
# Las metas y la regla de cumplimiento.
# ---------------------------------------------------------------------------

def test_el_oficio_del_cesfam_se_lee_entero():
    """Las veinticuatro filas del Ord. N°255, aunque el sistema calcule menos."""
    _, _, metas = leer_catalogo(CATALOGO)

    assert len(metas) == 24
    assert {m.deis for m in metas} == {"117301"}
    assert all("255" in m.fuente for m in metas)

    por_codigo = {m.codigo: m for m in metas}
    assert por_codigo["IAAPS-3"].valor == Decimal("1.00")
    assert por_codigo["IAAPS-4"].valor == Decimal("11.2")


def test_las_metas_sin_numero_se_guardan_como_lo_que_dicen():
    """«No aplica» y «linea base» son pronunciamientos del documento, no vacios."""
    _, _, metas = leer_catalogo(CATALOGO)
    sin_numero = {m.codigo: m.clase for m in metas if not m.exige_un_numero}

    assert sin_numero == {
        "IAAPS-11": "no_aplica",
        "IAAPS-16": "linea_base",
        "IAAPS-19": "linea_base",
    }


def test_la_meta_4_se_cumple_hacia_abajo():
    """Derivar menos al nivel secundario es cumplir; suponer lo contrario la daria
    por cumplida justo cuando esta peor."""
    indicadores = recetas_del(2026)
    sentido = {i.codigo: i.sentido for i in indicadores}

    assert sentido["IAAPS-3"] == "hacia_arriba"
    assert all(s in (None, "hacia_arriba", "hacia_abajo") for s in sentido.values())


def test_no_todos_los_indicadores_se_evaluan_en_los_cuatro_cortes():
    indicadores = recetas_del(2026)
    cortes = {i.codigo: i.cortes for i in indicadores}

    assert cortes["IAAPS-3"] == (1, 2, 3, 4)
    assert cortes["IAAPS-11"] == (2, 3)
    assert cortes["IAAPS-13"] == (2, 4)
    assert cortes["IAAPS-16"] == (3, 4)


def meta(valor=None, clase="numero"):
    return MetaDeclarada("IAAPS-X", 2026, "117301", clase, valor, "una prueba")


def test_hacia_arriba_cumple_el_que_llega_o_se_pasa():
    assert estado(Decimal("1.2"), meta(Decimal("1.0")), HACIA_ARRIBA) == EN_RANGO
    assert estado(Decimal("1.0"), meta(Decimal("1.0")), HACIA_ARRIBA) == EN_RANGO
    assert estado(Decimal("0.9"), meta(Decimal("1.0")), HACIA_ARRIBA) == BAJO_LO_ESPERADO


def test_hacia_abajo_cumple_el_que_se_queda_debajo():
    assert estado(Decimal("8.0"), meta(Decimal("11.2")), HACIA_ABAJO) == EN_RANGO
    assert estado(Decimal("11.2"), meta(Decimal("11.2")), HACIA_ABAJO) == EN_RANGO
    assert estado(Decimal("14.0"), meta(Decimal("11.2")), HACIA_ABAJO) == BAJO_LO_ESPERADO


def test_sin_meta_que_exija_un_numero_no_se_juzga():
    """Lo mismo que RN5, llevado al cumplimiento: lo que no se sabe se declara."""
    assert estado(Decimal("50"), meta(clase="no_aplica"), HACIA_ARRIBA) == SIN_META
    assert estado(Decimal("50"), meta(clase="linea_base"), HACIA_ARRIBA) == SIN_META
    assert estado(Decimal("50"), None, HACIA_ARRIBA) == SIN_META


def test_sin_sentido_escrito_tampoco_se_juzga():
    """Sin saber hacia donde se cumple, cualquier veredicto seria una moneda al aire."""
    assert estado(Decimal("50"), meta(Decimal("40")), None) == SIN_META


def test_una_medicion_no_calculable_no_tiene_estado():
    assert estado(None, meta(Decimal("1.0")), HACIA_ARRIBA) == NO_CALCULABLE


def test_una_meta_bien_puesta_se_puede_guardar():
    assert problema_de_la_meta(meta(Decimal("11.2")), HACIA_ABAJO) is None
    assert problema_de_la_meta(meta(clase="linea_base"), None) is None


@pytest.mark.parametrize("puesta, sentido, se_reclama", [
    (meta(), HACIA_ARRIBA, "Falta el número"),
    (meta(Decimal("5"), clase="no_aplica"), HACIA_ARRIBA, "no lleva número"),
    (meta(Decimal("-1")), HACIA_ARRIBA, "mayor que cero"),
    (meta(Decimal("NaN")), HACIA_ARRIBA, "mayor que cero"),
    (meta(Decimal("1"), clase="casi"), HACIA_ARRIBA, "«no aplica»"),
    (MetaDeclarada("IAAPS-X", 2026, "", "numero", Decimal("1"), "  "), HACIA_ARRIBA, "documento"),
    (meta(Decimal("1")), None, "sentido"),
])
def test_una_meta_mal_puesta_dice_por_que(puesta, sentido, se_reclama):
    assert se_reclama in problema_de_la_meta(puesta, sentido)


def test_un_porcentaje_no_pasa_de_cien_y_una_tasa_no_es_absurda():
    """Un 1e30 escrito por error dejaria el indicador «bajo lo esperado» para siempre."""
    assert "no puede pasar de 100" in problema_de_la_meta(meta(Decimal("101")), HACIA_ARRIBA, Decimal(100))
    assert problema_de_la_meta(meta(Decimal("100")), HACIA_ARRIBA, Decimal(100)) is None
    # Una tasa por habitante puede pasar de 100; 1e30, no.
    assert problema_de_la_meta(meta(Decimal("150")), HACIA_ARRIBA, Decimal(1)) is None
    assert "más grande" in problema_de_la_meta(meta(Decimal("1e30")), HACIA_ARRIBA, Decimal(1))


def test_una_meta_con_clase_inventada_se_rechaza(escribir, tmp_path):
    (tmp_path / "metas").mkdir(exist_ok=True)
    (tmp_path / "metas" / "x.yaml").write_text(yaml.safe_dump({
        "establecimiento": {"deis": "117301"},
        "anio_normativo": 2026,
        "fuente": "una prueba",
        "metas": [{"codigo": "IAAPS-X", "clase": "ojala"}],
    }, allow_unicode=True), encoding="utf-8")

    with pytest.raises(CatalogoInvalido, match="no_aplica o linea_base"):
        leer_catalogo(escribir())


def test_una_meta_con_numero_sobre_un_indicador_sin_sentido_se_rechaza(escribir, tmp_path):
    (tmp_path / "metas").mkdir(exist_ok=True)
    (tmp_path / "metas" / "x.yaml").write_text(yaml.safe_dump({
        "establecimiento": {"deis": "117301"},
        "anio_normativo": 2026,
        "fuente": "una prueba",
        "metas": [{"codigo": "IAAPS-X", "valor": 40}],
    }, allow_unicode=True), encoding="utf-8")

    with pytest.raises(CatalogoInvalido, match="no dice hacia donde se cumple"):
        leer_catalogo(escribir())


def test_una_seccion_cuyas_filas_tienen_varias_dimensiones_las_declara():
    """En A01 una fila no es «Preconcepcional» ni «Médico/a», es las dos juntas."""
    series, _, _ = leer_catalogo(CATALOGO)
    [serie_a] = [s for s in series if s.codigo == "A" and s.anio_normativo == 2026]
    secciones = {(s.hoja, s.codigo): s for s in serie_a.secciones}

    assert secciones[("A01", "A")].dimensiones_de_fila == {"tipo_control": 1, "profesional": 2}
    assert secciones[("A04", "A")].dimensiones_de_fila is None


def test_un_denominador_que_sale_del_rem_declara_sus_partes():
    indicadores = recetas_del(2026)
    [cuatro] = [i for i in indicadores if i.codigo == "IAAPS-4"]

    assert cuatro.denominador_fuente == "rem"
    assert len(cuatro.partes_del_numerador) == 1
    assert len(cuatro.partes_del_denominador) == 27
    assert cuatro.sentido == "hacia_abajo"


def test_declarar_la_fuente_rem_sin_partes_del_denominador_se_rechaza(escribir):
    sin_partes = con_cambios({"denominador_fuente": "rem"})

    with pytest.raises(CatalogoInvalido, match="de que partes se suma"):
        leer_catalogo(escribir(indicadores=sin_partes))


POR_TRAMO = "poblacion_por_tramo_anio_anterior"


def test_un_denominador_por_tramo_se_lee_con_su_tramo(escribir):
    hombres = con_cambios({
        "denominador_fuente": POR_TRAMO,
        "tramo_de_poblacion": {"sexo": "hombres", "desde": 20, "hasta": 64},
    })
    mayores = con_cambios({
        "denominador_fuente": POR_TRAMO,
        "tramo_de_poblacion": {"sexo": "ambos", "desde": 65},
    })

    [de_hombres] = leer_catalogo(escribir(indicadores=hombres))[1]
    [de_mayores] = leer_catalogo(escribir(indicadores=mayores))[1]

    assert de_hombres.tramo_de_poblacion == TramoPedido("hombres", 20, 64)
    assert de_mayores.tramo_de_poblacion == TramoPedido("ambos", 65, None)


@pytest.mark.parametrize("cambios", [
    {"denominador_fuente": POR_TRAMO},
    {"tramo_de_poblacion": {"sexo": "hombres", "desde": 20, "hasta": 64}},
    {"denominador_fuente": POR_TRAMO, "tramo_de_poblacion": {"sexo": "todos", "desde": 20}},
    {"denominador_fuente": POR_TRAMO, "tramo_de_poblacion": {"sexo": "hombres", "desde": 64, "hasta": 20}},
    {"denominador_fuente": POR_TRAMO, "tramo_de_poblacion": {"sexo": "hombres", "desde": "veinte"}},
], ids=["fuente sin tramo", "tramo sin fuente", "sexo que no existe", "al reves", "edad en palabras"])
def test_un_tramo_mal_declarado_se_rechaza(escribir, cambios):
    with pytest.raises(CatalogoInvalido, match="de que tramo"):
        leer_catalogo(escribir(indicadores=con_cambios(cambios)))


def test_cambiar_el_tramo_es_otra_receta():
    """Dividir por los hombres o por todos da otro numero: version nueva (RN2)."""
    de_hombres = receta(denominador_fuente=POR_TRAMO, tramo_de_poblacion=TramoPedido("hombres", 20, 64))
    de_todos = receta(denominador_fuente=POR_TRAMO, tramo_de_poblacion=TramoPedido("ambos", 20, 64))

    assert set(cambio_de_receta(de_todos, de_hombres)) == {"tramo_de_poblacion"}


def test_los_farmacos_trazadores_son_doce_de_veintidos():
    """El anexo 2 pide verificar veintidos; el indice cuenta los del asterisco."""
    indicadores = recetas_del(2026)
    [farmacos] = [i for i in indicadores if i.codigo == "IAAPS-2.2"]

    assert farmacos.plantilla.tipo == "lista"
    assert len(farmacos.plantilla.puntos) == 22
    assert sum(1 for p in farmacos.plantilla.puntos if p.cuenta) == 12
    assert farmacos.partes_del_numerador == () and farmacos.denominador_fuente is None


def test_los_pesos_del_indice_suman_cien_y_dicen_lo_mismo_que_su_texto():
    """El peso como numero y la importancia relativa como texto no pueden separarse."""
    indicadores = recetas_del(2026)
    con_peso = [i for i in indicadores if i.peso_en_el_indice is not None]

    assert sum(i.peso_en_el_indice for i in con_peso) == 100
    for indicador in con_peso:
        escrito = indicador.importancia_relativa.replace(" %", "").replace(",", ".")
        assert Decimal(escrito) == indicador.peso_en_el_indice, indicador.codigo
    assert {i.codigo for i in indicadores if i.peso_en_el_indice is None} == {"IAAPS-10"}


def test_los_que_se_cumplen_enteros_son_los_de_la_orientacion_tecnica():
    indicadores = recetas_del(2026)

    enteros = {i.codigo for i in indicadores if i.cumplimiento == "total"}

    assert enteros == {
        "IAAPS-2.1", "IAAPS-2.2", "IAAPS-4", "IAAPS-12", "IAAPS-13", "IAAPS-14", "IAAPS-15", "IAAPS-18",
    }


def test_en_2026_cuatro_no_tienen_fuente_y_tres_salen_de_plantillas():
    """docs/TRABAJO-FUTURO.md nombra a los cuatro que no salen del REM ni de una plantilla, y
    cuenta los demas. Si uno de ellos recibe su receta, o si otro la pierde, ese documento se
    cambia junto con el catalogo."""
    indicadores = recetas_del(2026)

    sin_fuente = {i.codigo for i in indicadores if i.no_calculable_porque}
    con_plantilla = {i.codigo for i in indicadores if i.plantilla is not None}

    assert len(indicadores) == 24
    assert sin_fuente == {"IAAPS-10", "IAAPS-11", "IAAPS-16", "IAAPS-19"}
    assert con_plantilla == {"IAAPS-1", "IAAPS-2.1", "IAAPS-2.2"}


def test_un_peso_sin_su_forma_de_cumplir_se_rechaza(escribir):
    with pytest.raises(CatalogoInvalido, match="cuanto pesa"):
        leer_catalogo(escribir(indicadores=con_cambios({"peso_en_el_indice": 5})))


UNA_PREGUNTA = {"tipo": "si_o_no", "pregunta": "¿Funciona de 8 a 20?"}


def test_una_plantilla_reemplaza_a_las_partes(escribir):
    con_plantilla = con_cambios({
        "partes_del_numerador": [], "denominador_fuente": None, "plantilla": UNA_PREGUNTA,
    })

    [indicador] = leer_catalogo(escribir(indicadores=con_plantilla))[1]

    assert indicador.plantilla.pregunta == "¿Funciona de 8 a 20?"


def test_una_plantilla_con_partes_del_rem_se_rechaza(escribir):
    """La plantilla trae su numerador y su denominador: dos fuentes a la vez se contradicen."""
    con_las_dos = con_cambios({"plantilla": UNA_PREGUNTA})

    with pytest.raises(CatalogoInvalido, match="trae su propio numerador"):
        leer_catalogo(escribir(indicadores=con_las_dos))


def test_una_lista_sin_un_punto_que_cuente_se_rechaza(escribir):
    nada_cuenta = con_cambios({
        "partes_del_numerador": [], "denominador_fuente": None,
        "plantilla": {"tipo": "lista", "pregunta": "¿?", "puntos": [
            {"clave": "a", "nombre": "A", "cuenta": False},
        ]},
    })

    with pytest.raises(CatalogoInvalido, match="ningun punto cuenta"):
        leer_catalogo(escribir(indicadores=nada_cuenta))


def test_elegir_filas_por_significado_exige_que_la_seccion_lo_declare(escribir):
    """Sin dimensiones de fila el lector no arma la ruta y la receta no hallaria nada."""
    por_significado = con_cambios({
        "partes_del_numerador": [{
            "hoja": "A04",
            "seccion": "A",
            "columnas": {"grupo": "RANGO ETARIO Y SEXO"},
            "filas_por": {"profesional": "Médico/a"},
        }]
    })

    with pytest.raises(CatalogoInvalido, match="no declara sus dimensiones de fila"):
        leer_catalogo(escribir(indicadores=por_significado))


# 2025 tiene sus propias recetas, con su numeracion: es la orientacion tecnica de ese año.

def test_en_2025_los_pesos_tambien_suman_cien():
    indicadores = recetas_del(2025)
    con_peso = [i for i in indicadores if i.peso_en_el_indice is not None]

    assert len(indicadores) == 22
    assert sum(i.peso_en_el_indice for i in con_peso) == 100
    assert {i.codigo for i in indicadores if i.peso_en_el_indice is None} == {"IAAPS-10"}


def test_en_2025_la_caries_es_la_16_y_se_calcula_igual_que_la_17_de_2026():
    """La orientacion renumera: el mismo indicador, con otro codigo y la misma receta."""
    [caries_2025] = [i for i in recetas_del(2025) if i.codigo == "IAAPS-16"]
    [caries_2026] = [i for i in recetas_del(2026) if i.codigo == "IAAPS-17"]

    assert "caries" in caries_2025.enunciado
    assert caries_2025.partes_del_numerador == caries_2026.partes_del_numerador
    assert caries_2025.tramo_de_poblacion == caries_2026.tramo_de_poblacion


def test_en_2025_los_que_se_cumplen_enteros_son_los_de_su_orientacion_tecnica():
    enteros = {i.codigo for i in recetas_del(2025) if i.cumplimiento == "total"}

    assert enteros == {
        "IAAPS-2.1", "IAAPS-2.2", "IAAPS-4", "IAAPS-12", "IAAPS-13", "IAAPS-14", "IAAPS-15", "IAAPS-17",
    }


def test_en_2025_la_visita_revisa_veintiun_farmacos_y_cuentan_doce():
    """La lista de 2025 no trae vildagliptina; los trazadores son los mismos doce."""
    [farmacos] = [i for i in recetas_del(2025) if i.codigo == "IAAPS-2.2"]

    assert len(farmacos.plantilla.puntos) == 21
    assert sum(1 for p in farmacos.plantilla.puntos if p.cuenta) == 12


# El mismo indicador en años distintos: la orientacion tecnica renumera.

def test_un_codigo_que_no_cambio_es_el_mismo_indicador():
    identidad, problemas = mismo_indicador([(2026, "IAAPS-3", None), (2025, "IAAPS-3", None)])

    assert problemas == []
    assert identidad[(2025, "IAAPS-3")] == (2026, "IAAPS-3")


def test_una_renumeracion_declarada_junta_los_dos_codigos():
    identidad, problemas = mismo_indicador([
        (2026, "IAAPS-16", {2025: None}),
        (2026, "IAAPS-17", {2025: "IAAPS-16"}),
        (2025, "IAAPS-16", None),
    ])

    assert problemas == []
    assert identidad[(2025, "IAAPS-16")] == (2026, "IAAPS-17")
    assert identidad[(2026, "IAAPS-16")] == (2026, "IAAPS-16")


def test_olvidar_que_un_codigo_nuevo_no_existia_es_un_problema():
    """Sin el None, IAAPS-16 de 2026 seria la caries de 2025, que ya es IAAPS-17."""
    _, problemas = mismo_indicador([
        (2026, "IAAPS-16", None),
        (2026, "IAAPS-17", {2025: "IAAPS-16"}),
        (2025, "IAAPS-16", None),
    ])

    assert len(problemas) == 1 and "IAAPS-16 de 2025" in problemas[0]


def test_un_codigo_anterior_que_ese_año_no_tiene_es_un_problema():
    _, problemas = mismo_indicador([(2026, "IAAPS-17", {2025: "IAAPS-99"}), (2025, "IAAPS-16", None)])

    assert problemas and "IAAPS-99" in problemas[0]


def test_un_año_anterior_tiene_que_ser_anterior(escribir):
    with pytest.raises(CatalogoInvalido, match="no es un año anterior"):
        leer_catalogo(escribir(indicadores=con_cambios({"codigos_anteriores": {2027: "IAAPS-1"}})))


def test_en_el_catalogo_la_caries_y_la_nutricion_de_2025_son_las_de_2026():
    _, indicadores, _ = leer_catalogo(CATALOGO)
    identidad, problemas = mismo_indicador(
        (i.anio_normativo, i.codigo, i.codigos_anteriores) for i in indicadores
    )

    assert problemas == []
    assert identidad[(2025, "IAAPS-16")] == (2026, "IAAPS-17")
    assert identidad[(2025, "IAAPS-17")] == (2026, "IAAPS-18")
    assert identidad[(2025, "IAAPS-3")] == (2026, "IAAPS-3")


# La serie P se informa a junio y a diciembre, y sus cifras no se suman: cada libro es
# una foto de cuantas personas hay en control. Las dos cosas las dice su archivo.

def con_cabecera(cambios):
    """Una copia de la serie de prueba con algo distinto en su cabecera."""
    copia = yaml.safe_load(yaml.safe_dump(SERIE, allow_unicode=True))
    copia["serie"].update(cambios)
    return copia


def test_la_serie_p_del_proyecto_se_informa_en_junio_y_diciembre_y_no_se_suma():
    series, _, _ = leer_catalogo(CATALOGO)
    [serie_p] = [s for s in series if s.codigo == "P" and s.anio_normativo == 2026]
    [serie_a] = [s for s in series if s.codigo == "A" and s.anio_normativo == 2026]

    assert serie_p.meses == (6, 12)
    assert serie_p.se_suma is False
    # La serie A no dice nada, y eso es todos los meses y sumandose.
    assert serie_a.meses is None
    assert serie_a.se_suma is True


def test_los_meses_de_una_serie_se_escriben_con_su_nombre(escribir):
    [serie] = leer_catalogo(escribir(serie=con_cabecera({"meses": ["Diciembre", "junio"]})))[0]
    assert serie.meses == (6, 12)


@pytest.mark.parametrize("meses, se_reclama", [
    (["junio", "juni"], "'juni' no es un mes"),
    ([6, 12], "6 no es un mes"),
    (["junio", "junio"], "junio esta dos veces"),
    ("junio", "es la lista de meses"),
    ([], "es la lista de meses"),
])
def test_un_mes_mal_escrito_se_rechaza(escribir, meses, se_reclama):
    with pytest.raises(CatalogoInvalido, match=se_reclama):
        leer_catalogo(escribir(serie=con_cabecera({"meses": meses})))


def test_se_suma_va_true_o_false(escribir):
    with pytest.raises(CatalogoInvalido, match="se_suma va true"):
        leer_catalogo(escribir(serie=con_cabecera({"se_suma": "no"})))


def test_la_receta_de_iaaps_18_sale_entera_de_p2():
    """Las casillas que nombra el anexo de la orientacion tecnica: de 1 a 23 meses."""
    [dieciocho] = [i for i in recetas_del(2026) if i.codigo == "IAAPS-18"]
    edades = ["1 mes", "2 meses", "3 meses", "4 meses", "5 meses", "6 meses",
              "7 a 11 meses", "12 a 17 meses", "18 a 23 meses"]

    assert dieciocho.no_calculable_porque is None
    assert dieciocho.denominador_fuente == "rem"
    assert [p.columnas["rango_etario"] for p in dieciocho.partes_del_numerador] == edades
    assert [p.columnas["rango_etario"] for p in dieciocho.partes_del_denominador] == edades
    assert {(p.hoja, p.seccion) for p in dieciocho.partes_del_numerador + dieciocho.partes_del_denominador} == {
        ("P2", "A")
    }
    assert all(p.filas_por == {"indicador": "Estado nutricional", "parametro": "Normal"}
               for p in dieciocho.partes_del_numerador)
    assert all(p.filas == ("TOTAL DE NIÑOS/AS EN CONTROL",) for p in dieciocho.partes_del_denominador)
