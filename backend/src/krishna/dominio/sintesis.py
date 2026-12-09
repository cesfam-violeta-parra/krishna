# El cuadro sintesis: como estan las familias de indicadores, sin una cifra que lo resuma.
#
# Es la pantalla de Direccion y del Comite Directivo (RN7). No da una nota del
# establecimiento —el diseño lo prohibe: una cifra agregada esconde donde esta el
# problema—, sino cuantos indicadores de cada familia estan en cada estado, y una lista
# corta de las brechas mayores.
#
# El estado de un indicador es el de su ultimo corte terminado, medido como lo mide la
# orientacion tecnica: el acumulado del corte contra lo esperado a esa fecha. Comparar la
# cifra de un mes con una meta anual diria «bajo lo esperado» de cualquier tasa: una
# consulta por habitante al año son 0,08 al mes. Por eso el corte, y no el mes.
#
# Mientras corre el año, el ultimo corte terminado es el de la ultima fecha de corte que ya
# paso: a fines de octubre, el de septiembre. Antes del primero —de enero a mayo— no hay
# ninguno terminado, y se mira el que corre, que va a estar a medio cargar.

import calendar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from krishna.dominio.motor import ULTIMO_MES_DEL_CORTE

# Los estados de la sintesis. Solo dos tienen color de cumplimiento: alcanza y bajo.
ALCANZA = "alcanza"
BAJO = "bajo"
A_MEDIO_CARGAR = "a_medio_cargar"
SIN_DATO = "sin_dato"
SIN_META = "sin_meta"
NO_SE_EVALUA = "no_se_evalua"
ESTADOS = (ALCANZA, BAJO, A_MEDIO_CARGAR, SIN_DATO, SIN_META, NO_SE_EVALUA)
NOMBRE_DEL_ESTADO = {
    ALCANZA: "Alcanza",
    BAJO: "Bajo lo esperado",
    A_MEDIO_CARGAR: "A medio cargar",
    SIN_DATO: "Sin dato",
    SIN_META: "Sin meta",
    NO_SE_EVALUA: "No se evalúa",
}

# Cuantas brechas se muestran. Es una lista corta a proposito: lo que pide atencion.
BRECHAS_A_MOSTRAR = 5


def corte_a_mirar(hoy: date, anio: int) -> int:
    """El ultimo corte terminado de ese año, o el primero si todavia no termina ninguno.

    Terminado no es cerrado: un corte termina solo, cuando pasa su ultimo mes, y lo
    cierra una persona, cuando deja fijo lo que se informa de el (servicio/cierres.py).
    """
    if anio < hoy.year:
        return 4
    terminados = [corte for corte, mes in ULTIMO_MES_DEL_CORTE.items() if anio == hoy.year and mes < hoy.month]
    return max(terminados, default=1)


def termino(hoy: date, anio: int, corte: int) -> bool:
    """Si ese corte ya termino: su ultimo mes ya paso entero."""
    return anio < hoy.year or (anio == hoy.year and ULTIMO_MES_DEL_CORTE[corte] < hoy.month)


@dataclass(frozen=True)
class ProximoCorte:
    corte: int
    cierra_el: date
    faltan_dias: int


def proximo_corte(hoy: date) -> ProximoCorte:
    """El corte que esta corriendo hoy y cuantos dias le quedan: cierra el ultimo dia de su mes."""
    corte = min(c for c, mes in ULTIMO_MES_DEL_CORTE.items() if mes >= hoy.month)
    mes = ULTIMO_MES_DEL_CORTE[corte]
    cierra = date(hoy.year, mes, calendar.monthrange(hoy.year, mes)[1])
    return ProximoCorte(corte, cierra, (cierra - hoy).days)


# Del indice: lo que dice cada estado de un indicador en un corte.
_DESDE_EL_INDICE = {
    "cero_de_cero": ALCANZA,
    "incompleto": A_MEDIO_CARGAR,
    "sin_dato": SIN_DATO,
    "sin_meta": SIN_META,
    "no_se_evalua": NO_SE_EVALUA,
}

# De la ultima medicion, para los indicadores que no entran al indice —IAAPS-10, el GES—.
_DESDE_LA_MEDICION = {
    "en_rango": ALCANZA,
    "bajo_lo_esperado": BAJO,
    "sin_meta": SIN_META,
    "no_calculable": SIN_DATO,
}


def estado_desde_el_indice(estado: str, cumplido: Decimal | None) -> str:
    """El estado de la sintesis de un indicador que entra al indice."""
    if estado == "con_dato":
        return ALCANZA if cumplido is not None and cumplido >= 1 else BAJO
    return _DESDE_EL_INDICE.get(estado, SIN_DATO)


def estado_desde_la_medicion(estado: str | None) -> str:
    """El estado de la sintesis de un indicador que no entra al indice, por su ultima cifra."""
    return _DESDE_LA_MEDICION.get(estado, SIN_DATO) if estado else SIN_DATO


@dataclass(frozen=True)
class Brecha:
    codigo: str
    puntos_que_faltan: Decimal   # del indice: lo que le falta cumplir, por lo que pesa
    cumplido: Decimal


def brechas_mayores(indicadores) -> list[Brecha]:
    """Los indicadores que no alcanzan, de los que mas puntos del indice cuestan a los que menos.

    indicadores traen codigo, estado de la sintesis, cumplido y peso del corte. Entran los
    que estan bajo lo esperado y pesan en el indice: los de afuera no tienen puntos. La
    magnitud de una brecha no es cuan lejos esta la cifra —un 80 % de una meta que pesa 6
    importa mas que un 50 % de una que pesa 2—, sino cuantos puntos se pierden.
    """
    brechas = [
        Brecha(i["codigo"], Decimal(i["peso_del_corte"]) * (1 - Decimal(i["cumplido"])), Decimal(i["cumplido"]))
        for i in indicadores
        if i["estado"] == BAJO and i["cumplido"] is not None and i["peso_del_corte"] is not None
    ]
    brechas.sort(key=lambda b: (-b.puntos_que_faltan, b.codigo))
    return brechas[:BRECHAS_A_MOSTRAR]


def cuantos_por_estado(estados) -> dict[str, int]:
    """Cuantos indicadores hay en cada estado, con todos los estados aunque sean cero."""
    cuenta = dict.fromkeys(ESTADOS, 0)
    for estado in estados:
        cuenta[estado] += 1
    return cuenta
