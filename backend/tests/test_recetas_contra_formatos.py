# Cada receta encuentra sus casillas en el formato de su año (RNF05).
#
# El catalogo dice donde esta cada seccion y la receta dice que pide de ella: que
# columnas, por su encabezado, y que filas, por su nombre. Si el Ministerio cambia un
# texto de un año al otro —«RANGO ETARIO Y SEXO» en 2026 era «RANGO ETARIO (en años)» en
# 2025—, la receta de ese año deja de encontrar lo que pide, y eso se sabe recien al
# procesar un libro, cuando ya es tarde. Esta prueba lo mira antes, contra el formato en
# blanco de cada año que vive en formatos-rem/: las casillas de dato son las que el
# Ministerio deja desbloqueadas, y eso esta en el formato aunque no tenga numeros.

from pathlib import Path

import pytest

from krishna.ingesta.catalogo_yaml import leer_catalogo
from krishna.ingesta.fuente_excel import LibroREM

RAIZ = Path(__file__).parents[2]
SERIES, INDICADORES, _ = leer_catalogo(RAIZ / "catalogo")


def formato_de(serie):
    ruta = RAIZ / "formatos-rem" / str(serie.anio_normativo) / serie.formato
    return ruta if ruta.exists() else None


# Las series cuyo formato esta en el repositorio.
CON_FORMATO = [s for s in SERIES if s.formato and formato_de(s)]


def coincide(casilla, parte):
    if any(casilla["encabezado"].get(nivel) != valor for nivel, valor in parte.columnas.items()):
        return False
    if parte.filas_por and any(casilla.get("ruta_fila", {}).get(d) != v for d, v in parte.filas_por.items()):
        return False
    return True


@pytest.mark.parametrize("serie", CON_FORMATO, ids=lambda s: f"{s.codigo}-{s.anio_normativo}")
def test_cada_parte_de_cada_receta_encuentra_sus_casillas(serie):
    libro = LibroREM(formato_de(serie))
    secciones = {(s.hoja, s.codigo): s for s in serie.secciones}
    casillas = {}

    problemas = []
    for indicador in (i for i in INDICADORES if i.anio_normativo == serie.anio_normativo):
        for rol, partes in (("numerador", indicador.partes_del_numerador),
                            ("denominador", indicador.partes_del_denominador)):
            for parte in partes:
                clave = (parte.hoja, parte.seccion)
                # Una parte de otra serie del mismo año se revisa con el formato de esa
                # serie: IAAPS-18 sale de P2, que no esta en el libro de la serie A.
                if clave not in secciones:
                    continue
                if clave not in casillas:
                    casillas[clave] = libro.casillas_de(secciones[clave])
                encontradas = [c for c in casillas[clave] if coincide(c, parte)]
                donde = f"{indicador.codigo} {rol} {parte.hoja} {parte.seccion} {parte.columnas}"
                if not encontradas:
                    problemas.append(f"{donde}: ninguna columna con ese encabezado")
                    continue
                # Cada fila que la receta nombra tiene que estar: una que no esta no
                # aporta nada, y el numero sale menor sin que nadie se entere.
                etiquetas = {c["etiqueta_fila"] for c in encontradas}
                for fila in parte.filas or ():
                    if fila not in etiquetas:
                        problemas.append(f"{donde}: no hay ninguna fila «{fila}»")

    assert problemas == []


def test_los_formatos_del_repositorio_estan_declarados():
    """Que la prueba de arriba no pase en silencio por no encontrar ningun formato."""
    assert {s.anio_normativo for s in CON_FORMATO} >= {2025, 2026}
    assert ("P", 2026) in {(s.codigo, s.anio_normativo) for s in CON_FORMATO}


def test_cada_parte_es_de_una_serie_con_formato():
    """Que saltar las partes de otra serie no deje ninguna sin revisar."""
    revisables = {
        (s.anio_normativo, seccion.hoja, seccion.codigo) for s in CON_FORMATO for seccion in s.secciones
    }
    sin_revisar = sorted(
        f"{i.codigo} {i.anio_normativo} {p.hoja} {p.seccion}"
        for i in INDICADORES
        for p in i.partes_del_numerador + i.partes_del_denominador
        if (i.anio_normativo, p.hoja, p.seccion) not in revisables
    )
    assert sin_revisar == []
