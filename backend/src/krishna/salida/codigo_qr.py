# El codigo QR que se escanea con la app de autenticacion, como imagen lista para la
# pantalla. Es un adaptador de salida, como planilla.py y correo.py: lo que dice el codigo
# llega armado desde servicio.

import segno


def imagen_del_qr(texto: str) -> str:
    """Un data URI con el codigo en SVG: la pantalla lo pone en un <img> y no pide nada
    mas. La correccion de errores media deja leerlo aunque la pantalla tenga un reflejo."""
    return segno.make(texto, error="m").svg_data_uri(scale=5, border=2)
