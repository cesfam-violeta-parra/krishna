# La serie P (RF01, RN8). KRISHNA reconoce el libro por sus hojas, lo valida igual que uno
# de la serie A y calcula IAAPS-18 con las casillas de P2. Lo que la distingue es que sus
# cifras son fotos —cuantos niños hay en control a junio, a diciembre— y no se suman: cada
# corte mira la foto que le toca.

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text

from krishna.almacen import consultas, repositorios
from krishna.ingesta.fuente_excel import LibroREM
from krishna.servicio.cargas import LibroRechazado, guardar_libro, procesar_carga
from krishna.servicio.indice import indice_del_anio
from krishna.servicio.metas import poner_meta
from krishna.servicio.sintesis import estado_en_el_corte
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from test_libros import MotorPrestado, abrir, motor  # noqa: F401


def cesfam(conexion):
    return conexion.execute(
        text("SELECT id FROM nucleo.establecimiento WHERE codigo_deis = '123456'")
    ).scalar()


def subir(
    motor, ruta  # noqa: F811
):
    carga = guardar_libro(motor, LibroREM(ruta), "pytest")
    procesar_carga(motor, carga["id"], abrir)
    return carga


def iaaps_18_de(conexion, carga_id):
    return conexion.execute(
        text(
            "SELECT m.id, m.numerador, m.denominador, m.valor, m.corte, p.mes"
            "  FROM indicadores.medicion m"
            "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
            "  JOIN nucleo.periodo p ON p.id = m.periodo_id"
            " WHERE m.carga_id = :carga AND d.codigo = 'IAAPS-18'"
        ),
        {"carga": carga_id},
    ).mappings().one()


def iaaps_18_por_corte(conexion):
    return {
        corte["corte"]: next(i for i in corte["indicadores"] if i["codigo"] == "IAAPS-18")
        for corte in indice_del_anio(conexion, cesfam(conexion), 2026)["cortes"]
    }


def test_un_libro_p_se_reconoce_y_calcula_iaaps_18(
    conexion, motor, libro_p_de_prueba  # noqa: F811
):
    carga = subir(motor, libro_p_de_prueba("JUNIO", normal=1, total=2))

    assert carga["serie"] == "P"
    assert repositorios.carga(conexion, carga["id"])["estado"] == "validada"
    medicion = iaaps_18_de(conexion, carga["id"])
    # 18 casillas en cada fila: de 1 a 23 meses, hombres y mujeres.
    assert (medicion["numerador"], medicion["denominador"], medicion["valor"]) == (18, 36, 50)
    assert (medicion["mes"], medicion["corte"]) == (6, 2)


def test_iaaps_18_guarda_de_que_casillas_salio(
    conexion, motor, libro_p_de_prueba  # noqa: F811
):
    carga = subir(motor, libro_p_de_prueba("JUNIO"))
    casillas = consultas.casillas_de_medicion(conexion, iaaps_18_de(conexion, carga["id"])["id"])

    # La fila «Normal» arriba y la de los niños en control abajo, de H a Y: las que nombra
    # el anexo de la orientacion tecnica.
    assert sorted({(c["rol"], c["fila"]) for c in casillas}) == [("denominador", 12), ("numerador", 36)]
    assert {c["columna"] for c in casillas} == set(range(8, 26))
    assert len(casillas) == 36


def test_un_libro_p_que_no_es_de_junio_ni_de_diciembre_se_rechaza(
    conexion, motor, libro_p_de_prueba  # noqa: F811
):
    with pytest.raises(LibroRechazado, match="La serie P se informa en junio y diciembre, y este libro dice marzo"):
        guardar_libro(motor, LibroREM(libro_p_de_prueba("MARZO")), "pytest")

    assert conexion.execute(text("SELECT count(*) FROM cruda.carga")).scalar() == 0


def test_un_libro_de_hojas_desconocidas_se_rechaza(
    conexion, motor, tmp_path  # noqa: F811
):
    class SinSerie:
        def identidad(self):
            return {"codigo_deis": "123456", "establecimiento": "CESFAM DE PRUEBA", "mes": "MARZO",
                    "anio": 2026, "version": "prueba", "serie": None}

        def huella(self):
            return "sin-serie"

        def origen(self):
            return str(tmp_path / "sin-serie.xlsm")

    with pytest.raises(LibroRechazado, match="No se reconoce de qué serie del REM es este libro"):
        guardar_libro(motor, SinSerie(), "pytest")


def test_el_libro_p_y_el_a_del_mismo_mes_no_se_reemplazan(
    conexion, motor, libro_de_prueba, libro_p_de_prueba  # noqa: F811
):
    de_a = subir(motor, libro_de_prueba("JUNIO"))
    de_p = subir(motor, libro_p_de_prueba("JUNIO"))

    libros = {libro["id"]: libro for libro in repositorios.libros_guardados(conexion)}
    assert (libros[de_a["id"]]["serie"], libros[de_a["id"]]["meses_de_la_serie"]) == ("A", None)
    assert (libros[de_p["id"]]["serie"], list(libros[de_p["id"]]["meses_de_la_serie"])) == ("P", [6, 12])

    # Ninguna cifra que sale solo del libro A de junio quedo reemplazada por el libro P de
    # junio. Las que juntan las dos series si: sin la foto de junio no tenian denominador.
    reemplazadas = set(conexion.execute(
        text(
            "SELECT m.codigo FROM indicadores.medicion m"
            " WHERE m.carga_id = :carga"
            "   AND EXISTS (SELECT 1 FROM indicadores.medicion r WHERE r.reemplaza_a = m.id)"
        ),
        {"carga": de_a["id"]},
    ).scalars())
    assert reemplazadas == {"IAAPS-6.1.A", "IAAPS-7", "IAAPS-9.1", "IAAPS-9.2", "IAAPS-9.3"}


def test_cada_corte_mira_la_foto_que_le_toca_y_no_suma(
    conexion, motor, libro_p_de_prueba  # noqa: F811
):
    subir(motor, libro_p_de_prueba("JUNIO", normal=1, total=2))       # 18 de 36: 50 %
    subir(motor, libro_p_de_prueba("DICIEMBRE", normal=3, total=4))   # 54 de 72: 75 %

    cortes = iaaps_18_por_corte(conexion)

    # Mayo no tiene foto en el año.
    assert (cortes[1]["valor"], cortes[1]["a_la_fecha"]) == (None, None)
    # Julio y septiembre miran junio.
    assert (cortes[2]["valor"], cortes[2]["a_la_fecha"]) == (50, 6)
    assert (cortes[3]["valor"], cortes[3]["a_la_fecha"]) == (50, 6)
    # Diciembre mira diciembre. Sumando junio daria (18 + 54) / (36 + 72) = 66,7 %.
    assert (cortes[4]["valor"], cortes[4]["a_la_fecha"]) == (75, 12)
    assert (cortes[4]["numerador"], cortes[4]["denominador"]) == (54, 72)
    # Una foto no se cuenta en meses.
    assert cortes[4]["meses"] is None


def test_un_corte_sin_su_foto_no_toma_la_anterior(
    conexion, motor, libro_p_de_prueba  # noqa: F811
):
    """Con solo junio, diciembre no tiene cifra: tomar la de junio diria que en diciembre
    habia los mismos niños en control."""
    subir(motor, libro_p_de_prueba("JUNIO"))

    cortes = iaaps_18_por_corte(conexion)

    assert (cortes[4]["valor"], cortes[4]["a_la_fecha"]) == (None, 12)


def test_la_foto_de_junio_es_el_corte_de_julio_entero(
    conexion, motor, libro_p_de_prueba  # noqa: F811
):
    """No queda a medio cargar por tener un mes de siete: la foto es la cifra del corte."""
    subir(motor, libro_p_de_prueba("JUNIO", normal=1, total=2))
    poner_meta(conexion, cesfam(conexion), "IAAPS-18", 2026, "numero", Decimal(65), "Ord. de prueba", None,
               registrado_por="pytest")

    estado = estado_en_el_corte(conexion, cesfam(conexion), date(2026, 8, 15))
    [dieciocho] = [i for i in estado["indicadores"] if i["codigo"] == "IAAPS-18"]

    assert estado["corte"] == 2
    assert dieciocho["estado"] == "bajo"
    assert (dieciocho["valor"], dieciocho["esperado"], dieciocho["a_la_fecha"]) == (50, 65, 6)


def test_la_ficha_de_una_medicion_p_dice_que_es_una_foto(
    conexion, motor, libro_p_de_prueba  # noqa: F811
):
    carga = subir(motor, libro_p_de_prueba("JUNIO"))

    ficha = consultas.ficha_de_medicion(conexion, iaaps_18_de(conexion, carga["id"])["id"])

    assert ficha["a_una_fecha"] is True
    assert ficha["de_plantilla"] is False


def test_una_medicion_de_la_serie_a_no_es_una_foto(
    conexion, motor, libro_de_prueba  # noqa: F811
):
    carga = subir(motor, libro_de_prueba("MARZO"))
    medicion = conexion.execute(
        text("SELECT id FROM indicadores.medicion WHERE carga_id = :carga LIMIT 1"), {"carga": carga["id"]}
    ).scalar()

    assert consultas.ficha_de_medicion(conexion, medicion)["a_una_fecha"] is False


def test_la_fila_de_una_casilla_se_nombra_entera():
    """En las casillas de origen, «Estado nutricional» solo no dice que fila es."""
    from krishna.servicio.principal import _nombre_de_la_fila

    normal = {"etiqueta_fila": "Estado nutricional", "dimensiones_de_fila": {"indicador": 1, "parametro": 2},
              "ruta_fila": {"parametro": "Normal", "indicador": "Estado nutricional"}}
    total = {"etiqueta_fila": "TOTAL DE NIÑOS/AS EN CONTROL", "dimensiones_de_fila": {"indicador": 1, "parametro": 2},
             "ruta_fila": {"indicador": "TOTAL DE NIÑOS/AS EN CONTROL", "parametro": "TOTAL DE NIÑOS/AS EN CONTROL"}}
    # En A01 la columna del profesional va despues, aunque la base guarde las claves al reves.
    a01 = {"etiqueta_fila": "Preconcepcional", "dimensiones_de_fila": {"tipo_control": 1, "profesional": 2},
           "ruta_fila": {"profesional": "Médico/a", "tipo_control": "Preconcepcional"}}
    a04 = {"etiqueta_fila": "Medicina General", "dimensiones_de_fila": None, "ruta_fila": None}

    assert _nombre_de_la_fila(normal) == "Estado nutricional · Normal"
    assert _nombre_de_la_fila(total) == "TOTAL DE NIÑOS/AS EN CONTROL"
    assert _nombre_de_la_fila(a01) == "Preconcepcional · Médico/a"
    assert _nombre_de_la_fila(a04) == "Medicina General"
