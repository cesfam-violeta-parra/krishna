# Que quiso decir la base cuando rechazo algo.
#
# Un IntegrityError no es siempre lo mismo. Cuando choca con una restriccion de unicidad
# —reemplaza_a, que es UNIQUE, o el indice de una sola primera— es que otro guardo lo
# mismo entre medio: un conflicto de edicion. Cuando choca con un CHECK —un año fuera de
# rango— es un dato que no se podia guardar, y decir «otro lo cambio mientras lo
# editabas» seria mentir. El codigo SQLSTATE lo distingue.

UNICIDAD = "23505"


def es_por_unicidad(error) -> bool:
    """Si la base rechazo la escritura porque ya habia otra fila igual."""
    return getattr(getattr(error, "orig", None), "sqlstate", None) == UNICIDAD
