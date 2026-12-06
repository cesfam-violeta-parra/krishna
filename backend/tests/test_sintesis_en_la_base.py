# El cuadro sintesis armado desde la base: el mismo indice, contado por estado.

from datetime import date

from krishna.dominio.sintesis import A_MEDIO_CARGAR, ALCANZA, BAJO, SIN_DATO
from krishna.servicio.sintesis import estado_en_el_corte, sintesis
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from test_indice_en_la_base import cesfam, medir  # noqa: F401

FINES_DE_OCTUBRE = date(2026, 10, 25)


def estado_de(cuadro, codigo):
    [indicador] = [i for i in cuadro["indicadores"] if i["codigo"] == codigo]
    return indicador["estado"]


def test_sin_cifras_todos_estan_sin_dato_y_no_hay_brechas(
    conexion, cesfam  # noqa: F811
):
    cuadro = sintesis(conexion, cesfam, FINES_DE_OCTUBRE)

    assert (cuadro["anio"], cuadro["corte"], cuadro["hasta_mes"], cuadro["terminado"]) == (2026, 3, 9, True)
    assert cuadro["proximo_corte"] == {"corte": 4, "cierra_el": date(2026, 12, 31), "faltan_dias": 67}
    assert cuadro["ultimo_calculo"] is None
    assert cuadro["brechas"] == []
    [iaaps] = cuadro["familias"]
    assert iaaps["familia"] == "IAAPS"
    assert sum(iaaps["estados"].values()) == len(cuadro["indicadores"])
    # IAAPS-10 no entra al indice, pero si a la sintesis: el GES tambien se mira.
    assert estado_de(cuadro, "IAAPS-10") == SIN_DATO


def test_un_corte_bajo_lo_esperado_es_una_brecha(
    conexion, cesfam  # noqa: F811
):
    """IAAPS-12 al 90 % de enero a septiembre contra una meta de 94,5 %."""
    for mes in range(1, 10):
        medir(conexion, cesfam, "IAAPS-12", mes, 9, 10)

    cuadro = sintesis(conexion, cesfam, FINES_DE_OCTUBRE)

    assert estado_de(cuadro, "IAAPS-12") == BAJO
    [brecha] = cuadro["brechas"]
    assert brecha["codigo"] == "IAAPS-12"
    assert brecha["valor"] == 90
    assert brecha["puntos_que_faltan"] == brecha["peso_del_corte"] * (1 - brecha["cumplido"])
    assert cuadro["familias"][0]["estados"][BAJO] == 1
    assert cuadro["ultimo_calculo"] is not None


def test_el_que_alcanza_no_es_brecha(
    conexion, cesfam  # noqa: F811
):
    for mes in range(1, 10):
        medir(conexion, cesfam, "IAAPS-12", mes, 10, 10)

    cuadro = sintesis(conexion, cesfam, FINES_DE_OCTUBRE)

    assert estado_de(cuadro, "IAAPS-12") == ALCANZA
    assert cuadro["brechas"] == []


def test_antes_del_primer_corte_se_ve_a_medio_cargar(
    conexion, cesfam  # noqa: F811
):
    for mes in (1, 2):
        medir(conexion, cesfam, "IAAPS-12", mes, 10, 10)

    cuadro = sintesis(conexion, cesfam, date(2026, 3, 10))

    assert (cuadro["corte"], cuadro["terminado"]) == (1, False)
    assert cuadro["proximo_corte"]["corte"] == 1
    assert estado_de(cuadro, "IAAPS-12") == A_MEDIO_CARGAR


def test_en_enero_sin_catalogo_nuevo_se_mira_el_año_que_termino(
    conexion, cesfam  # noqa: F811
):
    cuadro = sintesis(conexion, cesfam, date(2027, 1, 15))

    assert (cuadro["anio"], cuadro["corte"], cuadro["terminado"]) == (2026, 4, True)
    assert cuadro["proximo_corte"] is None


def test_se_puede_pedir_otro_año(
    conexion, cesfam  # noqa: F811
):
    cuadro = sintesis(conexion, cesfam, FINES_DE_OCTUBRE, anio=2025)

    assert (cuadro["anio"], cuadro["corte"], cuadro["proximo_corte"]) == (2025, 4, None)
    # Con los codigos de 2025: ese año la lista terminaba en IAAPS-17.
    codigos = {i["codigo"] for i in cuadro["indicadores"]}
    assert "IAAPS-17" in codigos and "IAAPS-18" not in codigos


def test_el_estado_del_corte_trae_la_cifra_y_lo_esperado(
    conexion, cesfam  # noqa: F811
):
    """La lista de una familia muestra la cifra del corte, no la del ultimo mes."""
    for mes in range(1, 10):
        medir(conexion, cesfam, "IAAPS-12", mes, 9, 10)

    estado = estado_en_el_corte(conexion, cesfam, FINES_DE_OCTUBRE)
    [doce] = [i for i in estado["indicadores"] if i["codigo"] == "IAAPS-12"]

    assert (doce["estado"], doce["valor"], doce["meses"], doce["meses_del_corte"]) == (BAJO, 90, 9, 9)
    assert doce["en_el_indice"] and doce["esperado"] == 94.5


def test_un_indicador_que_no_se_puede_calcular_dice_por_que(
    conexion, cesfam  # noqa: F811
):
    estado = estado_en_el_corte(conexion, cesfam, FINES_DE_OCTUBRE)
    [once] = [i for i in estado["indicadores"] if i["codigo"] == "IAAPS-11"]

    assert once["valor"] is None
    assert "Registro Nacional de Inmunizaciones" in once["no_calculable_porque"]
