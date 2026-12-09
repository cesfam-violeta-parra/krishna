# Tres tipos de datos: un mes de reporte, una celda buscada por lo que significa y la
# celda que se encontro al buscarla.
#
# Hoy ningun modulo los usa: solo los prueba tests/test_tipos.py. Las casillas de un
# libro se piden por seccion, con Seccion y FuenteDeCasillas de dominio/puertos.py.

from dataclasses import dataclass
from decimal import Decimal


# Un mes de reporte.
@dataclass(frozen=True)
class Periodo:
    anio: int
    mes: int

    def __str__(self) -> str:
        return f"{self.mes:02d}/{self.anio}"


# Ubica una celda por lo que significa y no por su posicion: hoja, seccion,
# etiqueta de la fila y encabezado. Si el MINSAL mueve las filas, sigue sirviendo.
@dataclass(frozen=True)
class ReferenciaCelda:
    hoja: str                    # 'A04'
    seccion: str                 # 'A'
    etiqueta_fila: str           # 'Neumonía'
    encabezado: dict[str, str]   # {'rango_etario': 'Menos de 1 año', 'sexo': 'Hombres'}


# Lo que se encontro al buscar una ReferenciaCelda: su posicion real y su valor.
@dataclass(frozen=True)
class CeldaResuelta:
    referencia: ReferenciaCelda
    fila: int
    columna: int
    valor: Decimal
