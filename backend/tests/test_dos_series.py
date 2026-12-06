# Los indicadores que juntan la serie A con la P, en sus reglas: que foto rige en cada
# mes, que meses mueven lo que la foto conto, como resta una parte y como se cuentan los
# casos que se esperan segun prevalencia. Sin base de datos.

from decimal import Decimal
from pathlib import Path

import pytest

from krishna.dominio.motor import ParteDelNumerador, foto_del_mes, meses_desde_la_foto, sumar
from krishna.dominio.poblacion import AMBOS, HOMBRES, MUJERES, Prevalencia, Tramo, TramoPedido, esperados
from krishna.ingesta.catalogo_yaml import CatalogoInvalido, leer_catalogo
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from test_catalogo import con_cambios, escribir  # noqa: F401

CATALOGO = Path(__file__).parents[2] / "catalogo"
JUNIO_Y_DICIEMBRE = (6, 12)


@pytest.mark.parametrize("mes, foto", [
    (1, (2025, 12)), (5, (2025, 12)),
    (6, (2026, 6)), (9, (2026, 6)), (11, (2026, 6)),
    (12, (2026, 12)),
])
def test_cada_mes_mira_la_foto_que_rige_en_el(mes, foto):
    assert foto_del_mes(JUNIO_Y_DICIEMBRE, 2026, mes) == foto


def test_cada_corte_queda_con_la_foto_que_pide_la_orientacion_tecnica():
    """Mayo mira diciembre del año anterior; julio y septiembre, junio; diciembre, diciembre."""
    ultimos_meses = {1: 5, 2: 7, 3: 9, 4: 12}
    assert {c: foto_del_mes(JUNIO_Y_DICIEMBRE, 2026, m) for c, m in ultimos_meses.items()} == {
        1: (2025, 12), 2: (2026, 6), 3: (2026, 6), 4: (2026, 12),
    }


def test_lo_que_mueve_una_foto_son_los_meses_que_vienen_despues():
    assert meses_desde_la_foto((2026, 6), 2026, 9) == [(2026, 7), (2026, 8), (2026, 9)]
    assert meses_desde_la_foto((2026, 6), 2026, 6) == []
    # Con la foto de diciembre del año anterior, desde enero.
    assert meses_desde_la_foto((2025, 12), 2026, 3) == [(2026, 1), (2026, 2), (2026, 3)]


def test_una_parte_que_resta_resta():
    controlados = ParteDelNumerador("P6", "A.1", [Decimal(100)])
    ingresos = ParteDelNumerador("A05", "N", [Decimal(4), Decimal(6)])
    egresos = ParteDelNumerador("A05", "O", [Decimal(3), None], signo=-1)

    assert sumar([controlados, ingresos, egresos]) == Decimal(107)


TRAMOS = [
    Tramo(HOMBRES, 15, 24, 100), Tramo(MUJERES, 15, 24, 100),
    Tramo(HOMBRES, 25, 44, 300), Tramo(MUJERES, 25, 44, 300),
    Tramo(HOMBRES, 45, 64, 200), Tramo(MUJERES, 45, 64, 200),
    Tramo(HOMBRES, 65, None, 50), Tramo(MUJERES, 65, None, 50),
]

DIABETES = [
    Prevalencia(TramoPedido(AMBOS, 15, 24), Decimal("1.8")),
    Prevalencia(TramoPedido(AMBOS, 25, 44), Decimal("6.3")),
    Prevalencia(TramoPedido(AMBOS, 45, 64), Decimal("18.3")),
    Prevalencia(TramoPedido(AMBOS, 65, None), Decimal("30.6")),
]


def test_los_casos_esperados_suman_la_prevalencia_de_cada_tramo():
    # 200 × 1,8 % + 600 × 6,3 % + 400 × 18,3 % + 100 × 30,6 %
    casos, falla = esperados(TRAMOS, DIABETES)

    assert (casos, falla) == (Decimal("3.6") + Decimal("37.8") + Decimal("73.2") + Decimal("30.6"), None)


def test_sin_un_tramo_no_se_sabe_cuantos_casos_se_esperan():
    sin_mayores = [t for t in TRAMOS if t.desde != 65]

    casos, falla = esperados(sin_mayores, DIABETES)

    assert casos is None
    assert falla.tramo.como_se_lee() == "personas de 65 años y más"


def test_una_prevalencia_se_lee_como_la_escribe_la_orientacion_tecnica():
    assert DIABETES[0].como_se_lee() == "personas de 15 a 24 años por 1,8 %"


# ---------------------------------------------------------------------------
# Como se escriben en el catalogo.
# ---------------------------------------------------------------------------

def test_una_lista_de_columnas_es_una_parte_por_cada_una(
    escribir  # noqa: F811
):
    con_lista = con_cambios({"partes_del_numerador": [
        {"hoja": "A04", "seccion": "A", "columnas": {"rango_etario": ["Menos de 1 año", "1 - 4 años"],
                                                      "sexo": "Hombres"}},
    ]})

    _, [indicador], _ = leer_catalogo(escribir(indicadores=con_lista))

    assert [p.columnas for p in indicador.partes_del_numerador] == [
        {"rango_etario": "Menos de 1 año", "sexo": "Hombres"},
        {"rango_etario": "1 - 4 años", "sexo": "Hombres"},
    ]


def test_una_parte_puede_restar_y_no_otra_cosa(
    escribir  # noqa: F811
):
    resta = con_cambios({"partes_del_numerador": [
        {"hoja": "A04", "seccion": "A", "columnas": {"grupo": "RANGO ETARIO Y SEXO"}},
        {"hoja": "A04", "seccion": "A", "operador": "resta", "columnas": {"rango_etario": "Menos de 1 año"}},
    ]})
    _, [indicador], _ = leer_catalogo(escribir(indicadores=resta))
    assert [p.operador for p in indicador.partes_del_numerador] == ["suma", "resta"]

    divide = con_cambios({"partes_del_numerador": [
        {"hoja": "A04", "seccion": "A", "operador": "divide", "columnas": {"grupo": "RANGO ETARIO Y SEXO"}},
    ]})
    with pytest.raises(CatalogoInvalido, match="una parte suma o resta"):
        leer_catalogo(escribir(indicadores=divide))


def test_la_poblacion_se_puede_corregir_con_partes(
    escribir  # noqa: F811
):
    """IAAPS-6.1.A: a las mujeres inscritas se les restan las embarazadas en control."""
    corregida = con_cambios({
        "denominador_fuente": "poblacion_por_tramo_anio_anterior",
        "tramo_de_poblacion": {"sexo": "mujeres", "desde": 20, "hasta": 64},
        "partes_del_denominador": [
            {"hoja": "A04", "seccion": "A", "operador": "resta", "columnas": {"rango_etario": "Menos de 1 año"}},
        ],
    })

    _, [indicador], _ = leer_catalogo(escribir(indicadores=corregida))

    assert [p.operador for p in indicador.partes_del_denominador] == ["resta"]


def test_partes_del_denominador_sin_fuente_se_rechazan(
    escribir  # noqa: F811
):
    sin_fuente = con_cambios({
        "denominador_fuente": None,
        "partes_del_denominador": [{"hoja": "A04", "seccion": "A", "columnas": {"grupo": "RANGO ETARIO Y SEXO"}}],
    })

    with pytest.raises(CatalogoInvalido, match="sin fuente no hay partes"):
        leer_catalogo(escribir(indicadores=sin_fuente))


def test_la_prevalencia_de_toda_la_poblacion_es_un_por_ciento(
    escribir  # noqa: F811
):
    _, [indicador], _ = leer_catalogo(escribir(indicadores=con_cambios({"prevalencia": 22})))
    assert indicador.prevalencia == Decimal(22)

    for mal in (0, 101, "mucho"):
        with pytest.raises(CatalogoInvalido, match="la prevalencia es un por ciento"):
            leer_catalogo(escribir(indicadores=con_cambios({"prevalencia": mal})))


def test_la_prevalencia_por_tramo_va_en_vez_del_tramo(
    escribir  # noqa: F811
):
    por_tramo = {
        "denominador_fuente": "poblacion_por_tramo_anio_anterior",
        "prevalencia_por_tramo": [
            {"sexo": "ambos", "desde": 15, "hasta": 24, "prevalencia": 1.8},
            {"sexo": "ambos", "desde": 65, "prevalencia": 30.6},
        ],
    }
    _, [indicador], _ = leer_catalogo(escribir(indicadores=con_cambios(por_tramo)))
    assert indicador.prevalencia_por_tramo == (
        Prevalencia(TramoPedido(AMBOS, 15, 24), Decimal("1.8")),
        Prevalencia(TramoPedido(AMBOS, 65, None), Decimal("30.6")),
    )

    con_los_dos = con_cambios({**por_tramo, "tramo_de_poblacion": {"sexo": "ambos", "desde": 15}})
    with pytest.raises(CatalogoInvalido, match="uno de los\\s+dos"):
        leer_catalogo(escribir(indicadores=con_los_dos))


def test_el_catalogo_escribe_las_prevalencias_de_la_orientacion_tecnica():
    _, indicadores, _ = leer_catalogo(CATALOGO)
    del_2026 = {i.codigo: i for i in indicadores if i.anio_normativo == 2026}

    assert del_2026["IAAPS-9.1"].prevalencia == Decimal(22)
    assert [p.por_ciento for p in del_2026["IAAPS-14"].prevalencia_por_tramo] == [
        Decimal("1.8"), Decimal("6.3"), Decimal("18.3"), Decimal("30.6"),
    ]
    assert [p.por_ciento for p in del_2026["IAAPS-15"].prevalencia_por_tramo] == [
        Decimal("0.7"), Decimal("10.6"), Decimal("45.1"), Decimal("73.3"),
    ]


def test_la_poblacion_en_control_de_salud_mental_es_la_misma_en_los_tres():
    """El numerador de 9.1 es el denominador de 9.2 y 9.3: la orientacion tecnica lo dice."""
    _, indicadores, _ = leer_catalogo(CATALOGO)
    del_2026 = {i.codigo: i for i in indicadores if i.anio_normativo == 2026}
    poblacion_en_control = del_2026["IAAPS-9.1"].partes_del_numerador

    assert del_2026["IAAPS-9.2"].partes_del_denominador == poblacion_en_control
    assert del_2026["IAAPS-9.3"].partes_del_denominador == poblacion_en_control
    # La foto, los ingresos de cada edad y los egresos de cada edad, mas los otros egresos.
    assert [p.hoja for p in poblacion_en_control].count("P6") == 1
    assert sum(1 for p in poblacion_en_control if p.operador == "resta") == 18

