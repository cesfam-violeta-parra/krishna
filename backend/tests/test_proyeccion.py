# La proyeccion de cumplimiento, sin base de datos: la cifra al cierre si el indicador
# sigue al ritmo que lleva, y si con eso llega a su meta (RF08, OE5).

from decimal import Decimal

import pytest

from krishna.dominio.catalogo import (
    DENOMINADOR_DEL_REM,
    POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
    POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR,
    IndicadorDeclarado,
    ParteDeclarada,
)
from krishna.dominio.plantilla import SI_O_NO, PlantillaDeclarada
from krishna.dominio.proyeccion import (
    ACUMULA,
    CUMPLIDO,
    EN_RIESGO,
    EN_TRAYECTORIA,
    FOTO,
    NO_CALCULABLE,
    PROPORCION,
    SIN_META,
    al_cierre,
    clase_de,
    proyectar,
)

D = Decimal


def test_lo_que_se_acumula_se_lleva_a_los_doce_meses():
    """1,10 consultas por persona en diez meses son 1,32 al ritmo de hoy."""
    assert al_cierre(ACUMULA, D("1.10"), 10) == D("1.32")


@pytest.mark.parametrize("clase", [PROPORCION, FOTO])
def test_una_proporcion_o_una_foto_queda_como_esta(clase):
    """El ingreso precoz no crece con los meses: lo que lleva es su mejor estimacion."""
    assert al_cierre(clase, D("48.99"), 9) == D("48.99")


def test_sin_cifra_o_sin_meses_no_hay_proyeccion():
    assert al_cierre(ACUMULA, None, 9) is None
    assert al_cierre(ACUMULA, D("1"), 0) is None
    assert proyectar(ACUMULA, None, 0, D("1.3"), "hacia_arriba").estado == NO_CALCULABLE


def test_al_ritmo_de_hoy_llega_o_no_llega():
    llega = proyectar(ACUMULA, D("1.10"), 10, D("1.30"), "hacia_arriba")
    assert (llega.al_cierre, llega.brecha, llega.estado) == (D("1.32"), D("0.02"), EN_TRAYECTORIA)

    no_llega = proyectar(ACUMULA, D("0.90"), 10, D("1.30"), "hacia_arriba")
    assert (no_llega.al_cierre, no_llega.estado) == (D("1.08"), EN_RIESGO)
    assert no_llega.brecha == D("-0.22")


def test_lo_que_se_acumula_y_ya_paso_la_meta_esta_cumplido():
    """Las consultas no se descuentan: si ya llego en octubre, llego."""
    assert proyectar(ACUMULA, D("1.35"), 10, D("1.30"), "hacia_arriba").estado == CUMPLIDO


def test_una_proporcion_que_hoy_alcanza_no_esta_cumplida_todavia():
    """Puede bajar con los ingresos que faltan: se dice que va en trayectoria."""
    assert proyectar(PROPORCION, D("92"), 9, D("90"), "hacia_arriba").estado == EN_TRAYECTORIA


def test_hacia_abajo_llega_quien_se_queda_bajo_la_meta():
    """IAAPS-4: las interconsultas por consulta no deben pasar de su meta."""
    assert proyectar(PROPORCION, D("10"), 9, D("12"), "hacia_abajo").estado == EN_TRAYECTORIA
    assert proyectar(PROPORCION, D("14"), 9, D("12"), "hacia_abajo").estado == EN_RIESGO


def test_sin_meta_se_proyecta_pero_no_se_juzga():
    sin_meta = proyectar(ACUMULA, D("1.10"), 10, None, "hacia_arriba")
    assert (sin_meta.al_cierre, sin_meta.estado) == (D("1.32"), SIN_META)


# De que clase es cada indicador: eso decide si se lleva a los doce meses o queda como esta.

def receta(**cambios):
    """Una receta del REM que divide por la poblacion inscrita, como IAAPS-3."""
    base = {
        "codigo": "IAAPS-X",
        "familia": "IAAPS",
        "anio_normativo": 2026,
        "enunciado": "Indicador de prueba",
        "factor": D(1),
        "denominador_fuente": POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
        "partes_del_numerador": (ParteDeclarada("A04", "A", {"grupo": "RANGO ETARIO Y SEXO"}),),
    }
    return IndicadorDeclarado(**(base | cambios))


@pytest.mark.parametrize("fuente", [POBLACION_INSCRITA_DEL_ANIO_ANTERIOR, POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR])
def test_lo_que_se_divide_por_la_poblacion_se_acumula(fuente):
    """IAAPS-3: las consultas crecen con el año y la poblacion queda fija."""
    assert clase_de(receta(denominador_fuente=fuente), es_foto=False, divide_por_una_foto=False) == ACUMULA


def test_dos_cifras_del_rem_que_crecen_juntas_son_una_proporcion():
    """IAAPS-12: los ingresos precoces y todos los ingresos crecen mes a mes, juntos."""
    precoz = receta(denominador_fuente=DENOMINADOR_DEL_REM)

    assert clase_de(precoz, es_foto=False, divide_por_una_foto=False) == PROPORCION


def test_lo_que_se_divide_por_una_foto_de_la_serie_p_se_acumula():
    """IAAPS-7: las evaluaciones crecen con el año; los niños en control son una foto."""
    desarrollo = receta(denominador_fuente=DENOMINADOR_DEL_REM)

    assert clase_de(desarrollo, es_foto=False, divide_por_una_foto=True) == ACUMULA


def test_una_foto_queda_como_foto_aunque_divida_por_la_poblacion():
    """IAAPS-9.1: las personas en control de salud mental se cuentan a una fecha."""
    assert clase_de(receta(), es_foto=True, divide_por_una_foto=False) == FOTO


def test_una_foto_que_divide_por_otra_foto_sigue_siendo_foto():
    """IAAPS-18: los niños con estado nutricional normal y los niños en control salen los dos
    de P2, a una fecha. Que el denominador sea del REM no la vuelve algo que se acumula."""
    normalidad = receta(denominador_fuente=DENOMINADOR_DEL_REM)

    assert clase_de(normalidad, es_foto=True, divide_por_una_foto=True) == FOTO


def test_lo_que_no_tiene_un_ritmo_que_seguir_no_se_proyecta():
    """Una plantilla se anota por corte; sin partes no hay cifra; sin fuente, nada que dividir."""
    plantilla = PlantillaDeclarada(SI_O_NO, "¿Esta autoevaluado en el modelo MAIS?")

    assert clase_de(receta(plantilla=plantilla), es_foto=False, divide_por_una_foto=False) is None
    assert clase_de(receta(partes_del_numerador=()), es_foto=False, divide_por_una_foto=False) is None
    assert clase_de(receta(denominador_fuente=None), es_foto=False, divide_por_una_foto=False) is None
