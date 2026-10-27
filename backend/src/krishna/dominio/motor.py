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
        super().__init__(f"La sección {seccion} de {hoja} no trajo casillas")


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
    por_que_falta: str | None = None,
) -> Medicion:
    """Suma las partes del numerador y divide por el denominador.

    Si el denominador no esta, por RN5 la medicion queda como no calculable con su
    causa a la vista: nunca se presenta como cero ni se imputa un valor. por_que_falta
    agrega lo que sabe quien lo busco, cuando hay mas de una manera de que falte.
    """
    numerador = Decimal(0)
    for parte in partes:
        if not parte.valores:
            raise ParteSinCasillas(parte.hoja, parte.seccion)
        numerador += sum((valor for valor in parte.valores if valor is not None), Decimal(0))

    if denominador is None:
        causa = f"Falta el denominador: {definicion.denominador} {anio_del_denominador}."
        if por_que_falta:
            causa += " " + por_que_falta
        if definicion.advertencia:
            causa += " " + definicion.advertencia
        return Medicion(numerador, None, None, True, causa)

    # Un mes sin ninguna gestante ingresada no tiene ingreso precoz: dividir por cero no
    # da un numero, y un cero diria que ninguna ingreso a tiempo. El denominador si se
    # guarda, porque es un dato y no una falta.
    if denominador == 0:
        causa = f"El denominador es cero: {definicion.denominador}."
        return Medicion(numerador, denominador, None, True, causa)

    return Medicion(
        numerador=numerador,
        denominador=denominador,
        valor=numerador * definicion.factor / denominador,
        no_calculable=False,
        causa_no_calculable=None,
    )


# El ultimo mes que entra en cada corte. Son los cuatro periodos del Decreto Afecto
# N°30: enero a mayo, a julio, a septiembre y a diciembre.
ULTIMO_MES_DEL_CORTE = {1: 5, 2: 7, 3: 9, 4: 12}


def mes_de_la_foto(meses_que_informa, corte):
    """El mes cuyo libro mira un corte cuando el indicador es una foto, o None.

    Lo que sale de la serie P no se acumula: cada libro dice cuantas personas hay en
    control a su fecha, y sumar junio con diciembre contaria dos veces a las mismas. Un
    corte mira la foto mas reciente hasta su ultimo mes, que es como lo pide la
    orientacion tecnica: el de julio y el de septiembre miran junio, el de diciembre
    mira diciembre. El de mayo no tiene foto en el año y queda sin cifra; la orientacion
    tecnica le hace mirar la de diciembre del año anterior.
    """
    hasta = ULTIMO_MES_DEL_CORTE[corte]
    return max((mes for mes in meses_que_informa if mes <= hasta), default=None)


@dataclass(frozen=True)
class Acumulado:
    """Lo que un indicador lleva en un corte, que es lo que la norma evalua.

    El IAAPS no se evalua mes a mes: en cada corte se miran las acciones efectuadas
    entre enero y el mes del corte. Una medicion mensual sirve para seguir la marcha;
    la cifra que se informa al Servicio de Salud es esta.
    """

    corte: int
    meses: int               # cuantos meses del corte ya estan cargados
    # Cuantos meses tiene el corte completo. Es el mismo numero que su ultimo mes
    # porque los cuatro periodos empiezan en enero.
    meses_del_corte: int
    numerador: Decimal
    denominador: Decimal | None
    valor: Decimal | None

    @property
    def completo(self) -> bool:
        return self.meses == self.meses_del_corte


def acumular(
    definicion: Definicion,
    corte: int,
    numerador: Decimal,
    denominador: Decimal | None,
    meses: int,
) -> Acumulado:
    """Arma la cifra de un corte a partir de lo que ya esta calculado.

    El numerador se suma siempre: son acciones, y las acciones del periodo son todas
    las del periodo. El denominador no, y de eso se encarga quien llama: cuando es la
    poblacion inscrita es el mismo numero todos los meses y sumarlo multiplicaria por
    doce el tamaño del CESFAM; cuando sale del REM son acciones tambien y se suma.
    """
    valor = None
    if denominador is not None and denominador != 0:
        valor = numerador * definicion.factor / denominador

    return Acumulado(
        corte=corte,
        meses=meses,
        meses_del_corte=ULTIMO_MES_DEL_CORTE[corte],
        numerador=numerador,
        denominador=denominador,
        valor=valor,
    )
