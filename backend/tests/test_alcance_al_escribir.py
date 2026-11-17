# El alcance por unidad en las rutas que escriben sobre un indicador (RN7). Hoy ninguno de
# los roles que ven solo su unidad puede escribir, asi que la prueba le presta el permiso al
# referente: si alguna vez un rol asi lo tuviera, seguiria limitado a lo de su unidad.

from krishna.dominio.acceso import PERMISOS_DEL_ROL, PONER_METAS, REFERENTE
from krishna.servicio.alcance import DE_OTRA_UNIDAD as FUERA_DE_SU_ALCANCE
# tests/ no es un paquete: pytest pone esa carpeta en el camino. Los fixtures vienen de alla.
from test_alcance_por_unidad import DE_OTRA_UNIDAD, con_libro, entrar, referente  # noqa: F401
from test_libros import motor  # noqa: F401
from test_rutas_protegidas import principal  # noqa: F401


def test_si_un_referente_pusiera_metas_seguiria_limitado_a_su_unidad(
    principal, referente, con_libro, monkeypatch  # noqa: F811
):
    monkeypatch.setitem(PERMISOS_DEL_ROL, REFERENTE, PERMISOS_DEL_ROL[REFERENTE] | {PONER_METAS})

    ajena = entrar(principal, referente).post(
        f"/establecimientos/{con_libro}/metas/{DE_OTRA_UNIDAD}",
        json={"anio_normativo": 2026, "clase": "numero", "valor": "1.2", "fuente": "Ordinario de prueba"},
    )

    assert (ajena.status_code, ajena.json()["detail"]) == (403, FUERA_DE_SU_ALCANCE)
