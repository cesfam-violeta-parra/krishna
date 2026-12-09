# Cerrar un corte deja fija la ficha de cada indicador: lo que cambie despues —una meta
# corregida, un libro atrasado— no la toca, y la pantalla dice que cambio. Para que lo
# nuevo cuente se cierra de nuevo, con un motivo, y el cierre anterior queda.

from datetime import date
from decimal import Decimal
from io import BytesIO

import pytest
from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from krishna.almacen import cierres as almacen_cierres
from krishna.almacen.auditoria import registros
from krishna.dominio import auditoria as acciones
from krishna.ingesta.fuente_excel import LibroREM
from krishna.servicio.cargas import guardar_libro, procesar_carga
from krishna.servicio.cierres import (
    CierreQueCambio,
    CierreRechazado,
    cerrar_corte,
    historial_de_cierres,
    indice_como_se_ve,
)
from krishna.servicio.exportaciones import exportar_sintesis
from krishna.servicio.metas import poner_meta
from krishna.servicio.sintesis import estado_en_el_corte
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from test_libros import MotorPrestado, abrir, motor  # noqa: F401

# El corte de mayo termina el 31: desde junio se puede cerrar, y es el que se mira.
EN_JUNIO = date(2026, 6, 10)


def cesfam(conexion):
    return conexion.execute(
        text("SELECT id FROM nucleo.establecimiento WHERE codigo_deis = '123456'")
    ).scalar()


def subir(
    motor, ruta  # noqa: F811
):
    carga = guardar_libro(motor, LibroREM(ruta), "pytest")
    procesar_carga(motor, carga["id"], abrir)
    return carga


def poner(conexion, valor, en_lugar_de=None):
    return poner_meta(conexion, cesfam(conexion), "IAAPS-3", 2026, "numero", Decimal(valor),
                      "Ord. de prueba", en_lugar_de, registrado_por="pytest")


def iaaps_3(estado):
    return next(i for i in estado["indicadores"] if i["codigo"] == "IAAPS-3")


@pytest.fixture
def con_marzo(
    conexion, motor, libro_de_prueba  # noqa: F811
):
    """Un libro de marzo procesado y la meta de IAAPS-3 puesta. Devuelve la meta."""
    subir(motor, libro_de_prueba("MARZO"))
    return poner(conexion, "1.3")


def test_un_corte_que_todavia_corre_no_se_cierra(conexion, con_marzo):
    with pytest.raises(CierreRechazado, match="todavía no termina: se puede cerrar desde el 1 de junio de 2026"):
        cerrar_corte(conexion, cesfam(conexion), 2026, 1, date(2026, 5, 20), quien="gestion")


def test_cerrar_deja_fija_la_ficha_de_cada_indicador(conexion, con_marzo):
    cierre = cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="gestion")

    fichas = {f["codigo"]: f for f in almacen_cierres.fichas(conexion, cierre)}
    tres = fichas["IAAPS-3"]
    # Todo el catalogo del año, tambien lo que no se puede calcular.
    assert "IAAPS-18" in fichas and fichas["IAAPS-18"]["valor"] is None
    # La cifra con su meta, su poblacion y su receta. Solo esta marzo de los cinco meses
    # del corte: se cierra igual, y queda dicho que estaba a medio cargar.
    assert tres["valor"] is not None and tres["estado"] == "a_medio_cargar"
    assert (tres["meta_valor"], tres["meta_fuente"], tres["meta_id"]) == (Decimal("1.3"), "Ord. de prueba", con_marzo)
    assert (tres["poblacion_fuente"], tres["poblacion_anio"]) == ("una prueba", 2025)
    assert tres["denominador_de"] == "poblacion_inscrita_validada_anio_anterior"
    assert tres["version_de_la_receta"] is not None and tres["ultima_medicion"] is not None
    assert tres["meses"] == 1 and tres["meses_del_corte"] == 5

    [registro] = registros(conexion, accion=acciones.CORTE_CERRADO)
    assert registro["usuario"] == "gestion"
    assert registro["detalle"]["corte"] == 1 and registro["detalle"]["indicadores"] == len(fichas)


def test_corregir_la_meta_despues_no_cambia_lo_cerrado(conexion, con_marzo):
    cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="gestion")

    poner(conexion, "2.0", en_lugar_de=con_marzo)

    estado = estado_en_el_corte(conexion, cesfam(conexion), EN_JUNIO)
    tres = iaaps_3(estado)
    # Lo que se ve es lo cerrado: la meta de entonces.
    assert tres["meta"]["valor"] == Decimal("1.3")
    # Y se dice que hoy es otra.
    assert {"codigo": "IAAPS-3", "que": "meta", "al_cerrar": Decimal("1.3"), "hoy": Decimal("2.0")} in estado["cierre"]["cambios"]
    # La cifra es la misma: lo que cambio es solo la meta, y la ficha lo dice asi.
    assert tres["hoy"]["que_cambio"] == ["meta"] and tres["hoy"]["meta"] == Decimal("2.0")


def test_un_libro_que_llega_despues_aparece_como_cambio(
    conexion, motor, con_marzo, libro_de_prueba  # noqa: F811
):
    cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="gestion")
    al_cerrar = iaaps_3(estado_en_el_corte(conexion, cesfam(conexion), EN_JUNIO))["valor"]

    subir(motor, libro_de_prueba("ABRIL"))

    estado = estado_en_el_corte(conexion, cesfam(conexion), EN_JUNIO)
    tres = iaaps_3(estado)
    assert tres["valor"] == al_cerrar
    assert tres["hoy"]["valor"] != al_cerrar
    assert ("IAAPS-3", "cifra") in {(c["codigo"], c["que"]) for c in estado["cierre"]["cambios"]}


def test_cerrar_de_nuevo_pide_motivo_y_que_algo_haya_cambiado(conexion, con_marzo):
    primero = cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="gestion")

    with pytest.raises(CierreRechazado, match="No cambió nada"):
        cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="gestion",
                     motivo="Por si acaso", en_lugar_de=primero)

    poner(conexion, "2.0", en_lugar_de=con_marzo)
    with pytest.raises(CierreRechazado, match="hay que decir por qué"):
        cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="gestion", en_lugar_de=primero)

    segundo = cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="gestion",
                           motivo="El Servicio corrigió la meta de IAAPS-3", en_lugar_de=primero)

    historial = historial_de_cierres(conexion, cesfam(conexion), 2026, 1)
    assert [(c["id"], c["vigente"], c["reemplaza_a"]) for c in historial] == [
        (segundo, True, primero), (primero, False, None),
    ]
    estado = estado_en_el_corte(conexion, cesfam(conexion), EN_JUNIO)
    assert iaaps_3(estado)["meta"]["valor"] == Decimal("2.0")
    assert estado["cierre"]["cambios"] == [] and estado["cierre"]["cierres"] == 2
    # El primero sigue diciendo lo que decia.
    assert {f["codigo"]: f for f in almacen_cierres.fichas(conexion, primero)}["IAAPS-3"]["meta_valor"] == Decimal("1.3")


def test_quien_cierra_tiene_que_haber_visto_el_ultimo_cierre(conexion, con_marzo):
    """Dos personas que cierran a la vez: la segunda creia que nadie lo habia cerrado."""
    cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="gestion")

    with pytest.raises(CierreQueCambio):
        cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="admin")


@pytest.mark.parametrize("orden", [
    "UPDATE indicadores.cierre_de_corte SET cerrado_por = 'otro'",
    "DELETE FROM indicadores.cierre_de_corte",
    "UPDATE indicadores.indicador_cerrado SET valor = 0",
    "DELETE FROM indicadores.indicador_cerrado",
    "TRUNCATE indicadores.indicador_cerrado CASCADE",
])
def test_un_cierre_no_se_cambia_ni_se_borra(conexion, con_marzo, orden):
    cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="gestion")

    with pytest.raises(DBAPIError, match="Un corte cerrado no se modifica ni se borra"):
        with conexion.begin_nested():
            conexion.execute(text(orden))


def test_el_indice_muestra_cada_corte_cerrado_o_de_hoy(conexion, con_marzo):
    cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="gestion")

    cortes = {c["corte"]: c for c in indice_como_se_ve(conexion, cesfam(conexion), 2026, EN_JUNIO)["cortes"]}

    assert cortes[1]["cierre"]["cerrado_por"] == "gestion" and cortes[1]["terminado"]
    assert cortes[2]["cierre"] is None and not cortes[2]["terminado"]
    # El corte cerrado trae la nota y sus indicadores como quedaron.
    tres = next(i for i in cortes[1]["indicadores"] if i["codigo"] == "IAAPS-3")
    assert tres["meta"]["valor"] == Decimal("1.3") and tres["peso"] is not None


def test_la_ficha_nombra_la_poblacion_que_regia_al_calcular(conexion, con_marzo):
    """Una poblacion corregida despues no se atribuye a una cifra calculada antes."""
    conexion.execute(text(
        "INSERT INTO nucleo.poblacion_inscrita_validada"
        "  (establecimiento_id, anio, cantidad, fuente, registrado_por, registrado_en, reemplaza_a)"
        " SELECT establecimiento_id, anio, 7350, 'FONASA corregido', 'uig', now() + interval '1 minute', id"
        "   FROM nucleo.poblacion_inscrita_validada WHERE fuente = 'una prueba'"
    ))

    cierre = cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="gestion")

    tres = {f["codigo"]: f for f in almacen_cierres.fichas(conexion, cierre)}["IAAPS-3"]
    assert (tres["poblacion_fuente"], tres["denominador"]) == ("una prueba", 7200)



def test_el_excel_de_un_corte_cerrado_lo_dice(conexion, con_marzo):
    """Un acta tiene que poder decir si sus cifras son las de un cierre o las de hoy."""
    antes = exportar_sintesis(conexion, cesfam(conexion), EN_JUNIO, "xlsx", quien="gestion")
    cerrar_corte(conexion, cesfam(conexion), 2026, 1, EN_JUNIO, quien="gestion")
    despues = exportar_sintesis(conexion, cesfam(conexion), EN_JUNIO, "xlsx", quien="gestion")

    def encabezado(exportacion):
        hoja = load_workbook(BytesIO(exportacion.contenido)).active
        return [hoja.cell(fila, 1).value for fila in range(1, 7)]

    assert any(str(linea).startswith("Corte sin cerrar") for linea in encabezado(antes))
    assert any(str(linea).startswith("Corte cerrado el") and "por gestion" in str(linea) for linea in encabezado(despues))
