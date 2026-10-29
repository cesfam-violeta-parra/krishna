# Los compromisos de gestion (RF12, HU-11, HU-12 y HU-28): lo que se acuerda hacer frente
# a un indicador que va mal, y las observaciones sobre una cifra.
#
# Un compromiso dice que se va a hacer, quien lo hace y para cuando, y despues se le anota
# si se cumplio. Una observacion es solo un texto: alguien cree que la cifra esta mal, o
# deja una nota para quien la mire despues. Los dos quedan en el indicador y en el corte
# en que se anotaron.
#
# Nada de esto se corrige en el lugar: un compromiso anotado no se cambia, se le anota un
# seguimiento. Asi el historial dice que se prometio, cuando y como termino, que es lo que
# el comite necesita para darle seguimiento (HU-12).

from dataclasses import dataclass
from datetime import date

COMPROMISO = "compromiso"
OBSERVACION = "observacion"
TIPOS = frozenset({COMPROMISO, OBSERVACION})

PENDIENTE = "pendiente"
CUMPLIDO = "cumplido"
NO_CUMPLIDO = "no_cumplido"
ESTADOS = frozenset({PENDIENTE, CUMPLIDO, NO_CUMPLIDO})

# Lo que cabe en cada dato. No son reglas de la norma: son lo que no puede ser verdad en
# una nota escrita a mano, y lo que la base guarda sin problema.
LARGO_DE_LA_DESCRIPCION = 2000
LARGO_DEL_RESPONSABLE = 200
LARGO_DE_LA_NOTA = 1000


@dataclass(frozen=True)
class CompromisoPedido:
    """Lo que alguien quiere anotar sobre un indicador en un corte."""

    tipo: str
    descripcion: str
    responsable: str | None = None
    plazo: date | None = None


def problemas_del_compromiso(pedido: CompromisoPedido, hoy: date) -> list[str]:
    """Lo que impide anotar, o una lista vacia si se puede. Las frases llegan a la pantalla.

    Un compromiso sin responsable o sin plazo no es un compromiso: nadie lo va a cumplir ni
    se sabe cuando mirarlo. Una observacion no lleva ninguno de los dos.
    """
    if pedido.tipo not in TIPOS:
        return ["Lo que se anota es un compromiso o una observación."]
    problemas = []
    descripcion = (pedido.descripcion or "").strip()
    if not descripcion:
        problemas.append(
            "Falta decir qué se va a hacer." if pedido.tipo == COMPROMISO else "Falta escribir la observación."
        )
    elif len(descripcion) > LARGO_DE_LA_DESCRIPCION:
        problemas.append(f"El texto tiene más de {LARGO_DE_LA_DESCRIPCION} caracteres.")

    responsable = (pedido.responsable or "").strip()
    if pedido.tipo == OBSERVACION:
        if responsable or pedido.plazo is not None:
            problemas.append("Una observación no lleva responsable ni plazo: eso es un compromiso.")
        return problemas
    if not responsable:
        problemas.append("Falta quién se hace cargo.")
    elif len(responsable) > LARGO_DEL_RESPONSABLE:
        problemas.append(f"El responsable tiene más de {LARGO_DEL_RESPONSABLE} caracteres.")
    if pedido.plazo is None:
        problemas.append("Falta para cuándo.")
    elif pedido.plazo < hoy:
        problemas.append("El plazo ya pasó: un compromiso se anota para algo que todavía se puede hacer.")
    return problemas


def problemas_del_seguimiento(tipo: str, estado_de_hoy: str | None, estado_nuevo: str, nota: str | None) -> list[str]:
    """Lo que impide anotar un seguimiento, o una lista vacia si se puede.

    Solo un compromiso tiene seguimiento. Se puede volver a pendiente —se creyo cumplido y
    no lo estaba—, pero no anotar el mismo estado que ya tiene: no diria nada nuevo.
    """
    if tipo != COMPROMISO:
        return ["Una observación no tiene seguimiento: solo un compromiso se cumple o no."]
    if estado_nuevo not in ESTADOS:
        return ["El estado de un compromiso es pendiente, cumplido o no cumplido."]
    problemas = []
    if estado_nuevo == estado_de_hoy:
        problemas.append("El compromiso ya está así.")
    if nota is not None and len(nota.strip()) > LARGO_DE_LA_NOTA:
        problemas.append(f"La nota tiene más de {LARGO_DE_LA_NOTA} caracteres.")
    return problemas


def esta_vencido(estado: str | None, plazo: date | None, hoy: date) -> bool:
    """Si un compromiso sigue pendiente despues de su plazo."""
    return estado == PENDIENTE and plazo is not None and plazo < hoy
