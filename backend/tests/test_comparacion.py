# Comparar dos años (RF16): cada cifra se calcula con la receta de su año, y comparar es
# decir cuando las recetas no son la misma. Sin base de datos.

from dataclasses import replace
from pathlib import Path

from krishna.dominio.catalogo import (
    MISMA_RECETA,
    NO_EXISTIA,
    NO_SE_CALCULABA,
    OTRA_RECETA,
    como_era,
    mismo_indicador,
)
from krishna.ingesta.catalogo_yaml import leer_catalogo

CATALOGO = Path(__file__).parents[2] / "catalogo"


def de_los_dos_anios():
    """De cada indicador de 2026, su receta y la del mismo indicador en 2025, o None."""
    _, indicadores, _ = leer_catalogo(CATALOGO)
    identidad, _ = mismo_indicador((i.anio_normativo, i.codigo, i.codigos_anteriores) for i in indicadores)
    de_2025 = {identidad[(2025, i.codigo)]: i for i in indicadores if i.anio_normativo == 2025}
    return {
        i.codigo: (i, de_2025.get(identidad[(2026, i.codigo)]))
        for i in indicadores
        if i.anio_normativo == 2026
    }


def test_una_receta_igual_es_la_misma():
    receta, _ = de_los_dos_anios()["IAAPS-12"]

    assert como_era(receta, receta) == MISMA_RECETA


def test_si_cambia_lo_que_suma_es_otra_receta():
    receta, _ = de_los_dos_anios()["IAAPS-12"]
    con_otro_factor = replace(receta, factor=receta.factor * 10)

    assert como_era(receta, con_otro_factor) == OTRA_RECETA


def test_lo_que_dice_el_catalogo_de_2026_frente_a_2025():
    anios = de_los_dos_anios()

    # La caries: en 2025 se llamaba IAAPS-16, con la misma receta.
    receta, entonces = anios["IAAPS-17"]
    assert (entonces.codigo, como_era(receta, entonces)) == ("IAAPS-16", MISMA_RECETA)
    # Las consultas de morbilidad: el formato de 2026 nombra otras columnas.
    assert como_era(*anios["IAAPS-3"]) == OTRA_RECETA
    # El desarrollo psicomotor no se calculaba en 2025: faltaba juntar la serie A con la P.
    assert como_era(*anios["IAAPS-7"]) == NO_SE_CALCULABA
    # Las hospitalizaciones evitables no existian en 2025.
    assert como_era(*anios["IAAPS-19"]) == NO_EXISTIA
