# La poblacion por sexo y edad guardada en la base: un documento con sus tramos, que se
# reemplaza entero y deja el anterior.

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from krishna.almacen import poblacion as almacen
from krishna.dominio.poblacion import HOMBRES, MUJERES, Tramo
from krishna.servicio.poblacion import (
    NoExiste,
    PoblacionQueCambio,
    PoblacionRechazada,
    poner_poblacion,
)

TRAMOS = [
    Tramo(HOMBRES, 0, 19, 1000),
    Tramo(HOMBRES, 20, 64, 2500),
    Tramo(HOMBRES, 65, None, 500),
    Tramo(MUJERES, 0, 19, 1100),
    Tramo(MUJERES, 20, 64, 2600),
    Tramo(MUJERES, 65, None, 700),
]


@pytest.fixture
def cesfam(conexion):
    return conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('123456', 'CESFAM DE PRUEBA', 'Servicio de Salud de prueba') RETURNING id"
    )).scalar()


def test_un_documento_se_guarda_con_sus_tramos(conexion, cesfam):
    almacen.guardar(conexion, cesfam, 2025, TRAMOS, "FONASA, corte de prueba", "pytest", None)

    guardado = almacen.vigente(conexion, cesfam, 2025)

    assert guardado["fuente"] == "FONASA, corte de prueba"
    assert sorted(guardado["tramos"], key=lambda t: (t.sexo, t.desde)) == sorted(
        TRAMOS, key=lambda t: (t.sexo, t.desde)
    )
    assert almacen.vigente(conexion, cesfam, 2024) is None


def test_otro_documento_reemplaza_al_anterior_y_el_anterior_queda(conexion, cesfam):
    primero = almacen.guardar(conexion, cesfam, 2025, TRAMOS, "corte de junio", "pytest", None)
    corregidos = [Tramo(t.sexo, t.desde, t.hasta, t.cantidad + 1) for t in TRAMOS]

    segundo = almacen.guardar(conexion, cesfam, 2025, corregidos, "corte de agosto", "pytest", primero)

    assert almacen.vigente(conexion, cesfam, 2025)["id"] == segundo
    historial = almacen.historial(conexion, cesfam, 2025)
    assert [(h["id"], h["vigente"], h["total"]) for h in historial] == [
        (segundo, True, 8406),
        (primero, False, 8400),
    ]
    assert len(almacen.tramos_de(conexion, primero)) == len(TRAMOS)


def test_nunca_hay_dos_documentos_vigentes(conexion, cesfam):
    """Dos que guardan a la vez habiendo visto lo mismo: la base deja pasar a uno."""
    primero = almacen.guardar(conexion, cesfam, 2025, TRAMOS, "uno", "pytest", None)
    almacen.guardar(conexion, cesfam, 2025, TRAMOS, "dos", "pytest", primero)

    with pytest.raises(IntegrityError), conexion.begin_nested():
        almacen.guardar(conexion, cesfam, 2025, TRAMOS, "otra primera", "pytest", None)
    with pytest.raises(IntegrityError), conexion.begin_nested():
        almacen.guardar(conexion, cesfam, 2025, TRAMOS, "otro reemplazo", "pytest", primero)


def test_un_documento_sin_fuente_no_entra(conexion, cesfam):
    with pytest.raises(IntegrityError), conexion.begin_nested():
        almacen.guardar(conexion, cesfam, 2025, TRAMOS, "   ", "pytest", None)


# ---------------------------------------------------------------------------
# Puesta desde la pantalla: las reglas del servicio.
# ---------------------------------------------------------------------------

def poner(conexion, cesfam, tramos=TRAMOS, fuente="FONASA, corte 2025", en_lugar_de=None):
    return poner_poblacion(conexion, cesfam, 2025, tramos, fuente, en_lugar_de, registrado_por="gestora")


def test_la_pantalla_guarda_un_documento_y_lo_reemplaza_despues(conexion, cesfam):
    primero = poner(conexion, cesfam)
    corregidos = [Tramo(t.sexo, t.desde, t.hasta, t.cantidad + 10) for t in TRAMOS]

    segundo = poner(conexion, cesfam, corregidos, "FONASA, corte 2025 corregido", primero)

    vigente = almacen.vigente(conexion, cesfam, 2025)
    assert vigente["id"] == segundo
    # Queda a nombre de quien lo puso.
    assert vigente["registrado_por"] == "gestora"


def test_sin_documento_no_se_guarda(conexion, cesfam):
    with pytest.raises(PoblacionRechazada, match="documento"):
        poner(conexion, cesfam, fuente="  ")


def test_un_año_imposible_dice_eso_y_no_que_otro_la_cambio(conexion, cesfam):
    """Antes la base lo rechazaba y se respondia «la población cambió mientras la editabas»."""
    with pytest.raises(PoblacionRechazada, match="entre 2000 y 2100") as rechazo:
        poner_poblacion(conexion, cesfam, 1800, TRAMOS, "FONASA", None, registrado_por="prueba")

    assert not isinstance(rechazo.value, PoblacionQueCambio)


def test_unos_tramos_que_se_pisan_no_se_guardan(conexion, cesfam):
    pisados = TRAMOS + [Tramo(HOMBRES, 30, 39, 10)]

    with pytest.raises(PoblacionRechazada, match="se pisa"):
        poner(conexion, cesfam, pisados)


def test_no_se_reemplaza_una_poblacion_que_no_se_vio(conexion, cesfam):
    """Dos abrieron la misma. La segunda que guarda se entera, no pisa."""
    las_dos_vieron = poner(conexion, cesfam)
    poner(conexion, cesfam, fuente="la primera que guardo", en_lugar_de=las_dos_vieron)

    with pytest.raises(PoblacionQueCambio):
        poner(conexion, cesfam, fuente="la segunda", en_lugar_de=las_dos_vieron)

    assert almacen.vigente(conexion, cesfam, 2025)["fuente"] == "la primera que guardo"


def test_lo_que_ya_rige_no_se_guarda_otra_vez(conexion, cesfam):
    vigente = poner(conexion, cesfam)

    with pytest.raises(PoblacionRechazada, match="igual"):
        poner(conexion, cesfam, list(reversed(TRAMOS)), en_lugar_de=vigente)


def test_no_hay_poblacion_para_un_establecimiento_que_no_existe(conexion, cesfam):
    with pytest.raises(NoExiste):
        poner_poblacion(conexion, cesfam + 1000, 2025, TRAMOS, "FONASA", None, registrado_por="prueba")
