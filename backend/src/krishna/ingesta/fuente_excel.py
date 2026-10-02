# El adaptador de ingesta cuando los datos vienen en un libro Excel del REM.
#
# Cumple el puerto FuenteDeCasillas: sabe de openpyxl, de celdas combinadas y de la
# hoja NOMBRE, y nadie mas necesita saberlo.

import hashlib

from krishna.dominio.puertos import Seccion, SeccionNoEncontrada
from krishna.ingesta.excel import (
    abrir_libro,
    buscar_secciones,
    casillas_de_seccion,
    identidad_del_libro,
    mapa_de_combinadas,
)


class LibroREM:
    """Un libro REM guardado en disco, como fuente de casillas."""

    def __init__(self, ruta):
        self.ruta = ruta
        self.libro = abrir_libro(ruta)

    def identidad(self) -> dict:
        datos = identidad_del_libro(self.libro)
        # La version del formato la escribe el MINSAL en la hoja NOMBRE.
        datos["version"] = str(self.libro["NOMBRE"]["A9"].value)
        return datos

    def huella(self) -> str:
        return hashlib.sha256(self.ruta.read_bytes()).hexdigest()

    def origen(self) -> str:
        return str(self.ruta.resolve())

    def casillas_de(self, seccion: Seccion) -> list[dict]:
        hoja = self.libro[seccion.hoja]
        mapa = mapa_de_combinadas(hoja)

        # El catalogo dice donde empieza la seccion; donde termina lo dice el libro,
        # porque es justo antes de la siguiente.
        ultima_fila = None
        for encontrada in buscar_secciones(hoja, mapa):
            if encontrada["fila_inicio"] == seccion.fila_marcador:
                ultima_fila = encontrada["fila_fin"]
        if ultima_fila is None:
            raise SeccionNoEncontrada(seccion.hoja, seccion.fila_marcador)

        return casillas_de_seccion(
            hoja,
            mapa,
            seccion.primera_fila_dato,
            ultima_fila,
            seccion.filas_encabezado,
            seccion.niveles_encabezado,
            seccion.columna_etiquetas,
            dimensiones_de_fila=seccion.dimensiones_de_fila,
        )
