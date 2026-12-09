# Subir un libro por la pantalla. Lo que pesa mas que el tope se rechaza con 413 y no deja
# nada; lo que cabe se guarda tal cual. Y como abrir un libro tarda, mientras se abre uno el
# servicio sigue atendiendo a las demas pantallas, y las subidas que llegan juntas abren sus
# libros de a una.

import gc
import threading
import weakref
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import openpyxl
import pytest
from sqlalchemy import text

from krishna.comun.errores import FuenteNoDisponible
from krishna.dominio.acceso import INFORMACION_PARA_LA_GESTION
from krishna.ingesta.fuente_excel import LibroREM
# tests/ no es un paquete: pytest pone esa carpeta en el camino.
from test_rutas_protegidas import con_sesion, principal, usuarios  # noqa: F401

MB = 1024 * 1024

# Lo que espera cada lado antes de darse por vencido. Si el servicio atiende en paralelo, la
# otra pantalla responde enseguida; si la subida lo frenara, esperaria esto entero.
ESPERA = 10


@pytest.fixture
def cliente(
    principal, usuarios, monkeypatch, tmp_path  # noqa: F811
):
    """La sesion de Información para la Gestión, con los libros en la carpeta de la prueba."""
    monkeypatch.setattr(principal, "CARPETA_DE_LIBROS", tmp_path)
    # Procesarlo no es lo que se prueba aqui, y tardaria.
    monkeypatch.setattr(principal, "procesar_lo_pendiente", lambda: None)
    return con_sesion(principal, INFORMACION_PARA_LA_GESTION)


def subir(cliente, nombre, contenido):
    """Sube un archivo como lo hace la pantalla."""
    return cliente.post("/libros", files={"archivo": (nombre, contenido)})


def cargas_en_la_base(conexion):
    return conexion.execute(text("SELECT count(*) FROM cruda.carga")).scalar()


def test_un_archivo_de_mas_de_25_mb_responde_413_y_no_deja_nada(
    principal, cliente, conexion, tmp_path  # noqa: F811
):
    respuesta = subir(cliente, "pesado.xlsx", bytes(principal.TAMANO_MAXIMO + 1))

    assert respuesta.status_code == 413
    assert respuesta.json()["detail"] == "El archivo pesa más de 25 MB"
    assert list(tmp_path.iterdir()) == []
    assert cargas_en_la_base(conexion) == 0


def test_el_tope_se_cuenta_al_byte_y_el_aviso_dice_cual_es(
    principal, cliente, monkeypatch  # noqa: F811
):
    """Si cambia el tope, el aviso cambia con el: no repite un numero escrito aparte."""
    monkeypatch.setattr(principal, "TAMANO_MAXIMO", 2 * MB)

    justo = subir(cliente, "justo.xlsx", bytes(2 * MB))
    de_mas = subir(cliente, "de-mas.xlsx", bytes(2 * MB + 1))

    # El que pesa justo el tope pasa, y se rechaza por lo que es: unos ceros no son un libro.
    assert justo.status_code == 409
    assert de_mas.status_code == 413
    assert de_mas.json()["detail"] == "El archivo pesa más de 2 MB"


def test_un_libro_se_guarda_tal_cual(cliente, catalogo, libro_de_prueba, tmp_path):
    original = Path(libro_de_prueba("MARZO")).read_bytes()

    respuesta = subir(cliente, "marzo.xlsm", original)

    assert respuesta.status_code == 201, respuesta.text
    [guardado] = tmp_path.iterdir()
    assert guardado.read_bytes() == original


def test_mientras_se_abre_un_libro_el_servicio_sigue_atendiendo(
    principal, cliente, catalogo, libro_de_prueba, monkeypatch  # noqa: F811
):
    """Abrir un libro tarda: medio segundo uno real, y mucho mas uno armado para eso. Aqui
    se queda abierto hasta que otra pantalla recibe su respuesta."""
    abriendo, soltar, sin_soltar = threading.Event(), threading.Event(), threading.Event()

    def libro_que_tarda(ruta):
        abriendo.set()
        if not soltar.wait(ESPERA):
            # Nadie lo solto a tiempo: la otra pantalla espero a que este terminara.
            sin_soltar.set()
        return LibroREM(ruta)

    monkeypatch.setattr(principal, "LibroREM", libro_que_tarda)
    libro = Path(libro_de_prueba("MARZO")).read_bytes()

    # Con el with, todos los pedidos pasan por un solo bucle de eventos, como en uvicorn.
    with cliente, ThreadPoolExecutor(max_workers=1) as aparte:
        subida = aparte.submit(subir, cliente, "marzo.xlsm", libro)
        assert abriendo.wait(ESPERA), "La subida no llego a abrir el libro"
        otra_pantalla = cliente.get("/sesion")
        soltar.set()
        subida = subida.result(ESPERA)

    assert otra_pantalla.status_code == 200
    assert not sin_soltar.is_set(), "La otra pantalla tuvo que esperar a que se abriera el libro"
    assert subida.status_code == 201, subida.text


class CandadoQueAvisa:
    """El candado de las subidas, que avisa cada vez que una llega a pedirlo."""

    def __init__(self, candado):
        self.candado = candado
        self.llegadas = threading.Semaphore(0)

    def __enter__(self):
        self.llegadas.release()
        return self.candado.__enter__()

    def __exit__(self, *falla):
        return self.candado.__exit__(*falla)

    def llegaron(self, cuantas):
        """Si llegaron cuantas subidas, esperandolas hasta ESPERA a cada una."""
        return all(self.llegadas.acquire(timeout=ESPERA) for _ in range(cuantas))


def test_dos_subidas_a_la_vez_abren_sus_libros_de_a_una(
    principal, cliente, monkeypatch, tmp_path  # noqa: F811
):
    """La primera se queda leyendo la hoja NOMBRE de su libro, y la segunda llega al candado
    mientras tanto: no abre el suyo hasta que la primera termina. Entretanto otra pantalla
    recibe su respuesta. Los dos resultan no ser un REM, asi que no anotan ninguna carga."""
    candado = CandadoQueAvisa(principal._UN_LIBRO_A_LA_VEZ)
    monkeypatch.setattr(principal, "_UN_LIBRO_A_LA_VEZ", candado)
    abiertos, a_la_vez, contar = [], [], threading.Lock()
    leyendo, soltar, sin_soltar = threading.Event(), threading.Event(), threading.Event()

    class LibroQueTarda:
        """Un libro que lee su hoja NOMBRE hasta que la prueba lo suelta, y no la tiene."""

        def __init__(self, _ruta):
            with contar:
                abiertos.append(self)
                a_la_vez.append(len(abiertos))

        def identidad(self):
            leyendo.set()
            if not soltar.wait(ESPERA):
                sin_soltar.set()
            with contar:
                abiertos.remove(self)
            raise FuenteNoDisponible("El libro no tiene la hoja NOMBRE: no parece un libro REM.")

    monkeypatch.setattr(principal, "LibroREM", LibroQueTarda)

    # La segunda sale recien cuando la primera esta leyendo, y la otra pantalla pide recien
    # cuando la segunda llego al candado: asi el orden es siempre el mismo.
    with cliente, ThreadPoolExecutor(max_workers=2) as aparte:
        primera = aparte.submit(subir, cliente, "enero.xlsm", b"primera")
        assert leyendo.wait(ESPERA), "La primera subida no llego a leer su libro"
        segunda = aparte.submit(subir, cliente, "febrero.xlsm", b"segunda")
        assert candado.llegaron(2), "La segunda subida no llego al candado"
        otra_pantalla = cliente.get("/sesion")
        soltar.set()

    # Al salir del with las dos subidas ya terminaron.
    assert a_la_vez == [1, 1], "Las dos subidas tuvieron su libro abierto a la vez"
    assert otra_pantalla.status_code == 200
    assert not sin_soltar.is_set(), "La otra pantalla tuvo que esperar a que se leyera el libro"
    assert [primera.result().status_code, segunda.result().status_code] == [409, 409]
    assert list(tmp_path.iterdir()) == []


def test_el_libro_de_openpyxl_se_suelta_antes_de_que_abra_el_siguiente(
    cliente, catalogo, libro_de_prueba, monkeypatch
):
    """Con openpyxl de verdad, que deja ciclos entre el libro y sus hojas: sin el recolector,
    que aqui se apaga, solo los suelta el gc.collect() de la subida. Se sube un REM que se
    acepta, y despues el mismo dos veces, que se rechaza por repetido. Cada subida abre su
    libro cuando el de la anterior ya no esta en memoria."""
    marzo = Path(libro_de_prueba("MARZO")).read_bytes()
    abrir = openpyxl.load_workbook
    abiertos, vivos_al_abrir = [], []

    def abrir_y_anotar(*args, **kwargs):
        vivos_al_abrir.append(sum(1 for libro in abiertos if libro() is not None))
        libro = abrir(*args, **kwargs)
        abiertos.append(weakref.ref(libro))
        return libro

    monkeypatch.setattr(openpyxl, "load_workbook", abrir_y_anotar)
    gc.disable()
    try:
        respuestas = [
            subir(cliente, nombre, marzo).status_code for nombre in ("marzo.xlsm", "otra.xlsm", "y-otra.xlsm")
        ]
    finally:
        gc.enable()

    assert respuestas == [201, 409, 409]
    assert vivos_al_abrir == [0, 0, 0]


def test_del_rechazo_queda_solo_el_texto(
    principal, cliente, monkeypatch  # noqa: F811
):
    """La ruta guarda solo el texto del rechazo. Si guardara la excepcion, su traceback
    retendria el libro despues de responder, y la subida siguiente lo encontraria vivo al
    abrir el suyo: el gc.collect() de cada subida corre despues de abrir. El libro de esta
    prueba no tiene ciclos, asi que sin el recolector, que aqui se apaga, se suelta apenas
    nadie lo tiene."""
    abiertos, vivos_al_abrir = [], []

    class LibroQueNoEsREM:
        def __init__(self, _ruta):
            vivos_al_abrir.append(sum(1 for libro in abiertos if libro() is not None))
            abiertos.append(weakref.ref(self))

        def identidad(self):
            raise FuenteNoDisponible("El libro no tiene la hoja NOMBRE: no parece un libro REM.")

    monkeypatch.setattr(principal, "LibroREM", LibroQueNoEsREM)
    gc.disable()
    try:
        respuestas = [subir(cliente, nombre, b"no es un libro").status_code for nombre in ("uno.xlsx", "dos.xlsx")]
    finally:
        gc.enable()

    assert respuestas == [409, 409]
    assert vivos_al_abrir == [0, 0]
