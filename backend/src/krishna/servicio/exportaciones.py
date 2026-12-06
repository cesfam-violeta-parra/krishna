# Exportar el cuadro sintesis y el detalle de un indicador (RF13), dejando registro de
# quien exporto, que y cuando (RN9).
#
# Lo que se exporta es lo mismo que muestra la pantalla, sacado de las mismas funciones:
# una planilla que dijera otra cosa que la pantalla seria peor que no tener planilla. El
# registro va en la bitacora de auditoria, en la misma transaccion que arma el archivo.
#
# Dos formatos, los que pide RF13: Excel, para leer y llevar al acta, y CSV, para otros
# sistemas.

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from krishna.almacen import auditoria
from krishna.almacen import catalogo as almacen_catalogo
from krishna.almacen import consultas
from krishna.comun.errores import ErrorDeDominio
from krishna.comun.tiempo import ZONA_DEL_ESTABLECIMIENTO
from krishna.dominio.auditoria import EXPORTACION, MESES
from krishna.dominio.motor import ULTIMO_MES_DEL_CORTE
from krishna.dominio.sintesis import ESTADOS, NOMBRE_DEL_ESTADO
from krishna.salida.planilla import Hoja, Tabla, csv_, xlsx
from krishna.servicio.catalogo import historia
from krishna.servicio.sintesis import anio_a_mirar, estado_en_el_corte, sintesis

TIPOS = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv; charset=utf-8",
}


class NadaQueExportar(ErrorDeDominio):
    """Lo pedido no existe: un establecimiento o un indicador que la base no tiene."""


@dataclass(frozen=True)
class Exportacion:
    nombre: str
    tipo: str
    contenido: bytes


def _establecimiento(conexion, establecimiento_id):
    for fila in consultas.establecimientos(conexion):
        if fila["id"] == establecimiento_id:
            return fila
    raise NadaQueExportar("No existe ese establecimiento.")


def _como_esta_el_corte(cierre):
    """Si lo exportado es lo cerrado o lo de hoy: un acta tiene que poder decirlo."""
    if cierre is None:
        return "Corte sin cerrar: son las cifras de hoy, y cambian si llega un libro o se corrige una meta."
    cerrado = cierre["cerrado_en"].astimezone(ZONA_DEL_ESTABLECIMIENTO)
    linea = f"Corte cerrado el {cerrado:%d-%m-%Y a las %H:%M} por {cierre['cerrado_por']}: son las cifras de ese cierre."
    if cierre["cambios"]:
        linea += f" Desde entonces cambiaron {len(cierre['cambios'])} datos; se ven en el índice IAAPS."
    return linea


def _exportado(quien):
    return f"Exportado el {datetime.now(ZONA_DEL_ESTABLECIMIENTO):%d-%m-%Y a las %H:%M} por {quien}."


def _dos(valor):
    """Una cifra con dos decimales, como la muestra la pantalla. La base guarda la division
    entera, con todos sus decimales, y en la planilla eso solo estorba."""
    if valor is None:
        return None
    return Decimal(valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _porcentaje(parte):
    """Cuanto de lo esperado se cumple, en porcentaje con un decimal y hacia abajo, como en
    la pantalla: un 99,96 % no se muestra como 100 %, que diria que alcanza."""
    if parte is None:
        return None
    return (Decimal(parte) * 100).quantize(Decimal("0.1"), rounding=ROUND_DOWN)


def _meses_del_corte(indicador):
    # Lo de la serie P no se acumula: es la foto de un mes.
    if indicador.get("a_la_fecha"):
        return f"a {MESES[indicador['a_la_fecha'] - 1]}"
    if indicador.get("meses") is None:
        return None
    return f"{indicador['meses']} de {indicador['meses_del_corte']}"


def _archivo(nombre, formato, hojas, tabla_para_csv):
    contenido = xlsx(hojas) if formato == "xlsx" else csv_(tabla_para_csv)
    return Exportacion(f"{nombre}.{formato}", TIPOS[formato], contenido)


def exportar_sintesis(conexion, establecimiento_id, hoy, formato, *, quien):
    """El cuadro sintesis del año que corre, con cada indicador y las brechas mayores."""
    establecimiento = _establecimiento(conexion, establecimiento_id)
    estado = estado_en_el_corte(conexion, establecimiento_id, hoy)
    cuadro = sintesis(conexion, establecimiento_id, hoy)
    if estado is None or cuadro is None:
        raise NadaQueExportar("El catálogo todavía no tiene ningún año cargado.")
    anio, corte = cuadro["anio"], cuadro["corte"]
    hasta = MESES[ULTIMO_MES_DEL_CORTE[corte] - 1]

    familias = Tabla(
        ["Familia"] + [NOMBRE_DEL_ESTADO[e] for e in ESTADOS],
        [[f["familia"]] + [f["estados"][e] for e in ESTADOS] for f in cuadro["familias"]],
        "Cuántos indicadores hay en cada estado",
    )
    indicadores = Tabla(
        ["Código", "Indicador", "Familia", "Estado", "Cifra del corte", "Esperado", "Meses del corte"],
        [
            [
                i["codigo"], i["enunciado"], i["familia"], NOMBRE_DEL_ESTADO[i["estado"]],
                _dos(i["valor"]), _dos(i["esperado"]), _meses_del_corte(i),
            ]
            for i in estado["indicadores"]
        ],
        "Cada indicador",
    )
    brechas = Tabla(
        ["Código", "Indicador", "Cumple de lo esperado (%)", "Puntos que faltan", "Pesa en el corte"],
        [
            [b["codigo"], b["enunciado"], _porcentaje(b["cumplido"]), _dos(b["puntos_que_faltan"]), _dos(b["peso_del_corte"])]
            for b in cuadro["brechas"]
        ],
        "Brechas mayores: lo que más puntos del índice cuesta",
    )
    hoja = Hoja(
        "Cuadro síntesis",
        [
            "KRISHNA — Cuadro síntesis",
            f"{establecimiento['nombre']} (DEIS {establecimiento['codigo_deis']})",
            f"Año {anio}, corte de {hasta}: lo acumulado de enero a {hasta}"
            + ("." if cuadro["terminado"] else ", todavía en curso."),
            _como_esta_el_corte(cuadro["cierre"]),
            "Sin una cifra que resuma al establecimiento: cada familia se mira por separado.",
            _exportado(quien),
        ],
        [familias, indicadores, brechas],
    )
    para_csv = Tabla(
        ["anio", "corte"] + ["codigo", "indicador", "familia", "estado", "cifra_del_corte", "esperado", "meses_del_corte"],
        [[anio, corte] + fila for fila in indicadores.filas],
    )

    auditoria.anotar(
        conexion, quien, EXPORTACION, f"sintesis:{establecimiento_id}/{anio}/{corte}",
        {
            "que": "sintesis",
            "establecimiento_id": establecimiento_id,
            "anio": anio,
            "corte": corte,
            "formato": formato,
            "filas": len(indicadores.filas),
            # De que cierre son las cifras, o None si son las de hoy.
            "cierre": cuadro["cierre"]["id"] if cuadro["cierre"] else None,
        },
    )
    return _archivo(f"krishna-sintesis-{anio}-corte-{corte}", formato, [hoja], para_csv)


def exportar_indicador(conexion, codigo, establecimiento_id, hoy, formato, *, quien):
    """Un indicador: su definicion, su estado en el corte y todos sus meses."""
    establecimiento = _establecimiento(conexion, establecimiento_id)
    anio = anio_a_mirar(conexion, hoy)
    encontrado = almacen_catalogo.indicador_vigente(conexion, codigo, anio) if anio else None
    if encontrado is None:
        raise NadaQueExportar(f"El catálogo no tiene un indicador {codigo}.")
    _, receta = encontrado
    estado = estado_en_el_corte(conexion, establecimiento_id, hoy)
    en_su_corte = next((i for i in estado["indicadores"] if i["codigo"] == codigo), None) if estado else None
    meses = [m for m in historia(conexion, codigo) if m["establecimiento"] == establecimiento["nombre"]]

    definicion = [
        ["Código", receta.codigo],
        ["Indicador", receta.enunciado],
        ["Familia", receta.familia],
        ["Numerador", receta.numerador_dicho],
        ["Denominador", receta.denominador_dicho],
        ["Se multiplica por", receta.factor],
        ["Meta nacional", receta.meta_nacional],
    ]
    if receta.no_calculable_porque:
        definicion.append(["Todavía no se calcula porque", receta.no_calculable_porque])
    if en_su_corte:
        hasta = MESES[ULTIMO_MES_DEL_CORTE[estado["corte"]] - 1]
        definicion += [
            ["Meta del año", (en_su_corte["meta"] or {}).get("valor")],
            [f"Estado al corte de {hasta} {estado['anio']}", NOMBRE_DEL_ESTADO[en_su_corte["estado"]]],
            ["Cifra del corte", _dos(en_su_corte["valor"])],
            ["Esperado al corte", _dos(en_su_corte["esperado"])],
            ["Meses del corte", _meses_del_corte(en_su_corte)],
            ["El corte", _como_esta_el_corte(estado["cierre"])],
        ]
    meses_tabla = Tabla(
        ["Año", "Mes", "Código ese año", "Corte", "Valor", "Numerador", "Denominador"],
        [
            [
                m["anio"], MESES[m["mes"] - 1], m["codigo"], m["corte"],
                None if m["no_calculable"] else _dos(m["valor"]), m["numerador"], m["denominador"],
            ]
            for m in meses
        ],
        "Todos los meses",
    )
    hoja = Hoja(
        codigo,
        [
            f"KRISHNA — {receta.codigo}",
            receta.enunciado,
            f"{establecimiento['nombre']} (DEIS {establecimiento['codigo_deis']})",
            _exportado(quien),
        ],
        [Tabla(["Dato", "Valor"], definicion, "Definición y estado"), meses_tabla],
    )
    para_csv = Tabla(
        ["codigo_hoy", "anio", "mes", "codigo_ese_anio", "corte", "valor", "numerador", "denominador"],
        [[codigo, m["anio"], m["mes"], m["codigo"], m["corte"],
          None if m["no_calculable"] else _dos(m["valor"]), m["numerador"], m["denominador"]] for m in meses],
    )

    auditoria.anotar(
        conexion, quien, EXPORTACION, f"indicador:{codigo}",
        {
            "que": "indicador",
            "codigo": codigo,
            "establecimiento_id": establecimiento_id,
            "formato": formato,
            "filas": len(meses),
        },
    )
    return _archivo(f"krishna-{codigo}", formato, [hoja], para_csv)
