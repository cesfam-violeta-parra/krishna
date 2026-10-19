# La poblacion por sexo y edad guardada en la base: un documento con sus tramos, que se
# reemplaza entero y deja el anterior.

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from krishna.almacen import poblacion as almacen
from krishna.dominio.poblacion import HOMBRES, MUJERES, Tramo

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
