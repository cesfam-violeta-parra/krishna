# Arma el diccionario de una familia para validarlo con su referente (A9): una planilla
# con cada indicador, como lo define la orientacion tecnica, de que casillas lo calcula
# KRISHNA, de que unidad es y que dudas quedan, mas dos columnas en blanco para que el
# referente marque si esta conforme y anote lo que no.
#
# Sale del catalogo y no se escribe a mano: si una receta cambia, el diccionario cambia
# con ella. Lo que se valida es exactamente lo que el sistema calcula.
#
# Uso:  python herramientas/diccionario.py [FAMILIA] [AÑO]   (sin nada: IAAPS 2026)
# Queda en backend/datos/, que no entra al repositorio.

import sys
from pathlib import Path

from krishna.ingesta.catalogo_yaml import leer_catalogo
from krishna.salida.planilla import Hoja, Tabla, xlsx

BACKEND = Path(__file__).parents[1]
CATALOGO = BACKEND.parent / "catalogo"

# Las dudas que el catalogo deja escritas para el referente, por codigo. Son las que la
# orientacion tecnica no resuelve sola, y por eso estan aqui y en el CHANGELOG.
DUDAS_IAAPS_2026 = {
    "IAAPS-4": (
        "Se cumple hacia abajo. Pasarse de la meta se lee como la meta dividida por el "
        "resultado: ¿es así como lo evalúa el Servicio de Salud?"
    ),
    "IAAPS-12": (
        "La orientación técnica dice sumar las ingresadas antes de las 14 semanas y la "
        "columna extrasistema, pero el formato no deja que la segunda supere a la primera: "
        "¿son las mismas gestantes, y no habría que sumarlas?"
    ),
    "IAAPS-17": (
        "La sección de procedimiento dice que se evalúa solo en los cortes 2 y 4; su ficha "
        "y la tabla de cortes dicen que en los cuatro. KRISHNA lo evalúa en los cuatro: "
        "¿cuál rige?"
    ),
}


def _partes(partes):
    """Las casillas de una receta, dichas como se buscan en el libro.

    Las partes que solo cambian de columna van en una linea: IAAPS-18 son nueve edades de
    la misma fila, y nueve lineas iguales no se leen.
    """
    grupos = {}
    for parte in partes:
        donde = f"{parte.hoja} sección {parte.seccion}"
        if parte.filas:
            donde += " · filas: " + "; ".join(parte.filas)
        if parte.filas_por:
            donde += " · fila: " + " / ".join(parte.filas_por.values())
        grupos.setdefault(donde, []).extend(parte.columnas.values())
    return "\n".join(
        donde + (" · columnas: " + ", ".join(columnas) if columnas else "") for donde, columnas in grupos.items()
    )


def _de_donde(indicador):
    if indicador.no_calculable_porque:
        return f"Todavía no se calcula: {indicador.no_calculable_porque}."
    if indicador.plantilla is not None:
        return f"Plantilla, una vez por corte: {indicador.plantilla.pregunta}"
    texto = "Numerador:\n" + _partes(indicador.partes_del_numerador)
    if indicador.partes_del_denominador:
        texto += "\nDenominador:\n" + _partes(indicador.partes_del_denominador)
    elif indicador.denominador_fuente:
        texto += "\nDenominador: población inscrita validada del año anterior"
        if indicador.tramo_de_poblacion:
            texto += f", {indicador.tramo_de_poblacion.como_se_lee()}"
    return texto


def _orden(indicador):
    partes = indicador.codigo.split("-", 1)[1].replace(".", " ").split()
    return [int(p) if p.isdigit() else ord(p[0]) for p in partes]


def diccionario(familia="IAAPS", anio=2026):
    _, indicadores, _ = leer_catalogo(CATALOGO)
    de_la_familia = sorted(
        (i for i in indicadores if i.familia == familia and i.anio_normativo == anio), key=_orden
    )
    dudas = DUDAS_IAAPS_2026 if (familia, anio) == ("IAAPS", 2026) else {}
    filas = [
        [
            i.codigo,
            i.enunciado,
            i.numerador_dicho,
            i.denominador_dicho,
            i.medio_de_verificacion,
            _de_donde(i),
            ", ".join(str(c) for c in i.cortes),
            i.meta_nacional,
            i.unidad_responsable,
            dudas.get(i.codigo),
            None,
            None,
        ]
        for i in de_la_familia
    ]
    tabla = Tabla(
        ["Código", "Indicador", "Numerador", "Denominador", "Medio de verificación",
         "De dónde lo calcula KRISHNA", "Cortes", "Meta nacional", "Unidad (propuesta)",
         "Duda abierta", "¿Conforme? (sí / no)", "Observaciones"],
        filas,
        f"Diccionario {familia} {anio}",
    )
    hoja = Hoja(
        f"{familia} {anio}",
        [
            f"KRISHNA — Diccionario {familia} {anio}, para validar con el referente",
            "Cada fila es un indicador como lo calcula KRISHNA. Marque en «¿Conforme?» si la "
            "receta es la que usa el CESFAM, y anote en «Observaciones» lo que no.",
            "La unidad de cada indicador es una propuesta: confirme o corrija la que corresponde.",
            "Validado por: ____________________   Cargo: ____________________   Fecha: __________",
        ],
        [tabla],
    )
    return xlsx([hoja]), len(filas)


if __name__ == "__main__":
    familia = sys.argv[1] if len(sys.argv) > 1 else "IAAPS"
    anio = int(sys.argv[2]) if len(sys.argv) > 2 else 2026
    contenido, cuantos = diccionario(familia, anio)
    salida = BACKEND / "datos" / f"diccionario-{familia.lower()}-{anio}.xlsx"
    salida.parent.mkdir(exist_ok=True)
    salida.write_bytes(contenido)
    print(f"{cuantos} indicadores en {salida}")
