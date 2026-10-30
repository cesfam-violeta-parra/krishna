# Los puertos: lo que KRISHNA necesita pedirle al mundo de afuera, dicho en su idioma.
#
# Un puerto es un enchufe. Aqui se declara la forma del enchufe; quien lo cumple es un
# adaptador: hoy un libro Excel del REM, mañana una integracion con otro sistema. El
# nucleo y el paso a paso de una carga hablan con el enchufe y no con el adaptador, que
# es lo que pide RNF08: sustituir la fuente de ingesta sin modificar el nucleo.

from dataclasses import dataclass
from typing import Protocol

from krishna.comun.errores import ErrorDeDominio


@dataclass(frozen=True)
class Seccion:
    """Una tabla del REM, descrita por lo que significa y no por como se ve.

    hoja                  'A04'
    fila_marcador         donde dice "SECCION A:"
    filas_encabezado      en que filas esta cada piso del encabezado
    niveles_encabezado    como se llama cada piso: grupo, rango_etario, sexo
    columna_etiquetas     columna principal con el nombre de la fila
    primera_fila_dato     donde empiezan las cifras
    dimensiones_de_fila   las demas columnas que, juntas, identifican la fila
    """

    hoja: str
    fila_marcador: int
    filas_encabezado: list[int]
    niveles_encabezado: list[str]
    columna_etiquetas: int
    primera_fila_dato: int
    dimensiones_de_fila: dict[str, int] | None = None


class SeccionNoEncontrada(ErrorDeDominio):
    """La fuente no tiene la seccion que pide el catalogo."""

    def __init__(self, hoja: str, fila_marcador: int):
        self.hoja = hoja
        self.fila_marcador = fila_marcador
        super().__init__(f"En la hoja {hoja} no hay una sección en la fila {fila_marcador}")


class FuenteDeCasillas(Protocol):
    """De donde salen las casillas de un periodo.

    Un adaptador que cumpla estos cuatro metodos se puede usar sin tocar nada mas.
    """

    def identidad(self) -> dict:
        """De quien es, de que mes y de que serie: codigo_deis, establecimiento, mes, anio,
        version y serie —A, P—, o None en serie si no se reconoce."""

    def huella(self) -> str:
        """Una huella que distingue esta fuente de cualquier otra, para no cargar dos veces lo mismo."""

    def origen(self) -> str:
        """Donde quedo guardado lo que se cargo, para poder volver a mirarlo."""

    def casillas_de(self, seccion: Seccion) -> list[dict]:
        """Las casillas de una seccion.

        Cada casilla trae fila, columna, etiqueta_fila, encabezado y valor. Si la
        seccion no existe en la fuente, lanza SeccionNoEncontrada.
        """


# El otro enchufe hacia afuera es el correo: por el salen los enlaces para poner la
# contraseña. El adaptador de hoy es un servidor SMTP; mientras se programa, una carpeta
# donde cada mensaje queda como archivo (salida/correo.py).

@dataclass(frozen=True)
class Mensaje:
    para: str
    asunto: str
    texto: str


class CorreoNoEnviado(Exception):
    """El mensaje no salio: el servidor no respondio, no acepto la cuenta, o lo rechazo."""


class Correo(Protocol):
    def enviar(self, mensaje: Mensaje) -> None:
        """Entrega el mensaje. Si no puede, lanza CorreoNoEnviado con el motivo."""
