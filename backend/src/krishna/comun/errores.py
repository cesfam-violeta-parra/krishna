class ErrorDeDominio(Exception):
    """Raíz de todos los errores propios del negocio."""


class CeldaNoEncontrada(ErrorDeDominio):
    def __init__(self, referencia):
        self.referencia = referencia
        super().__init__(f"No existe la celda {referencia}")


class FuenteNoDisponible(ErrorDeDominio):
    def __init__(self, causa: str):
        self.causa = causa
        super().__init__(causa)