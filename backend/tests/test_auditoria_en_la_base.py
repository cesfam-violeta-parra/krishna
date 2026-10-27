# La bitacora de auditoria en la base: se encadena, no se deja cambiar, y si alguien se
# salta eso, la revision lo encuentra (RNF09).

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from krishna.almacen.auditoria import anotar, registros, revisar_la_cadena
from krishna.dominio.auditoria import LIBRO_PROCESADO, LIBRO_SUBIDO, META_PUESTA


def ultimas(conexion, cuantas):
    return conexion.execute(
        text(
            "SELECT posicion, huella, huella_anterior FROM nucleo.registro_auditoria"
            " ORDER BY posicion DESC LIMIT :cuantas"
        ),
        {"cuantas": cuantas},
    ).mappings().all()[::-1]


def test_cada_registro_cuelga_del_anterior(conexion):
    anotar(conexion, "ana", LIBRO_SUBIDO, "carga:1", {"anio": 2026, "mes": 3})
    anotar(conexion, "sistema", LIBRO_PROCESADO, "carga:1", {"publicadas": []})

    primero, segundo = ultimas(conexion, 2)

    assert segundo["posicion"] == primero["posicion"] + 1
    assert segundo["huella_anterior"] == primero["huella"]
    assert revisar_la_cadena(conexion)["primero_alterado"] is None


def test_el_detalle_guarda_cifras_y_fechas(conexion):
    from datetime import date
    from decimal import Decimal

    anotar(conexion, "ana", META_PUESTA, "meta:IAAPS-3/2026", {"valor": Decimal("1.30"), "dia": date(2026, 10, 27)})

    [registro] = registros(conexion, accion=META_PUESTA, limite=1)

    assert registro["detalle"] == {"valor": "1.30", "dia": "2026-10-27"}


@pytest.mark.parametrize(
    "orden",
    [
        "UPDATE nucleo.registro_auditoria SET usuario = 'otro'",
        "DELETE FROM nucleo.registro_auditoria",
        "TRUNCATE nucleo.registro_auditoria",
    ],
)
def test_la_base_no_deja_cambiar_ni_borrar(conexion, orden):
    anotar(conexion, "ana", LIBRO_SUBIDO, "carga:1")

    with pytest.raises(DBAPIError, match="no se modifica ni se borra"):
        with conexion.begin_nested():
            conexion.execute(text(orden))


def _saltandose_la_proteccion(conexion, orden, parametros):
    """Lo que podria hacer el dueño de la base: apagar la proteccion y cambiar algo."""
    conexion.execute(text("ALTER TABLE nucleo.registro_auditoria DISABLE TRIGGER no_se_cambia"))
    conexion.execute(text(orden), parametros)
    conexion.execute(text("ALTER TABLE nucleo.registro_auditoria ENABLE TRIGGER no_se_cambia"))


def test_un_registro_cambiado_rompe_la_cadena(conexion):
    for numero in range(3):
        anotar(conexion, "ana", META_PUESTA, f"meta:{numero}", {"valor": numero})
    del_medio = ultimas(conexion, 3)[1]["posicion"]

    _saltandose_la_proteccion(
        conexion,
        "UPDATE nucleo.registro_auditoria SET usuario = 'otro' WHERE posicion = :posicion",
        {"posicion": del_medio},
    )

    assert revisar_la_cadena(conexion)["primero_alterado"] == del_medio


def test_un_registro_borrado_rompe_la_cadena(conexion):
    for numero in range(3):
        anotar(conexion, "ana", META_PUESTA, f"meta:{numero}", {"valor": numero})
    del_medio = ultimas(conexion, 3)[1]["posicion"]

    _saltandose_la_proteccion(
        conexion,
        "DELETE FROM nucleo.registro_auditoria WHERE posicion = :posicion",
        {"posicion": del_medio},
    )

    # El que seguia queda colgando de una huella que ya no esta.
    assert revisar_la_cadena(conexion)["primero_alterado"] == del_medio + 1


def test_se_filtra_por_accion_y_por_usuario(conexion):
    anotar(conexion, "ana", LIBRO_SUBIDO, "carga:1")
    anotar(conexion, "beto", META_PUESTA, "meta:IAAPS-3/2026")

    de_beto = registros(conexion, usuario="beto")
    subidas = registros(conexion, accion=LIBRO_SUBIDO)

    assert {r["usuario"] for r in de_beto} == {"beto"}
    assert {r["accion"] for r in subidas} == {LIBRO_SUBIDO}
