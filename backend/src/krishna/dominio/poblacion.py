# La poblacion inscrita validada repartida por sexo y edad.
#
# Varios indicadores IAAPS no dividen por toda la poblacion inscrita sino por una parte:
# los hombres de 20 a 64 años, las personas de 65 y mas, los adolescentes de 10 a 19,
# los niños menores de 3. Para eso hace falta la poblacion repartida, y se guarda en
# tramos: un tramo puede ser un año —de 2 a 2— o varios —de 20 a 24—, y el ultimo puede
# quedar abierto —80 y mas—. Asi sirve llegue como llegue.
#
# Lo que un indicador pide tambien es un tramo, y se responde sumando los tramos
# guardados que caben enteros adentro. Si uno queda partido —se piden los menores de 3
# y lo guardado es «0 a 4»— o falta un pedazo, no se sabe cuanta poblacion hay en lo
# pedido, y se dice eso. Repartir el tramo en proporcion seria inventar un denominador
# (RN5).

from dataclasses import dataclass
from decimal import Decimal

HOMBRES = "hombres"
MUJERES = "mujeres"
SEXOS = (HOMBRES, MUJERES)

# Un tramo pedido puede ser de los dos sexos juntos; uno guardado, no: guardar «ambos»
# impediria responder despues por un solo sexo.
AMBOS = "ambos"
SEXOS_PEDIBLES = (HOMBRES, MUJERES, AMBOS)


@dataclass(frozen=True)
class Tramo:
    """Cuantas personas de un sexo tienen entre desde y hasta años. hasta None es «y mas»."""

    sexo: str
    desde: int
    hasta: int | None
    cantidad: int


@dataclass(frozen=True)
class TramoPedido:
    """La parte de la poblacion por la que divide un indicador."""

    sexo: str
    desde: int
    hasta: int | None

    def como_se_lee(self) -> str:
        quienes = {HOMBRES: "hombres", MUJERES: "mujeres", AMBOS: "personas"}[self.sexo]
        if self.hasta is None:
            return f"{quienes} de {self.desde} años y más"
        return f"{quienes} de {self.desde} a {self.hasta} años"


# Los limites de lo que se puede escribir. No son reglas de la norma: son lo que no puede
# ser verdad. Nadie tiene 130 años, y un CESFAM no tiene diez millones de inscritos en un
# tramo. Sin ellos, un dedo pegado al teclado llegaba a la base y volvia como «error del
# servidor», porque la base no guarda numeros de ese tamaño.
EDAD_MAXIMA = 120
CANTIDAD_MAXIMA = 10_000_000
ANIOS_POSIBLES = range(2000, 2101)


def _fin(hasta):
    return float("inf") if hasta is None else hasta


def problemas_de_los_tramos(tramos) -> list[str]:
    """Lo que esta mal en un juego de tramos, o una lista vacia si esta bien.

    Dentro de un sexo los tramos no se pueden pisar: una persona de 22 años contada en
    «20 a 24» y en «20 a 29» quedaria dos veces en cualquier suma. Puede haber huecos;
    los indicadores que caigan en un hueco quedan sin denominador, y lo dicen. Las
    respuestas llegan a la pantalla, por eso van con tildes.
    """
    problemas = []
    for tramo in tramos:
        if tramo.sexo not in SEXOS:
            problemas.append(f"El sexo de un tramo es «{HOMBRES}» o «{MUJERES}», no «{tramo.sexo}».")
        if tramo.desde < 0 or (tramo.hasta is not None and tramo.hasta < tramo.desde):
            problemas.append(f"El tramo de {tramo.desde} a {tramo.hasta} años no tiene sentido.")
        elif tramo.desde > EDAD_MAXIMA or (tramo.hasta is not None and tramo.hasta > EDAD_MAXIMA):
            problemas.append(f"Las edades de un tramo van de 0 a {EDAD_MAXIMA} años.")
        if tramo.cantidad < 0:
            problemas.append(f"El tramo de {tramo.desde} años de {tramo.sexo} tiene una cantidad negativa.")
        elif tramo.cantidad > CANTIDAD_MAXIMA:
            problemas.append(
                f"El tramo de {tramo.desde} años de {tramo.sexo} tiene {tramo.cantidad} personas:"
                " es más de lo que puede ser."
            )

    for sexo in SEXOS:
        suyos = sorted((t for t in tramos if t.sexo == sexo), key=lambda t: t.desde)
        for anterior, siguiente in zip(suyos, suyos[1:], strict=False):
            if siguiente.desde <= _fin(anterior.hasta):
                problemas.append(
                    f"En {sexo}, el tramo que empieza a los {siguiente.desde} años se pisa"
                    f" con el que empieza a los {anterior.desde}."
                )
    return problemas


def poblacion_del_tramo(tramos, pedido: TramoPedido) -> int | None:
    """Cuantas personas hay en el tramo pedido, o None si los tramos guardados no lo dicen.

    Se suman los tramos que caben enteros en lo pedido, y tienen que cubrirlo sin
    huecos de punta a punta. Un tramo pedido «y mas» solo se cubre con un tramo
    guardado abierto: sin el no se sabe cuantos hay despues del ultimo cerrado.
    """
    sexos = SEXOS if pedido.sexo == AMBOS else (pedido.sexo,)
    total = 0
    for sexo in sexos:
        cubierto = pedido.desde - 1
        for tramo in sorted((t for t in tramos if t.sexo == sexo), key=lambda t: t.desde):
            se_tocan = tramo.desde <= _fin(pedido.hasta) and _fin(tramo.hasta) >= pedido.desde
            if not se_tocan:
                continue
            cabe = tramo.desde >= pedido.desde and _fin(tramo.hasta) <= _fin(pedido.hasta)
            if not cabe or tramo.desde != cubierto + 1:
                return None
            total += tramo.cantidad
            cubierto = _fin(tramo.hasta)
        if cubierto != _fin(pedido.hasta):
            return None
    return total


# ---------------------------------------------------------------------------
# Los casos esperados segun prevalencia.
# ---------------------------------------------------------------------------
#
# Hay coberturas que no dividen por la poblacion sino por cuantos se espera que tengan
# algo. IAAPS-14 divide las personas con diabetes en control por las que se espera que
# tengan diabetes: la poblacion de cada tramo de edad por la prevalencia que la Encuesta
# Nacional de Salud le da a ese tramo —1,8 % entre 15 y 24 años, 30,6 % desde los 65—,
# sumado. La prevalencia la fija la orientacion tecnica y esta escrita en el catalogo.


@dataclass(frozen=True)
class Prevalencia:
    """Que parte de un tramo se espera que tenga algo, en por ciento."""

    tramo: TramoPedido
    por_ciento: Decimal

    def como_se_lee(self) -> str:
        cifra = format(self.por_ciento.normalize(), "f").replace(".", ",")
        return f"{self.tramo.como_se_lee()} por {cifra} %"


def esperados(tramos, prevalencias) -> tuple[Decimal | None, Prevalencia | None]:
    """Cuantos casos se esperan en la poblacion, y si no se puede, en que tramo falla.

    Devuelve (casos, None) o (None, la prevalencia cuyo tramo no se puede separar): sin
    uno de los tramos no se sabe cuantos se esperan, y repartir seria inventar (RN5).
    """
    total = Decimal(0)
    for prevalencia in prevalencias:
        cantidad = poblacion_del_tramo(tramos, prevalencia.tramo)
        if cantidad is None:
            return None, prevalencia
        total += Decimal(cantidad) * prevalencia.por_ciento / 100
    return total, None
