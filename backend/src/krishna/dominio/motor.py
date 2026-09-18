# El nucleo de KRISHNA: la regla de como se calcula un indicador, en Python puro.
#
# No sabe de Excel ni de Postgres. Recibe la receta y las casillas ya encontradas, y
# devuelve la medicion. Gracias a eso la regla se prueba sin base de datos (A7) y
# cambiar la fuente de los datos no obliga a tocarla (RNF08).

from dataclasses import dataclass
from decimal import Decimal

from krishna.comun.errores import ErrorDeDominio


@dataclass(frozen=True)
class Definicion:
    """La receta de un indicador: que lo multiplica y de donde sale su denominador."""

    codigo: str
    version: int
    factor: Decimal
    denominador: str                 # dicho en palabras, para explicarlo cuando falta
    advertencia: str | None = None   # lo que hay que saber al leer el resultado


@dataclass(frozen=True)
class ParteDelNumerador:
    """Lo que aporta una seccion del REM: los valores de sus casillas."""

    hoja: str
    seccion: str
    valores: list[Decimal | None]


@dataclass(frozen=True)
class Medicion:
    """El resultado del calculo. Guardarlo y numerarlo no es cosa suya."""

    numerador: Decimal
    denominador: Decimal | None
    valor: Decimal | None
    no_calculable: bool
    causa_no_calculable: str | None


class ParteSinCasillas(ErrorDeDominio):
    """Una parte del numerador no trajo ninguna casilla.

    Una casilla en blanco cuenta como cero, pero una parte entera sin casillas no:
    sumar cero ahi seria inventar un numerador.
    """

    def __init__(self, hoja: str, seccion: str):
        self.hoja = hoja
        self.seccion = seccion
        super().__init__(f"La seccion {seccion} de {hoja} no trajo casillas")


def corte_iaaps(mes: int) -> int:
    """A que corte pertenece un mes.

    Los cortes IAAPS acumulan de enero a mayo, a julio, a septiembre y a diciembre.
    """
    if mes <= 5:
        return 1
    if mes <= 7:
        return 2
    if mes <= 9:
        return 3
    return 4


def calcular(
    definicion: Definicion,
    partes: list[ParteDelNumerador],
    denominador: Decimal | None,
    anio_del_denominador: int,
) -> Medicion:
    """Suma las partes del numerador y divide por el denominador.

    Si el denominador no esta, por RN5 la medicion queda como no calculable con su
    causa a la vista: nunca se presenta como cero ni se imputa un valor.
    """
    numerador = Decimal(0)
    for parte in partes:
        if not parte.valores:
            raise ParteSinCasillas(parte.hoja, parte.seccion)
        numerador += sum((valor for valor in parte.valores if valor is not None), Decimal(0))

    if denominador is None:
        causa = f"Falta el denominador: {definicion.denominador} {anio_del_denominador}."
        if definicion.advertencia:
            causa += " " + definicion.advertencia
        return Medicion(numerador, None, None, True, causa)

    return Medicion(
        numerador=numerador,
        denominador=denominador,
        valor=numerador * definicion.factor / denominador,
        no_calculable=False,
        causa_no_calculable=None,
    )
