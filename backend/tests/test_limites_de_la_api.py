# Lo que la API responde a un pedido con datos imposibles: un mensaje que se entiende, y
# nunca «error del servidor».

import pytest
from sqlalchemy import text

from krishna.dominio.acceso import ADMINISTRADOR, INFORMACION_PARA_LA_GESTION
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino. principal y usuarios son fixtures de alla.
from test_rutas_protegidas import con_sesion, principal, usuarios  # noqa: F401


@pytest.fixture
def cesfam(conexion):
    return conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('123456', 'CESFAM DE PRUEBA', 'Servicio de Salud de prueba') RETURNING id"
    )).scalar()


def poblacion(cantidad=100, anio=2025, desde=20):
    return {
        "anio": anio,
        "fuente": "FONASA",
        "en_lugar_de": None,
        "tramos": [{"sexo": "hombres", "desde": desde, "hasta": 24, "cantidad": cantidad}],
    }


def test_un_numero_enorme_en_la_poblacion_se_explica(
    principal, usuarios, cesfam  # noqa: F811
):
    """Un dedo pegado al teclado: antes la base no lo podia guardar y respondia 500."""
    cliente = con_sesion(principal, INFORMACION_PARA_LA_GESTION)

    respuesta = cliente.post(f"/establecimientos/{cesfam}/poblacion", json=poblacion(cantidad=99_999_999_999_999))

    assert respuesta.status_code == 422
    assert "más de lo que puede ser" in respuesta.json()["detail"]


def test_un_año_imposible_no_es_un_conflicto_de_edicion(
    principal, usuarios, cesfam  # noqa: F811
):
    cliente = con_sesion(principal, INFORMACION_PARA_LA_GESTION)

    respuesta = cliente.post(f"/establecimientos/{cesfam}/poblacion", json=poblacion(anio=1800))

    assert respuesta.status_code == 422
    assert "entre 2000 y 2100" in respuesta.json()["detail"]


def test_un_año_imposible_al_cerrar_un_corte_se_explica(
    principal, usuarios, cesfam  # noqa: F811
):
    """Con treinta digitos no se podia calcular desde cuando se cierra, y respondia 500."""
    cliente = con_sesion(principal, ADMINISTRADOR)

    respuesta = cliente.post(f"/establecimientos/{cesfam}/indice/{'9' * 30}/cortes/1/cierre", json={})

    assert respuesta.status_code == 422
    assert "entre 2000 y 2100" in respuesta.json()["detail"]
