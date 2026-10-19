# Las plantillas de estructura y proceso: lo que no se cuenta en el REM sino que se
# constata en un documento.
#
# IAAPS-1 pregunta si el centro esta autoevaluado en el modelo MAIS; IAAPS-2.1, si
# funcionaba de 8 a 20 cuando vino la visita del Servicio de Salud; IAAPS-2.2, que
# farmacos trazadores estaban disponibles en esa visita. Ninguno sale de una casilla:
# alguien mira un documento y lo anota, una vez por corte. Y cada corte vale por si
# mismo, no se acumula desde enero: la visita de julio no se suma a la de mayo, es la
# foto de otro momento.
#
# Una plantilla es una lista de puntos que se responden con si o no. Algunos cuentan
# para el indice y otros solo se revisan: el anexo 2 de la orientacion tecnica pide
# verificar veintidos farmacos y el indice mira los doce trazadores. El numerador son
# los puntos que cuentan y se respondieron que si; el denominador, los que cuentan. Una
# pregunta sola —IAAPS-1, IAAPS-2.1— es una lista de un punto.

from dataclasses import dataclass

SI_O_NO = "si_o_no"
LISTA = "lista"
TIPOS = (SI_O_NO, LISTA)

# La clave del unico punto de una pregunta de si o no.
LA_RESPUESTA = "respuesta"


@dataclass(frozen=True)
class PuntoDePlantilla:
    """Algo que se responde con si o no. grupo agrupa en pantalla; cuenta dice si entra al indice."""

    clave: str
    nombre: str
    grupo: str | None = None
    cuenta: bool = True


@dataclass(frozen=True)
class PlantillaDeclarada:
    """Lo que se anota de un documento para un indicador: una pregunta, o una lista de puntos."""

    tipo: str
    pregunta: str
    puntos: tuple[PuntoDePlantilla, ...] = ()

    def los_puntos(self) -> tuple[PuntoDePlantilla, ...]:
        if self.tipo == SI_O_NO:
            return (PuntoDePlantilla(LA_RESPUESTA, self.pregunta),)
        return self.puntos


def problemas_de_la_plantilla(plantilla: PlantillaDeclarada) -> list[str]:
    """Lo que esta mal en una plantilla escrita en el catalogo, o una lista vacia."""
    problemas = []
    if plantilla.tipo not in TIPOS:
        problemas.append(f"una plantilla es {SI_O_NO} o {LISTA}, no {plantilla.tipo}")
    if not plantilla.pregunta.strip():
        problemas.append("la plantilla no dice que se pregunta")
    if plantilla.tipo == SI_O_NO and plantilla.puntos:
        problemas.append("una pregunta de si o no no lleva puntos")
    if plantilla.tipo == LISTA:
        claves = [p.clave for p in plantilla.puntos]
        if not plantilla.puntos:
            problemas.append("una lista no tiene puntos")
        if len(set(claves)) != len(claves):
            problemas.append("hay dos puntos con la misma clave")
        if plantilla.puntos and not any(p.cuenta for p in plantilla.puntos):
            problemas.append("ningun punto cuenta para el indice")
    return problemas


def sin_responder(plantilla: PlantillaDeclarada, respuestas: dict[str, bool]) -> list[str]:
    """Los nombres de los puntos que cuentan y no tienen respuesta.

    Un punto que cuenta sin responder no se toma como un no: no se sabe, y entonces no
    hay cifra (RN5). Los que no cuentan pueden quedar sin responder.
    """
    return [p.nombre for p in plantilla.los_puntos() if p.cuenta and p.clave not in respuestas]


def ajenas(plantilla: PlantillaDeclarada, respuestas: dict[str, bool]) -> list[str]:
    """Las claves respondidas que la plantilla no tiene."""
    claves = {p.clave for p in plantilla.los_puntos()}
    return sorted(clave for clave in respuestas if clave not in claves)


def contar(plantilla: PlantillaDeclarada, respuestas: dict[str, bool]) -> tuple[int, int]:
    """El numerador y el denominador: los que cuentan y se respondieron que si, y los que cuentan."""
    que_cuentan = [p for p in plantilla.los_puntos() if p.cuenta]
    return sum(1 for p in que_cuentan if respuestas.get(p.clave) is True), len(que_cuentan)
