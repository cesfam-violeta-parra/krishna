from krishna.comun.tipos import Periodo, CeldaResuelta, ReferenciaCelda
from decimal import Decimal


# Test para verificar fechas

def test_un_periodo_se_crea_con_anio_y_mes():
    p = Periodo(anio=2026, mes=3)

    assert p.anio == 2026
    assert p.mes == 3


# Test para verificar que se puede guardar una celda resuelta con su referencia y valor

def test_una_celda_resuelta_guarda_el_valor_y_de_donde_salio():
    busco = ReferenciaCelda(
        hoja="A04",
        seccion="A",
        etiqueta_fila="Neumonía",
        encabezado={"rango_etario": "Menos de 1 año", "sexo": "Hombres"},
    )

    encontre = CeldaResuelta(referencia=busco, fila=15, columna=5, valor=Decimal(441))

    assert encontre.valor == Decimal(441)
    assert encontre.fila == 15
    assert encontre.referencia.etiqueta_fila == "Neumonía"
