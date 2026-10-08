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
    IndicadorDeclarado,
    ParteDeclarada,
    cambio_de_receta,
    cambio_de_texto,
)
from krishna.ingesta.catalogo_yaml import CatalogoInvalido, leer_catalogo

CATALOGO = Path(__file__).parents[2] / "catalogo"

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
            "partes": [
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
    series, indicadores = leer_catalogo(CATALOGO)
    [serie_a] = [s for s in series if s.codigo == "A" and s.anio_normativo == 2026]
    [iaaps_3] = [i for i in indicadores if i.codigo == "IAAPS-3"]

    assert {(s.hoja, s.codigo) for s in serie_a.secciones} == {
        ("A04", "A"), ("A07", "A.1"), ("A08", "A.4"), ("A23", "D"), ("A32", "C")
    }
    assert iaaps_3.factor == Decimal(1)
    assert iaaps_3.vigente_desde == date(2026, 1, 1)
    assert iaaps_3.denominador_fuente == "poblacion_inscrita_validada_anio_anterior"
    assert len(iaaps_3.partes) == 5


def test_el_catalogo_del_proyecto_dice_las_cinco_partes_de_la_meta_3():
    """Las cinco hojas de la orientacion tecnica, con las filas que nombra cada una."""
    _, indicadores = leer_catalogo(CATALOGO)
    [iaaps_3] = [i for i in indicadores if i.codigo == "IAAPS-3"]

    partes = {(p.hoja, p.seccion): p for p in iaaps_3.partes}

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
        "partes": [{"hoja": "A04", "seccion": "A", "columnas": {"edad": "RANGO ETARIO Y SEXO"}}]
    })

    with pytest.raises(CatalogoInvalido, match="pide las columnas de A04 seccion A por edad"):
        leer_catalogo(escribir(indicadores=indicadores))


def test_una_receta_no_puede_apuntar_a_una_seccion_que_no_existe(escribir):
    indicadores = con_cambios({
        "partes": [{"hoja": "A99", "seccion": "Z", "columnas": {"grupo": "RANGO ETARIO Y SEXO"}}]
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
        leer_catalogo(escribir(indicadores=con_cambios({"partes": []})))


def test_un_indicador_con_receta_y_con_razon_se_rechaza(escribir):
    """Calcular algo que el propio catalogo da por imposible no tiene sentido."""
    contradictorio = con_cambios({"no_calculable_porque": "falta la serie P"})

    with pytest.raises(CatalogoInvalido, match="nunca las dos cosas y nunca ninguna"):
        leer_catalogo(escribir(indicadores=contradictorio))


def test_un_indicador_sin_receta_pero_con_razon_se_acepta(escribir):
    sin_receta = con_cambios({"partes": [], "no_calculable_porque": "falta la serie P"})

    _, indicadores = leer_catalogo(escribir(indicadores=sin_receta))

    [uno] = indicadores
    assert uno.partes == ()
    assert uno.no_calculable_porque == "falta la serie P"


# Los indicadores que no se pueden calcular estan declarados a proposito: un cuadro con
# once de veinticuatro deja creyendo que la familia es mas chica de lo que es.

def test_el_catalogo_declara_los_indicadores_que_todavia_no_se_pueden_calcular():
    _, indicadores = leer_catalogo(CATALOGO)
    sin_receta = [i for i in indicadores if not i.partes]

    assert len(sin_receta) == 13
    assert all(i.no_calculable_porque for i in sin_receta)

    porque = {i.codigo: i.no_calculable_porque for i in sin_receta}
    assert "serie P" in porque["IAAPS-7"]
    assert "Registro Nacional de Inmunizaciones" in porque["IAAPS-11"]
    assert "egresos hospitalarios del DEIS" in porque["IAAPS-19"]


def test_los_indicadores_sin_receta_igual_dicen_que_miden():
    """Sin numerador ni denominador escritos, la pantalla no podria explicar que falta."""
    _, indicadores = leer_catalogo(CATALOGO)

    for indicador in (i for i in indicadores if not i.partes):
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
        "partes": (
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
    sin_urgencia = receta(partes=(ParteDeclarada("A04", "A", {"grupo": "RANGO ETARIO Y SEXO"}),))

    assert set(cambio_de_receta(sin_urgencia, receta())) == {"partes"}


def test_pedir_otras_filas_cambia_la_receta():
    otra_fila = receta(partes=(
        ParteDeclarada("A04", "A", {"grupo": "RANGO ETARIO Y SEXO"}),
        ParteDeclarada("A08", "A.4", {"grupo": "RANGO ETARIO Y SEXO"}, ("Médico/a",)),
    ))

    assert set(cambio_de_receta(otra_fila, receta())) == {"partes"}


def test_el_orden_en_que_se_escriben_las_partes_no_es_parte_de_la_receta():
    """Sumar A04 y despues A08 da el mismo numero que al reves."""
    al_reves = receta(partes=tuple(reversed(receta().partes)))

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
