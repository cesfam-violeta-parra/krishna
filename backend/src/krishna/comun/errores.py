class ErrorDeDominio(Exception):
    """Raíz de todos los errores propios del negocio.

    Los de la infraestructura —el correo, el cifrado del secreto— y los de los comandos
    de terminal no heredan de aquí.
    """


class FuenteNoDisponible(ErrorDeDominio):
    def __init__(self, causa: str):
        self.causa = causa
        super().__init__(causa)
