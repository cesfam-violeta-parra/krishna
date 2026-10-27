# Las reglas del cierre de un corte, sin base de datos: desde cuando se puede cerrar,
# cuando no, y que cuenta como un cambio despues de cerrarlo.

from datetime import date
from decimal import Decimal

import pytest

from krishna.dominio.cierre import (
    CambioDesdeElCierre,
    cambios_desde_el_cierre,
    desde_cuando_se_puede_cerrar,
    por_que_no_se_puede_cerrar,
)


def indicador(codigo="IAAPS-3", valor="1.10", estado="bajo", meta_clase="numero", meta_valor="1.30"):
    return {
        "codigo": codigo,
        "valor": None if valor is None else Decimal(valor),
        "estado": estado,
        "meta_clase": meta_clase,
        "meta_valor": None if meta_valor is None else Decimal(meta_valor),
    }


@pytest.mark.parametrize("corte, desde", [
    (1, date(2026, 6, 1)),
    (2, date(2026, 8, 1)),
    (3, date(2026, 10, 1)),
    (4, date(2027, 1, 1)),
])
def test_un_corte_se_puede_cerrar_desde_el_dia_siguiente_a_su_ultimo_mes(corte, desde):
    assert desde_cuando_se_puede_cerrar(2026, corte) == desde


def test_un_corte_que_todavia_corre_no_se_cierra():
    razon = por_que_no_se_puede_cerrar(date(2026, 7, 31), 2026, 2, False, None, [])
    assert razon == "El corte de julio 2026 todavía no termina: se puede cerrar desde el 1 de agosto de 2026."
    assert por_que_no_se_puede_cerrar(date(2026, 8, 1), 2026, 2, False, None, []) is None


def test_cerrar_de_nuevo_pide_motivo():
    cambio = [CambioDesdeElCierre("IAAPS-3", "cifra", Decimal(1), Decimal(2))]
    assert "hay que decir por qué" in por_que_no_se_puede_cerrar(date(2026, 8, 1), 2026, 2, True, "  ", cambio)
    assert por_que_no_se_puede_cerrar(date(2026, 8, 1), 2026, 2, True, "Llegó el libro de julio", cambio) is None


def test_cerrar_de_nuevo_sin_que_nada_haya_cambiado_no_sirve():
    razon = por_que_no_se_puede_cerrar(date(2026, 8, 1), 2026, 2, True, "Por si acaso", [])
    assert razon == "No cambió nada desde que se cerró: no hay nada que cerrar de nuevo."


def test_lo_mismo_no_es_un_cambio():
    assert cambios_desde_el_cierre([indicador()], [indicador()]) == []


def test_una_diferencia_en_el_decimo_decimal_no_es_un_cambio():
    """La misma division guardada y vuelta a hacer no tiene por que dar los mismos 28 digitos."""
    hoy = indicador(valor="1.100000000000000000000000001")
    assert cambios_desde_el_cierre([indicador()], [hoy]) == []


def test_cambian_la_cifra_el_estado_y_la_meta():
    hoy = indicador(valor="1.35", estado="alcanza", meta_valor="1.20")
    assert cambios_desde_el_cierre([indicador()], [hoy]) == [
        CambioDesdeElCierre("IAAPS-3", "cifra", Decimal("1.10"), Decimal("1.35")),
        CambioDesdeElCierre("IAAPS-3", "estado", "bajo", "alcanza"),
        CambioDesdeElCierre("IAAPS-3", "meta", Decimal("1.30"), Decimal("1.20")),
    ]


def test_una_cifra_que_aparece_despues_es_un_cambio():
    """IAAPS-18 cerro sin cifra porque faltaba el libro P; hoy la tiene."""
    al_cerrar = indicador("IAAPS-18", valor=None, estado="sin_dato")
    hoy = indicador("IAAPS-18", valor="62.44", estado="bajo")
    assert [c.que for c in cambios_desde_el_cierre([al_cerrar], [hoy])] == ["cifra", "estado"]


def test_un_indicador_nuevo_o_quitado_del_catalogo_es_un_cambio():
    cambios = cambios_desde_el_cierre([indicador("IAAPS-3")], [indicador("IAAPS-4")])
    assert [(c.codigo, c.que) for c in cambios] == [("IAAPS-3", "quitado"), ("IAAPS-4", "nuevo")]
