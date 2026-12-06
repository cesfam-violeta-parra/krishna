# La proyeccion con libros cargados: lo que se acumula se lleva a los doce meses, una
# proporcion y una foto quedan como estan, y de un año terminado no se proyecta nada.

from datetime import date
from decimal import Decimal

from sqlalchemy import text

from krishna.ingesta.fuente_excel import LibroREM
from krishna.servicio.cargas import guardar_libro, procesar_carga
from krishna.servicio.metas import poner_meta
from krishna.servicio.proyeccion import proyeccion_del_anio
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from test_libros import MotorPrestado, abrir, motor  # noqa: F401

A_FINES_DE_OCTUBRE = date(2026, 10, 27)


def cesfam(conexion):
    return conexion.execute(
        text("SELECT id FROM nucleo.establecimiento WHERE codigo_deis = '123456'")
    ).scalar()


def subir(
    motor, ruta  # noqa: F811
):
    carga = guardar_libro(motor, LibroREM(ruta), "pytest")
    procesar_carga(motor, carga["id"], abrir)


def de(proyeccion, codigo):
    return next(i for i in proyeccion["indicadores"] if i["codigo"] == codigo)


def test_lo_que_se_acumula_se_proyecta_a_diciembre(
    conexion, motor, libro_de_prueba  # noqa: F811
):
    subir(motor, libro_de_prueba("MARZO"))
    subir(motor, libro_de_prueba("ABRIL"))
    poner_meta(conexion, cesfam(conexion), "IAAPS-3", 2026, "numero", Decimal("1.3"), "Ord. de prueba", None,
               registrado_por="pytest")

    proyeccion = proyeccion_del_anio(conexion, cesfam(conexion), A_FINES_DE_OCTUBRE)
    tres = de(proyeccion, "IAAPS-3")

    # IAAPS-3 divide por la poblacion inscrita: con dos meses cargados, al cierre es seis
    # veces lo que lleva.
    assert tres["clase"] == "acumula" and tres["meses"] == 2 and tres["ultimo_mes"] == 4
    assert round(tres["al_cierre"], 10) == round(tres["valor_hoy"] * 6, 10)
    assert tres["meta"] == Decimal("1.3") and tres["brecha"] == tres["al_cierre"] - Decimal("1.3")
    assert tres["estado"] == "en_riesgo"
    assert proyeccion["hasta_mes"] == 4 and proyeccion["termino"] is False


def test_una_proporcion_queda_como_esta(
    conexion, motor, libro_de_prueba  # noqa: F811
):
    subir(motor, libro_de_prueba("MARZO"))

    doce = de(proyeccion_del_anio(conexion, cesfam(conexion), A_FINES_DE_OCTUBRE), "IAAPS-12")

    assert doce["clase"] == "proporcion"
    assert doce["al_cierre"] == doce["valor_hoy"]
    # Sin meta del CESFAM se proyecta igual, pero no se dice si llega.
    assert doce["estado"] == "sin_meta"


def test_una_foto_de_la_serie_p_queda_como_la_mas_reciente(
    conexion, motor, libro_p_de_prueba  # noqa: F811
):
    subir(motor, libro_p_de_prueba("JUNIO", normal=1, total=2))

    dieciocho = de(proyeccion_del_anio(conexion, cesfam(conexion), A_FINES_DE_OCTUBRE), "IAAPS-18")

    assert (dieciocho["clase"], dieciocho["valor_hoy"], dieciocho["al_cierre"]) == ("foto", 50, 50)


def test_las_plantillas_y_los_que_no_se_calculan_no_se_proyectan(
    conexion, motor  # noqa: F811
):
    codigos = {i["codigo"] for i in proyeccion_del_anio(conexion, cesfam(conexion), A_FINES_DE_OCTUBRE)["indicadores"]}

    assert "IAAPS-1" not in codigos      # plantilla
    assert "IAAPS-10" not in codigos     # sin receta: sale del registro GES


def test_de_un_año_terminado_no_se_proyecta_nada(
    conexion, motor  # noqa: F811
):
    """En enero de 2027, sin catalogo de 2027, se mira 2026: su cierre ya esta medido."""
    proyeccion = proyeccion_del_anio(conexion, cesfam(conexion), date(2027, 1, 15))

    assert proyeccion == {"anio": 2026, "termino": True, "hasta_mes": None, "indicadores": []}
