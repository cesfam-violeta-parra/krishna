# La proyeccion de cumplimiento (RF08, OE5): donde va a cerrar el año un indicador si
# sigue al ritmo que lleva, y si con eso llega a su meta.
#
# RF08 la define asi: la cifra al cierre se estima dividiendo lo que lleva por la parte
# del año que ya paso, y como todavia no hay historia del CESFAM para saber en que meses
# se concentra cada indicador, se supone que avanza parejo, mes a mes.
# Ese supuesto es una aproximacion y a veces es falso —las campañas de vacunas se juntan
# en unos meses—, y por eso la pantalla la muestra siempre como estimacion, nunca con el
# peso de una cifra medida.
#
# Dividir por la parte del año solo tiene sentido en lo que se acumula hacia la meta:
# consultas por persona inscrita, examenes sobre una poblacion fija. Una proporcion, como
# el ingreso precoz —ingresos antes de las 14 semanas sobre todos los ingresos—, no crece
# con los meses: lo que lleva ya es su mejor estimacion. Y una foto de la serie P tampoco.

from dataclasses import dataclass
from decimal import Decimal

from krishna.dominio.catalogo import (
    DENOMINADOR_DEL_REM,
    HACIA_ABAJO,
    POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
    POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR,
    IndicadorDeclarado,
)

MESES_DEL_ANIO = Decimal(12)

# Como se proyecta cada clase de indicador.
ACUMULA = "acumula"         # crece mes a mes hacia la meta: se lleva a los doce meses
PROPORCION = "proporcion"   # numerador y denominador crecen juntos: queda como esta
FOTO = "foto"               # cuantas personas hay en control: queda como esta

# Lo que se dice de un indicador con su proyeccion.
CUMPLIDO = "cumplido"              # ya llego a la meta del año, y no puede bajar
EN_TRAYECTORIA = "en_trayectoria"  # al ritmo de hoy, llega
EN_RIESGO = "en_riesgo"            # al ritmo de hoy, no llega
SIN_META = "sin_meta"
NO_CALCULABLE = "no_calculable"

# Desde cuanto bajo la meta se dice en riesgo, como parte de la meta. Es cero, llega o no
# llega, porque la orientacion tecnica no da un margen y cualquier otro numero seria
# inventado. Un umbral configurable queda fuera del alcance del proyecto.
TOLERANCIA = Decimal(0)


@dataclass(frozen=True)
class Proyeccion:
    clase: str
    valor_hoy: Decimal | None
    meses: int                     # cuantos meses del año ya estan cargados
    al_cierre: Decimal | None      # la cifra estimada a diciembre
    meta: Decimal | None
    brecha: Decimal | None         # al cierre menos la meta: lo que sobra o falta
    estado: str


def clase_de(receta: IndicadorDeclarado, es_foto: bool, divide_por_una_foto: bool) -> str | None:
    """Como se proyecta un indicador, o None si no se proyecta.

    es_foto dice si su numerador cuenta personas a una fecha, como la serie P;
    divide_por_una_foto, si su denominador del REM las cuenta asi.

    Una plantilla se anota por corte y un indicador sin receta no tiene cifra: ninguno
    de los dos tiene un ritmo que seguir. Lo que se divide por una foto de la serie P
    —las evaluaciones del año contra los niños en control— crece con el año igual que lo
    que se divide por la poblacion.
    """
    if receta.plantilla is not None or not receta.partes_del_numerador:
        return None
    if es_foto:
        return FOTO
    if receta.denominador_fuente in (POBLACION_INSCRITA_DEL_ANIO_ANTERIOR, POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR):
        return ACUMULA
    if receta.denominador_fuente == DENOMINADOR_DEL_REM:
        return ACUMULA if divide_por_una_foto else PROPORCION
    return None


def al_cierre(clase: str, valor: Decimal | None, meses: int) -> Decimal | None:
    """La cifra de diciembre si el indicador sigue al ritmo que lleva.

    Lo que se acumula se lleva a los doce meses: si en diez meses lleva 1,10 consultas
    por persona, al ritmo de hoy cierra en 1,32. Lo demas queda como esta.
    """
    if valor is None or meses <= 0:
        return None
    if clase == ACUMULA:
        return valor * MESES_DEL_ANIO / Decimal(meses)
    return valor


def proyectar(clase: str, valor: Decimal | None, meses: int, meta: Decimal | None,
              sentido: str | None) -> Proyeccion:
    """La proyeccion de un indicador: su cifra al cierre, la brecha con su meta y su estado."""
    estimada = al_cierre(clase, valor, meses)
    if estimada is None:
        return Proyeccion(clase, valor, meses, None, meta, None, NO_CALCULABLE)
    if meta is None or sentido is None:
        return Proyeccion(clase, valor, meses, estimada, meta, None, SIN_META)

    brecha = estimada - meta
    if sentido == HACIA_ABAJO:
        llega = estimada <= meta * (1 + TOLERANCIA)
        estado = EN_TRAYECTORIA if llega else EN_RIESGO
    else:
        # Lo que se acumula no baja: si ya paso la meta, la cumplio aunque falten meses.
        if clase == ACUMULA and valor >= meta:
            estado = CUMPLIDO
        else:
            estado = EN_TRAYECTORIA if estimada >= meta * (1 - TOLERANCIA) else EN_RIESGO
    return Proyeccion(clase, valor, meses, estimada, meta, brecha, estado)
