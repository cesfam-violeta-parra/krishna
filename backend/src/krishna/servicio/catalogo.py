# El paso a paso de cargar el catalogo: leer los archivos, compararlos con lo que la
# base ya tiene, y dejar escrito lo que cambio.
#
# El catalogo se declara en archivos y no se escribe a mano en la base. Antes de esto
# agregar un indicador era escribir una migracion con su SQL adentro, y eso tiene dos
# problemas: una migracion ya aplicada no se vuelve a correr, asi que la base y el
# repositorio se separan en silencio; y nadie que no programe puede leer una receta
# escrita en INSERT. Un archivo se lee, se revisa en un pull request y se vuelve a
# cargar cuantas veces haga falta.
#
# Cargar dos veces el mismo catalogo no cambia nada la segunda vez. Eso es lo que
# permite correr esto en cada despliegue sin pensarlo.
#
# Que se guarda como version nueva y que se corrige en la que rige lo decide
# dominio/catalogo.py. Aqui se ordenan los pasos y se cuenta lo que paso.

from dataclasses import dataclass, field

from krishna.almacen import auditoria
from krishna.almacen import catalogo as almacen
from krishna.almacen import consultas as almacen_consultas
from krishna.dominio.auditoria import CATALOGO_CAMBIADO
from krishna.dominio.catalogo import (
    DENOMINADOR_DEL_REM,
    META_DEL_CATALOGO,
    META_NUMERO,
    META_PUESTA_A_MANO,
    MetaDeclarada,
    cambio_de_receta,
    cambio_de_texto,
    estado,
    mismo_indicador,
)
from krishna.dominio.motor import ULTIMO_MES_DEL_CORTE, Definicion, acumular
from krishna.ingesta.catalogo_yaml import leer_catalogo
from krishna.servicio.cargas import cantidad

# Todo lo que puede cambiar de una seccion. Nada de esto es texto suelto: donde esta
# una seccion decide que casillas se leen.
CAMPOS_DE_SECCION = (
    "nombre",
    "fila_marcador",
    "filas_encabezado",
    "niveles_encabezado",
    "columna_etiquetas",
    "primera_fila_dato",
    "dimensiones_de_fila",
)

# De esos, los que mueven la lectura. El nombre es solo como se llama la tabla.
CAMPOS_QUE_MUEVEN_LA_LECTURA = tuple(c for c in CAMPOS_DE_SECCION if c != "nombre")


@dataclass(frozen=True)
class Cambio:
    """Una cosa que el catalogo dejo distinta, contada para poder imprimirla."""

    que: str        # 'serie', 'seccion' o 'indicador'
    nombre: str     # 'serie P 2026', 'A04 seccion A', 'IAAPS-3'
    accion: str     # 'agregada', 'agregado', 'actualizada', 'version_nueva', 'texto_corregido'
    detalle: str = ""
    version: int | None = None


@dataclass
class ResultadoDelCatalogo:
    """Lo que hay que contar despues de cargar el catalogo."""

    cambios: list[Cambio] = field(default_factory=list)
    sin_cambios: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


def _como_frase(cambiados):
    """'enunciado y factor', a partir de lo que devuelve diferencias()."""
    nombres = sorted(cambiados)
    if len(nombres) == 1:
        return nombres[0]
    return ", ".join(nombres[:-1]) + " y " + nombres[-1]


def _diferencias_de_seccion(escrita, guardada):
    return {
        campo: (getattr(guardada, campo), getattr(escrita, campo))
        for campo in CAMPOS_DE_SECCION
        if getattr(escrita, campo) != getattr(guardada, campo)
    }


def _guardar_series(conexion, series, resultado):
    """Deja los formatos y sus secciones como los declaran los archivos.

    Devuelve, por año normativo, el id de cada seccion: es lo que necesitan las recetas
    para apuntar a ellas.
    """
    secciones_por_anio = {}

    for serie in series:
        nombre_de_la_serie = f"{serie.codigo} {serie.anio_normativo}"
        antes = almacen.serie_guardada(conexion, serie.codigo, serie.anio_normativo)
        serie_id = almacen.guardar_serie(conexion, serie)
        if antes is None:
            resultado.cambios.append(Cambio("serie", f"serie {nombre_de_la_serie}", "agregada"))
        else:
            # Que una serie deje de sumarse, o cambie sus meses, cambia como se arma el
            # corte de sus indicadores: tiene que quedar dicho.
            distinto = [campo for campo in ("nombre", "meses", "se_suma") if antes[campo] != getattr(serie, campo)]
            if distinto:
                resultado.cambios.append(
                    Cambio("serie", f"serie {nombre_de_la_serie}", "actualizada", _como_frase(distinto))
                )
        guardadas = almacen.secciones_guardadas(conexion, serie_id)

        for seccion in serie.secciones:
            clave = (seccion.hoja, seccion.codigo)
            etiqueta = f"{seccion.hoja} seccion {seccion.codigo}"

            if clave not in guardadas:
                seccion_id = almacen.insertar_seccion(conexion, serie_id, seccion)
                resultado.cambios.append(
                    Cambio("seccion", etiqueta, "agregada", f"serie {nombre_de_la_serie}")
                )
            else:
                seccion_id, guardada = guardadas[clave]
                distinto = _diferencias_de_seccion(seccion, guardada)
                if distinto:
                    almacen.actualizar_seccion(conexion, seccion_id, seccion)
                    resultado.cambios.append(
                        Cambio("seccion", etiqueta, "actualizada", _como_frase(distinto))
                    )
                    # Mover una seccion no mueve las casillas que ya se leyeron con la
                    # posicion anterior: esas quedaron guardadas donde estaban.
                    mueve = set(distinto) & set(CAMPOS_QUE_MUEVEN_LA_LECTURA)
                    leidas = almacen.casillas_leidas_con(conexion, seccion_id) if mueve else 0
                    if leidas:
                        resultado.avisos.append(
                            f"{etiqueta} cambio de posicion y ya tiene {leidas} casillas leidas"
                            " con la anterior. Hay que cargar de nuevo los libros de esos periodos."
                        )
                else:
                    resultado.sin_cambios.append(etiqueta)

            secciones_por_anio[(serie.anio_normativo, seccion.hoja, seccion.codigo)] = seccion_id

    return secciones_por_anio


def _guardar_indicadores(conexion, indicadores, secciones_por_anio, resultado):
    """Deja cada receta como la declara su archivo, versionando cuando hace falta."""
    for escrito in indicadores:
        guardado = almacen.indicador_vigente(conexion, escrito.codigo, escrito.anio_normativo)
        seccion_de = {
            (hoja, codigo): seccion_id
            for (anio, hoja, codigo), seccion_id in secciones_por_anio.items()
            if anio == escrito.anio_normativo
        }

        if guardado is None:
            definicion_id = almacen.insertar_indicador(conexion, escrito, 1)
            almacen.insertar_partes(conexion, definicion_id, escrito, seccion_de)
            resultado.cambios.append(
                Cambio("indicador", escrito.codigo, "agregado", escrito.enunciado, version=1)
            )
            continue

        definicion_id, vigente = guardado
        receta = cambio_de_receta(escrito, vigente)

        if receta:
            version = (vigente.version or 0) + 1
            nueva_id = almacen.insertar_indicador(conexion, escrito, version)
            almacen.insertar_partes(conexion, nueva_id, escrito, seccion_de)
            resultado.cambios.append(
                Cambio(
                    "indicador", escrito.codigo, "version_nueva", _como_frase(receta),
                    version=version,
                )
            )
            # Una receta nueva no cambia por si sola ninguna medicion ya calculada: cada
            # una quedo apuntando a la version con que se calculo (RN2).
            calculadas = almacen.mediciones_de(conexion, definicion_id)
            if calculadas:
                resultado.avisos.append(
                    f"{escrito.codigo} tiene {calculadas} mediciones calculadas con la version"
                    f" {vigente.version}. Para que pasen a la {version} hay que recalcular sus cargas."
                )
            continue

        texto = cambio_de_texto(escrito, vigente)
        if texto:
            almacen.corregir_texto(conexion, definicion_id, escrito)
            resultado.cambios.append(
                Cambio(
                    "indicador", escrito.codigo, "texto_corregido", _como_frase(texto),
                    version=vigente.version,
                )
            )
        else:
            resultado.sin_cambios.append(f"{escrito.codigo} version {vigente.version}")


def _guardar_metas(conexion, metas, resultado):
    """Deja las metas de cada establecimiento como las fija su documento.

    Una meta que apunta a un indicador que la base todavia no conoce no se guarda y no
    es un error: el oficio fija veinticuatro metas y el sistema por ahora declara
    menos. Se cuentan y se dicen, para que no se pierdan de vista.

    El archivo llena lo que esta vacio y corrige lo que el mismo puso, pero una meta
    puesta a mano no la pisa: alguien la puso a proposito y con su documento, y este
    paso corre en cada despliegue sin que nadie lo mire. Desde que alguien la pone a
    mano, esa meta se cambia en la pantalla. Si el archivo dice otra cosa se avisa, y
    deja de avisar cuando dice lo mismo.
    """
    esperando = []
    for deis in sorted({m.deis for m in metas}):
        suyas = [m for m in metas if m.deis == deis]
        establecimiento_id = almacen.establecimiento_por_deis(conexion, deis)
        if establecimiento_id is None:
            resultado.avisos.append(
                f"No hay ningun establecimiento con codigo DEIS {deis}, asi que sus"
                f" {len(suyas)} metas no se guardaron."
            )
            continue

        for anio in sorted({m.anio_normativo for m in suyas}):
            del_anio = [m for m in suyas if m.anio_normativo == anio]
            existen = almacen.indicadores_que_existen(conexion, anio)
            guardadas = almacen.metas_guardadas(conexion, establecimiento_id, anio)

            for meta in del_anio:
                if meta.codigo not in existen:
                    esperando.append(meta.codigo)
                    continue

                antes = guardadas.get(meta.codigo)
                igual = (
                    antes is not None
                    and antes["clase"] == meta.clase
                    and antes["valor"] == meta.valor
                    and antes["fuente"] == meta.fuente
                )
                if igual:
                    resultado.sin_cambios.append(f"meta de {meta.codigo}")
                    continue
                if antes is not None and antes["origen"] == META_PUESTA_A_MANO:
                    resultado.sin_cambios.append(f"meta de {meta.codigo}")
                    resultado.avisos.append(
                        f"La meta de {meta.codigo} se puso a mano"
                        f" ({_como_se_lee(antes['clase'], antes['valor'])}, {antes['fuente']})"
                        f" y se mantiene. El archivo dice {_como_se_lee(meta.clase, meta.valor)}."
                    )
                    continue

                almacen.guardar_meta(
                    conexion, meta, establecimiento_id, META_DEL_CATALOGO,
                    antes["id"] if antes is not None else None,
                )
                resultado.cambios.append(
                    Cambio("meta", f"meta de {meta.codigo}",
                           "agregada" if antes is None else "actualizada",
                           _como_se_lee(meta.clase, meta.valor))
                )

    if esperando:
        resultado.avisos.append(
            f"{len(esperando)} metas esperan a que su indicador exista en el catalogo:"
            f" {', '.join(sorted(esperando))}."
        )


def _como_se_lee(clase, valor):
    """Lo que dice una meta: su numero, o «no aplica» o «linea base»."""
    return f"{valor}" if clase == META_NUMERO else clase.replace("_", " ")


def revisar_catalogo(carpeta):
    """Lee el catalogo y revisa su forma, sin base de datos.

    Sirve para escribir una receta nueva sin levantar nada: si el archivo esta mal, se
    sabe aqui.
    """
    return leer_catalogo(carpeta)


def resumir(series, indicadores, metas):
    """Una linea que dice cuanto trae el catalogo leido."""
    secciones = sum(len(s.secciones) for s in series)
    return (
        f"{cantidad(len(series), 'formato')}"
        f" con {cantidad(secciones, 'seccion', 'secciones')},"
        f" {cantidad(len(indicadores), 'indicador', 'indicadores')}"
        f" y {cantidad(len(metas), 'meta')}"
    )


def aplicar_catalogo(conexion, series, indicadores, metas=()):
    """Deja la base diciendo lo que dicen los archivos, y devuelve lo que cambio.

    Recibe la conexion abierta para que las pruebas pasen por aqui mismo y no por una
    copia: lo que se verifica es el camino que corre en parra.
    """
    resultado = ResultadoDelCatalogo()
    secciones_por_anio = _guardar_series(conexion, series, resultado)
    _guardar_indicadores(conexion, indicadores, secciones_por_anio, resultado)
    _guardar_metas(conexion, metas, resultado)
    return resultado


def cargar_catalogo(motor, carpeta, *, quien):
    """Carga el catalogo entero y devuelve lo que cambio.

    Todo va en una transaccion: si una receta esta mal escrita, no queda media cargada.
    Si algo cambio, queda en la bitacora de auditoria con cada cambio (RF15); cargar el
    mismo catalogo otra vez, como hace cada despliegue, no anota nada.
    """
    series, indicadores, metas = leer_catalogo(carpeta)

    with motor.begin() as conexion:
        resultado = aplicar_catalogo(conexion, series, indicadores, metas)
        if resultado.cambios:
            auditoria.anotar(
                conexion, quien, CATALOGO_CAMBIADO, "catalogo",
                {
                    "cambios": [
                        {
                            "que": cambio.que,
                            "nombre": cambio.nombre,
                            "accion": cambio.accion,
                            "detalle": cambio.detalle,
                            "version": cambio.version,
                        }
                        for cambio in resultado.cambios
                    ]
                },
            )
        return resultado


ACCIONES = {
    "agregada": "agregada",
    "agregado": "agregado",
    "actualizada": "actualizada",
    "version_nueva": "version nueva",
    "texto_corregido": "texto corregido",
}


def describir(resultado):
    """Las lineas que cuentan que paso al cargar el catalogo."""
    lineas = []
    for cambio in resultado.cambios:
        version = f" v{cambio.version}" if cambio.version is not None else ""
        detalle = f": {cambio.detalle}" if cambio.detalle else ""
        lineas.append(f"  {cambio.nombre}{version} {ACCIONES[cambio.accion]}{detalle}")

    if not resultado.cambios:
        lineas.append("  Sin cambios: la base ya dice lo mismo que los archivos.")
    elif resultado.sin_cambios:
        lineas.append(f"  Sin cambios: {len(resultado.sin_cambios)}.")

    for aviso in resultado.avisos:
        lineas.append(f"  Aviso: {aviso}")

    return lineas


def con_su_estado(fila):
    """Una medicion vista como la responde el servicio: con su meta y su estado.

    La fila trae la meta del establecimiento y hacia donde se cumple el indicador; el
    veredicto lo da dominio. Aqui solo se arma el diccionario, para que las dos rutas
    que devuelven mediciones respondan con la misma forma.
    """
    datos = dict(fila)
    clase = datos.pop("meta_clase", None)
    valor_meta = datos.pop("meta_valor", None)
    fuente = datos.pop("meta_fuente", None)
    sentido = datos.get("sentido")

    meta = None
    if clase is not None:
        meta = MetaDeclarada(
            codigo=datos.get("codigo", ""),
            anio_normativo=0,
            deis="",
            clase=clase,
            valor=valor_meta,
            fuente=fuente,
        )
        datos["meta"] = {"clase": clase, "valor": valor_meta, "fuente": fuente}
    else:
        datos["meta"] = None

    datos["estado"] = estado(datos.get("valor"), meta, sentido)
    return datos


def acumulado_del_corte(conexion, ficha):
    """La cifra del corte al que pertenece una medicion.

    El IAAPS no se evalua mes a mes: en cada corte se miran las acciones efectuadas
    entre enero y el mes del corte. La medicion mensual sirve para seguir la marcha, y
    esta es la que se informa.
    """
    corte = ficha["corte"]
    sumado = almacen_consultas.acumulado_del_corte(
        conexion,
        codigo=ficha["codigo"],
        anio_normativo=ficha["anio_normativo"],
        establecimiento_id=ficha["establecimiento_id"],
        anio=ficha["anio"],
        hasta_mes=ULTIMO_MES_DEL_CORTE[corte],
    )
    if not sumado:
        return None
    return cifra_del_corte(
        sumado[0],
        corte,
        Definicion(
            codigo=ficha["codigo"],
            version=ficha.get("version_definicion", 1),
            factor=ficha["factor"],
            denominador="",
        ),
        ficha.get("denominador_fuente"),
        ficha.get("denominador_a_una_fecha", False),
    )


def cifra_del_corte(sumado, corte, definicion, denominador_fuente, denominador_a_una_fecha=False):
    """La cifra de un corte a partir de lo que suma acumulado_del_corte.

    El denominador se trata distinto segun de donde salga, y eso no es un detalle: la
    poblacion inscrita es el mismo numero todos los meses, asi que sumarla haria crecer
    el CESFAM un doceavo por mes; lo que sale del REM son acciones y si se suma. De la
    poblacion va la del mes mas reciente, que es la vigente si se corrigio entre medio.
    Lo mismo con un denominador del REM que cuenta personas a una fecha —los niños en
    control de la serie P—: denominador_a_una_fecha lo dice.
    """
    del_rem = denominador_fuente == DENOMINADOR_DEL_REM and not denominador_a_una_fecha
    denominador = sumado["suma_denominadores"] if del_rem else sumado["denominador_del_ultimo_mes"]
    return acumular(definicion, corte, sumado["numerador"], denominador, sumado["meses"])


# ---------------------------------------------------------------------------
# El mismo indicador a lo largo de los años.
#
# La pantalla muestra el catalogo de hoy —el del año mas nuevo— y, de cada indicador,
# todos los años en que existio, con el codigo que tenia en cada uno. Que indicador de
# un año es cual del otro lo decide dominio/catalogo.py con los codigos_anteriores que
# declara el catalogo.
# ---------------------------------------------------------------------------

def identidades(conexion):
    """De cada (año, codigo) del catalogo, el (año, codigo) con que se lo conoce hoy."""
    filas = almacen_consultas.identidades_del_catalogo(conexion)
    identidad, _ = mismo_indicador(
        (
            f["anio_normativo"],
            f["codigo"],
            {int(anio): codigo for anio, codigo in (f["codigos_anteriores"] or {}).items()},
        )
        for f in filas
    )
    return identidad


def _anio_de_hoy(identidad):
    return max((anio for anio, _ in identidad), default=None)


def catalogo_de_hoy(conexion):
    """El catalogo del año mas nuevo, con la ultima medicion de cada indicador en
    cualquiera de los años en que existio."""
    identidad = identidades(conexion)
    hoy = _anio_de_hoy(identidad)
    if hoy is None:
        return []
    miembros = [(anio, codigo, clave[1]) for (anio, codigo), clave in identidad.items() if clave[0] == hoy]
    return almacen_consultas.catalogo_con_su_ultima_medicion(conexion, hoy, miembros)


def historia(conexion, codigo):
    """Las mediciones de un indicador del catalogo de hoy, de todos los años en que existio."""
    identidad = identidades(conexion)
    clave = (_anio_de_hoy(identidad), codigo)
    pares = [par for par, de_quien in identidad.items() if de_quien == clave]
    if not pares:
        return []
    return almacen_consultas.mediciones_vigentes(conexion, pares=pares)


def codigo_de_hoy(conexion, anio, codigo):
    """Con que codigo se conoce hoy el indicador que en ese año tenia ese codigo.

    None si hoy ya no existe.
    """
    identidad = identidades(conexion)
    clave = identidad.get((anio, codigo))
    return clave[1] if clave is not None and clave[0] == _anio_de_hoy(identidad) else None
