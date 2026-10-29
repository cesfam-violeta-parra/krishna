# Que forma tiene el catalogo y cuando una receta dejo de ser la misma.
#
# El catalogo es lo que KRISHNA sabe de los indicadores antes de ver un solo dato: que
# mide cada uno, de que hoja y de que filas del REM sale su numerador, con que se
# divide. Vive escrito en catalogo/, se carga a la base, y de ahi lo lee el motor.
#
# Aqui esta la forma de lo declarado y una sola regla, que es la que importa: separar
# lo que cambia el numero de lo que cambia como se lee.
#
#   Si cambia la receta —el factor, de donde sale el denominador, o las partes que
#   suma el numerador— el indicador ya no se calcula igual, y lo nuevo entra como una
#   version nueva. Las mediciones que ya se calcularon siguen apuntando a la suya, asi
#   que marzo se puede recalcular con la regla que regia en marzo (RN2).
#
#   Si cambia solo el texto —el enunciado, como se dice el denominador, el medio de
#   verificacion— el numero es el mismo y una version nueva seria mentira: diria que
#   hubo un cambio de regla donde solo se arreglo la ortografia. Eso se corrige en la
#   version que rige, igual que hizo la migracion c4b8e2d1a930 con el «ano» de IAAPS-3.
#
# Nada de esto sabe de YAML ni de SQL. Quien lee el archivo es ingesta, quien lo
# guarda es almacen.

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from krishna.dominio.plantilla import PlantillaDeclarada
from krishna.dominio.poblacion import Prevalencia, TramoPedido

# De donde puede salir un denominador que no viene en el REM. Un indicador que no
# nombra ninguna queda sin denominador, y entonces no se calcula y dice por que: nunca
# se presenta como cero ni se imputa un valor (RN5).
#
# La lista esta aqui y no en el paso a paso de la carga para que escribir una fuente
# que no existe se note al cargar el catalogo, y no meses despues cuando el indicador
# aparezca en pantalla como no calculable sin que nadie entienda por que.
POBLACION_INSCRITA_DEL_ANIO_ANTERIOR = "poblacion_inscrita_validada_anio_anterior"

# Hay indicadores cuyo denominador tambien sale del REM: IAAPS-4 divide las
# interconsultas generadas por el total de controles y consultas realizadas, y las dos
# cifras estan en el mismo libro. Importa distinguirlos porque al acumular un corte la
# poblacion no se suma —es el mismo numero todos los meses— y esto si.
DENOMINADOR_DEL_REM = "rem"

# Y hay indicadores que no dividen por toda la poblacion sino por una parte: IAAPS-6.2
# divide por las personas de 65 años y mas. La receta dice que tramo en
# tramo_de_poblacion, y sale de la poblacion por sexo y edad del año anterior.
POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR = "poblacion_por_tramo_anio_anterior"

# Como se cumple un indicador en el indice: entero en cada corte que se evalua, o de a
# poco, con una parte de la meta esperada en cada corte (dominio/indice.py).
CUMPLIMIENTO_TOTAL = "total"
CUMPLIMIENTO_PROGRESIVO = "progresivo"
FORMAS_DE_CUMPLIR = frozenset({CUMPLIMIENTO_TOTAL, CUMPLIMIENTO_PROGRESIVO})

FUENTES_DE_DENOMINADOR = frozenset({
    POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
    DENOMINADOR_DEL_REM,
    POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR,
})
FUENTES_DE_POBLACION = frozenset({
    POBLACION_INSCRITA_DEL_ANIO_ANTERIOR,
    POBLACION_POR_TRAMO_DEL_ANIO_ANTERIOR,
})

# Como entra una parte en su lado de la division. Casi todas suman; algunas restan:
# IAAPS-6.1.A le quita a las mujeres inscritas las embarazadas en control, y la
# poblacion en control de salud mental de IAAPS-9.1 pierde a los que egresaron.
SUMA = "suma"
RESTA = "resta"
OPERADORES = frozenset({SUMA, RESTA})


@dataclass(frozen=True)
class SeccionDeclarada:
    """Donde esta una tabla del REM dentro de su libro.

    Es lo mismo que dominio.puertos.Seccion, mas el nombre y el codigo que el lector no
    necesita y el catalogo si: al lector se le entrega una posicion, y el catalogo
    guarda tambien como se llama la seccion y de que serie es.
    """

    hoja: str
    codigo: str
    nombre: str
    fila_marcador: int
    filas_encabezado: tuple[int, ...]
    niveles_encabezado: tuple[str, ...]
    columna_etiquetas: int
    primera_fila_dato: int
    dimensiones_de_fila: dict[str, int] | None = None


@dataclass(frozen=True)
class SerieDeclarada:
    """Un formato del REM: la serie A del 2026 y donde esta cada una de sus secciones.

    meses son los meses en que se informa, o None si es todos: la serie P se informa a
    junio y a diciembre. se_suma dice si sus cifras se suman de un mes a otro, como las
    atenciones de la serie A, o si cada libro es una foto de cuantas personas hay en
    control a esa fecha, como en la serie P, y entonces no se suman.
    """

    codigo: str
    nombre: str
    anio_normativo: int
    formato: str | None
    secciones: tuple[SeccionDeclarada, ...]
    meses: tuple[int, ...] | None = None
    se_suma: bool = True


@dataclass(frozen=True)
class ParteDeclarada:
    """Una parte del numerador: que casillas de una seccion entran en la suma.

    columnas dice bajo que encabezado tienen que estar; filas, cuales cuentan por su
    etiqueta; filas_por, cuales cuentan por lo que significan. Si no se dice ninguna de
    las dos, cuentan todas. Nunca hay un numero de fila ni una letra de columna: eso lo
    resuelve el lector con la seccion.

    Hay dos maneras de nombrar una fila porque hay dos clases de fila. La etiqueta
    alcanza cuando la fila se llama de una sola cosa —«Médico»—; cuando su identidad son
    varias juntas —el tipo de control y el profesional— hay que decir cada una, y para
    eso la seccion tiene que declarar sus dimensiones de fila.
    """

    hoja: str
    seccion: str
    columnas: dict[str, str]
    filas: tuple[str, ...] | None = None
    filas_por: dict[str, str] | None = None
    operador: str = "suma"

    def como_se_compara(self):
        """La parte vista como algo ordenable, para comparar dos recetas."""
        return (
            self.hoja,
            self.seccion,
            tuple(sorted(self.columnas.items())),
            self.filas,
            tuple(sorted(self.filas_por.items())) if self.filas_por else None,
            self.operador,
        )


@dataclass(frozen=True)
class IndicadorDeclarado:
    """La receta completa de un indicador, tal como la declara el catalogo.

    Es la misma cosa que el archivo describe y que la base guarda, asi que comparar lo
    escrito con lo guardado es comparar dos de estos y no una traduccion contra otra.
    """

    codigo: str
    familia: str
    anio_normativo: int
    enunciado: str
    factor: Decimal
    denominador_fuente: str | None
    partes_del_numerador: tuple[ParteDeclarada, ...]
    partes_del_denominador: tuple[ParteDeclarada, ...] = ()
    # La parte de la poblacion por la que divide, si el denominador sale de la
    # poblacion por sexo y edad.
    tramo_de_poblacion: TramoPedido | None = None
    # Si no divide por la poblacion sino por los casos que se esperan en ella: la
    # prevalencia, en por ciento, de toda la poblacion inscrita (IAAPS-9.1) o de cada
    # tramo de edad (IAAPS-14 y 15).
    prevalencia: Decimal | None = None
    prevalencia_por_tramo: tuple[Prevalencia, ...] = ()
    # Lo que se anota de un documento, si el indicador no sale del REM sino de una
    # plantilla de estructura y proceso. Lleva su propio numerador y denominador.
    plantilla: PlantillaDeclarada | None = None
    numerador_dicho: str | None = None
    denominador_dicho: str | None = None
    medio_de_verificacion: str | None = None
    advertencia: str | None = None
    # Por que todavia no se puede calcular. Lo llevan los indicadores sin receta, que
    # estan declarados a proposito: esconderlos dejaria creyendo que la familia es mas
    # chica de lo que es, y RN5 pide decir que falta y no callarlo.
    no_calculable_porque: str | None = None
    # Lo que dice la norma del indicador y no de su receta: hacia donde se cumple, que
    # meta fija el pais, cuanto pesa en el indice y en que cortes se evalua. Nada de
    # esto cambia el numero que se calcula; cambia como se lee.
    sentido: str | None = None
    meta_nacional: str | None = None
    importancia_relativa: str | None = None
    cortes: tuple[int, ...] = ()
    # Cuanto pesa en el indice, en puntos de cien, y si se cumple entero en cada corte
    # o de a poco a lo largo del año. Los dos van juntos: sin ellos el indicador no
    # entra al indice, como IAAPS-10, que se evalua por separado.
    peso_en_el_indice: Decimal | None = None
    cumplimiento: str | None = None
    # Con que codigo estaba este mismo indicador en años anteriores, cuando no es el
    # mismo: la orientacion tecnica renumera. None dice que ese año no existia. Un año
    # que no se nombra quiere decir que tenia el mismo codigo (ver mismo_indicador).
    codigos_anteriores: dict[int, str | None] | None = None
    unidad_responsable: str | None = None
    vigente_desde: date | None = None
    vigente_hasta: date | None = None
    version: int | None = None   # lo pone la base; el archivo no lo escribe


# Lo que cambia el numero. Si alguno de estos quedo distinto, es otra receta.
CAMPOS_DE_LA_RECETA = (
    "factor",
    "denominador_fuente",
    "partes_del_numerador",
    "partes_del_denominador",
    "tramo_de_poblacion",
    "prevalencia",
    "prevalencia_por_tramo",
    "plantilla",
)

# Lo que cambia como se lee y no lo que vale. Se corrige en la version que rige.
CAMPOS_DESCRITOS = (
    "familia",
    "enunciado",
    "numerador_dicho",
    "denominador_dicho",
    "medio_de_verificacion",
    "advertencia",
    "no_calculable_porque",
    "sentido",
    "meta_nacional",
    "importancia_relativa",
    "cortes",
    "peso_en_el_indice",
    "cumplimiento",
    "codigos_anteriores",
    "unidad_responsable",
    "vigente_desde",
    "vigente_hasta",
)


def mismo_indicador(definiciones):
    """Que indicador de cada año es el mismo en el año mas nuevo del catalogo.

    definiciones son tuplas (año, codigo, codigos_anteriores). Devuelve, por cada
    (año, codigo), el (año, codigo) que lo identifica: el del año mas nuevo en que
    existe, que es como se lo conoce hoy. Y la lista de problemas, si los hay.

    Se recorren los años de a pares, del mas nuevo al mas viejo. Un indicador del año
    nuevo es, en el viejo, el del mismo codigo, salvo que diga otra cosa en
    codigos_anteriores: otro codigo, o que ese año no existia. Asi la caries, que en
    2025 es IAAPS-16 y en 2026 IAAPS-17, se ve como un solo indicador en dos años.

    Lo que no puede pasar es que dos indicadores nuevos digan ser el mismo viejo. Eso es
    justo lo que pasa si alguien olvida declarar una renumeracion —IAAPS-16 de 2026
    seria por defecto la IAAPS-16 de 2025, que ya es la caries—, y por eso es un
    problema y no se resuelve en silencio.
    """
    por_anio = {}
    for anio, codigo, anteriores in definiciones:
        por_anio.setdefault(anio, {})[codigo] = anteriores or {}
    anios = sorted(por_anio, reverse=True)

    identidad = {}
    problemas = []
    if not anios:
        return identidad, problemas
    for codigo in por_anio[anios[0]]:
        identidad[(anios[0], codigo)] = (anios[0], codigo)

    for nuevo, viejo in zip(anios, anios[1:], strict=False):
        quien_lo_es = {}
        for codigo, anteriores in sorted(por_anio[nuevo].items()):
            antes = anteriores.get(viejo, codigo)
            if antes is None:
                continue
            if antes not in por_anio[viejo]:
                if viejo in anteriores:
                    problemas.append(
                        f"{codigo} de {nuevo} dice que en {viejo} era {antes}, y {viejo} no tiene {antes}"
                    )
                continue
            if antes in quien_lo_es:
                problemas.append(
                    f"{antes} de {viejo} seria a la vez {quien_lo_es[antes]} y {codigo} de {nuevo}:"
                    f" a uno de los dos le falta decir en codigos_anteriores que en {viejo}"
                    " era otro o no existia"
                )
                continue
            quien_lo_es[antes] = codigo
            identidad[(viejo, antes)] = identidad[(nuevo, codigo)]
        # Lo que el año nuevo ya no tiene se identifica por si mismo.
        for codigo in por_anio[viejo]:
            identidad.setdefault((viejo, codigo), (viejo, codigo))

    return identidad, problemas


def _comparable(indicador: IndicadorDeclarado, campo: str):
    """El valor de un campo en una forma que se puede comparar sin sorpresas."""
    valor = getattr(indicador, campo)
    if campo in ("partes_del_numerador", "partes_del_denominador"):
        # El orden en que se escriben las partes no es parte de la receta: sumar A04 y
        # despues A08 da lo mismo que al reves.
        return sorted(parte.como_se_compara() for parte in valor)
    return valor


def diferencias(escrito: IndicadorDeclarado, guardado: IndicadorDeclarado, campos):
    """Los campos en que dos recetas no dicen lo mismo, con el valor viejo y el nuevo."""
    return {
        campo: (_comparable(guardado, campo), _comparable(escrito, campo))
        for campo in campos
        if _comparable(escrito, campo) != _comparable(guardado, campo)
    }


def cambio_de_receta(escrito: IndicadorDeclarado, guardado: IndicadorDeclarado):
    """Lo que cambio del calculo. Si devuelve algo, hace falta una version nueva."""
    return diferencias(escrito, guardado, CAMPOS_DE_LA_RECETA)


def cambio_de_texto(escrito: IndicadorDeclarado, guardado: IndicadorDeclarado):
    """Lo que cambio de como se lee. Se corrige en la version que rige."""
    return diferencias(escrito, guardado, CAMPOS_DESCRITOS)


# Como era un indicador en otro año, frente a la receta de este. Una cifra de cada año se
# calcula con la receta de su año (RF16): comparar dos años es comparar dos recetas, y hay
# que decirlo cuando no son la misma.
MISMA_RECETA = "misma_receta"
OTRA_RECETA = "otra_receta"
NO_SE_CALCULABA = "no_se_calculaba"
NO_EXISTIA = "no_existia"


def como_era(receta: IndicadorDeclarado, la_de_entonces: IndicadorDeclarado | None) -> str:
    """Si el indicador existia el otro año, si se calculaba, y si con la misma receta."""
    if la_de_entonces is None:
        return NO_EXISTIA
    if la_de_entonces.no_calculable_porque and not receta.no_calculable_porque:
        return NO_SE_CALCULABA
    return OTRA_RECETA if cambio_de_receta(receta, la_de_entonces) else MISMA_RECETA


def como_version(indicador: IndicadorDeclarado, version: int) -> IndicadorDeclarado:
    """El mismo indicador, numerado."""
    return replace(indicador, version=version)


# ---------------------------------------------------------------------------
# Las metas, y cuando un numero cumple.
# ---------------------------------------------------------------------------
#
# Hasta aqui KRISHNA media y no juzgaba, porque sin meta no se puede decir si un
# numero esta bien. Con el Ord. N°255 en la mano si se puede, y esto es lo que lo
# decide. Es la unica parte del sistema que dice «esto no alcanza», asi que conviene
# que sea corta y que se pueda leer entera.
#
# Dos cosas que no son obvias y que estan en la norma:
#
#   No todos los indicadores se cumplen hacia arriba. La meta 4 es el porcentaje de
#   derivacion al nivel secundario, y la orientacion tecnica la escribe «< 10 %»:
#   derivar menos es cumplir. Suponer que mas siempre es mejor la daria por cumplida
#   justo cuando esta peor.
#
#   Hay metas sin numero. «No aplica» y «linea base» son pronunciamientos del
#   documento, no vacios: dicen que este año no se exige nada. El indicador se mide y
#   se muestra, y no se le pone estado.

HACIA_ARRIBA = "hacia_arriba"
HACIA_ABAJO = "hacia_abajo"

SENTIDOS = frozenset({HACIA_ARRIBA, HACIA_ABAJO})

# Las tres formas en que un documento puede fijar una meta.
META_NUMERO = "numero"
META_NO_APLICA = "no_aplica"
META_LINEA_BASE = "linea_base"

CLASES_DE_META = frozenset({META_NUMERO, META_NO_APLICA, META_LINEA_BASE})

# Quien escribio una meta. La del catalogo la puede corregir el catalogo; la que se
# puso a mano en la pantalla no la pisa nadie mas que otra puesta a mano.
META_DEL_CATALOGO = "catalogo"
META_PUESTA_A_MANO = "pantalla"

# Lo que se puede decir de una medicion frente a su meta.
EN_RANGO = "en_rango"
BAJO_LO_ESPERADO = "bajo_lo_esperado"
SIN_META = "sin_meta"
NO_CALCULABLE = "no_calculable"


@dataclass(frozen=True)
class MetaDeclarada:
    """Lo que un documento le exige a un establecimiento en un indicador y un año.

    clase dice de que forma se pronuncio el documento: con un numero, «no aplica» o
    «linea base». fuente dice que documento fue, porque una cifra que se lee como
    oficial tiene que poder mostrar de donde salio.
    """

    codigo: str
    anio_normativo: int
    deis: str
    clase: str
    valor: Decimal | None = None
    fuente: str | None = None

    @property
    def exige_un_numero(self) -> bool:
        return self.clase == META_NUMERO


def estado(valor: Decimal | None, meta: MetaDeclarada | None, sentido: str | None) -> str:
    """Como se lee una medicion frente a su meta.

    Sin valor no hay nada que juzgar, y sin meta que exija un numero tampoco: en los
    dos casos se dice eso mismo y no se inventa un veredicto. Es la misma regla de RN5
    llevada al cumplimiento: lo que no se sabe se declara, no se rellena.
    """
    if valor is None:
        return NO_CALCULABLE
    if meta is None or not meta.exige_un_numero or sentido not in SENTIDOS:
        return SIN_META
    if sentido == HACIA_ABAJO:
        return EN_RANGO if valor <= meta.valor else BAJO_LO_ESPERADO
    return EN_RANGO if valor >= meta.valor else BAJO_LO_ESPERADO


# La meta mas grande que se acepta en un indicador que no es un porcentaje. Ninguna tasa
# de la atencion primaria se acerca; es el tope de lo que no puede ser, para que un
# 1e30 escrito por error no deje el indicador «bajo lo esperado» para siempre.
META_MAXIMA = Decimal(1_000_000)


def problema_de_la_meta(
    meta: MetaDeclarada, sentido: str | None, factor: Decimal | None = None
) -> str | None:
    """Lo que impide guardar una meta puesta a mano, o None si se puede guardar.

    Son las reglas que el lector del catalogo le pone al archivo, mas las que en el
    archivo no hacen falta porque lo revisa un pull request: el numero no puede ser
    negativo, ni pasar de 100 en un porcentaje —factor 100—, ni ser absurdo en una tasa.
    La respuesta llega tal cual a la pantalla, por eso va con tildes.
    """
    if meta.clase not in CLASES_DE_META:
        return "La meta es un número, «no aplica» o «línea base»."
    if meta.exige_un_numero and meta.valor is None:
        return "Falta el número de la meta."
    if not meta.exige_un_numero and meta.valor is not None:
        return "Una meta «no aplica» o «línea base» no lleva número."
    if meta.valor is not None and (not meta.valor.is_finite() or meta.valor < 0):
        return "La meta tiene que ser un número igual o mayor que cero."
    if meta.valor is not None and factor is not None and Decimal(factor) == 100 and meta.valor > 100:
        return "Es un porcentaje: la meta no puede pasar de 100."
    if meta.valor is not None and meta.valor > META_MAXIMA:
        return "La meta es más grande de lo que puede ser."
    if not (meta.fuente or "").strip():
        return "Falta el documento que fija la meta, por ejemplo «Ord. N°255»."
    # Sin saber hacia donde se cumple, un numero no se puede leer: el sistema no
    # sabria si pasarse de la meta es bueno o malo. Eso se arregla en el catalogo.
    if meta.exige_un_numero and sentido not in SENTIDOS:
        return (
            f"{meta.codigo} no dice hacia dónde se cumple, así que una meta con número no"
            " se podría leer. Hay que declararle el sentido en el catálogo."
        )
    return None
