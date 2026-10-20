# Las plantillas de estructura y proceso anotadas en la base: IAAPS-1, 2.1 y 2.2.

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text

from krishna.almacen import consultas
from krishna.almacen import plantilla as almacen
from krishna.dominio.plantilla import LA_RESPUESTA
from krishna.ingesta.catalogo_yaml import leer_catalogo
from krishna.servicio.catalogo import aplicar_catalogo
from krishna.servicio.plantillas import (
    NoExiste,
    PlantillaQueCambio,
    PlantillaRechazada,
    anotar,
    plantillas_del_anio,
)
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino.
from test_catalogo import CATALOGO

VISITA = date(2026, 5, 20)
HOY = date(2026, 10, 19)


@pytest.fixture
def cesfam(conexion):
    """El CESFAM, con el catalogo del proyecto cargado."""
    cesfam_id = conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('123456', 'CESFAM DE PRUEBA', 'Servicio de Salud de prueba') RETURNING id"
    )).scalar()
    aplicar_catalogo(conexion, *leer_catalogo(CATALOGO))
    return cesfam_id


def farmacos():
    _, indicadores, _ = leer_catalogo(CATALOGO)
    [receta] = [i for i in indicadores if i.codigo == "IAAPS-2.2" and i.anio_normativo == 2026]
    return receta.plantilla.puntos


def todos_disponibles_menos(*faltantes):
    return {p.clave: p.clave not in faltantes for p in farmacos()}


def anotar_22(conexion, cesfam, respuestas, corte=1, fuente="Visita de supervisión", en_lugar_de=None):
    return anotar(conexion, cesfam, "IAAPS-2.2", 2026, corte, respuestas, fuente, VISITA,
                  en_lugar_de, registrado_por="prueba", hoy=HOY)


def medicion(conexion, medicion_id):
    return conexion.execute(text(
        "SELECT m.numerador, m.denominador, m.valor, m.corte, p.mes, m.registro_de_plantilla_id,"
        "       m.carga_id, m.reemplaza_a"
        "  FROM indicadores.medicion m JOIN nucleo.periodo p ON p.id = m.periodo_id"
        " WHERE m.id = :id"
    ), {"id": medicion_id}).mappings().one()


def test_once_de_doce_trazadores_es_un_91_por_ciento(conexion, cesfam):
    """Falta un trazador y uno que no cuenta: este ultimo no cambia nada."""
    anotada = anotar_22(conexion, cesfam, todos_disponibles_menos("losartan-50", "vildagliptina-50"))

    calculada = medicion(conexion, anotada["medicion"])
    assert (calculada["numerador"], calculada["denominador"]) == (11, 12)
    assert round(calculada["valor"], 2) == Decimal("91.67")
    assert (calculada["corte"], calculada["mes"]) == (1, 5)
    assert calculada["registro_de_plantilla_id"] == anotada["registro"]
    assert calculada["carga_id"] is None


def test_la_medicion_de_una_plantilla_se_ve_como_las_demas(conexion, cesfam):
    anotar_22(conexion, cesfam, todos_disponibles_menos())

    [vista] = consultas.mediciones_vigentes(conexion, "IAAPS-2.2")
    assert vista["valor"] == 100


def test_una_pregunta_de_si_o_no_vale_cien_o_cero(conexion, cesfam):
    si = anotar(conexion, cesfam, "IAAPS-2.1", 2026, 1, {LA_RESPUESTA: True}, "Visita", VISITA, None, registrado_por="prueba", hoy=HOY)
    no = anotar(conexion, cesfam, "IAAPS-2.1", 2026, 2, {LA_RESPUESTA: False}, "Visita", VISITA, None, registrado_por="prueba", hoy=HOY)

    assert medicion(conexion, si["medicion"])["valor"] == 100
    assert medicion(conexion, no["medicion"])["valor"] == 0
    assert medicion(conexion, no["medicion"])["mes"] == 7


def test_otra_anotacion_del_mismo_corte_reemplaza_a_la_anterior_y_esa_queda(conexion, cesfam):
    primera = anotar_22(conexion, cesfam, todos_disponibles_menos("losartan-50"))

    segunda = anotar_22(conexion, cesfam, todos_disponibles_menos(), fuente="Visita corregida",
                        en_lugar_de=primera["registro"])

    assert almacen.vigente(conexion, cesfam, "IAAPS-2.2", 2026, 1)["id"] == segunda["registro"]
    assert medicion(conexion, segunda["medicion"])["reemplaza_a"] == primera["medicion"]
    [vista] = consultas.mediciones_vigentes(conexion, "IAAPS-2.2")
    assert vista["valor"] == 100
    assert len(almacen.historial(conexion, cesfam, "IAAPS-2.2", 2026, 1)) == 2


def test_un_trazador_sin_responder_no_se_toma_como_un_no(conexion, cesfam):
    incompletas = todos_disponibles_menos()
    del incompletas["losartan-50"]
    del incompletas["vildagliptina-50"]   # este no cuenta: puede faltar

    with pytest.raises(PlantillaRechazada, match="Falta responder: Losartán"):
        anotar_22(conexion, cesfam, incompletas)


def test_iaaps_1_no_se_anota_en_los_cortes_que_no_evalua(conexion, cesfam):
    with pytest.raises(PlantillaRechazada, match="no se evalúa en el corte 1"):
        anotar(conexion, cesfam, "IAAPS-1", 2026, 1, {LA_RESPUESTA: True}, "MAIS", VISITA, None, registrado_por="prueba", hoy=HOY)


def test_sin_documento_o_con_una_fecha_futura_no_se_anota(conexion, cesfam):
    with pytest.raises(PlantillaRechazada, match="Falta el documento"):
        anotar_22(conexion, cesfam, todos_disponibles_menos(), fuente="  ")
    with pytest.raises(PlantillaRechazada, match="posterior a hoy"):
        anotar(conexion, cesfam, "IAAPS-2.1", 2026, 1, {LA_RESPUESTA: True}, "Visita",
               date(2026, 12, 1), None, registrado_por="prueba", hoy=HOY)


def test_no_se_reemplaza_una_anotacion_que_no_se_vio(conexion, cesfam):
    las_dos_vieron = anotar_22(conexion, cesfam, todos_disponibles_menos())["registro"]
    anotar_22(conexion, cesfam, todos_disponibles_menos("losartan-50"), en_lugar_de=las_dos_vieron)

    with pytest.raises(PlantillaQueCambio):
        anotar_22(conexion, cesfam, todos_disponibles_menos("metformina-1000-xr"), en_lugar_de=las_dos_vieron)


def test_un_indicador_del_rem_no_se_anota_en_una_plantilla(conexion, cesfam):
    with pytest.raises(PlantillaRechazada, match="sale del REM"):
        anotar(conexion, cesfam, "IAAPS-3", 2026, 1, {}, "x", VISITA, None, registrado_por="prueba", hoy=HOY)
    with pytest.raises(NoExiste):
        anotar(conexion, cesfam, "IAAPS-99", 2026, 1, {}, "x", VISITA, None, registrado_por="prueba", hoy=HOY)


def test_la_ficha_dice_que_sale_de_una_plantilla_y_de_cual(conexion, cesfam):
    anotada = anotar_22(conexion, cesfam, todos_disponibles_menos())

    ficha = consultas.ficha_de_medicion(conexion, anotada["medicion"])

    assert ficha["de_plantilla"] is True
    assert ficha["registro_de_plantilla_id"] == anotada["registro"]
    [fila] = [f for f in consultas.catalogo_con_su_ultima_medicion(conexion) if f["codigo"] == "IAAPS-1"]
    assert fila["de_plantilla"] is True and fila["medicion"] is None


def test_la_pantalla_recibe_cada_plantilla_con_lo_anotado_por_corte(conexion, cesfam):
    anotar_22(conexion, cesfam, todos_disponibles_menos("losartan-50"))

    por_codigo = {p["codigo"]: p for p in plantillas_del_anio(conexion, cesfam, 2026)}

    assert set(por_codigo) == {"IAAPS-1", "IAAPS-2.1", "IAAPS-2.2"}
    assert por_codigo["IAAPS-1"]["cortes"] == [3, 4]
    assert por_codigo["IAAPS-2.1"]["plantilla"]["puntos"][0]["clave"] == LA_RESPUESTA
    del_corte = por_codigo["IAAPS-2.2"]["anotaciones"][1]
    assert (del_corte["numerador"], del_corte["denominador"]) == (11, 12)
    assert por_codigo["IAAPS-2.1"]["anotaciones"] == {}
