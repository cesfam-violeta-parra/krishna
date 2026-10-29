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

from krishna.dominio.catalogo import DENOMINADOR_DEL_REM, RESTA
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
    "IAAPS-7": (
        "La orientación técnica pide descontar del denominador a los niños a quienes no "
        "corresponde aplicar el test —síndrome de Down, enfermedades neurológicas—, pero el "
        "anexo de casillas no lo hace y el REM P2 no los separa. KRISHNA no los descuenta: "
        "¿de dónde sale ese número en el CESFAM?"
    ),
    "IAAPS-9.1": (
        "La fórmula divide por los casos esperados según prevalencia, el 22 % de la población "
        "inscrita, y así lo calcula KRISHNA; el anexo de casillas dice solo «Población Inscrita "
        "Validada FONASA». ¿Se divide por el 22 % o por la población entera?"
    ),
}


def _partes(partes):
    """Las casillas de una receta, dichas como se buscan en el libro.

    Las partes que solo cambian de columna van en una linea: IAAPS-18 son nueve edades de
    la misma fila, y nueve lineas iguales no se leen. Las que restan empiezan con «menos».
    """
    grupos = {}
    for parte in partes:
        donde = ("menos " if parte.operador == RESTA else "") + f"{parte.hoja} sección {parte.seccion}"
        if parte.filas:
            donde += " · filas: " + "; ".join(parte.filas)
        if parte.filas_por:
            donde += " · fila: " + " / ".join(parte.filas_por.values())
        grupos.setdefault(donde, []).append(parte.columnas)
    return "\n".join(donde + _columnas(columnas) for donde, columnas in grupos.items())


def _columnas(de_cada_parte):
    """Las columnas de unas partes, con lo que es igual en todas dicho una sola vez.

    IAAPS-6.1.A pide nueve edades, todas de mujeres: «20 - 24 años, … 60 - 64 años ·
    Mujeres», y no «Mujeres» nueve veces.
    """
    niveles = list(dict.fromkeys(nivel for columnas in de_cada_parte for nivel in columnas))
    if not niveles:
        return ""
    primera = de_cada_parte[0]
    fijos = [n for n in niveles if all(c.get(n) == primera.get(n) for c in de_cada_parte)]
    cambian = [n for n in niveles if n not in fijos]
    lo_fijo = " / ".join(primera[n] for n in fijos if primera.get(n))
    if not cambian:
        return " · columnas: " + lo_fijo
    lo_que_cambia = ", ".join(" / ".join(c[n] for n in cambian if n in c) for c in de_cada_parte)
    return " · columnas: " + lo_que_cambia + (f" · {lo_fijo}" if lo_fijo else "")


def _de_donde(indicador):
    if indicador.no_calculable_porque:
        return f"Todavía no se calcula: {indicador.no_calculable_porque}."
    if indicador.plantilla is not None:
        return f"Plantilla, una vez por corte: {indicador.plantilla.pregunta}"
    texto = "Numerador:\n" + _partes(indicador.partes_del_numerador)
    if indicador.denominador_fuente == DENOMINADOR_DEL_REM:
        return texto + "\nDenominador:\n" + _partes(indicador.partes_del_denominador)
    if not indicador.denominador_fuente:
        return texto
    texto += "\nDenominador: población inscrita validada del año anterior"
    if indicador.prevalencia is not None:
        texto += f", por {_por_ciento(indicador.prevalencia)} %"
    if indicador.tramo_de_poblacion:
        texto += f", {indicador.tramo_de_poblacion.como_se_lee()}"
    if indicador.prevalencia_por_tramo:
        texto += ", casos esperados: " + "; ".join(p.como_se_lee() for p in indicador.prevalencia_por_tramo)
    if indicador.partes_del_denominador:
        texto += "\n" + _partes(indicador.partes_del_denominador)
    return texto


def _por_ciento(numero):
    return format(numero.normalize(), "f").replace(".", ",")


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
