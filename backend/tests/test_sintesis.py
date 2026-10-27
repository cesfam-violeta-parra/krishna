# El cuadro sintesis, sin base de datos.

from datetime import date
from decimal import Decimal

from krishna.dominio.sintesis import (
    A_MEDIO_CARGAR,
    ALCANZA,
    BAJO,
    NO_SE_EVALUA,
    SIN_DATO,
    brechas_mayores,
    corte_a_mirar,
    cuantos_por_estado,
    estado_desde_el_indice,
    estado_desde_la_medicion,
    proximo_corte,
)

D = Decimal


def test_a_fines_de_octubre_se_mira_el_corte_de_septiembre():
    assert corte_a_mirar(date(2026, 10, 25), 2026) == 3


def test_antes_del_primer_corte_se_mira_el_que_corre():
    assert corte_a_mirar(date(2026, 3, 10), 2026) == 1


def test_el_dia_del_corte_todavia_no_esta_cerrado():
    """El 31 de mayo el corte 1 sigue abierto: cierra al terminar el dia."""
    assert corte_a_mirar(date(2026, 5, 31), 2026) == 1
    assert corte_a_mirar(date(2026, 6, 1), 2026) == 1
    assert corte_a_mirar(date(2026, 8, 1), 2026) == 2


def test_un_año_que_ya_paso_se_mira_entero():
    assert corte_a_mirar(date(2026, 10, 25), 2025) == 4


def test_el_proximo_corte_dice_cuando_cierra_y_cuanto_falta():
    proximo = proximo_corte(date(2026, 10, 25))

    assert (proximo.corte, proximo.cierra_el, proximo.faltan_dias) == (4, date(2026, 12, 31), 67)


def test_el_proximo_corte_en_marzo_es_el_de_mayo():
    assert proximo_corte(date(2026, 3, 1)).cierra_el == date(2026, 5, 31)


def test_los_estados_del_indice():
    assert estado_desde_el_indice("con_dato", D("1")) == ALCANZA
    assert estado_desde_el_indice("con_dato", D("0.8")) == BAJO
    assert estado_desde_el_indice("cero_de_cero", D("1")) == ALCANZA
    assert estado_desde_el_indice("incompleto", None) == A_MEDIO_CARGAR
    assert estado_desde_el_indice("no_se_evalua", None) == NO_SE_EVALUA


def test_un_indicador_fuera_del_indice_se_lee_por_su_ultima_cifra():
    assert estado_desde_la_medicion("en_rango") == ALCANZA
    assert estado_desde_la_medicion("no_calculable") == SIN_DATO
    assert estado_desde_la_medicion(None) == SIN_DATO


def test_la_brecha_mayor_es_la_que_mas_puntos_cuesta():
    """Un 80 % de algo que pesa 6 cuesta mas que un 50 % de algo que pesa 2."""
    indicadores = [
        {"codigo": "A", "estado": BAJO, "cumplido": D("0.5"), "peso_del_corte": D(2)},
        {"codigo": "B", "estado": BAJO, "cumplido": D("0.8"), "peso_del_corte": D(6)},
        {"codigo": "C", "estado": ALCANZA, "cumplido": D("1"), "peso_del_corte": D(6)},
        {"codigo": "D", "estado": SIN_DATO, "cumplido": None, "peso_del_corte": D(6)},
        # Fuera del indice: esta bajo, pero no tiene puntos que perder.
        {"codigo": "E", "estado": BAJO, "cumplido": None, "peso_del_corte": None},
    ]

    brechas = brechas_mayores(indicadores)

    assert [b.codigo for b in brechas] == ["B", "A"]
    assert brechas[0].puntos_que_faltan == D("1.2")


def test_la_cuenta_trae_todos_los_estados():
    cuenta = cuantos_por_estado([ALCANZA, ALCANZA, BAJO])

    assert cuenta[ALCANZA] == 2 and cuenta[BAJO] == 1 and cuenta[SIN_DATO] == 0
