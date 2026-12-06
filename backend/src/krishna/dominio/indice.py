# El indice de actividad de la atencion primaria: la nota de un corte.
#
# Es la regla de la orientacion tecnica IAAPS 2026, seccion «Procedimiento de calculo de
# porcentaje de cumplimiento». En cada corte, cada indicador que se evalua aporta su
# porcentaje de cumplimiento multiplicado por su peso, y la suma es la nota. De esa nota
# depende la rebaja del aporte estatal a la comuna.
#
#   Lo esperado. Un indicador de cumplimiento total exige la meta entera en cada corte;
#   uno progresivo, una parte: el 30 % de la meta a mayo, el 50 % a julio, el 70 % a
#   septiembre y el 100 % a diciembre.
#
#   El cumplimiento. El resultado dividido por lo esperado, con tope de cien: pasarse en
#   un indicador no compensa quedarse corto en otro. Un indicador que da cero de cero en
#   el corte —IAAPS-12 sin ningun ingreso prenatal— cuenta como cumplido, porque no es
#   atribuible a la gestion.
#
#   El peso. Los indicadores que no se evaluan en un corte, o cuya meta dice «no aplica»,
#   salen, y los pesos de los que quedan se reparten para que sigan sumando cien.
#
# Lo que el sistema no sabe no se rellena (RN5). Un indicador que se evalua y no tiene
# cifra, o no tiene meta, deja sus puntos sin saber: la nota no es un numero sino un
# rango, entre lo que daria si todos esos sacaran cero y lo que daria si sacaran cien.
# Lo mismo un corte a medio cargar: con tres de los cinco meses la cifra es la de marzo,
# no la de mayo, y medirla contra lo esperado a mayo diria que se cumple menos de lo que
# se va a cumplir. El tramo de la rebaja solo se dice cuando el rango entero cae en uno.

from dataclasses import dataclass
from decimal import Decimal

from krishna.dominio.catalogo import CUMPLIMIENTO_PROGRESIVO, HACIA_ABAJO, META_NO_APLICA, IndicadorDeclarado

CIEN = Decimal(100)

# La parte de la meta que se espera en cada corte de un indicador progresivo.
AVANCE_ESPERADO = {1: Decimal("0.30"), 2: Decimal("0.50"), 3: Decimal("0.70"), 4: Decimal("1")}

# Los tramos de la rebaja: desde que nota, cuanto se rebaja. La orientacion tecnica los
# escribe «> 90», «> 80 ; < 90», «> 70 ; < 80» y «< 70», y deja fuera los bordes
# exactos. Aqui un borde exacto cae en el tramo de abajo: es la lectura que no promete
# de mas.
TRAMOS = ((Decimal(90), 1, Decimal(0)), (Decimal(80), 2, Decimal(4)), (Decimal(70), 3, Decimal(8)))
ULTIMO_TRAMO = (4, Decimal(12))

# En el cuarto corte se mide igual, pero la orientacion tecnica no rebaja: la rebaja del
# año se aplica en los tres primeros.
CORTE_SIN_REBAJA = 4

# Estados de un indicador dentro del indice.
CON_DATO = "con_dato"
CERO_DE_CERO = "cero_de_cero"
SIN_DATO = "sin_dato"
INCOMPLETO = "incompleto"
SIN_META = "sin_meta"


@dataclass(frozen=True)
class EnElCorte:
    """Lo que un indicador trae a un corte: su receta, su meta y su cifra del corte."""

    codigo: str
    peso: Decimal                  # el de la orientacion tecnica, en puntos de cien
    cumplimiento: str              # total o progresivo
    sentido: str | None
    meta: Decimal | None           # None si no hay meta con numero
    se_evalua: bool                # en este corte, y con una meta que no dice «no aplica»
    valor: Decimal | None          # la cifra del corte, o None si no se sabe
    numerador: Decimal | None = None
    denominador: Decimal | None = None
    completo: bool = True          # si estan todos los meses del corte


@dataclass(frozen=True)
class Aporte:
    """Lo que un indicador aporta a la nota de un corte."""

    codigo: str
    peso_del_corte: Decimal        # repartido entre los que se evaluan
    esperado: Decimal | None
    cumplimiento: Decimal | None   # de 0 a 1
    puntos: Decimal | None         # None si no se sabe
    estado: str


@dataclass(frozen=True)
class Nota:
    """La nota de un corte. Si hay puntos sin saber, es un rango y no un numero."""

    corte: int
    aportes: tuple[Aporte, ...]
    logrados: Decimal              # los puntos que se saben
    sin_saber: Decimal             # los de indicadores sin cifra, sin meta o a medio cargar

    @property
    def minima(self) -> Decimal:
        return self.logrados

    @property
    def maxima(self) -> Decimal:
        return self.logrados + self.sin_saber

    @property
    def tramo(self) -> tuple[int, Decimal] | None:
        """El tramo y su rebaja, si todo el rango cae en uno; si no, None.

        Sin ningun indicador que evaluar no hay nota, y una nota cero diria el peor tramo.
        """
        if not self.aportes:
            return None
        de_la_minima, de_la_maxima = tramo_de(self.minima), tramo_de(self.maxima)
        return de_la_minima if de_la_minima == de_la_maxima else None

    @property
    def con_rebaja(self) -> bool:
        """Si este corte lleva rebaja. El cuarto no, aunque tramo diga la que le tocaria."""
        return self.corte != CORTE_SIN_REBAJA


def tramo_de(nota: Decimal) -> tuple[int, Decimal]:
    for desde, tramo, rebaja in TRAMOS:
        if nota > desde:
            return tramo, rebaja
    return ULTIMO_TRAMO


def esperado(meta: Decimal, cumplimiento: str, corte: int) -> Decimal:
    """Lo que se espera haber logrado de la meta en un corte."""
    if cumplimiento == CUMPLIMIENTO_PROGRESIVO:
        return meta * AVANCE_ESPERADO[corte]
    return meta


def cumplido(valor: Decimal, lo_esperado: Decimal, sentido: str | None) -> Decimal:
    """Que parte de lo esperado se logro, de 0 a 1.

    Hacia abajo —IAAPS-4, derivar menos es cumplir— la orientacion tecnica no dice como
    se reparte un incumplimiento. Aqui quedarse en la meta o debajo es cumplir entero, y
    pasarse da la meta dividida por el resultado: derivar el doble de lo permitido es
    cumplir la mitad. Falta confirmarlo con el referente IAAPS.
    """
    if sentido == HACIA_ABAJO:
        if valor <= lo_esperado:
            return Decimal(1)
        return lo_esperado / valor
    if lo_esperado <= 0:
        return Decimal(1)
    return min(valor / lo_esperado, Decimal(1))


def por_que_no_se_evalua(receta: IndicadorDeclarado, clase_de_la_meta: str | None, corte: int) -> str | None:
    """Por que un indicador no entra a la nota de un corte, o None si entra.

    clase_de_la_meta es la de la meta del establecimiento, o None si no tiene. Sin meta
    entra igual; lo que aporta lo decide nota_del_corte.
    """
    if receta.peso_en_el_indice == 0:
        return "No pesa en el índice: este año se mide para conocer la línea base."
    if clase_de_la_meta == META_NO_APLICA:
        return "La meta dice que este año no se evalúa."
    if corte not in receta.cortes:
        cortes = ", ".join(str(c) for c in receta.cortes)
        return f"Se evalúa solo en los cortes {cortes}."
    return None


def nota_del_corte(corte: int, indicadores: list[EnElCorte]) -> Nota:
    """La nota de un corte a partir de lo que trae cada indicador."""
    evaluados = [i for i in indicadores if i.se_evalua and i.peso > 0]
    suma = sum((i.peso for i in evaluados), Decimal(0))

    aportes = []
    logrados = sin_saber = Decimal(0)
    for indicador in evaluados:
        peso = indicador.peso * CIEN / suma
        cero_de_cero = indicador.numerador == 0 and indicador.denominador == 0
        if cero_de_cero and indicador.completo:
            aportes.append(Aporte(indicador.codigo, peso, None, Decimal(1), peso, CERO_DE_CERO))
            logrados += peso
            continue
        if indicador.meta is None:
            aportes.append(Aporte(indicador.codigo, peso, None, None, None, SIN_META))
            sin_saber += peso
            continue
        lo_esperado = esperado(indicador.meta, indicador.cumplimiento, corte)
        if indicador.valor is None or not indicador.completo:
            hay_algo = indicador.valor is not None or indicador.numerador is not None
            falta = INCOMPLETO if hay_algo and not indicador.completo else SIN_DATO
            aportes.append(Aporte(indicador.codigo, peso, lo_esperado, None, None, falta))
            sin_saber += peso
            continue
        parte = cumplido(indicador.valor, lo_esperado, indicador.sentido)
        aportes.append(Aporte(indicador.codigo, peso, lo_esperado, parte, peso * parte, CON_DATO))
        logrados += peso * parte

    return Nota(corte, tuple(aportes), logrados, sin_saber)
