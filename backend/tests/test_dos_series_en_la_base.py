# Los indicadores que juntan la serie A con la P, con libros sintéticos armados sobre el
# formato del MINSAL: cada mes se divide por la foto que rige en el, la medicion espera la
# foto que falta y se rearma cuando llega, y si se archiva un libro del que sale, deja de
# contar.
#
# Las cifras se saben de antemano. El libro A de prueba tiene un 1 en cada casilla de sus
# hojas y nada en A03, asi que IAAPS-7 cuenta solo lo que la prueba escribe ahi. El libro
# P tiene `total` en cada casilla de niños en control: IAAPS-7 divide por cuatro de ellas,
# los niños de 12 a 23 meses, hombres y mujeres.

from datetime import date
from decimal import Decimal

from sqlalchemy import text

from krishna.almacen import cierres as almacen_cierres
from krishna.almacen import consultas, repositorios
from krishna.dominio.poblacion import HOMBRES, MUJERES, Tramo
from krishna.servicio.cargas import archivar_libro, sacar_libro_del_archivo
from krishna.servicio.cierres import cerrar_corte
from krishna.servicio.indice import indice_del_anio
from krishna.servicio.poblacion import poner_poblacion
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from test_libros import MotorPrestado, abrir, motor  # noqa: F401
from test_serie_p import cesfam, subir


def vigente(conexion, codigo, mes):
    """La medicion vigente de un indicador en un mes de 2026, con su motivo."""
    return conexion.execute(
        text(
            "SELECT m.id, m.carga_id, m.numerador, m.denominador, m.valor, m.no_calculable,"
            "       m.causa_no_calculable, m.reemplaza_a, m.motivo_reemplazo"
            "  FROM indicadores.medicion m"
            "  JOIN nucleo.periodo p ON p.id = m.periodo_id"
            " WHERE m.codigo = :codigo AND m.anio_normativo = 2026 AND p.anio = 2026 AND p.mes = :mes"
            "   AND NOT EXISTS (SELECT 1 FROM indicadores.medicion r WHERE r.reemplaza_a = m.id)"
        ),
        {"codigo": codigo, "mes": mes},
    ).mappings().one()


def del_corte(conexion, codigo, corte):
    return next(
        fila for fila in indice_del_anio(conexion, cesfam(conexion), 2026)["cortes"][corte - 1]["indicadores"]
        if fila["codigo"] == codigo
    )


# ---------------------------------------------------------------------------
# IAAPS-7: lo que se hizo en el mes, contra los niños en control de la foto.
# ---------------------------------------------------------------------------

def test_iaaps_7_divide_las_evaluaciones_del_mes_por_los_ninos_del_libro_p(
    conexion, motor, libro_de_prueba, libro_p_de_prueba  # noqa: F811
):
    de_a = subir(motor, libro_de_prueba("JUNIO", cambios={"A03!J21": 3}))
    de_p = subir(motor, libro_p_de_prueba("JUNIO", total=5))

    medicion = vigente(conexion, "IAAPS-7", 6)

    assert (medicion["numerador"], medicion["denominador"], medicion["valor"]) == (3, 20, 15)
    assert medicion["carga_id"] == de_a["id"]
    assert repositorios.libros_del_linaje(conexion, medicion["id"]) == {de_a["id"], de_p["id"]}
    libro = consultas.carga_de_medicion(conexion, medicion["id"])
    assert libro["id"] == de_a["id"]
    assert libro["otros_libros"] == [{"id": de_p["id"], "serie": "P", "anio": 2026, "mes": 6}]


def test_sin_su_foto_el_mes_espera_y_cuando_llega_se_calcula(
    conexion, motor, libro_de_prueba, libro_p_de_prueba  # noqa: F811
):
    subir(motor, libro_de_prueba("JUNIO", cambios={"A03!J21": 3}))
    esperando = vigente(conexion, "IAAPS-7", 6)
    assert esperando["no_calculable"]
    assert esperando["causa_no_calculable"] == "Falta el libro P de junio de 2026 para el denominador."
    # Lo que se hizo en el mes si se sabe.
    assert esperando["numerador"] == 3

    de_p = subir(motor, libro_p_de_prueba("JUNIO", total=5))

    calculada = vigente(conexion, "IAAPS-7", 6)
    assert calculada["valor"] == 15
    assert calculada["reemplaza_a"] == esperando["id"]
    assert calculada["motivo_reemplazo"] == f"Llegó el libro P de junio de 2026 (carga {de_p['id']})"


def test_archivar_la_foto_deja_el_mes_sin_denominador_y_sacarla_lo_devuelve(
    conexion, motor, libro_de_prueba, libro_p_de_prueba  # noqa: F811
):
    subir(motor, libro_de_prueba("JUNIO", cambios={"A03!J21": 3}))
    de_p = subir(motor, libro_p_de_prueba("JUNIO", total=5))

    archivar_libro(motor, de_p["id"], quien="pytest")
    sin_foto = vigente(conexion, "IAAPS-7", 6)
    assert sin_foto["no_calculable"]
    assert sin_foto["motivo_reemplazo"] == f"Se archivó el libro P de junio de 2026 (carga {de_p['id']})"

    sacar_libro_del_archivo(motor, de_p["id"], quien="pytest")
    assert vigente(conexion, "IAAPS-7", 6)["valor"] == 15


def test_de_enero_a_mayo_rige_la_foto_de_diciembre_del_anio_anterior(
    conexion, motor, libro_de_prueba, libro_p_de_prueba  # noqa: F811
):
    subir(motor, libro_de_prueba("MARZO", cambios={"A03!J21": 3}))
    # La de junio no le sirve a marzo.
    subir(motor, libro_p_de_prueba("JUNIO", total=5))

    marzo = vigente(conexion, "IAAPS-7", 3)

    assert marzo["no_calculable"]
    assert marzo["causa_no_calculable"] == "Falta el libro P de diciembre de 2025 para el denominador."


def test_el_corte_de_julio_suma_desde_enero_y_divide_por_la_foto_de_junio(
    conexion, motor, libro_de_prueba, libro_p_de_prueba  # noqa: F811
):
    subir(motor, libro_de_prueba("MARZO", cambios={"A03!J21": 3}))
    subir(motor, libro_de_prueba("JUNIO", cambios={"A03!J21": 2}))
    subir(motor, libro_de_prueba("JULIO", cambios={"A03!J21": 1}))
    subir(motor, libro_p_de_prueba("JUNIO", total=5))

    julio = del_corte(conexion, "IAAPS-7", 2)
    mayo = del_corte(conexion, "IAAPS-7", 1)

    # Marzo no tiene foto, pero sus evaluaciones son parte del corte de julio. Los niños
    # en control son los de la foto de junio, no la suma de los meses.
    assert (julio["numerador"], julio["denominador"], julio["valor"], julio["meses"]) == (6, 20, 30, 3)
    # El de mayo no tiene contra que dividirse.
    assert mayo["valor"] is None


# ---------------------------------------------------------------------------
# IAAPS-9: la poblacion en control de salud mental, llevada mes a mes desde la foto.
#
# En el libro A de prueba hay 34 ingresos al programa —17 edades por dos sexos— y 37
# egresos: 34 altas clinicas y un abandono, un fallecimiento y un traslado. Cada mes
# despues de la foto la poblacion baja en 3.
# ---------------------------------------------------------------------------

def test_la_poblacion_en_control_de_salud_mental_se_lleva_mes_a_mes_desde_la_foto(
    conexion, motor, libro_de_prueba, libro_p_de_prueba  # noqa: F811
):
    subir(motor, libro_p_de_prueba("JUNIO", cambios={"P6!F13": 100}))
    for mes in ("JUNIO", "JULIO", "AGOSTO", "SEPTIEMBRE"):
        subir(motor, libro_de_prueba(mes))

    en_control = {mes: vigente(conexion, "IAAPS-9.1", mes)["numerador"] for mes in (6, 7, 8, 9)}
    assert en_control == {6: 100, 7: 97, 8: 94, 9: 91}

    # Se divide por el 22 % de la poblacion inscrita, que en la prueba es 7.200.
    septiembre = vigente(conexion, "IAAPS-9.1", 9)
    assert septiembre["denominador"] == Decimal(1584)
    # La misma poblacion es el denominador de 9.2 y de 9.3.
    assert vigente(conexion, "IAAPS-9.2", 9)["denominador"] == 91
    altas = vigente(conexion, "IAAPS-9.3", 9)
    assert (altas["numerador"], altas["denominador"]) == (34, 91)

    # El corte de septiembre es la poblacion de septiembre, y dice de que foto parte.
    corte = del_corte(conexion, "IAAPS-9.1", 3)
    assert corte["numerador"] == 91
    assert (corte["a_la_fecha"], corte["desde_la_foto"]) == (9, {"anio": 2026, "mes": 6})

    # Y al cerrar el corte, la ficha lo guarda.
    cierre = cerrar_corte(conexion, cesfam(conexion), 2026, 3, date(2026, 10, 29), quien="pytest")
    [ficha] = [f for f in almacen_cierres.fichas(conexion, cierre) if f["codigo"] == "IAAPS-9.1"]
    assert (ficha["a_la_fecha"], ficha["foto_anio"], ficha["foto_mes"]) == (9, 2026, 6)


def test_si_falta_un_mes_entre_la_foto_y_el_mes_no_se_inventa_la_poblacion(
    conexion, motor, libro_de_prueba, libro_p_de_prueba  # noqa: F811
):
    subir(motor, libro_p_de_prueba("JUNIO", cambios={"P6!F13": 100}))
    subir(motor, libro_de_prueba("JUNIO"))
    subir(motor, libro_de_prueba("AGOSTO"))

    agosto = vigente(conexion, "IAAPS-9.1", 8)
    assert agosto["no_calculable"] and agosto["numerador"] is None
    assert agosto["causa_no_calculable"] == (
        "Falta el libro A de julio de 2026: el numerador parte de la foto de junio y se lleva"
        " mes a mes con cada libro."
    )
    # Los controles de agosto si se saben; lo que falta es contra que dividirlos.
    controles = vigente(conexion, "IAAPS-9.2", 8)
    assert controles["no_calculable"] and controles["numerador"] > 0


def test_un_libro_atrasado_rearma_los_meses_que_vienen_despues(
    conexion, motor, libro_de_prueba, libro_p_de_prueba  # noqa: F811
):
    subir(motor, libro_p_de_prueba("JUNIO", cambios={"P6!F13": 100}))
    subir(motor, libro_de_prueba("JUNIO"))
    subir(motor, libro_de_prueba("AGOSTO"))

    julio = subir(motor, libro_de_prueba("JULIO"))

    agosto = vigente(conexion, "IAAPS-9.1", 8)
    assert agosto["numerador"] == 94
    assert agosto["motivo_reemplazo"] == f"Llegó el libro A de julio de 2026 (carga {julio['id']})"


# ---------------------------------------------------------------------------
# Las que dividen por la poblacion de un tramo: corregida, o por su prevalencia.
# ---------------------------------------------------------------------------

def con_su_poblacion(conexion):
    """La poblacion de 2025 por sexo y edad, la misma para hombres y mujeres."""
    tramos = [
        Tramo(sexo, desde, hasta, cantidad)
        for sexo in (HOMBRES, MUJERES)
        for desde, hasta, cantidad in ((0, 14, 100), (15, 19, 50), (20, 24, 50), (25, 44, 300),
                                       (45, 64, 200), (65, None, 50))
    ]
    poner_poblacion(conexion, cesfam(conexion), 2025, tramos, "una prueba", None, registrado_por="pytest")


def test_iaaps_6_1_a_le_resta_a_las_mujeres_inscritas_las_embarazadas_en_control(
    conexion, motor, libro_de_prueba, libro_p_de_prueba  # noqa: F811
):
    con_su_poblacion(conexion)
    subir(motor, libro_p_de_prueba("JUNIO", cambios={"P1!B46": 5, "P1!B47": 5}))
    subir(motor, libro_de_prueba("JUNIO"))

    junio = vigente(conexion, "IAAPS-6.1.A", 6)

    # 36 exámenes —nueve edades de mujeres por cuatro estados nutricionales— contra 550
    # mujeres de 20 a 64 años menos 10 embarazadas.
    assert (junio["numerador"], junio["denominador"]) == (36, 540)


def test_iaaps_14_divide_por_los_casos_de_diabetes_que_se_esperan(
    conexion, motor, libro_p_de_prueba  # noqa: F811
):
    con_su_poblacion(conexion)
    subir(motor, libro_p_de_prueba("JUNIO", cambios={"P4!F17": 10}))

    junio = vigente(conexion, "IAAPS-14", 6)

    # 200 de 15 a 24 por 1,8 %, 600 de 25 a 44 por 6,3 %, 400 de 45 a 64 por 18,3 % y 100
    # de 65 y más por 30,6 %.
    assert (junio["numerador"], junio["denominador"]) == (10, Decimal("145.2"))


def test_iaaps_13_cuenta_los_metodos_y_no_lo_que_va_debajo_del_total(
    conexion, motor, libro_p_de_prueba  # noqa: F811
):
    con_su_poblacion(conexion)
    # Un DIU de cobre, un hormonal y una fila de debajo del total, que no es un metodo.
    subir(motor, libro_p_de_prueba("JUNIO", cambios={"P1!E11": 4, "P1!E14": 6, "P1!E26": 100}))

    junio = vigente(conexion, "IAAPS-13", 6)

    assert (junio["numerador"], junio["denominador"], junio["valor"]) == (10, 100, 10)
