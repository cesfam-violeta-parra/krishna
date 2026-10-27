import pytest
from sqlalchemy import text

from krishna.ingesta.fuente_excel import LibroREM
from krishna.servicio.cargas import calcular_mediciones, guardar_casillas, registrar_carga
from krishna.ingesta.validar import validar_casillas


def cargar(conexion, ruta):
    fuente = LibroREM(ruta)
    carga = registrar_carga(conexion, fuente, "pytest")
    guardar_casillas(conexion, fuente, carga)
    return carga


def casilla(valor):
    return {"fila": 13, "columna": 5, "etiqueta_fila": "IRA Alta", "encabezado": {}, "valor": valor}


# Las reglas, sin base de datos: una casilla mala deja una sola observacion.

@pytest.mark.parametrize(
    "valor, regla",
    [
        ("12a", "cifra"), (True, "cifra"), (-3, "no_negativa"), (2.5, "entera"),
        (float("nan"), "cifra"), (float("inf"), "cifra"),
    ],
)
def test_cada_regla_marca_su_casilla(valor, regla):
    [observacion] = validar_casillas([casilla(1), casilla(valor)])

    assert observacion["posicion"] == 1
    assert observacion["regla"] == regla
    assert observacion["severidad"] == "bloqueante"
    assert observacion["valor_encontrado"] == str(valor)


def test_las_cifras_y_las_casillas_en_blanco_no_dejan_observaciones():
    assert validar_casillas([casilla(None), casilla("  "), casilla(0), casilla(12), casilla(7.0)]) == []


# La carga completa: el estado, las observaciones guardadas y el efecto en el calculo.

def test_un_libro_limpio_queda_validado(conexion, catalogo, libro_de_prueba):
    carga = cargar(conexion, libro_de_prueba("MARZO"))

    estado = conexion.execute(
        text("SELECT estado FROM cruda.carga WHERE id = :id"), {"id": carga["id"]}
    ).scalar()
    assert estado == "validada"


def test_un_libro_con_errores_queda_en_cuarentena_y_no_pisa_la_medicion_vigente(
    conexion, catalogo, libro_de_prueba
):
    limpia = cargar(conexion, libro_de_prueba("ABRIL"))
    [vigente] = calcular_mediciones(conexion, limpia)

    con_errores = cargar(
        conexion,
        libro_de_prueba("ABRIL", variante="errores", cambios={"A04!E13": "12a", "A04!F13": -3}),
    )
    [resultado] = calcular_mediciones(conexion, con_errores)

    estado = conexion.execute(
        text("SELECT estado FROM cruda.carga WHERE id = :id"), {"id": con_errores["id"]}
    ).scalar()
    assert estado == "en_cuarentena"

    observaciones = conexion.execute(
        text(
            "SELECT fila, columna, regla, valor_encontrado FROM cruda.observacion_validacion"
            " WHERE carga_id = :id ORDER BY columna"
        ),
        {"id": con_errores["id"]},
    ).all()
    assert [tuple(o) for o in observaciones] == [(13, 5, "cifra", "12a"), (13, 6, "no_negativa", "-3")]

    assert resultado["omitida"] is True
    assert resultado["secciones"] == ["A04 A"]
    reemplazos = conexion.execute(
        text("SELECT count(*) FROM indicadores.medicion WHERE reemplaza_a = :id"),
        {"id": vigente["medicion"]},
    ).scalar()
    assert reemplazos == 0
