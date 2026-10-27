# Las planillas que KRISHNA entrega (RF13): un libro de Excel para leer y llevar al acta,
# y un CSV para otros sistemas.
#
# Es el adaptador de salida, el espejo de ingesta: aqui solo se escribe el archivo. Lo
# que va adentro —titulos, columnas, filas— llega ya armado desde servicio.
#
# Un texto que empieza con = + - @ se escribe como texto y nunca como formula. Una
# formula en una celda se ejecuta al abrir la planilla, y una meta o un documento
# escritos a mano en KRISHNA podrian traer una. En Excel la celda se marca como texto; en
# el CSV, que no tiene tipos, se le antepone un apostrofo, como recomienda OWASP.

import csv
import io
from dataclasses import dataclass, field

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

PELIGROSOS = ("=", "+", "-", "@", "\t", "\r")
ANCHO_MAXIMO = 70


@dataclass(frozen=True)
class Tabla:
    columnas: list[str]
    filas: list[list]
    titulo: str | None = None


@dataclass(frozen=True)
class Hoja:
    nombre: str
    # Las lineas de arriba: que es, de donde, de cuando y quien lo exporto.
    encabezado: list[str] = field(default_factory=list)
    tablas: list[Tabla] = field(default_factory=list)


def _escribir(hoja, fila, columna, valor, negrita=False, tamano=None):
    celda = hoja.cell(row=fila, column=columna, value=valor)
    # openpyxl toma como formula un texto que empieza con =; se le dice que es texto.
    if isinstance(valor, str):
        celda.data_type = "s"
    if negrita or tamano:
        celda.font = Font(bold=negrita, size=tamano)
    return celda


def xlsx(hojas):
    """Un libro de Excel con una hoja por cada Hoja. Devuelve sus bytes."""
    libro = Workbook()
    libro.remove(libro.active)
    for hoja in hojas:
        destino = libro.create_sheet(hoja.nombre[:31])
        anchos = {}
        fila = 1
        for posicion, linea in enumerate(hoja.encabezado):
            _escribir(destino, fila, 1, linea, negrita=posicion == 0, tamano=14 if posicion == 0 else None)
            fila += 1
        for tabla in hoja.tablas:
            fila += 1
            if tabla.titulo:
                _escribir(destino, fila, 1, tabla.titulo, negrita=True, tamano=12)
                fila += 1
            for columna, nombre in enumerate(tabla.columnas, 1):
                _escribir(destino, fila, columna, nombre, negrita=True)
                anchos[columna] = max(anchos.get(columna, 0), len(nombre))
            fila += 1
            for valores in tabla.filas:
                for columna, valor in enumerate(valores, 1):
                    _escribir(destino, fila, columna, valor)
                    anchos[columna] = max(anchos.get(columna, 0), len(str(valor if valor is not None else "")))
                fila += 1
        for columna, ancho in anchos.items():
            destino.column_dimensions[get_column_letter(columna)].width = min(ANCHO_MAXIMO, ancho + 2)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _a_salvo(valor):
    if isinstance(valor, str) and valor.startswith(PELIGROSOS):
        return "'" + valor
    return valor


def csv_(tabla):
    """Una tabla como CSV: separado por comas, en UTF-8 y con la marca que le dice a Excel
    que es UTF-8, para que las tildes no se lean mal. Devuelve sus bytes."""
    texto = io.StringIO()
    escritor = csv.writer(texto)
    escritor.writerow(tabla.columnas)
    for valores in tabla.filas:
        escritor.writerow([_a_salvo(valor) for valor in valores])
    return ("﻿" + texto.getvalue()).encode("utf-8")
