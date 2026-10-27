# La poblacion por sexo y edad, sin base de datos: que tramos se pueden guardar y
# cuanta poblacion cae en lo que pide un indicador.

import pytest

from krishna.dominio.poblacion import (
    AMBOS,
    HOMBRES,
    MUJERES,
    Tramo,
    TramoPedido,
    poblacion_del_tramo,
    problemas_de_los_tramos,
)


def quinquenios(sexo, cantidad_por_tramo=10):
    """0, 1, 2 y 3 a 4 sueltos; de ahi de cinco en cinco hasta 79, y 80 y mas."""
    tramos = [Tramo(sexo, edad, edad, cantidad_por_tramo) for edad in (0, 1, 2)]
    tramos.append(Tramo(sexo, 3, 4, cantidad_por_tramo))
    tramos += [Tramo(sexo, desde, desde + 4, cantidad_por_tramo) for desde in range(5, 80, 5)]
    tramos.append(Tramo(sexo, 80, None, cantidad_por_tramo))
    return tramos


PADRON = quinquenios(HOMBRES) + quinquenios(MUJERES, cantidad_por_tramo=20)


def test_se_suman_los_tramos_que_caben_enteros():
    """Hombres de 20 a 64: nueve quinquenios de 10."""
    assert poblacion_del_tramo(PADRON, TramoPedido(HOMBRES, 20, 64)) == 90


def test_los_dos_sexos_se_suman_juntos():
    """De 10 a 19: dos quinquenios de cada sexo."""
    assert poblacion_del_tramo(PADRON, TramoPedido(AMBOS, 10, 19)) == 2 * 10 + 2 * 20


def test_y_mas_necesita_un_tramo_abierto():
    """65 y más: tres quinquenios hasta 79 y el abierto de 80."""
    assert poblacion_del_tramo(PADRON, TramoPedido(MUJERES, 65, None)) == 4 * 20

    sin_abierto = [t for t in PADRON if t.hasta is not None]
    assert poblacion_del_tramo(sin_abierto, TramoPedido(MUJERES, 65, None)) is None


def test_un_tramo_que_queda_partido_no_se_reparte():
    """Los menores de 3 caben en 0, 1 y 2; en un «0 a 4» no se sabe cuantos son."""
    assert poblacion_del_tramo(PADRON, TramoPedido(AMBOS, 0, 2)) == 3 * 10 + 3 * 20

    gruesos = [Tramo(HOMBRES, 0, 4, 50), Tramo(HOMBRES, 5, 9, 50)]
    assert poblacion_del_tramo(gruesos, TramoPedido(HOMBRES, 0, 2)) is None


def test_un_hueco_deja_el_tramo_sin_responder():
    con_hueco = [t for t in PADRON if not (t.sexo == HOMBRES and t.desde == 40)]

    assert poblacion_del_tramo(con_hueco, TramoPedido(HOMBRES, 20, 64)) is None
    assert poblacion_del_tramo(con_hueco, TramoPedido(MUJERES, 20, 64)) == 9 * 20


def test_sin_tramos_de_un_sexo_no_hay_respuesta_para_ese_sexo():
    solo_hombres = quinquenios(HOMBRES)

    assert poblacion_del_tramo(solo_hombres, TramoPedido(MUJERES, 20, 64)) is None
    assert poblacion_del_tramo(solo_hombres, TramoPedido(AMBOS, 20, 64)) is None


def test_un_padron_bien_armado_no_tiene_problemas():
    assert problemas_de_los_tramos(PADRON) == []


@pytest.mark.parametrize("tramos, se_reclama", [
    ([Tramo(HOMBRES, 20, 24, 5), Tramo(HOMBRES, 20, 29, 5)], "se pisa"),
    ([Tramo(HOMBRES, 80, None, 5), Tramo(HOMBRES, 85, 89, 5)], "se pisa"),
    ([Tramo(HOMBRES, 80, None, 5), Tramo(HOMBRES, 90, None, 5)], "se pisa"),
    ([Tramo("ambos", 20, 24, 5)], "sexo"),
    ([Tramo(HOMBRES, 30, 20, 5)], "no tiene sentido"),
    ([Tramo(MUJERES, 20, 24, -1)], "negativa"),
    # Lo que no puede ser verdad, y que la base ademas no podria guardar.
    ([Tramo(MUJERES, 20, 24, 99_999_999_999_999)], "más de lo que puede ser"),
    ([Tramo(HOMBRES, 0, 2_147_483_648, 5)], "van de 0 a 120"),
    ([Tramo(HOMBRES, 130, None, 5)], "van de 0 a 120"),
])
def test_un_padron_mal_armado_dice_por_que(tramos, se_reclama):
    assert any(se_reclama in problema for problema in problemas_de_los_tramos(tramos))


def test_un_tramo_pedido_se_lee_en_castellano():
    assert TramoPedido(HOMBRES, 20, 64).como_se_lee() == "hombres de 20 a 64 años"
    assert TramoPedido(AMBOS, 65, None).como_se_lee() == "personas de 65 años y más"
