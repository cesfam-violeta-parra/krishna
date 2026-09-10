from dataclasses import dataclass
from decimal import Decimal



# Definir como son los periodos (año y mes)
@dataclass(frozen=True)
class Periodo:
    anio: int
    mes: int

    def __str__(self) -> str:
        return f"{self.mes:02d}/{self.anio}"



# Definir como se referencia una celda en excel no por posición sino por siginificado.
# En vez de buscar la hoja tanto, fila tanto, celda tanto para encontrar neumonía en hombres menores de un año
# Se busca la hoja tanto y la celda que diga "Neumonía". Así si el ministerio cambia la posición de la celda, 
# el codigo no se rompe

@dataclass(frozen=True)
class ReferenciaCelda:           # Papelito en una biblioteca que dice donde está el libro que necesito
    hoja: str                    # 'A04'
    seccion: str                 # 'A'
    etiqueta_fila: str           # 'Neumonía'
    encabezado: dict[str, str]   # {'rango_etario': 'Menos de 1 año', 'sexo': 'Hombres'}



@dataclass(frozen=True)          
class CeldaResuelta:             # Papelito en una biblioteca que dice donde está el libro que necesito y además dice que libro es y que página
    referencia: ReferenciaCelda
    fila: int
    columna: int
    valor: Decimal