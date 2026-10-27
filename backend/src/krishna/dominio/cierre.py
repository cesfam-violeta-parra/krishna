# Cerrar un corte: dejar fijo lo que se informa de el.
#
# Un corte termina solo, cuando pasa su ultimo mes. Lo cierra una persona, cuando revisa
# que esta lo que tiene que estar, y al cerrarlo queda fija la ficha de cada indicador: la
# cifra, la meta y la poblacion con que se juzgo. Despues, si llega un libro atrasado o se
# corrige una meta, la ficha cerrada no cambia: las pantallas muestran lo cerrado y dicen
# que cambio. Para que lo nuevo cuente hay que cerrar de nuevo, diciendo por que, y el
# cierre anterior queda.
#
# Aqui estan las reglas que no dependen de la base: desde cuando se puede cerrar, cuando
# no, y que cambio entre lo cerrado y lo de hoy.

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from krishna.comun.tiempo import MESES
from krishna.dominio.motor import ULTIMO_MES_DEL_CORTE

# Con cuantos decimales se comparan dos cifras. Una division guarda muchos, y una
# diferencia en el decimo decimal no es un cambio que alguien pueda ver ni informar.
PRECISION_DE_LA_COMPARACION = Decimal("0.000001")


@dataclass(frozen=True)
class CambioDesdeElCierre:
    """Algo de un indicador que hoy es distinto de como quedo al cerrar el corte."""

    codigo: str
    que: str            # 'cifra', 'estado', 'meta', 'nuevo' o 'quitado'
    al_cerrar: object
    hoy: object


def desde_cuando_se_puede_cerrar(anio: int, corte: int) -> date:
    """El primer dia despues del corte: el de julio se puede cerrar desde el 1 de agosto."""
    ultimo = ULTIMO_MES_DEL_CORTE[corte]
    return date(anio + 1, 1, 1) if ultimo == 12 else date(anio, ultimo + 1, 1)


def por_que_no_se_puede_cerrar(hoy: date, anio: int, corte: int, ya_cerrado: bool,
                               motivo: str | None, cambios: list) -> str | None:
    """None si el corte se puede cerrar, o la frase que dice por que no.

    Un corte que todavia corre no se cierra: lo que se fijaria cambiaria al dia
    siguiente. Uno ya cerrado se puede cerrar de nuevo, pero solo diciendo por que y solo
    si algo cambio: un cierre que repite al anterior no dice nada.
    """
    desde = desde_cuando_se_puede_cerrar(anio, corte)
    if hoy < desde:
        return (
            f"El corte de {MESES[ULTIMO_MES_DEL_CORTE[corte] - 1]} {anio} todavía no termina:"
            f" se puede cerrar desde el {desde.day} de {MESES[desde.month - 1]} de {desde.year}."
        )
    if ya_cerrado:
        if not (motivo or "").strip():
            return "Para cerrarlo de nuevo hay que decir por qué. El cierre anterior queda, y el nuevo dice qué cambió."
        if not cambios:
            return "No cambió nada desde que se cerró: no hay nada que cerrar de nuevo."
    return None


def _cifra(valor):
    if valor is None:
        return None
    return Decimal(valor).quantize(PRECISION_DE_LA_COMPARACION)


def cambios_desde_el_cierre(cerrados: list[dict], de_hoy: list[dict]) -> list[CambioDesdeElCierre]:
    """Lo que hoy es distinto de lo cerrado, indicador por indicador.

    Cada lado trae, por indicador, codigo, valor, estado, meta_clase y meta_valor. Se
    comparan la cifra, el estado y la meta, que son lo que se informa. Un indicador que
    aparecio en el catalogo despues del cierre, o que ya no esta, tambien es un cambio.
    """
    hoy = {indicador["codigo"]: indicador for indicador in de_hoy}
    cambios = []
    for cerrado in cerrados:
        codigo = cerrado["codigo"]
        ahora = hoy.pop(codigo, None)
        if ahora is None:
            cambios.append(CambioDesdeElCierre(codigo, "quitado", cerrado["valor"], None))
            continue
        if _cifra(cerrado["valor"]) != _cifra(ahora["valor"]):
            cambios.append(CambioDesdeElCierre(codigo, "cifra", cerrado["valor"], ahora["valor"]))
        if cerrado["estado"] != ahora["estado"]:
            cambios.append(CambioDesdeElCierre(codigo, "estado", cerrado["estado"], ahora["estado"]))
        meta_al_cerrar = (cerrado["meta_clase"], _cifra(cerrado["meta_valor"]))
        meta_de_hoy = (ahora["meta_clase"], _cifra(ahora["meta_valor"]))
        if meta_al_cerrar != meta_de_hoy:
            cambios.append(CambioDesdeElCierre(codigo, "meta", cerrado["meta_valor"], ahora["meta_valor"]))
    for codigo, ahora in sorted(hoy.items()):
        cambios.append(CambioDesdeElCierre(codigo, "nuevo", None, ahora["valor"]))
    return cambios
