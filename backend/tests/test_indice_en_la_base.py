# El indice IAAPS armado desde la base: recetas, metas y cifras de cada corte.

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text

from krishna.almacen import repositorios
from krishna.ingesta.catalogo_yaml import leer_catalogo
from krishna.servicio.catalogo import aplicar_catalogo
from krishna.servicio.indice import NO_SE_EVALUA, indice_del_anio
from krishna.servicio.plantillas import anotar
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino.
from test_catalogo import CATALOGO


@pytest.fixture
def cesfam(conexion):
    """El CESFAM con el catalogo del proyecto, que trae sus metas del Ordinario N°255."""
    cesfam_id = conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('117301', 'CESFAM Violeta Parra', 'Servicio de Salud Ñuble') RETURNING id"
    )).scalar()
    aplicar_catalogo(conexion, *leer_catalogo(CATALOGO))
    return cesfam_id


def medir(conexion, cesfam, codigo, mes, numerador, denominador):
    """Una medicion mensual como la dejaria un libro, sin pasar por el libro."""
    definicion_id = conexion.execute(text(
        "SELECT id FROM indicadores.definicion_indicador"
        " WHERE codigo = :codigo AND anio_normativo = 2026 ORDER BY version DESC LIMIT 1"
    ), {"codigo": codigo}).scalar()
    cero = denominador == 0
    repositorios.anotar_medicion(conexion, {
        "definicion": definicion_id,
        "version": 1,
        "establecimiento": cesfam,
        "periodo": repositorios.periodo(conexion, 2026, mes),
        "corte": next(c for c, hasta in ((1, 5), (2, 7), (3, 9), (4, 12)) if mes <= hasta),
        "numerador": Decimal(numerador),
        "denominador": Decimal(denominador),
        "valor": None if cero else Decimal(numerador) * 100 / Decimal(denominador),
        "no_calculable": cero,
        "causa": "El denominador es cero." if cero else None,
        "reemplaza_a": None,
        "motivo_reemplazo": None,
    })


def fila(indice, corte, codigo):
    [encontrada] = [i for i in indice["cortes"][corte - 1]["indicadores"] if i["codigo"] == codigo]
    return encontrada


def test_sin_ninguna_cifra_la_nota_es_todo_el_rango(conexion, cesfam):
    indice = indice_del_anio(conexion, cesfam, 2026)

    primero = indice["cortes"][0]
    assert (primero["minima"], primero["maxima"]) == (0, 100)
    assert primero["tramo"] is None
    # IAAPS-10 se evalua aparte, con su propia rebaja.
    assert "IAAPS-10" not in {i["codigo"] for i in primero["indicadores"]}


def test_los_que_no_entran_dicen_por_que(conexion, cesfam):
    indice = indice_del_anio(conexion, cesfam, 2026)

    assert fila(indice, 1, "IAAPS-11")["estado"] == NO_SE_EVALUA
    assert "no se evalúa" in fila(indice, 1, "IAAPS-11")["por_que_no_se_evalua"]
    assert "línea base" in fila(indice, 1, "IAAPS-16")["por_que_no_se_evalua"]
    assert "línea base" in fila(indice, 1, "IAAPS-19")["por_que_no_se_evalua"]
    # IAAPS-1, la autoevaluacion MAIS, solo en los cortes 3 y 4.
    assert fila(indice, 1, "IAAPS-1")["estado"] == NO_SE_EVALUA
    assert fila(indice, 3, "IAAPS-1")["estado"] != NO_SE_EVALUA


def test_un_corte_completo_se_mide_contra_su_meta(conexion, cesfam):
    """IAAPS-12 con 36 de 40 ingresos precoces de enero a mayo: 90 % contra 94,5 %."""
    for mes, (numerador, denominador) in enumerate([(9, 10), (9, 10), (0, 0), (9, 10), (9, 10)], 1):
        medir(conexion, cesfam, "IAAPS-12", mes, numerador, denominador)

    doce = fila(indice_del_anio(conexion, cesfam, 2026), 1, "IAAPS-12")

    # Marzo sin ingresos no se calcula, pero el libro esta: cuenta como mes cargado.
    assert doce["meses"] == 5
    assert doce["valor"] == 90
    assert doce["esperado"] == Decimal("94.5")
    assert round(doce["cumplido"], 4) == Decimal("0.9524")
    assert doce["estado"] == "con_dato"
    assert doce["puntos"] == doce["peso_del_corte"] * doce["cumplido"]


def test_un_corte_a_medio_cargar_no_da_puntos(conexion, cesfam):
    for mes in (1, 2, 3):
        medir(conexion, cesfam, "IAAPS-12", mes, 10, 10)

    doce = fila(indice_del_anio(conexion, cesfam, 2026), 1, "IAAPS-12")

    assert (doce["meses"], doce["meses_del_corte"]) == (3, 5)
    assert doce["valor"] == 100
    assert doce["estado"] == "incompleto"
    assert doce["puntos"] is None


def test_una_plantilla_cuenta_solo_en_su_corte(conexion, cesfam):
    """La anotacion de mayo es la del corte 1; en julio no se arrastra."""
    _, indicadores, _ = leer_catalogo(CATALOGO)
    [receta] = [i for i in indicadores if i.codigo == "IAAPS-2.1" and i.anio_normativo == 2026]
    respuestas = {p.clave: True for p in receta.plantilla.los_puntos()}
    anotar(conexion, cesfam, "IAAPS-2.1", 2026, 1, respuestas, "Visita", date(2026, 5, 20),
           None, registrado_por="prueba", hoy=date(2026, 10, 19))

    indice = indice_del_anio(conexion, cesfam, 2026)

    assert fila(indice, 1, "IAAPS-2.1")["estado"] == "con_dato"
    assert fila(indice, 1, "IAAPS-2.1")["cumplido"] == 1
    assert fila(indice, 1, "IAAPS-2.1")["meses"] is None
    assert fila(indice, 2, "IAAPS-2.1")["estado"] == "sin_dato"


def test_el_cuarto_corte_no_rebaja(conexion, cesfam):
    indice = indice_del_anio(conexion, cesfam, 2026)

    assert [c["con_rebaja"] for c in indice["cortes"]] == [True, True, True, False]
