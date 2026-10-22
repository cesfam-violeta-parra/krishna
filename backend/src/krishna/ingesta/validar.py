# Validacion de las casillas de un libro REM con las reglas de tipo y rango del
# contrato de la serie. Cada casilla que no cumple una regla deja una observacion.
# Las bloqueantes impiden calcular los indicadores que usan su seccion; las
# advertencias solo se registran y se muestran.
#
# Las reglas se declaran con Pandera, la herramienta de validacion del diseno.

import math

import pandas as pd
import pandera.pandas as pa


def es_numero(valor):
    """Dice si la casilla trae una cifra.

    Una casilla marcada VERDADERO en Excel llega como bool, y Python tambien lo
    considera numero. En el REM no lo es. Tampoco un NaN ni un infinito: no cuentan
    atenciones. Excel no los escribe, pero un libro armado con otra herramienta si.
    """
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return False
    return math.isfinite(valor)


def esta_en_blanco(valor):
    """Una casilla vacia, o con solo espacios, no informa nada y no es un error."""
    return valor is None or (isinstance(valor, str) and not valor.strip())


# Cada regla con su severidad y lo que se le dice a quien cargo el libro.
REGLAS = {
    "cifra": ("bloqueante", "Tiene texto u otro dato donde va una cifra."),
    "no_negativa": ("bloqueante", "Tiene un número negativo."),
    "entera": ("bloqueante", "Tiene decimales, y el REM cuenta atenciones enteras."),
}

# Cada regla deja pasar lo que le toca revisar a otra: un texto no es negativo ni
# decimal, solo no es cifra. Asi una casilla mala deja una sola observacion.
#
# Pandera salta los vacios antes de revisar, y para pandas un NaN es un vacio: sin
# ignore_na=False en «cifra», un NaN pasaba por casilla en blanco sin ninguna
# observacion, y despues podia volver NaN la suma del indicador. Las casillas vacias de
# verdad las deja pasar la propia regla, con esta_en_blanco.
ESQUEMA = pa.DataFrameSchema({
    "valor": pa.Column(
        nullable=True,
        checks=[
            pa.Check(
                lambda v: es_numero(v) or esta_en_blanco(v), element_wise=True, ignore_na=False, name="cifra"
            ),
            pa.Check(lambda v: not es_numero(v) or v >= 0, element_wise=True, name="no_negativa"),
            pa.Check(lambda v: not es_numero(v) or float(v).is_integer(), element_wise=True, name="entera"),
        ],
    ),
})


def validar_casillas(casillas):
    """Devuelve una observacion por cada casilla que incumple una regla.

    Cada observacion trae la posicion de la casilla en la lista recibida, la regla,
    su severidad, el mensaje y el valor tal como venia en el libro.
    """
    if not casillas:
        return []

    # dtype=object conserva cada valor como vino: sin el, pandas convertiria los
    # enteros a decimales en cuanto aparece una casilla vacia.
    tabla = pd.DataFrame({"valor": pd.Series([c["valor"] for c in casillas], dtype=object)})
    try:
        ESQUEMA.validate(tabla, lazy=True)
    except pa.errors.SchemaErrors as errores:
        observaciones = []
        for fallo in errores.failure_cases.itertuples():
            posicion = int(fallo.index)
            severidad, mensaje = REGLAS[fallo.check]
            observaciones.append({
                "posicion": posicion,
                "regla": fallo.check,
                "severidad": severidad,
                "mensaje": mensaje,
                "valor_encontrado": str(casillas[posicion]["valor"]),
            })
        return sorted(observaciones, key=lambda o: o["posicion"])
    return []
