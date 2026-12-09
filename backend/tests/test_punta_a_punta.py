# El sistema entero, de punta a punta: cada rol hace lo suyo por la API, en el orden en
# que se trabaja en el CESFAM, y cada uno ve lo que hicieron los demas.
#
# Las otras pruebas revisan cada pieza por separado. Esta revisa que las piezas se
# conecten: que el libro que sube Información para la Gestión llegue a la pantalla de
# Dirección con sus casillas de origen, que la meta que pone Gestión Estratégica sea la
# que juzga al indicador, que el compromiso que anota Gestión Estratégica lo vea el
# referente de esa unidad y aparezca al comparar años, y que todo quede en la bitacora a
# nombre de quien lo hizo.
#
# Los libros son sinteticos (los arma conftest.py). Esto prueba que el flujo funciona, no
# que las cifras del CESFAM sean correctas: eso lo prueba el contraste contra el calculo
# manual.

import math
import time
from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import load_workbook

from krishna.dominio import auditoria as acciones
from krishna.dominio.acceso import (
    ADMINISTRADOR,
    DIRECCION,
    GESTION_ESTRATEGICA,
    INFORMACION_PARA_LA_GESTION,
    REFERENTE,
)
from krishna.dominio.catalogo import OTRA_RECETA
from krishna.dominio.sintesis import A_MEDIO_CARGAR
from krishna.servicio.acceso import asignar_unidad
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from test_comparacion_en_la_base import libro_de_marzo_de_2025  # noqa: F401
from test_libros import motor  # noqa: F401
from test_rutas_protegidas import con_sesion, principal, usuarios  # noqa: F401

# Un dia de agosto: el segundo corte, de enero a julio, ya termino y se puede cerrar.
HOY = date(2026, 8, 10)

# La poblacion de 2025 por sexo y edad, la misma para hombres y mujeres: 550 mujeres de
# 20 a 64 años.
TRAMOS = [
    {"sexo": sexo, "desde": desde, "hasta": hasta, "cantidad": cantidad}
    for sexo in ("hombres", "mujeres")
    for desde, hasta, cantidad in ((0, 14, 100), (15, 19, 50), (20, 24, 50), (25, 44, 300),
                                   (45, 64, 200), (65, None, 50))
]

# Lo que exige RNF01: un libro de la serie A procesado y validado en menos de 3 minutos, y
# el cuadro sintesis en menos de 3 segundos en el percentil 95. Aqui el servicio corre en
# el mismo computador que la prueba; lo que se mide en parra lo dice
# herramientas/medir_tiempos.py.
LIMITE_DEL_LIBRO = 180
LIMITE_DE_LA_SINTESIS = 3


@pytest.fixture
def servicio(
    principal, motor, usuarios, conexion, monkeypatch, tmp_path  # noqa: F811
):
    """El servicio con el catalogo, el CESFAM, un usuario de cada rol y un dia fijo.

    El referente es de Curso de Vida, la unidad del ingreso precoz (IAAPS-12) y no la de
    las consultas de morbilidad (IAAPS-3), que son de Gestión Estratégica.
    """
    monkeypatch.setattr(principal, "CARPETA_DE_LIBROS", tmp_path)
    monkeypatch.setattr(principal, "hoy_en_chile", lambda: HOY)
    asignar_unidad(conexion, "referente", "Curso de Vida", quien="administrador")
    return principal


def subir(cliente, ruta):
    """Sube un libro como lo hace la pantalla. El TestClient espera a que se procese."""
    with Path(ruta).open("rb") as libro:
        respuesta = cliente.post("/libros", files={"archivo": (Path(ruta).name, libro)})
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()["carga"]


def del_mes(cliente, codigo, anio, mes):
    [medicion] = [
        m for m in cliente.get("/mediciones", params={"codigo": codigo}).json()
        if (m["anio"], m["mes"]) == (anio, mes)
    ]
    return medicion


def fila(corte, codigo):
    return next(i for i in corte["indicadores"] if i["codigo"] == codigo)


def numero(valor):
    """Una cifra de la respuesta, que el JSON trae como entero o con decimales."""
    return Decimal(str(valor))


def test_un_anio_de_trabajo_de_punta_a_punta(
    servicio, libro_de_prueba, libro_p_de_prueba, libro_de_marzo_de_2025  # noqa: F811
):
    uig = con_sesion(servicio, INFORMACION_PARA_LA_GESTION)
    gestion = con_sesion(servicio, GESTION_ESTRATEGICA)
    direccion = con_sesion(servicio, DIRECCION)
    referente = con_sesion(servicio, REFERENTE)
    administrador = con_sesion(servicio, ADMINISTRADOR)
    [cesfam] = [e["id"] for e in uig.get("/establecimientos").json()]

    # --- Información para la Gestión pone las poblaciones y sube los libros. ---
    # La poblacion de 2024 divide los indicadores de 2025; la de 2025, los de 2026.
    respuesta = uig.post(f"/establecimientos/{cesfam}/poblacion-total",
                         json={"anio": 2024, "cantidad": 7000, "fuente": "FONASA, corte 2024"})
    assert respuesta.status_code == 201, respuesta.text
    respuesta = uig.post(f"/establecimientos/{cesfam}/poblacion",
                         json={"anio": 2025, "fuente": "FONASA, corte 2025", "tramos": TRAMOS})
    assert respuesta.status_code == 201, respuesta.text

    marzo_2025 = subir(uig, libro_de_marzo_de_2025)
    marzo = subir(uig, libro_de_prueba("MARZO"))
    # Junio trae 3 evaluaciones del desarrollo psicomotor, y la foto de junio, 20 niños en
    # control de 12 a 23 meses y 10 embarazadas.
    junio = subir(uig, libro_de_prueba("JUNIO", cambios={"A03!J21": 3}))
    foto_de_junio = subir(uig, libro_p_de_prueba("JUNIO", total=5, cambios={"P1!B46": 5, "P1!B47": 5}))

    libros = {libro["id"]: libro for libro in uig.get("/libros").json()}
    subidos = [marzo_2025, marzo, junio, foto_de_junio]
    assert [libros[carga]["estado"] for carga in subidos] == ["validada"] * 4
    assert {libros[carga]["cargado_por"] for carga in subidos} == {"informacion-para-la-gestion"}

    # --- Cada cifra se puede seguir hasta sus casillas. ---
    consultas = del_mes(direccion, "IAAPS-3", 2026, 3)
    linaje = direccion.get(f"/mediciones/{consultas['id']}/linaje").json()
    assert sum(numero(c["valor"]) * c["signo"] for c in linaje["casillas"] if c["rol"] == "numerador") == numero(
        consultas["numerador"]
    )
    assert {c["carga"] for c in linaje["casillas"]} == {marzo}

    # Un indicador de dos series sale de dos libros: lo hecho en junio, de la serie A, y
    # los niños en control, de la foto de la serie P.
    psicomotor = del_mes(direccion, "IAAPS-7", 2026, 6)
    assert (psicomotor["numerador"], psicomotor["denominador"], psicomotor["valor"]) == (3, 20, 15)
    origen = direccion.get(f"/mediciones/{psicomotor['id']}/carga").json()
    assert (origen["id"], [otro["id"] for otro in origen["otros_libros"]]) == (junio, [foto_de_junio])
    # Y la poblacion por sexo y edad que puso Información para la Gestión es la que divide:
    # las 550 mujeres de 20 a 64 años, menos las 10 embarazadas.
    assert numero(del_mes(direccion, "IAAPS-6.1.A", 2026, 6)["denominador"]) == 540

    # --- Gestión Estratégica pone la meta, y es la que juzga al indicador. ---
    respuesta = gestion.post(f"/establecimientos/{cesfam}/metas/IAAPS-3", json={
        "anio_normativo": 2026, "clase": "numero", "valor": "1.2", "fuente": "Ordinario de prueba",
    })
    assert respuesta.status_code == 201, respuesta.text

    indice = direccion.get(f"/establecimientos/{cesfam}/indice", params={"anio": 2026}).json()
    del_segundo = fila(indice["cortes"][1], "IAAPS-3")
    assert numero(del_segundo["meta"]["valor"]) == Decimal("1.2")
    # Del corte de enero a julio hay marzo y junio: la sintesis no lo juzga como si
    # estuviera completo.
    assert (del_segundo["meses"], del_segundo["meses_del_corte"]) == (2, 7)
    sintesis = direccion.get(f"/establecimientos/{cesfam}/sintesis").json()
    assert (sintesis["anio"], sintesis["corte"]) == (2026, 2)
    assert fila(sintesis, "IAAPS-3")["estado"] == A_MEDIO_CARGAR

    # --- Gestión Estratégica cierra el corte, y Dirección lo ve cerrado. ---
    respuesta = gestion.post(f"/establecimientos/{cesfam}/indice/2026/cortes/2/cierre", json={})
    assert respuesta.status_code == 201, respuesta.text
    indice = direccion.get(f"/establecimientos/{cesfam}/indice", params={"anio": 2026}).json()
    assert indice["cortes"][1]["cierre"]["cerrado_por"] == "gestion-estrategica"
    assert direccion.get(f"/establecimientos/{cesfam}/sintesis").json()["cierre"] is not None

    # --- El referente consulta solo lo de su unidad, y no anota. ---
    assert {i["unidad"] for i in referente.get("/indicadores").json()} == {"Curso de Vida"}
    compromiso = {
        "codigo": "IAAPS-12", "anio": 2026, "corte": 2, "tipo": "compromiso",
        "descripcion": "Rescatar a las gestantes que no ingresaron antes de las 14 semanas",
        "responsable": "Matrona del sector", "plazo": "2026-09-30",
    }
    rechazado = referente.post(f"/establecimientos/{cesfam}/compromisos", json=compromiso)
    assert (rechazado.status_code, rechazado.json()["detail"]) == (403, "Tu rol no permite hacer esto.")
    assert referente.get(f"/establecimientos/{cesfam}/indice", params={"anio": 2026}).status_code == 403

    # --- Gestión Estratégica anota el compromiso, una observacion sobre un indicador de otra
    # unidad, y le hace el seguimiento al compromiso. ---
    respuesta = gestion.post(f"/establecimientos/{cesfam}/compromisos", json=compromiso)
    assert respuesta.status_code == 201, respuesta.text
    del_ingreso_precoz = respuesta.json()["id"]
    respuesta = gestion.post(f"/establecimientos/{cesfam}/compromisos", json={
        "codigo": "IAAPS-3", "anio": 2026, "corte": 2, "tipo": "observacion",
        "descripcion": "Faltan cinco meses del corte: la cifra todavía no dice nada",
    })
    assert respuesta.status_code == 201, respuesta.text
    respuesta = gestion.post(f"/compromisos/{del_ingreso_precoz}/seguimiento",
                             json={"estado": "cumplido", "nota": "Ingresaron las cuatro gestantes rescatadas"})
    assert respuesta.status_code == 201, respuesta.text

    los_ve_direccion = direccion.get(f"/establecimientos/{cesfam}/compromisos").json()
    assert sorted(c["codigo"] for c in los_ve_direccion) == ["IAAPS-12", "IAAPS-3"]
    # El referente ve solo el de su unidad, ya cumplido.
    [el_de_su_unidad] = referente.get(f"/establecimientos/{cesfam}/compromisos").json()
    assert (el_de_su_unidad["id"], el_de_su_unidad["estado"]) == (del_ingreso_precoz, "cumplido")

    # --- Dirección compara con el año anterior. ---
    comparacion = direccion.get(f"/establecimientos/{cesfam}/indice/2026/comparacion", params={"con": 2025}).json()
    primero, segundo = comparacion["cortes"][0], comparacion["cortes"][1]
    consultas = fila(primero, "IAAPS-3")
    assert consultas["valor"] is not None and consultas["valor_entonces"] is not None
    assert consultas["como_era"] == OTRA_RECETA
    # La observacion no es un compromiso: no se cuenta.
    assert fila(segundo, "IAAPS-3")["compromisos"]["total"] == 0
    assert fila(segundo, "IAAPS-12")["compromisos"] == {"total": 1, "cumplidos": 1, "no_cumplidos": 0, "pendientes": 0}
    assert segundo["cerrado"] and not segundo["cerrado_entonces"]

    # --- Lo que se exporta se abre como planilla, y cada uno exporta solo lo suyo. ---
    planilla = direccion.get(f"/establecimientos/{cesfam}/sintesis/exportar", params={"formato": "xlsx"})
    assert planilla.status_code == 200, planilla.text
    hojas = load_workbook(BytesIO(planilla.content))
    assert any(celda.value == "IAAPS-3" for hoja in hojas for filas in hoja.iter_rows() for celda in filas)
    exportar = f"/indicadores/{{}}/exportar?establecimiento={cesfam}"
    assert referente.get(exportar.format("IAAPS-12")).status_code == 200
    assert referente.get(exportar.format("IAAPS-3")).status_code == 403

    # --- El administrador revisa la bitacora: nada alterado, y cada cosa a nombre de quien
    # la hizo. ---
    assert administrador.get("/auditoria/integridad").json()["primero_alterado"] is None

    def quienes(accion):
        registros = administrador.get("/auditoria", params={"accion": accion}).json()["registros"]
        return sorted(r["usuario"] for r in registros)

    assert quienes(acciones.POBLACION_TOTAL_PUESTA) == ["informacion-para-la-gestion"]
    assert quienes(acciones.POBLACION_PUESTA) == ["informacion-para-la-gestion"]
    assert quienes(acciones.LIBRO_SUBIDO) == ["informacion-para-la-gestion"] * 4
    assert quienes(acciones.LIBRO_PROCESADO) == [acciones.SISTEMA] * 4
    assert quienes(acciones.META_PUESTA) == ["gestion-estrategica"]
    assert quienes(acciones.CORTE_CERRADO) == ["gestion-estrategica"]
    assert quienes(acciones.COMPROMISO_ANOTADO) == ["gestion-estrategica", "gestion-estrategica"]
    assert quienes(acciones.COMPROMISO_SEGUIDO) == ["gestion-estrategica"]
    assert quienes(acciones.EXPORTACION) == ["direccion", "referente"]


def test_ni_el_libro_ni_la_sintesis_se_demoran_mas_de_lo_que_pide_rnf01(servicio, libro_de_prueba):
    uig = con_sesion(servicio, INFORMACION_PARA_LA_GESTION)
    direccion = con_sesion(servicio, DIRECCION)
    [cesfam] = [e["id"] for e in uig.get("/establecimientos").json()]

    inicio = time.perf_counter()
    subir(uig, libro_de_prueba("MARZO"))
    assert time.perf_counter() - inicio < LIMITE_DEL_LIBRO

    tiempos = []
    for _ in range(20):
        inicio = time.perf_counter()
        assert direccion.get(f"/establecimientos/{cesfam}/sintesis").status_code == 200
        tiempos.append(time.perf_counter() - inicio)
    percentil_95 = sorted(tiempos)[math.ceil(0.95 * len(tiempos)) - 1]
    assert percentil_95 < LIMITE_DE_LA_SINTESIS
