# El adaptador de ingesta cuando los datos vienen en un libro Excel del REM.
#
# Cumple el puerto FuenteDeCasillas: sabe de openpyxl, de celdas combinadas y de la
# hoja NOMBRE, y nadie mas necesita saberlo.

import hashlib

from krishna.comun.errores import FuenteNoDisponible
from krishna.dominio.puertos import Seccion, SeccionNoEncontrada
from krishna.ingesta.excel import (
    abrir_libro,
    buscar_secciones,
    casillas_de_seccion,
    fallas_del_archivo,
    identidad_del_libro,
    mapa_de_combinadas,
    serie_del_libro,
)


class LibroREM:
    """Un libro REM guardado en disco, como fuente de casillas."""

    def __init__(self, ruta):
        self.ruta = ruta
        # Que falte el archivo es algo que puede pasar —un volumen que se perdio, una
        # carga anotada desde otro computador— y se dice con una frase, no con el error
        # de Python, que es lo que llegaba a la pantalla.
        try:
            self.libro = abrir_libro(ruta)
        except FileNotFoundError as falla:
            raise FuenteNoDisponible(
                "El archivo de este libro ya no está en el servidor. Súbelo de nuevo."
            ) from falla

    def identidad(self) -> dict:
        # Una planilla cualquiera se abre bien, pero sin la hoja NOMBRE no se sabe de quien
        # ni de que mes es, y no se sigue.
        if "NOMBRE" not in self.libro:
            raise FuenteNoDisponible("El libro no tiene la hoja NOMBRE: no parece un libro REM.")
        # Abrir el libro no lee sus hojas: NOMBRE se lee recien aqui, al anotar la carga. Si no
        # se puede leer, el archivo no es un libro que se pueda leer, igual que si no se pudiera
        # abrir. Las hojas de datos se leen al procesar, y ahi su falla no se traduce.
        with fallas_del_archivo(self.ruta):
            datos = identidad_del_libro(self.libro)
        # La version del formato la escribe el MINSAL en la hoja NOMBRE.
        datos["version"] = str(self.libro["NOMBRE"]["A9"].value)
        # La serie no la escribe en ninguna parte: se sabe por como se llaman las hojas.
        datos["serie"] = serie_del_libro(self.libro.sheetnames)
        return datos

    def huella(self) -> str:
        return hashlib.sha256(self.ruta.read_bytes()).hexdigest()

    def origen(self) -> str:
        return str(self.ruta.resolve())

    def casillas_de(self, seccion: Seccion) -> list[dict]:
        # Lo que promete el puerto: si la fuente no tiene la seccion, SeccionNoEncontrada.
        # Tambien cuando le falta la hoja entera, que openpyxl diria con un KeyError.
        if seccion.hoja not in self.libro:
            raise SeccionNoEncontrada(seccion.hoja, seccion.fila_marcador)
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
