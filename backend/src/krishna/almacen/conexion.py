# El motor con que KRISHNA entra a la base. Lo usan el servicio y cada comando de terminal, asi
# que todos entran con las mismas opciones.
#
# Si la base se reinicia, las conexiones guardadas quedan muertas, y sin pre_ping lo primero que
# se le pidiera fallaria hasta que se renovaran. Con pre_ping cada conexion se prueba antes de
# usarse; recycle renueva las que llevan media hora abiertas.
#
# El texto de un error de la base trae la consulta y sus valores, que pueden ser huellas de
# contraseñas o correos, y llega al registro del servicio, a la terminal donde corre un comando y,
# con el comando del catalogo, al registro del despliegue. Con hide_parameters, SQLAlchemy deja la
# consulta y no los valores. Lo que escribe la base misma sigue ahi: un choque de unicidad nombra
# la clave repetida, como un correo que ya es de otro usuario.

import os

from sqlalchemy import create_engine


def motor_de_la_base():
    """El motor de la base que dice KRISHNA_BD_URL. No se conecta hasta que se le pide algo."""
    return create_engine(os.environ["KRISHNA_BD_URL"], pool_pre_ping=True, pool_recycle=1800, hide_parameters=True)
