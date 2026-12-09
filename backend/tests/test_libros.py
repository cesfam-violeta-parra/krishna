# Subir un libro lo guarda; procesarlo es otro paso, que el servicio hace despues, de a
# uno y en orden de llegada. Lo que se prueba aqui es esa separacion: que guardar no
# lee casillas, que procesar deja lo mismo que dejaba cargar de una vez, que un libro
# que falla queda guardado con su motivo y sin nada a medias, y que la cola no se
# atasca ni se procesa dos veces.

import re
import shutil
import zipfile
from contextlib import contextmanager
from pathlib import Path

import openpyxl
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError

from krishna.almacen import consultas, repositorios
from krishna.ingesta.catalogo_yaml import leer_catalogo
from krishna.ingesta.fuente_excel import LibroREM
from krishna.servicio.cargas import (
    CANDADO_DEL_PROCESADOR,
    LibroRechazado,
    ProcesadoRechazado,
    archivar_libro,
    archivar_todos,
    eliminar_archivados,
    eliminar_libro,
    sacar_libro_del_archivo,
    guardar_libro,
    informe_del_libro,
    procesar_carga,
    procesar_pendientes,
    reintentar_carga,
    soltar_al_arrancar,
)
from krishna.servicio.catalogo import aplicar_catalogo, catalogo_de_hoy

CATALOGO = Path(__file__).parents[2] / "catalogo"


class MotorPrestado:
    """Hace pasar la conexion de la prueba por donde el servicio espera un motor.

    Cada begin() abre un punto de guardado dentro de la transaccion de la prueba: si lo
    de adentro falla, se deshace solo eso, igual que una transaccion de verdad. Sin eso
    no se podria probar que un libro rechazado no deja casillas. Al final la prueba
    deshace todo y la base queda limpia.
    """

    def __init__(self, conexion):
        self.conexion = conexion

    def connect(self):
        @contextmanager
        def prestar():
            yield self.conexion

        return prestar()

    def begin(self):
        @contextmanager
        def con_punto_de_guardado():
            with self.conexion.begin_nested():
                yield self.conexion

        return con_punto_de_guardado()


def abrir(ruta):
    return LibroREM(Path(ruta))


@pytest.fixture
def motor(conexion):
    """El catalogo del proyecto cargado, el CESFAM del libro de prueba y su poblacion."""
    aplicar_catalogo(conexion, *leer_catalogo(CATALOGO))
    cesfam = conexion.execute(text(
        "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud)"
        " VALUES ('123456', 'CESFAM DE PRUEBA', 'Servicio de Salud de prueba') RETURNING id"
    )).scalar()
    conexion.execute(text(
        "INSERT INTO nucleo.poblacion_inscrita_validada"
        "  (establecimiento_id, anio, cantidad, fuente, registrado_por)"
        " VALUES (:cesfam, 2025, 7200, 'una prueba', 'pytest')"
    ), {"cesfam": cesfam})
    return MotorPrestado(conexion)


def estado_de(conexion, carga_id):
    return conexion.execute(
        text("SELECT estado, motivo_rechazo, procesada_en FROM cruda.carga WHERE id = :id"),
        {"id": carga_id},
    ).mappings().one()


def casillas_de(conexion, carga_id):
    return conexion.execute(
        text("SELECT count(*) FROM curada.celda_origen WHERE carga_id = :id"), {"id": carga_id}
    ).scalar()


# ---------------------------------------------------------------------------
# Guardar
# ---------------------------------------------------------------------------

def test_guardar_no_lee_ninguna_casilla(conexion, motor, libro_de_prueba):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest", "marzo.xlsm")

    guardada = estado_de(conexion, carga["id"])
    assert guardada["estado"] == "recibida"
    assert guardada["procesada_en"] is None
    assert casillas_de(conexion, carga["id"]) == 0
    assert conexion.execute(text("SELECT count(*) FROM indicadores.medicion")).scalar() == 0


def test_guardar_anota_el_nombre_con_que_se_subio(conexion, motor, libro_de_prueba):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest", "REM marzo.xlsm")

    nombre = conexion.execute(
        text("SELECT nombre_archivo FROM cruda.carga WHERE id = :id"), {"id": carga["id"]}
    ).scalar()
    assert nombre == "REM marzo.xlsm"


def test_el_mismo_archivo_se_rechaza_al_guardar_y_no_queda_otra_carga(
    conexion, motor, libro_de_prueba
):
    ruta = libro_de_prueba("MARZO")
    guardar_libro(motor, LibroREM(ruta), "pytest")

    with pytest.raises(LibroRechazado, match="ya se cargó"):
        guardar_libro(motor, LibroREM(ruta), "pytest")

    assert conexion.execute(text("SELECT count(*) FROM cruda.carga")).scalar() == 1


def test_un_establecimiento_desconocido_se_rechaza_al_guardar(conexion, libro_de_prueba):
    """Sin el CESFAM en la base no hay a quien atribuirle el libro: no se guarda."""
    aplicar_catalogo(conexion, *leer_catalogo(CATALOGO))

    with pytest.raises(LibroRechazado, match="No existe un establecimiento"):
        guardar_libro(MotorPrestado(conexion), LibroREM(libro_de_prueba("MARZO")), "pytest")

    assert conexion.execute(text("SELECT count(*) FROM cruda.carga")).scalar() == 0


# ---------------------------------------------------------------------------
# Procesar
# ---------------------------------------------------------------------------

def test_procesar_deja_lo_mismo_que_cargar_de_una_vez(conexion, motor, libro_de_prueba):
    """El libro de prueba vale 1 en cada casilla: IAAPS-3 tiene que dar 485."""
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")

    resultado = procesar_carga(motor, carga["id"], abrir)

    procesada = estado_de(conexion, carga["id"])
    assert procesada["estado"] == "validada"
    assert procesada["procesada_en"] is not None
    assert casillas_de(conexion, carga["id"]) == resultado.casillas > 0
    [iaaps_3] = [m for m in resultado.mediciones if m["codigo"] == "IAAPS-3"]
    assert iaaps_3["numerador"] == 485


def test_un_libro_que_falla_queda_guardado_con_su_motivo_y_sin_nada_a_medias(
    conexion, motor, libro_de_prueba
):
    """Sin el marcador de la seccion A.4 de A08 el libro no se puede leer.

    Antes un libro asi se borraba. Ahora ya estaba guardado cuando fallo, y se queda:
    es evidencia de lo que llego. Lo que no queda son casillas a medias, porque el
    procesado entero se deshace.
    """
    sin_marcador = libro_de_prueba("AGOSTO", cambios={"A08!A37": ""})
    carga = guardar_libro(motor, LibroREM(sin_marcador), "pytest")

    with pytest.raises(ProcesadoRechazado) as rechazo:
        procesar_carga(motor, carga["id"], abrir)

    assert rechazo.value.carga_id == carga["id"]
    rechazada = estado_de(conexion, carga["id"])
    assert rechazada["estado"] == "rechazada"
    assert "A08" in rechazada["motivo_rechazo"]
    assert casillas_de(conexion, carga["id"]) == 0
    assert Path(conexion.execute(
        text("SELECT archivo_ruta FROM cruda.carga WHERE id = :id"), {"id": carga["id"]}
    ).scalar()).exists()


def test_un_error_que_nadie_previo_tambien_termina_rechazado(conexion, motor, libro_de_prueba):
    """Un disco que no responde no puede dejar la carga en la cola para siempre."""
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")

    def disco_que_no_responde(_ruta):
        raise OSError("el disco no responde")

    with pytest.raises(ProcesadoRechazado):
        procesar_carga(motor, carga["id"], disco_que_no_responde)

    rechazada = estado_de(conexion, carga["id"])
    assert rechazada["estado"] == "rechazada"
    assert "OSError" in rechazada["motivo_rechazo"]


def con_una_fecha_que_no_es_fecha(libro, hoja, copia):
    """Una copia del libro donde la casilla E13 de esa hoja dice ser una fecha y trae otra
    cosa. openpyxl recien lo nota al leer la hoja."""
    abierto = openpyxl.load_workbook(libro, read_only=True)
    # Donde esta la hoja dentro del ZIP. Es el mismo atributo que usa el lector.
    parte = abierto[hoja]._worksheet_path.lstrip("/")
    abierto.close()
    with zipfile.ZipFile(libro) as original, zipfile.ZipFile(copia, "w", zipfile.ZIP_DEFLATED) as nuevo:
        for cada_una in original.infolist():
            datos = original.read(cada_una)
            if cada_una.filename == parte:
                datos, cambiadas = re.subn(
                    rb'<c r="E13"[^>]*?(?:/>|>.*?</c>)', b'<c r="E13" t="d"><v>no-es-fecha</v></c>', datos,
                    count=1, flags=re.S,
                )
                assert cambiadas == 1
            nuevo.writestr(cada_una, datos)
    return copia


def test_una_hoja_de_datos_que_no_se_puede_leer_deja_su_causa(conexion, motor, libro_de_prueba, tmp_path):
    """La hoja NOMBRE se lee al guardar el libro; las de datos, recien al procesarlo. Una hoja
    de datos que openpyxl no puede leer no se disfraza de «no es un libro de Excel», que la
    subida ya acepto: el motivo dice que fallo y por que, como con un error que nadie previo."""
    libro = con_una_fecha_que_no_es_fecha(libro_de_prueba("MARZO"), "A04", tmp_path / "marzo.xlsm")
    carga = guardar_libro(motor, LibroREM(libro), "pytest")

    with pytest.raises(ProcesadoRechazado):
        procesar_carga(motor, carga["id"], abrir)

    motivo = estado_de(conexion, carga["id"])["motivo_rechazo"]
    assert motivo == "No se pudo leer el libro (ValueError: Invalid datetime value no-es-fecha)."


def test_si_falta_el_archivo_el_motivo_lo_dice_con_una_frase(
    conexion, motor, libro_de_prueba, tmp_path
):
    """Antes llegaba a la pantalla el error de Python, con la ruta entera adentro."""
    # Se borra una copia: el libro de prueba lo comparten las demas pruebas.
    ruta = Path(shutil.copy(libro_de_prueba("MARZO"), tmp_path))
    carga = guardar_libro(motor, LibroREM(ruta), "pytest")
    ruta.unlink()

    with pytest.raises(ProcesadoRechazado):
        procesar_carga(motor, carga["id"], abrir)

    motivo = estado_de(conexion, carga["id"])["motivo_rechazo"]
    assert motivo == "El archivo de este libro ya no está en el servidor. Súbelo de nuevo."


def test_una_carga_ya_procesada_no_se_procesa_otra_vez(conexion, motor, libro_de_prueba):
    """Procesarla de nuevo chocaria con sus propias casillas y la dejaria rechazada."""
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    procesar_carga(motor, carga["id"], abrir)

    with pytest.raises(LibroRechazado, match="ya se procesó"):
        procesar_carga(motor, carga["id"], abrir)

    assert estado_de(conexion, carga["id"])["estado"] == "validada"


# ---------------------------------------------------------------------------
# La cola
# ---------------------------------------------------------------------------

def test_la_cola_procesa_todo_en_orden_de_llegada(conexion, motor, libro_de_prueba):
    primera = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    segunda = guardar_libro(motor, LibroREM(libro_de_prueba("ABRIL")), "pytest")

    hechas = procesar_pendientes(motor, abrir)

    assert hechas == 2
    assert estado_de(conexion, primera["id"])["estado"] == "validada"
    assert estado_de(conexion, segunda["id"])["estado"] == "validada"
    procesadas = conexion.execute(text(
        "SELECT id FROM cruda.carga ORDER BY procesada_en, id"
    )).scalars().all()
    assert procesadas == [primera["id"], segunda["id"]]


def test_un_libro_rechazado_no_detiene_la_cola(conexion, motor, libro_de_prueba):
    malo = guardar_libro(motor, LibroREM(libro_de_prueba("AGOSTO", cambios={"A08!A37": ""})), "pytest")
    bueno = guardar_libro(motor, LibroREM(libro_de_prueba("SEPTIEMBRE")), "pytest")

    procesar_pendientes(motor, abrir)

    assert estado_de(conexion, malo["id"])["estado"] == "rechazada"
    assert estado_de(conexion, bueno["id"])["estado"] == "validada"


def test_si_otro_procesador_trabaja_la_cola_no_se_toca(
    conexion, motor, motor_de_prueba, libro_de_prueba
):
    """Con el candado tomado por otra conexion, este procesador sale sin hacer nada: ni
    procesa lo que espera ni devuelve a la cola lo que el otro puede estar procesando."""
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    del_otro = guardar_libro(motor, LibroREM(libro_de_prueba("ABRIL")), "pytest")
    conexion.execute(
        text("UPDATE cruda.carga SET estado = 'procesando' WHERE id = :id"), {"id": del_otro["id"]}
    )

    with motor_de_prueba.connect() as otro:
        otro.execute(text("SELECT pg_advisory_lock(:clave)"), {"clave": CANDADO_DEL_PROCESADOR})
        try:
            hechas = procesar_pendientes(motor, abrir)
        finally:
            otro.execute(text("SELECT pg_advisory_unlock(:clave)"), {"clave": CANDADO_DEL_PROCESADOR})

    assert hechas == 0
    assert estado_de(conexion, carga["id"])["estado"] == "recibida"
    assert estado_de(conexion, del_otro["id"])["estado"] == "procesando"


def test_reintentar_vuelve_a_poner_en_la_cola_un_libro_rechazado(conexion, motor, libro_de_prueba):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    with pytest.raises(ProcesadoRechazado):
        procesar_carga(motor, carga["id"], lambda _ruta: (_ for _ in ()).throw(OSError("disco")))

    reintentar_carga(motor, carga["id"], quien="prueba")
    devuelta = estado_de(conexion, carga["id"])
    assert devuelta["estado"] == "recibida"
    assert devuelta["motivo_rechazo"] is None

    procesar_pendientes(motor, abrir)
    assert estado_de(conexion, carga["id"])["estado"] == "validada"


def sin_validar(conexion, motor, libro_de_prueba):
    """Una carga como las de antes del 14 de septiembre: procesada, y nadie la reviso."""
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    procesar_carga(motor, carga["id"], abrir)
    for orden in (
        "DELETE FROM cruda.observacion_validacion WHERE carga_id = :id",
        "UPDATE cruda.carga SET estado = 'sin_validar' WHERE id = :id",
    ):
        conexion.execute(text(orden), {"id": carga["id"]})
    return carga["id"]


def test_una_carga_sin_validar_no_dice_que_salio_limpia(conexion, motor, libro_de_prueba):
    """«Sin observaciones» de un libro que nadie reviso seria afirmar algo que no se sabe."""
    carga_id = sin_validar(conexion, motor, libro_de_prueba)

    [linea] = informe_del_libro(conexion, carga_id, "sin_validar")

    assert linea.startswith("Sin validar")
    assert "sin observaciones" not in linea


def test_una_carga_sin_validar_no_se_procesa_ni_se_reintenta(conexion, motor, libro_de_prueba):
    """Ya tiene sus casillas: procesarla de nuevo chocaria con ellas."""
    carga_id = sin_validar(conexion, motor, libro_de_prueba)

    with pytest.raises(LibroRechazado, match="ya se procesó"):
        procesar_carga(motor, carga_id, abrir)
    with pytest.raises(LibroRechazado, match="Solo se puede reintentar"):
        reintentar_carga(motor, carga_id, quien="prueba")

    assert estado_de(conexion, carga_id)["estado"] == "sin_validar"
    assert casillas_de(conexion, carga_id) > 0


def test_solo_se_puede_reintentar_un_libro_rechazado(motor, libro_de_prueba):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")

    with pytest.raises(LibroRechazado, match="Solo se puede reintentar"):
        reintentar_carga(motor, carga["id"], quien="prueba")


def test_lo_que_quedo_procesando_vuelve_a_la_cola_al_arrancar(conexion, motor, libro_de_prueba):
    """Si el servicio se cae a la mitad, la transaccion se deshace y basta con reencolar."""
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    conexion.execute(
        text("UPDATE cruda.carga SET estado = 'procesando' WHERE id = :id"), {"id": carga["id"]}
    )

    assert soltar_al_arrancar(motor) == 1
    assert estado_de(conexion, carga["id"])["estado"] == "recibida"


class BaseQueSeCae(MotorPrestado):
    """El motor prestado, con una base que se puede apagar.

    Mientras caida, cada begin() falla como falla una base que no responde. connect()
    sigue andando: el candado vive en esa conexion, y una base caida de verdad lo soltaria
    sola al cortarse la sesion.
    """

    def __init__(self, conexion):
        super().__init__(conexion)
        self.caida = False

    def begin(self):
        if self.caida:
            raise OperationalError("BEGIN", {}, Exception("la base no responde"))
        return super().begin()


@pytest.fixture
def base_que_se_cae(conexion, motor):
    """La base del motor de las pruebas, con su catalogo y su CESFAM, y que se puede apagar."""
    return BaseQueSeCae(conexion)


def test_si_la_base_se_cae_a_la_mitad_el_libro_vuelve_a_la_cola_al_arrancar(
    conexion, base_que_se_cae, libro_de_prueba
):
    """La base se cae a la mitad de un libro y sigue caida al anotar el rechazo: la carga
    queda procesando. Una vuelta de la cola no la toma, porque no puede saber si otro la
    sigue procesando; al arrancar el servicio vuelve a la cola y se procesa entera."""
    carga = guardar_libro(base_que_se_cae, LibroREM(libro_de_prueba("MARZO")), "pytest")

    def se_cae_la_base(ruta):
        base_que_se_cae.caida = True
        return abrir(ruta)

    with pytest.raises(OperationalError):
        procesar_pendientes(base_que_se_cae, se_cae_la_base)
    assert estado_de(conexion, carga["id"])["estado"] == "procesando"

    base_que_se_cae.caida = False
    assert procesar_pendientes(base_que_se_cae, abrir) == 0
    assert estado_de(conexion, carga["id"])["estado"] == "procesando"

    assert soltar_al_arrancar(base_que_se_cae) == 1
    assert procesar_pendientes(base_que_se_cae, abrir) == 1
    assert estado_de(conexion, carga["id"])["estado"] == "validada"


def test_un_libro_que_no_se_pudo_rechazar_no_detiene_la_cola(
    conexion, motor, libro_de_prueba, monkeypatch
):
    """Si anotar el rechazo de un libro falla, ese libro queda procesando y la cola sigue
    con los que vienen detras. Al arrancar el servicio vuelve a la cola."""
    ruta_mala = libro_de_prueba("MARZO")
    malo = guardar_libro(motor, LibroREM(ruta_mala), "pytest")
    bueno = guardar_libro(motor, LibroREM(libro_de_prueba("ABRIL")), "pytest")

    def el_malo_no_se_abre(ruta):
        if Path(ruta).name == ruta_mala.name:
            raise OSError("el disco no responde")
        return abrir(ruta)

    def la_base_no_responde(*_):
        raise OperationalError("UPDATE cruda.carga", {}, Exception("la base no responde"))

    with monkeypatch.context() as cambios:
        cambios.setattr(repositorios, "marcar_rechazada", la_base_no_responde)
        assert procesar_pendientes(motor, el_malo_no_se_abre) == 1

    assert estado_de(conexion, malo["id"])["estado"] == "procesando"
    assert estado_de(conexion, bueno["id"])["estado"] == "validada"

    assert soltar_al_arrancar(motor) == 1
    assert procesar_pendientes(motor, abrir) == 1
    assert estado_de(conexion, malo["id"])["estado"] == "validada"


# ---------------------------------------------------------------------------
# Archivados: no se procesan y sus cifras no cuentan.
# ---------------------------------------------------------------------------

def archivar_a_mano(conexion, carga_id):
    conexion.execute(
        text("UPDATE cruda.carga SET archivada_en = now() WHERE id = :id"), {"id": carga_id}
    )


def test_cada_medicion_dice_de_que_carga_salio(conexion, motor, libro_de_prueba):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")

    resultado = procesar_carga(motor, carga["id"], abrir)

    cargas = {
        conexion.execute(
            text("SELECT carga_id FROM indicadores.medicion WHERE id = :id"), {"id": m["medicion"]}
        ).scalar()
        for m in resultado.mediciones
    }
    assert cargas == {carga["id"]}


def test_las_cifras_de_un_libro_archivado_no_se_muestran(conexion, motor, libro_de_prueba):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    procesar_carga(motor, carga["id"], abrir)
    assert consultas.mediciones_vigentes(conexion, "IAAPS-3") != []

    archivar_a_mano(conexion, carga["id"])

    assert consultas.mediciones_vigentes(conexion, "IAAPS-3") == []
    [tres] = [f for f in catalogo_de_hoy(conexion) if f["codigo"] == "IAAPS-3"]
    assert tres["medicion"] is None


def test_un_libro_archivado_no_se_procesa_ni_se_reintenta(conexion, motor, libro_de_prueba):
    esperando = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    archivar_a_mano(conexion, esperando["id"])

    assert procesar_pendientes(motor, abrir) == 0
    assert estado_de(conexion, esperando["id"])["estado"] == "recibida"
    with pytest.raises(LibroRechazado, match="archivada"):
        procesar_carga(motor, esperando["id"], abrir)

    conexion.execute(text(
        "UPDATE cruda.carga SET estado = 'rechazada', motivo_rechazo = 'una prueba' WHERE id = :id"
    ), {"id": esperando["id"]})
    with pytest.raises(LibroRechazado, match="Solo se puede reintentar"):
        reintentar_carga(motor, esperando["id"], quien="prueba")


def test_un_libro_nuevo_del_mes_reemplaza_al_archivado_y_se_muestra(conexion, motor, libro_de_prueba):
    """El archivado sigue siendo el ultimo de la cadena: el nuevo lo reemplaza a el."""
    viejo = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    procesar_carga(motor, viejo["id"], abrir)
    archivar_a_mano(conexion, viejo["id"])
    nuevo = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO", variante="B")), "pytest")

    procesar_carga(motor, nuevo["id"], abrir)

    [vigente] = consultas.mediciones_vigentes(conexion, "IAAPS-3")
    assert conexion.execute(
        text("SELECT carga_id FROM indicadores.medicion WHERE id = :id"), {"id": vigente["id"]}
    ).scalar() == nuevo["id"]


# ---------------------------------------------------------------------------
# Archivar, sacar del archivo y eliminar, como lo hace la pantalla.
# ---------------------------------------------------------------------------

def test_archivar_y_sacar_del_archivo_no_pierde_nada(conexion, motor, libro_de_prueba):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    procesar_carga(motor, carga["id"], abrir)
    casillas = casillas_de(conexion, carga["id"])

    archivar_libro(motor, carga["id"], quien="prueba")
    assert consultas.mediciones_vigentes(conexion, "IAAPS-3") == []
    with pytest.raises(LibroRechazado, match="ya está archivado"):
        archivar_libro(motor, carga["id"], quien="prueba")

    sacar_libro_del_archivo(motor, carga["id"], quien="prueba")
    assert len(consultas.mediciones_vigentes(conexion, "IAAPS-3")) == 1
    assert casillas_de(conexion, carga["id"]) == casillas


def test_un_libro_que_se_esta_procesando_no_se_archiva(conexion, motor, libro_de_prueba):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    conexion.execute(
        text("UPDATE cruda.carga SET estado = 'procesando' WHERE id = :id"), {"id": carga["id"]}
    )

    with pytest.raises(LibroRechazado, match="se está procesando"):
        archivar_libro(motor, carga["id"], quien="prueba")
    assert archivar_todos(motor, quien="prueba") == 0


def test_solo_se_elimina_un_libro_archivado(conexion, motor, libro_de_prueba, tmp_path):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")

    with pytest.raises(LibroRechazado, match="Solo se puede eliminar un libro archivado"):
        eliminar_libro(motor, carga["id"], tmp_path, quien="prueba")
    assert estado_de(conexion, carga["id"])["estado"] == "recibida"


def test_eliminar_borra_todo_lo_del_libro_y_anota_que_se_borro(conexion, motor, libro_de_prueba, tmp_path):
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest", "marzo.xlsm")
    procesar_carga(motor, carga["id"], abrir)
    archivar_libro(motor, carga["id"], quien="prueba")

    eliminar_libro(motor, carga["id"], tmp_path, quien="prueba")

    queda = lambda tabla, columna="carga_id": conexion.execute(  # noqa: E731
        text(f"SELECT count(*) FROM {tabla} WHERE {columna} = :id"), {"id": carga["id"]}
    ).scalar()
    assert queda("cruda.carga", "id") == 0
    assert queda("curada.celda_origen") == 0
    assert queda("indicadores.medicion") == 0
    assert queda("cruda.observacion_validacion") == 0
    anotada = conexion.execute(text(
        "SELECT nombre_archivo, mes FROM cruda.carga_eliminada WHERE carga_id = :id"
    ), {"id": carga["id"]}).mappings().one()
    assert (anotada["nombre_archivo"], anotada["mes"]) == ("marzo.xlsm", 3)
    # Ya no esta repetido: el mismo archivo se puede volver a subir.
    guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")


def revisar_que_haya_una_vigente(conexion):
    """Pide a la base revisar ahora la restriccion que eliminar deja para el final."""
    conexion.execute(text("SET CONSTRAINTS indicadores.medicion_una_primera IMMEDIATE"))


def test_la_base_no_deja_dos_mediciones_vigentes_del_mismo_mes(conexion, motor, libro_de_prueba):
    """Si dos procesadores calcularan a la vez el mismo mes, el segundo choca."""
    carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    procesar_carga(motor, carga["id"], abrir)
    [vigente] = consultas.mediciones_vigentes(conexion, "IAAPS-3")
    otra = dict(conexion.execute(text(
        "SELECT definicion_id AS definicion, version_definicion AS version,"
        "       establecimiento_id AS establecimiento, periodo_id AS periodo, corte,"
        "       numerador, denominador, valor, no_calculable, causa_no_calculable AS causa"
        "  FROM indicadores.medicion WHERE id = :id"
    ), {"id": vigente["id"]}).mappings().one())

    with pytest.raises(IntegrityError, match="medicion_una_primera"):
        with conexion.begin_nested():
            repositorios.anotar_medicion(conexion, {**otra, "reemplaza_a": None, "motivo_reemplazo": None})


def test_al_eliminar_el_libro_viejo_el_nuevo_queda_reemplazando_a_nada(
    conexion, motor, libro_de_prueba, tmp_path
):
    """La medicion del libro nuevo apuntaba a la del viejo: no puede quedar colgando."""
    viejo = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    procesar_carga(motor, viejo["id"], abrir)
    nuevo = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO", variante="B")), "pytest")
    procesar_carga(motor, nuevo["id"], abrir)
    archivar_libro(motor, viejo["id"], quien="prueba")

    eliminar_libro(motor, viejo["id"], tmp_path, quien="prueba")
    # La prueba nunca confirma la transaccion, y la base revisa al confirmar que quede
    # una sola medicion vigente por mes: aqui se le pide que lo revise ya.
    revisar_que_haya_una_vigente(conexion)

    [vigente] = consultas.mediciones_vigentes(conexion, "IAAPS-3")
    fila = conexion.execute(text(
        "SELECT carga_id, reemplaza_a, motivo_reemplazo FROM indicadores.medicion WHERE id = :id"
    ), {"id": vigente["id"]}).mappings().one()
    assert fila["carga_id"] == nuevo["id"]
    assert fila["reemplaza_a"] is None and fila["motivo_reemplazo"] is None


def test_al_eliminar_el_del_medio_la_cadena_se_reengancha(conexion, motor, libro_de_prueba, tmp_path):
    """Tres libros del mismo mes: se elimina el segundo y el tercero pasa a reemplazar al primero."""
    cargas = []
    for variante in ("", "B", "C"):
        carga = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO", variante=variante)), "pytest")
        procesar_carga(motor, carga["id"], abrir)
        cargas.append(carga["id"])
    primero, segundo, tercero = cargas
    archivar_libro(motor, segundo, quien="prueba")

    eliminar_libro(motor, segundo, tmp_path, quien="prueba")
    revisar_que_haya_una_vigente(conexion)

    de = lambda carga_id: conexion.execute(text(  # noqa: E731
        "SELECT m.id, m.reemplaza_a FROM indicadores.medicion m"
        "  JOIN indicadores.definicion_indicador d ON d.id = m.definicion_id"
        " WHERE m.carga_id = :carga AND d.codigo = 'IAAPS-3'"
    ), {"carga": carga_id}).mappings().one()
    assert de(tercero)["reemplaza_a"] == de(primero)["id"]


def test_eliminar_borra_el_archivo_solo_si_esta_en_la_carpeta_de_libros(
    conexion, motor, libro_de_prueba, tmp_path
):
    """El libro de prueba vive fuera de la carpeta: es como uno cargado por terminal."""
    ruta = libro_de_prueba("MARZO")
    carga = guardar_libro(motor, LibroREM(ruta), "pytest")
    archivar_libro(motor, carga["id"], quien="prueba")

    eliminar_libro(motor, carga["id"], tmp_path / "libros", quien="prueba")

    assert ruta.exists()


def test_eliminar_los_archivados_deja_los_demas(conexion, motor, libro_de_prueba, tmp_path):
    uno = guardar_libro(motor, LibroREM(libro_de_prueba("MARZO")), "pytest")
    otro = guardar_libro(motor, LibroREM(libro_de_prueba("ABRIL")), "pytest")
    archivar_libro(motor, uno["id"], quien="prueba")

    assert eliminar_archivados(motor, tmp_path, quien="prueba") == 1

    assert estado_de(conexion, otro["id"])["estado"] == "recibida"
