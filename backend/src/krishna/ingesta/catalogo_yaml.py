# El catalogo escrito en archivos: se lee de catalogo/ y se revisa antes de que toque
# la base.
#
# Hay tres clases de archivo. En catalogo/series/ esta donde queda cada tabla dentro de
# un formato del REM; en catalogo/indicadores/, la receta de cada indicador, y en
# catalogo/metas/, las metas que un documento le fija a un establecimiento para un año.
# Separados a proposito: el formato lo cambia el Ministerio y las recetas, la
# orientacion tecnica, y casi nunca el mismo año; las metas son de cada establecimiento.
#
# Revisar aqui y no despues es lo que evita el error que no avisa. Un catalogo con un
# nivel de encabezado mal escrito no falla: lee casillas que no corresponden, o
# ninguna, y entrega un numero que parece bueno. Las reglas de abajo estan puestas
# contra esa clase de error:
#
#   - cada piso del encabezado tiene que tener su nombre, porque el lector los empareja
#     de a uno y si sobra un piso lo ignora en silencio;
#   - el marcador va antes del encabezado y el encabezado antes de los datos, que es el
#     orden en que estan las cosas en el REM;
#   - una receta solo puede pedir columnas por un nivel que su seccion declare;
#   - una receta solo puede apuntar a una seccion que exista en la serie de su año.
#
# Las reglas de forma se declaran con Pandera, que es la herramienta de validacion del
# diseño, igual que para las casillas de un libro.

import itertools
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pandera.pandas as pa
import yaml

from krishna.comun.errores import ErrorDeDominio
from krishna.comun.tiempo import MESES
from krishna.dominio.catalogo import (
    CLASES_DE_META,
    DENOMINADOR_DEL_REM,
    FORMAS_DE_CUMPLIR,
    FUENTES_DE_DENOMINADOR,
    FUENTES_DE_POBLACION,
    META_NUMERO,
    OPERADORES,
    POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
    POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR,
    SUMA,
    MetaDeclarada,
    SENTIDOS,
    IndicadorDeclarado,
    ParteDeclarada,
    SeccionDeclarada,
    SerieDeclarada,
    mismo_indicador,
)
from krishna.dominio.plantilla import PlantillaDeclarada, PuntoDePlantilla, problemas_de_la_plantilla
from krishna.dominio.poblacion import SEXOS_PEDIBLES, Prevalencia, TramoPedido


class CatalogoInvalido(ErrorDeDominio):
    """El catalogo escrito no se puede cargar, y hay que decir exactamente por que."""

    def __init__(self, archivo, problemas):
        self.archivo = archivo
        self.problemas = list(problemas)
        detalle = "\n".join(f"  - {p}" for p in self.problemas)
        super().__init__(f"{archivo}:\n{detalle}")


def _texto(valor):
    """Un texto con algo escrito, o None. El YAML vacio llega como None."""
    if valor is None:
        return None
    escrito = str(valor).strip()
    return escrito or None


def _numero(valor):
    """Un numero de fila o de columna, o 0 si lo que hay escrito no lo es.

    El 0 no es un numero de fila valido, asi que lo que no se pudo leer como numero cae
    en la misma regla que lo que falta y se cuenta con la misma frase.
    """
    return valor if isinstance(valor, int) and not isinstance(valor, bool) else 0


def _fecha(valor):
    """Una fecha de vigencia, venga como fecha o escrita como texto.

    El YAML convierte 2026-01-01 en una fecha, pero '2026-01-01' entre comillas queda
    como texto. Si eso llegara asi a la comparacion, la fecha guardada y la escrita
    nunca serian iguales y el cargador corregiria el mismo texto para siempre. Lo que
    no se pueda leer como fecha vuelve como esta y lo rechaza la revision.
    """
    if valor is None or isinstance(valor, date):
        return valor.date() if isinstance(valor, datetime) else valor
    try:
        return date.fromisoformat(str(valor).strip())
    except ValueError:
        return valor


def _factor(valor):
    """El factor que multiplica el resultado: 100 para un porcentaje, 1 para una tasa.

    Lo que no se pueda leer como numero vuelve como cero, que es justo lo que la regla
    del factor no deja pasar.
    """
    try:
        return Decimal(str(valor))
    except (ArithmeticError, ValueError):
        return Decimal(0)


def _columna_de_objetos(valores):
    """Una columna que conserva cada valor como vino, sin que pandas lo convierta."""
    return pd.Series(list(valores), dtype=object)


def _pisos_emparejados(fila):
    """Cada piso del encabezado tiene que tener su nombre."""
    return len(fila["filas_encabezado"]) == len(fila["niveles_encabezado"])


def _en_orden(fila):
    """El marcador, despues el encabezado, despues los datos."""
    filas = fila["filas_encabezado"]
    if not filas:
        return False
    return fila["fila_marcador"] < min(filas) and max(filas) < fila["primera_fila_dato"]


def _receta_o_razon(fila):
    """O dice de donde sale su numerador, o dice por que todavia no se puede calcular.

    El numerador sale de partes del REM o de una plantilla. Las dos cosas a la vez se
    contradicen: una receta que ademas declara que no se puede calcular dejaria al
    sistema calculando algo que el propio catalogo da por imposible. Ninguna de las dos
    es un indicador del que no se sabe nada.
    """
    tiene_receta = len(fila["partes_del_numerador"]) > 0 or fila["plantilla"] is not None
    return tiene_receta != (fila["no_calculable_porque"] is not None)


def _plantilla_sola(fila):
    """Una plantilla trae su numerador y su denominador: no lleva partes ni otra fuente."""
    escrita = fila["plantilla"]
    if escrita is None:
        return True
    return (
        isinstance(escrita, dict)
        and not fila["partes_del_numerador"]
        and not fila["partes_del_denominador"]
        and fila["denominador_fuente"] is None
    )


def _plantilla(escrita):
    """La plantilla de una receta, ya revisada por _plantilla_sola, o None."""
    if not isinstance(escrita, dict):
        return None
    puntos = tuple(
        PuntoDePlantilla(
            clave=str(p.get("clave") or "").strip(),
            nombre=str(p.get("nombre") or "").strip(),
            grupo=_texto(p.get("grupo")),
            cuenta=p.get("cuenta", True) is not False,
        )
        for p in (escrita.get("puntos") or [])
        if isinstance(p, dict)
    )
    return PlantillaDeclarada(
        tipo=str(escrita.get("tipo") or ""),
        pregunta=" ".join(str(escrita.get("pregunta") or "").split()),
        puntos=puntos,
    )


def _denominador_completo(fila):
    """Un denominador que sale del REM dice de que partes; uno de la poblacion puede
    corregirla con partes, y sin fuente no hay partes.

    Sin esta regla, declarar la fuente y olvidar las partes daria un denominador de
    cero y una division que nadie podria explicar; y declarar partes sin la fuente las
    dejaria guardadas sin que nadie las sume, en silencio. La poblacion se corrige en
    IAAPS-6.1.A, que a las mujeres inscritas les resta las embarazadas en control.
    """
    tiene_partes = len(fila["partes_del_denominador"]) > 0
    if fila["denominador_fuente"] == DENOMINADOR_DEL_REM:
        return tiene_partes
    return fila["denominador_fuente"] in FUENTES_DE_POBLACION or not tiene_partes


def _partes_bien_escritas(fila):
    """Cada parte suma o resta, y pide cada columna con un texto o con una lista de textos."""
    for parte in list(fila["partes_del_numerador"]) + list(fila["partes_del_denominador"]):
        if not isinstance(parte, dict) or str(parte.get("operador", SUMA)) not in OPERADORES:
            return False
        for valor in (parte.get("columnas") or {}).values():
            valores = valor if isinstance(valor, list) else [valor]
            if not valores or any(v is None or isinstance(v, (list, dict)) for v in valores):
                return False
    return True


def _por_ciento(valor):
    """Un por ciento escrito como numero —22, 1.8—, o None si no es uno entre 0 y 100."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float, str)):
        return None
    try:
        numero = Decimal(str(valor))
    except (ArithmeticError, ValueError):
        return None
    return numero if numero.is_finite() and 0 < numero <= 100 else None


def _prevalencia_completa(fila):
    """La prevalencia de toda la poblacion va con la poblacion inscrita, y es un por ciento."""
    escrita = fila["prevalencia"]
    if escrita is None:
        return True
    return fila["denominador_fuente"] == POBLACION_INSCRITA_DEL_ANIO_ANTERIOR and _por_ciento(escrita) is not None


def _peso(escrito):
    """El peso en el indice como numero, o None si no esta escrito."""
    if escrito is None:
        return None
    try:
        return Decimal(str(escrito))
    except (ArithmeticError, ValueError):
        return Decimal(-1)


def _indice_completo(fila):
    """El peso y la forma de cumplir van juntos, y el peso no es negativo."""
    peso, forma = fila["peso_en_el_indice"], fila["cumplimiento"]
    if peso is None and forma is None:
        return True
    return peso is not None and peso >= 0 and forma in FORMAS_DE_CUMPLIR


def _es_entero(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


def _tramo_completo(fila):
    """Un denominador que sale de la poblacion por tramo dice que tramo, y solo ese lo dice.

    El tramo es un sexo —hombres, mujeres o ambos— y un rango de edad en años; sin hasta,
    es «y mas». Igual que con las partes del denominador: la fuente sin tramo no se
    podria calcular, y un tramo sin la fuente quedaria escrito sin que nadie lo use.

    Si divide por los casos esperados, en vez de un tramo dice la prevalencia de cada
    uno: uno de los dos, nunca los dos.
    """
    escrito, por_tramo = fila["tramo_de_poblacion"], fila["prevalencia_por_tramo"]
    if fila["denominador_fuente"] != POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR:
        return escrito is None and por_tramo is None
    if (escrito is None) == (por_tramo is None):
        return False
    if escrito is not None:
        return _tramo_valido(escrito)
    return (
        isinstance(por_tramo, list)
        and len(por_tramo) > 0
        and all(_tramo_valido(p) and _por_ciento(p.get("prevalencia")) is not None for p in por_tramo)
    )


def _tramo_valido(escrito):
    if not isinstance(escrito, dict):
        return False
    desde, hasta = escrito.get("desde"), escrito.get("hasta")
    return (
        escrito.get("sexo") in SEXOS_PEDIBLES
        and _es_entero(desde)
        and desde >= 0
        and (hasta is None or (_es_entero(hasta) and hasta >= desde))
    )


def _tramo(escrito):
    """El tramo pedido de una receta, ya revisado por _tramo_completo, o None."""
    if not isinstance(escrito, dict):
        return None
    return TramoPedido(str(escrito["sexo"]), int(escrito["desde"]), escrito.get("hasta"))


def _prevalencias(escritas):
    """La prevalencia de cada tramo, ya revisada por _tramo_completo."""
    if not isinstance(escritas, list):
        return ()
    return tuple(Prevalencia(_tramo(p), _por_ciento(p["prevalencia"])) for p in escritas)


def _codigos_anteriores(escrito, anio, codigo):
    """Los codigos de este indicador en años anteriores, y lo que este mal escrito.

    Es un diccionario de año a codigo, o a nada si ese año el indicador no existia. Los
    años tienen que ser anteriores al del archivo: es el año nuevo el que renumera.
    """
    if escrito is None:
        return None, []
    if not isinstance(escrito, dict) or not escrito:
        return None, [f"indicador {codigo}: codigos_anteriores tiene que decir, por año, el codigo de entonces"]
    leidos, problemas = {}, []
    for clave, valor in escrito.items():
        if not _es_entero(clave) or clave >= anio:
            problemas.append(f"indicador {codigo}: en codigos_anteriores, {clave} no es un año anterior a {anio}")
            continue
        if valor is not None and not _texto(valor):
            problemas.append(f"indicador {codigo}: en codigos_anteriores, el codigo de {clave} esta vacio")
            continue
        leidos[int(clave)] = None if valor is None else str(valor).strip()
    return leidos, problemas


def _vigencia_en_orden(fila):
    """Una vigencia que termina antes de empezar no dice nada."""
    hasta = fila["vigente_hasta"]
    return hasta is None or not isinstance(hasta, date) or fila["vigente_desde"] <= hasta


ESQUEMA_DE_SECCIONES = pa.DataFrameSchema(
    {
        "hoja": pa.Column(str, pa.Check.str_matches(r"^[A-Z]+\d+[a-z]?$", name="hoja")),
        "codigo": pa.Column(str, pa.Check.str_length(min_value=1, name="codigo")),
        "nombre": pa.Column(str, pa.Check.str_length(min_value=1, name="nombre")),
        "fila_marcador": pa.Column(int, pa.Check.ge(1, name="fila_marcador")),
        "columna_etiquetas": pa.Column(int, pa.Check.ge(1, name="columna_etiquetas")),
        "primera_fila_dato": pa.Column(int, pa.Check.ge(2, name="primera_fila_dato")),
        "filas_encabezado": pa.Column(object),
        "niveles_encabezado": pa.Column(object),
    },
    checks=[
        pa.Check(lambda t: t.apply(_pisos_emparejados, axis=1), name="pisos_emparejados"),
        pa.Check(lambda t: t.apply(_en_orden, axis=1), name="en_orden"),
    ],
    unique=["hoja", "codigo"],
    strict=False,
)

ESQUEMA_DE_INDICADORES = pa.DataFrameSchema(
    {
        "codigo": pa.Column(str, pa.Check.str_length(min_value=1, name="codigo"), unique=True),
        "familia": pa.Column(str, pa.Check.str_length(min_value=1, name="familia")),
        "enunciado": pa.Column(str, pa.Check.str_length(min_value=1, name="enunciado")),
        "factor": pa.Column(object, pa.Check(lambda v: v > 0, element_wise=True, name="factor")),
        "partes_del_numerador": pa.Column(object),
        "partes_del_denominador": pa.Column(object),
        "no_calculable_porque": pa.Column(object, nullable=True),
        "sentido": pa.Column(
            object,
            pa.Check(lambda v: v is None or v in SENTIDOS, element_wise=True, name="sentido"),
            nullable=True,
        ),
        "cortes": pa.Column(
            object,
            pa.Check(
                lambda v: all(isinstance(c, int) and 1 <= c <= 4 for c in v),
                element_wise=True,
                name="cortes",
            ),
        ),
        "denominador_fuente": pa.Column(
            object,
            pa.Check(
                lambda v: v is None or v in FUENTES_DE_DENOMINADOR,
                element_wise=True,
                name="denominador_fuente",
            ),
            nullable=True,
        ),
        "vigente_desde": pa.Column(
            object,
            pa.Check(lambda v: isinstance(v, date), element_wise=True, name="vigente_desde"),
        ),
        "vigente_hasta": pa.Column(
            object,
            pa.Check(
                lambda v: v is None or isinstance(v, date),
                element_wise=True,
                name="vigente_hasta",
            ),
            nullable=True,
        ),
    },
    checks=[
        pa.Check(lambda t: t.apply(_vigencia_en_orden, axis=1), name="vigencia_en_orden"),
        pa.Check(lambda t: t.apply(_receta_o_razon, axis=1), name="receta_o_razon"),
        pa.Check(lambda t: t.apply(_denominador_completo, axis=1), name="denominador_completo"),
        pa.Check(lambda t: t.apply(_tramo_completo, axis=1), name="tramo_completo"),
        pa.Check(lambda t: t.apply(_prevalencia_completa, axis=1), name="prevalencia_completa"),
        pa.Check(lambda t: t.apply(_partes_bien_escritas, axis=1), name="partes_bien_escritas"),
        pa.Check(lambda t: t.apply(_plantilla_sola, axis=1), name="plantilla_sola"),
        pa.Check(lambda t: t.apply(_indice_completo, axis=1), name="indice_completo"),
    ],
    strict=False,
)

# Lo que se le dice a quien escribio el catalogo cuando una regla no se cumple.
MENSAJES = {
    "hoja": "la hoja se nombra como en el REM: A04, A19a",
    "codigo": "falta el codigo de la seccion o del indicador",
    "nombre": "falta el nombre",
    "enunciado": "falta el enunciado",
    "familia": "falta la familia",
    "fila_marcador": "la fila del marcador tiene que ser un numero de fila",
    "columna_etiquetas": "la columna de las etiquetas tiene que ser un numero de columna",
    "primera_fila_dato": "la primera fila con datos tiene que ser un numero de fila",
    "pisos_emparejados": "sobra o falta un nombre de nivel: hay un nombre por fila de encabezado",
    "en_orden": "el marcador va antes del encabezado, y el encabezado antes de los datos",
    "factor": "el factor multiplica el resultado y tiene que ser mayor que cero",
    "sentido": (
        "hacia donde se cumple la meta se escribe hacia_arriba o hacia_abajo; sin eso el"
        " sistema no puede decir si un numero alcanza"
    ),
    "cortes": "los cortes en que se evalua un indicador van entre 1 y 4",
    "denominador_completo": (
        "un denominador que sale del REM dice de que partes se suma; uno que sale de la"
        " poblacion puede corregirla con partes; y sin fuente no hay partes"
    ),
    "tramo_completo": (
        "un denominador que sale de la poblacion por tramo dice de que tramo —sexo"
        " (hombres, mujeres o ambos), desde y hasta, en años, sin hasta si es «y mas»—,"
        " o la prevalencia de cada tramo si divide por los casos esperados; uno de los"
        " dos, y solo ese lo dice"
    ),
    "prevalencia_completa": (
        "la prevalencia es un por ciento, entre 0 y 100, de la poblacion inscrita validada:"
        " va solo con esa fuente de denominador"
    ),
    "partes_bien_escritas": (
        "una parte suma o resta —operador: resta—, y pide cada columna con un texto o con"
        " una lista de textos"
    ),
    "receta_o_razon": (
        "un indicador dice de donde sale su numerador —partes del REM o una plantilla—, o"
        " dice por que todavia no se puede calcular; nunca las dos cosas y nunca ninguna"
    ),
    "indice_completo": (
        "un indicador que entra al indice dice cuanto pesa —un numero, sin el signo %— y"
        " como se cumple: total o progresivo; los dos, o ninguno"
    ),
    "plantilla_sola": (
        "una plantilla trae su propio numerador y denominador: no lleva partes del REM ni"
        " fuente de denominador"
    ),
    "vigente_desde": "falta desde cuando rige el indicador, o no es una fecha",
    "vigente_hasta": "hasta cuando rige el indicador no es una fecha",
    "vigencia_en_orden": "la vigencia termina antes de empezar",
    "denominador_fuente": (
        "el denominador se pide a una fuente que el sistema no conoce; las que conoce son "
        + ", ".join(sorted(FUENTES_DE_DENOMINADOR))
    ),
}


def _revisar(esquema, tabla, archivo, nombra):
    """Pasa una tabla por su esquema y traduce los fallos a frases con su culpable."""
    try:
        esquema.validate(tabla, lazy=True)
    except pa.errors.SchemaErrors as errores:
        problemas = []
        for fallo in errores.failure_cases.itertuples():
            regla = MENSAJES.get(fallo.check, fallo.check)
            quien = nombra(fallo.index) if fallo.index is not None else ""
            problemas.append(f"{quien}: {regla}" if quien else regla)
        raise CatalogoInvalido(archivo, sorted(set(problemas))) from errores


def _meses_que_informa(escritos):
    """Los meses en que se informa una serie, escritos con su nombre, y lo mal escrito.

    Sin meses, la serie se informa todos los meses y vuelve None. Se escriben con su
    nombre y no con su numero porque quien mantiene el catalogo lee «junio» de una vez.
    """
    if escritos is None:
        return None, []
    if not isinstance(escritos, list) or not escritos:
        return None, ["meses es la lista de meses en que se informa la serie: [junio, diciembre]"]
    meses, problemas = [], []
    for escrito in escritos:
        nombre = str(escrito).strip().lower()
        if nombre not in MESES:
            problemas.append(f"en meses, {escrito!r} no es un mes: se escriben con su nombre, como junio")
        elif MESES.index(nombre) + 1 in meses:
            problemas.append(f"en meses, {nombre} esta dos veces")
        else:
            meses.append(MESES.index(nombre) + 1)
    return tuple(sorted(meses)), problemas


def leer_serie(archivo: Path) -> SerieDeclarada:
    """Lee un archivo de catalogo/series/ y devuelve el formato que declara."""
    escrito = yaml.safe_load(archivo.read_text(encoding="utf-8")) or {}
    cabecera = escrito.get("serie") or {}
    secciones = escrito.get("secciones") or []

    faltan = [campo for campo in ("codigo", "nombre", "anio_normativo") if not cabecera.get(campo)]
    if faltan:
        raise CatalogoInvalido(archivo, [f"la serie no dice {campo}" for campo in faltan])
    if not secciones:
        raise CatalogoInvalido(archivo, ["la serie no declara ninguna seccion"])

    meses, problemas = _meses_que_informa(cabecera.get("meses"))
    se_suma = cabecera.get("se_suma", True)
    if not isinstance(se_suma, bool):
        problemas.append(
            "se_suma va true, si las cifras de la serie se suman de un mes a otro, o false si"
            " cada libro dice cuantas personas hay en control a su fecha"
        )
    if problemas:
        raise CatalogoInvalido(archivo, problemas)

    tabla = pd.DataFrame({
        "hoja": [str(s.get("hoja") or "") for s in secciones],
        "codigo": [str(s.get("codigo") or "") for s in secciones],
        "nombre": [str(s.get("nombre") or "") for s in secciones],
        "fila_marcador": [_numero(s.get("fila_marcador")) for s in secciones],
        "columna_etiquetas": [_numero(s.get("columna_etiquetas", 1)) for s in secciones],
        "primera_fila_dato": [_numero(s.get("primera_fila_dato")) for s in secciones],
        "filas_encabezado": _columna_de_objetos(
            list(s.get("filas_encabezado") or []) for s in secciones
        ),
        "niveles_encabezado": _columna_de_objetos(
            list(s.get("niveles_encabezado") or []) for s in secciones
        ),
    })
    _revisar(
        ESQUEMA_DE_SECCIONES,
        tabla,
        archivo,
        lambda i: f"seccion {tabla.at[i, 'hoja']} {tabla.at[i, 'codigo']}".strip(),
    )

    return SerieDeclarada(
        codigo=str(cabecera["codigo"]),
        nombre=str(cabecera["nombre"]),
        anio_normativo=int(cabecera["anio_normativo"]),
        formato=_texto(cabecera.get("formato")),
        meses=meses,
        se_suma=se_suma,
        secciones=tuple(
            SeccionDeclarada(
                hoja=str(s["hoja"]),
                codigo=str(s["codigo"]),
                nombre=str(s["nombre"]),
                fila_marcador=int(s["fila_marcador"]),
                filas_encabezado=tuple(int(f) for f in s["filas_encabezado"]),
                niveles_encabezado=tuple(str(n) for n in s["niveles_encabezado"]),
                columna_etiquetas=int(s.get("columna_etiquetas", 1)),
                primera_fila_dato=int(s["primera_fila_dato"]),
                dimensiones_de_fila=(
                    {str(k): int(v) for k, v in s["dimensiones_de_fila"].items()}
                    if s.get("dimensiones_de_fila")
                    else None
                ),
            )
            for s in secciones
        ),
    )


def _columnas_de_a_una(columnas):
    """Las columnas de una parte que pide varias de un nivel, de a una.

    Una receta puede pedir en una lista lo que serian partes iguales que solo cambian de
    columna: los ingresos de salud mental de 0 a 4 años, de 5 a 9… hasta 80 y mas son
    diecisiete partes, y escritas de a una no se leen. Se guardan igual, como partes
    separadas, que es lo que sabe sumar el lector. Si dos niveles traen lista, va cada
    combinacion.
    """
    niveles = list(columnas)
    opciones = [valor if isinstance(valor, list) else [valor] for valor in columnas.values()]
    return [
        {str(nivel): str(valor) for nivel, valor in zip(niveles, combinacion, strict=True)}
        for combinacion in itertools.product(*opciones)
    ]


def _partes(escritas) -> tuple[ParteDeclarada, ...]:
    """Las partes de un numerador o de un denominador: se declaran igual las dos."""
    return tuple(
        ParteDeclarada(
            hoja=str(p.get("hoja") or ""),
            seccion=str(p.get("seccion") or ""),
            columnas=columnas,
            filas=tuple(str(f) for f in p["filas"]) if p.get("filas") else None,
            filas_por=(
                {str(k): str(v) for k, v in p["filas_por"].items()}
                if p.get("filas_por")
                else None
            ),
            operador=str(p.get("operador", SUMA)),
        )
        for p in (escritas or [])
        for columnas in _columnas_de_a_una(p.get("columnas") or {})
    )


def leer_indicadores(archivo: Path) -> list[IndicadorDeclarado]:
    """Lee un archivo de catalogo/indicadores/ y devuelve las recetas que declara."""
    escrito = yaml.safe_load(archivo.read_text(encoding="utf-8")) or {}
    familia = _texto(escrito.get("familia"))
    anio = escrito.get("anio_normativo")
    vigente_desde = escrito.get("vigente_desde")
    indicadores = escrito.get("indicadores") or []

    if not familia or not anio:
        raise CatalogoInvalido(
            archivo, ["el archivo no dice de que familia y de que año normativo es"]
        )
    if not indicadores:
        raise CatalogoInvalido(archivo, ["el archivo no declara ningun indicador"])

    tabla = pd.DataFrame({
        "codigo": [str(i.get("codigo") or "") for i in indicadores],
        "familia": [str(i.get("familia") or familia) for i in indicadores],
        "enunciado": [str(i.get("enunciado") or "") for i in indicadores],
        "factor": _columna_de_objetos(_factor(i.get("factor", 100)) for i in indicadores),
        "partes_del_numerador": _columna_de_objetos(
            list(i.get("partes_del_numerador") or []) for i in indicadores
        ),
        "partes_del_denominador": _columna_de_objetos(
            list(i.get("partes_del_denominador") or []) for i in indicadores
        ),
        "no_calculable_porque": _columna_de_objetos(
            _texto(i.get("no_calculable_porque")) for i in indicadores
        ),
        "sentido": _columna_de_objetos(_texto(i.get("sentido")) for i in indicadores),
        "cortes": _columna_de_objetos(list(i.get("cortes") or []) for i in indicadores),
        "denominador_fuente": _columna_de_objetos(
            _texto(i.get("denominador_fuente")) for i in indicadores
        ),
        "tramo_de_poblacion": _columna_de_objetos(
            i.get("tramo_de_poblacion") for i in indicadores
        ),
        "prevalencia": _columna_de_objetos(i.get("prevalencia") for i in indicadores),
        "prevalencia_por_tramo": _columna_de_objetos(
            i.get("prevalencia_por_tramo") for i in indicadores
        ),
        "plantilla": _columna_de_objetos(i.get("plantilla") for i in indicadores),
        "peso_en_el_indice": _columna_de_objetos(_peso(i.get("peso_en_el_indice")) for i in indicadores),
        "cumplimiento": _columna_de_objetos(_texto(i.get("cumplimiento")) for i in indicadores),
        "vigente_desde": _columna_de_objetos(
            _fecha(i.get("vigente_desde", vigente_desde)) for i in indicadores
        ),
        "vigente_hasta": _columna_de_objetos(_fecha(i.get("vigente_hasta")) for i in indicadores),
    })
    _revisar(
        ESQUEMA_DE_INDICADORES,
        tabla,
        archivo,
        lambda i: f"indicador {tabla.at[i, 'codigo']}".strip() or "un indicador",
    )

    leidos = [
        IndicadorDeclarado(
            codigo=str(i["codigo"]),
            familia=str(i.get("familia") or familia),
            anio_normativo=int(i.get("anio_normativo", anio)),
            enunciado=str(i["enunciado"]),
            factor=_factor(i.get("factor", 100)),
            denominador_fuente=_texto(i.get("denominador_fuente")),
            partes_del_numerador=_partes(i.get("partes_del_numerador")),
            partes_del_denominador=_partes(i.get("partes_del_denominador")),
            tramo_de_poblacion=_tramo(i.get("tramo_de_poblacion")),
            prevalencia=_por_ciento(i.get("prevalencia")) if i.get("prevalencia") is not None else None,
            prevalencia_por_tramo=_prevalencias(i.get("prevalencia_por_tramo")),
            plantilla=_plantilla(i.get("plantilla")),
            no_calculable_porque=_texto(i.get("no_calculable_porque")),
            sentido=_texto(i.get("sentido")),
            meta_nacional=_texto(i.get("meta_nacional")),
            importancia_relativa=_texto(i.get("importancia_relativa")),
            cortes=tuple(int(c) for c in (i.get("cortes") or [])),
            peso_en_el_indice=_peso(i.get("peso_en_el_indice")),
            cumplimiento=_texto(i.get("cumplimiento")),
            codigos_anteriores=_codigos_anteriores(i.get("codigos_anteriores"), int(anio), str(i["codigo"]))[0],
            numerador_dicho=_texto(i.get("numerador")),
            denominador_dicho=_texto(i.get("denominador")),
            medio_de_verificacion=_texto(i.get("medio_de_verificacion")),
            advertencia=_texto(i.get("advertencia")),
            unidad_responsable=_texto(i.get("unidad_responsable")),
            vigente_desde=_fecha(i.get("vigente_desde", vigente_desde)),
            vigente_hasta=_fecha(i.get("vigente_hasta")),
        )
        for i in indicadores
    ]

    # Como esta armada una plantilla se revisa con la regla del dominio, que es la que
    # sabe que una lista necesita puntos y que alguno tiene que contar.
    problemas = [
        problema
        for i in indicadores
        for problema in _codigos_anteriores(i.get("codigos_anteriores"), int(anio), str(i.get("codigo")))[1]
    ] + [
        f"indicador {indicador.codigo}: {problema}"
        for indicador in leidos
        if indicador.plantilla is not None
        for problema in problemas_de_la_plantilla(indicador.plantilla)
    ]
    if problemas:
        raise CatalogoInvalido(archivo, problemas)
    return leidos


def leer_metas(archivo: Path) -> list[MetaDeclarada]:
    """Lee un archivo de catalogo/metas/ y devuelve lo que ese documento le exige.

    Una meta sin clase escrita es un numero, que es el caso corriente. Las otras dos
    —«no aplica» y «linea base»— se escriben, porque son un pronunciamiento del
    documento y no un dato que falte.
    """
    escrito = yaml.safe_load(archivo.read_text(encoding="utf-8")) or {}
    establecimiento = escrito.get("establecimiento") or {}
    deis = _texto(establecimiento.get("deis"))
    anio = escrito.get("anio_normativo")
    fuente = _texto(escrito.get("fuente"))
    metas = escrito.get("metas") or []

    problemas = []
    if not deis:
        problemas.append("el archivo no dice de que establecimiento son las metas")
    if not anio:
        problemas.append("el archivo no dice de que año normativo son las metas")
    if not fuente:
        problemas.append("el archivo no dice de que documento salieron las metas")
    if not metas:
        problemas.append("el archivo no declara ninguna meta")
    if problemas:
        raise CatalogoInvalido(archivo, problemas)

    leidas, vistos = [], set()
    for meta in metas:
        codigo = _texto(meta.get("codigo"))
        clase = _texto(meta.get("clase")) or META_NUMERO
        valor = meta.get("valor")

        if not codigo:
            problemas.append("hay una meta sin indicador")
            continue
        if codigo in vistos:
            problemas.append(f"{codigo} tiene dos metas en el mismo archivo")
        vistos.add(codigo)
        if clase not in CLASES_DE_META:
            problemas.append(
                f"{codigo}: la meta se escribe con un numero, o como no_aplica o"
                f" linea_base; dice {clase!r}"
            )
            continue
        if (clase == META_NUMERO) != (valor is not None):
            problemas.append(
                f"{codigo}: una meta con numero lleva valor y una sin numero no lo lleva"
            )
            continue

        leidas.append(MetaDeclarada(
            codigo=codigo,
            anio_normativo=int(anio),
            deis=deis,
            clase=clase,
            valor=_factor(valor) if valor is not None else None,
            fuente=fuente,
        ))

    if problemas:
        raise CatalogoInvalido(archivo, problemas)
    return leidas


def leer_catalogo(carpeta):
    """Lee la carpeta entera y revisa que sus archivos calcen entre si.

    Devuelve las series, los indicadores y las metas declarados. Las revisiones que solo
    se pueden hacer aqui, con todos los archivos a la vista, son cinco: que cada parte
    apunte a una seccion que exista en la serie de su año; que pida sus columnas por un
    nivel que esa seccion tenga; que, si elige filas por su significado, la seccion
    declare esas dimensiones de fila; que la identidad entre años calce —el codigo
    anterior que declara un indicador existe, y dos indicadores de un año no dicen ser
    el mismo de otro—; y que ninguna meta con numero sea de un indicador que no dice
    hacia donde se cumple.
    """
    carpeta = Path(carpeta)
    if not carpeta.is_dir():
        raise CatalogoInvalido(carpeta, ["no existe esa carpeta"])

    series = [leer_serie(a) for a in sorted((carpeta / "series").glob("*.yaml"))]
    indicadores = []
    for archivo in sorted((carpeta / "indicadores").glob("*.yaml")):
        indicadores.extend(leer_indicadores(archivo))
    metas = []
    for archivo in sorted((carpeta / "metas").glob("*.yaml")):
        metas.extend(leer_metas(archivo))

    if not series:
        raise CatalogoInvalido(carpeta / "series", ["no hay ningun formato declarado"])

    # Las secciones de cada año, para revisar contra ellas las recetas de ese mismo año.
    por_anio = {}
    for serie in series:
        for seccion in serie.secciones:
            por_anio[(serie.anio_normativo, seccion.hoja, seccion.codigo)] = seccion

    problemas = []
    for indicador in indicadores:
        for parte in indicador.partes_del_numerador + indicador.partes_del_denominador:
            seccion = por_anio.get((indicador.anio_normativo, parte.hoja, parte.seccion))
            if seccion is None:
                problemas.append(
                    f"{indicador.codigo} pide {parte.hoja} seccion {parte.seccion},"
                    f" que no esta declarada para {indicador.anio_normativo}"
                )
                continue
            desconocidos = set(parte.columnas) - set(seccion.niveles_encabezado)
            if desconocidos:
                problemas.append(
                    f"{indicador.codigo} pide las columnas de {parte.hoja} seccion {parte.seccion}"
                    f" por {', '.join(sorted(desconocidos))}, y esa seccion tiene"
                    f" {', '.join(seccion.niveles_encabezado)}"
                )
            # Elegir filas por significado necesita que la seccion diga que columnas
            # forman la identidad de una fila. Sin eso el lector no arma la ruta y la
            # receta no encontraria ninguna casilla, en silencio.
            if parte.filas_por:
                dimensiones = set(seccion.dimensiones_de_fila or {})
                if not dimensiones:
                    problemas.append(
                        f"{indicador.codigo} elige filas de {parte.hoja} seccion"
                        f" {parte.seccion} por su significado, y esa seccion no declara"
                        " sus dimensiones de fila"
                    )
                elif set(parte.filas_por) - dimensiones:
                    faltan = sorted(set(parte.filas_por) - dimensiones)
                    problemas.append(
                        f"{indicador.codigo} elige filas de {parte.hoja} seccion"
                        f" {parte.seccion} por {', '.join(faltan)}, y esa seccion tiene"
                        f" {', '.join(sorted(dimensiones))}"
                    )
    # Que indicador de un año es el mismo en otro. Se revisa aqui porque hacen falta los
    # archivos de todos los años a la vez: dos indicadores nuevos no pueden decir ser el
    # mismo viejo.
    _, de_la_identidad = mismo_indicador(
        (i.anio_normativo, i.codigo, i.codigos_anteriores) for i in indicadores
    )
    problemas.extend(de_la_identidad)

    # Una meta con numero sobre un indicador que no dice hacia donde se cumple no se
    # puede juzgar: el sistema no sabria si pasarse de la meta es bueno o malo. Se
    # revisa aqui porque hace falta ver las dos cosas a la vez. Por codigo y año: un
    # codigo puede ser otro indicador en otro año.
    sentido_de = {(i.codigo, i.anio_normativo): i.sentido for i in indicadores}
    for meta in metas:
        clave = (meta.codigo, meta.anio_normativo)
        if meta.exige_un_numero and clave in sentido_de and not sentido_de[clave]:
            problemas.append(
                f"{meta.codigo} tiene una meta de {meta.valor} y no dice hacia donde se"
                " cumple: le falta sentido en el catalogo de indicadores"
            )

    if problemas:
        raise CatalogoInvalido(carpeta, problemas)

    return series, indicadores, metas
