# El dia de hoy es el de Chile, no el del servidor. El contenedor corre en UTC, que va
# tres o cuatro horas adelante: con date.today(), desde las nueve de la noche se
# aceptaba un documento fechado mañana, y el cuadro sintesis contaria un dia menos para
# el corte.

from datetime import datetime
from zoneinfo import ZoneInfo

ZONA_DEL_ESTABLECIMIENTO = ZoneInfo("America/Santiago")


def hoy_en_chile():
    return datetime.now(ZONA_DEL_ESTABLECIMIENTO).date()


# Los meses como se escriben en la pantalla, en el catalogo y en la bitacora.
MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]
