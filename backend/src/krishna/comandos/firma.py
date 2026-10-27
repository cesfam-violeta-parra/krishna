# Quien firma en la bitacora de auditoria lo que se corre en la terminal.
#
# El despliegue dice KRISHNA_QUIEN=despliegue al cargar el catalogo; si no se dice, firma
# el usuario del sistema operativo que corrio el comando.

import os
from getpass import getuser


def quien_en_la_terminal():
    return os.environ.get("KRISHNA_QUIEN") or f"terminal ({getuser()})"
