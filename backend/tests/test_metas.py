# Las metas puestas a mano desde la pantalla.
#
# Corren sobre el catalogo del proyecto cargado en la base de pruebas, con el CESFAM
# del Ord. N°255: las reglas dependen de lo que dice cada indicador, como hacia donde
# se cumple, y de la meta que ya puso el oficio.

from decimal import Decimal

import pytest
from sqlalchemy import text

from krishna.almacen import consultas
from krishna.ingesta.catalogo_yaml import leer_catalogo
from krishna.servicio import metas as servicio_metas
from krishna.servicio.catalogo import aplicar_catalogo
from krishna.servicio.metas import (
    MetaQueCambio,
    MetaRechazada,
    NoExiste,
    como_se_responde,
    poner_meta,
)
# tests/ no es un paquete, asi que el import va sin prefijo: pytest pone esa carpeta
# en el camino.
from test_catalogo import CATALOGO


@pytest.fixture
def cesfam(conexion):
    """El CESFAM del oficio, con el catalogo del proyecto y sus metas ya cargados."""
    cesfam_id = conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('117301', 'CESFAM Violeta Parra', 'Servicio de Salud Ñuble') RETURNING id"
    )).scalar()
    aplicar_catalogo(conexion, *leer_catalogo(CATALOGO))
    return cesfam_id


def la_de(conexion, cesfam, codigo, anio=2026):
    """El indicador de un año como lo lista el servicio, con su meta vigente."""
    [fila] = [
        f for f in consultas.metas_del_establecimiento(conexion, cesfam)
        if f["codigo"] == codigo and f["anio_normativo"] == anio
    ]
    return como_se_responde(fila)


def id_vigente(conexion, cesfam, codigo):
    meta = la_de(conexion, cesfam, codigo)["meta"]
    return meta["id"] if meta else None


def poner(conexion, cesfam, en_lugar_de, codigo="IAAPS-3", clase="numero",
          valor=Decimal("1.20"), fuente="Ord. N°312"):
    return poner_meta(conexion, cesfam, codigo, 2026, clase, valor, fuente, en_lugar_de,
                      registrado_por="gestora")


def test_la_meta_puesta_a_mano_reemplaza_a_la_del_oficio_y_esa_queda(conexion, cesfam):
    del_oficio = la_de(conexion, cesfam, "IAAPS-3")["meta"]

    poner(conexion, cesfam, del_oficio["id"])

    ahora = la_de(conexion, cesfam, "IAAPS-3")
    assert ahora["meta"]["valor"] == Decimal("1.20")
    assert ahora["meta"]["origen"] == "pantalla"
    assert ahora["meta"]["fuente"] == "Ord. N°312"
    assert ahora["anteriores"] == 1
    historial = consultas.historial_de_meta(conexion, cesfam, "IAAPS-3", 2026)
    assert [(h["valor"], h["vigente"]) for h in historial] == [
        (Decimal("1.20"), True),
        (Decimal("1.00"), False),
    ]
    assert historial[0]["reemplaza_a"] == del_oficio["id"]


def test_la_lista_trae_el_catalogo_entero_tenga_o_no_meta(conexion, cesfam):
    """Un indicador sin meta tiene que aparecer: es justo al que hay que ponersela."""
    _, indicadores, metas = leer_catalogo(CATALOGO)

    filas = [como_se_responde(f) for f in consultas.metas_del_establecimiento(conexion, cesfam)]

    assert {f["codigo"] for f in filas} == {i.codigo for i in indicadores}
    con_meta = {f["codigo"] for f in filas if f["meta"] is not None}
    assert con_meta == {m.codigo for m in metas} & {i.codigo for i in indicadores}


def test_sin_el_documento_no_se_guarda(conexion, cesfam):
    with pytest.raises(MetaRechazada, match="documento"):
        poner(conexion, cesfam, id_vigente(conexion, cesfam, "IAAPS-3"), fuente="   ")


def test_un_indicador_que_no_dice_hacia_donde_se_cumple_no_recibe_un_numero(conexion, cesfam):
    """IAAPS-16 es linea base: puede pasar a «no aplica», pero no a un numero."""
    anterior = id_vigente(conexion, cesfam, "IAAPS-16")

    with pytest.raises(MetaRechazada, match="sentido"):
        poner(conexion, cesfam, anterior, codigo="IAAPS-16", valor=Decimal("50"))

    poner(conexion, cesfam, anterior, codigo="IAAPS-16", clase="no_aplica", valor=None)
    assert la_de(conexion, cesfam, "IAAPS-16")["meta"]["clase"] == "no_aplica"


def test_lo_que_ya_rige_no_se_guarda_otra_vez(conexion, cesfam):
    del_oficio = la_de(conexion, cesfam, "IAAPS-3")["meta"]

    with pytest.raises(MetaRechazada, match="igual"):
        poner(conexion, cesfam, del_oficio["id"], valor=Decimal("1"), fuente=del_oficio["fuente"])


def test_no_se_reemplaza_una_meta_que_no_se_vio(conexion, cesfam):
    """Dos personas abrieron la misma meta. La segunda que guarda se entera, no pisa."""
    las_dos_vieron = id_vigente(conexion, cesfam, "IAAPS-3")
    poner(conexion, cesfam, las_dos_vieron, valor=Decimal("1.20"))

    with pytest.raises(MetaQueCambio):
        poner(conexion, cesfam, las_dos_vieron, valor=Decimal("1.30"))

    assert la_de(conexion, cesfam, "IAAPS-3")["meta"]["valor"] == Decimal("1.20")


def test_si_otro_guarda_justo_entre_medio_la_base_lo_ataja(conexion, cesfam, monkeypatch):
    """La revision previa no alcanza a ver al otro: lo ataja la base, y nada se rompe."""
    las_dos_vieron = id_vigente(conexion, cesfam, "IAAPS-3")
    lo_que_vio = servicio_metas.almacen.metas_guardadas(conexion, cesfam, 2026)
    poner(conexion, cesfam, las_dos_vieron, valor=Decimal("1.20"))
    monkeypatch.setattr(
        servicio_metas.almacen, "metas_guardadas", lambda *_argumentos: lo_que_vio
    )

    with pytest.raises(MetaQueCambio):
        poner(conexion, cesfam, las_dos_vieron, valor=Decimal("1.30"))

    monkeypatch.undo()
    assert la_de(conexion, cesfam, "IAAPS-3")["meta"]["valor"] == Decimal("1.20")


def test_no_hay_meta_para_lo_que_no_existe(conexion, cesfam):
    with pytest.raises(NoExiste):
        poner(conexion, cesfam, None, codigo="IAAPS-99")
    with pytest.raises(NoExiste):
        poner(conexion, cesfam + 1000, None)


def test_queda_quien_puso_la_meta(conexion, cesfam):
    poner(conexion, cesfam, id_vigente(conexion, cesfam, "IAAPS-3"), valor=Decimal("1.1"))

    [puesta] = consultas.historial_de_meta(conexion, cesfam, "IAAPS-3", 2026)[:1]

    assert puesta["registrado_por"] == "gestora"
    assert la_de(conexion, cesfam, "IAAPS-3")["meta"]["registrada_por"] == "gestora"
