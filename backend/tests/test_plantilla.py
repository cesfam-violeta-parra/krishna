# Las plantillas de estructura y proceso, sin base de datos.

from datetime import UTC, datetime
from unittest import mock

from krishna.dominio.plantilla import (
    LA_RESPUESTA,
    LISTA,
    SI_O_NO,
    PlantillaDeclarada,
    PuntoDePlantilla,
    ajenas,
    contar,
    problemas_de_la_plantilla,
    sin_responder,
)
from krishna.servicio import plantillas

FARMACOS = PlantillaDeclarada(LISTA, "¿Estaba disponible en la visita?", (
    PuntoDePlantilla("losartan-50", "Losartán 50 mg", "Hipertensión arterial", True),
    PuntoDePlantilla("metformina-1000", "Metformina 1.000 mg XR", "Diabetes", True),
    PuntoDePlantilla("vildagliptina-50", "Vildagliptina 50 mg", "Diabetes", False),
))

MAIS = PlantillaDeclarada(SI_O_NO, "¿Tiene autoevaluación MAIS vigente?")


def test_cuentan_solo_los_puntos_que_entran_al_indice():
    """Vildagliptina se revisa en la visita, pero no es trazador: no entra."""
    respuestas = {"losartan-50": True, "metformina-1000": False, "vildagliptina-50": True}

    assert contar(FARMACOS, respuestas) == (1, 2)


def test_una_pregunta_de_si_o_no_es_una_lista_de_un_punto():
    assert contar(MAIS, {LA_RESPUESTA: True}) == (1, 1)
    assert contar(MAIS, {LA_RESPUESTA: False}) == (0, 1)


def test_un_punto_que_cuenta_sin_responder_no_es_un_no():
    """Si no se sabe, no hay cifra: se dice cual falta."""
    assert sin_responder(FARMACOS, {"losartan-50": True}) == ["Metformina 1.000 mg XR"]
    assert sin_responder(FARMACOS, {"losartan-50": True, "metformina-1000": False}) == []
    assert sin_responder(MAIS, {}) == [MAIS.pregunta]


def test_una_respuesta_que_la_plantilla_no_tiene_se_nota():
    assert ajenas(FARMACOS, {"losartan-50": True, "paracetamol": True}) == ["paracetamol"]


def test_una_plantilla_mal_escrita_dice_por_que():
    assert problemas_de_la_plantilla(FARMACOS) == []
    assert problemas_de_la_plantilla(MAIS) == []
    repetida = PlantillaDeclarada(LISTA, "¿?", (PuntoDePlantilla("a", "A"), PuntoDePlantilla("a", "B")))
    ninguno = PlantillaDeclarada(LISTA, "¿?", (PuntoDePlantilla("a", "A", cuenta=False),))
    assert any("misma clave" in p for p in problemas_de_la_plantilla(repetida))
    assert any("ningun punto cuenta" in p for p in problemas_de_la_plantilla(ninguno))
    assert any("no lleva puntos" in p for p in problemas_de_la_plantilla(
        PlantillaDeclarada(SI_O_NO, "¿?", FARMACOS.puntos)
    ))


def test_hoy_es_el_dia_de_chile_y_no_el_del_servidor():
    """A las 23:30 del 19 de octubre en Chile, en UTC ya es 20: hoy sigue siendo 19."""
    noche_en_utc = datetime(2026, 10, 20, 2, 30, tzinfo=UTC)
    with mock.patch.object(plantillas, "datetime") as reloj:
        reloj.now.side_effect = lambda zona: noche_en_utc.astimezone(zona)
        assert plantillas.hoy_en_chile().isoformat() == "2026-10-19"
