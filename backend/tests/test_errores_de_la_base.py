# Que se responde cuando la base rechaza algo: un conflicto de edicion no es lo mismo que
# un dato que no cabe.

from types import SimpleNamespace

from krishna.almacen.errores import es_por_unicidad


def error_con(sqlstate):
    """Como llega un IntegrityError de psycopg: el codigo de la base va en orig."""
    return SimpleNamespace(orig=SimpleNamespace(sqlstate=sqlstate))


def test_un_choque_de_unicidad_es_un_conflicto_de_edicion():
    assert es_por_unicidad(error_con("23505"))


def test_un_check_que_no_se_cumple_no_lo_es():
    """23514 es un CHECK: un año fuera de rango, por ejemplo."""
    assert not es_por_unicidad(error_con("23514"))
    assert not es_por_unicidad(SimpleNamespace())
