# Los roles, sus permisos y las reglas de la contraseña, sin base de datos.

from datetime import datetime, timedelta

import pytest

from krishna.dominio.acceso import (
    ADMINISTRADOR,
    ANOTAR_COMPROMISOS,
    ANOTAR_PLANTILLAS,
    CERRAR_CORTES,
    DIRECCION,
    GESTION_ESTRATEGICA,
    INFORMACION_PARA_LA_GESTION,
    MANEJAR_LIBROS,
    PERMISOS_DEL_ROL,
    PONER_METAS,
    PONER_POBLACION,
    REFERENTE,
    ROLES,
    VER_INDICADORES,
    VER_AUDITORIA,
    VER_COMPROMISOS,
    VER_INDICE,
    VER_SINTESIS,
    Intentos,
    correo_escrito,
    donde_entra,
    problemas_de_la_clave,
    problemas_del_correo,
    problemas_del_usuario,
    puede,
    usuario_escrito,
)

AHORA = datetime(2026, 10, 19, 9, 0)

# La tabla del plan, escrita aparte de la regla: si alguien cambia un permiso sin querer,
# esta prueba lo nota.
QUIEN_PUEDE = {
    VER_INDICADORES: ROLES,
    VER_INDICE: {DIRECCION, GESTION_ESTRATEGICA, ADMINISTRADOR},
    VER_SINTESIS: {DIRECCION, GESTION_ESTRATEGICA, ADMINISTRADOR},
    VER_AUDITORIA: {ADMINISTRADOR},
    MANEJAR_LIBROS: {INFORMACION_PARA_LA_GESTION, ADMINISTRADOR},
    PONER_METAS: {GESTION_ESTRATEGICA, ADMINISTRADOR},
    # Cada cosa que se registra, un solo responsable, ademas del administrador.
    PONER_POBLACION: {INFORMACION_PARA_LA_GESTION, ADMINISTRADOR},
    ANOTAR_PLANTILLAS: {GESTION_ESTRATEGICA, ADMINISTRADOR},
    CERRAR_CORTES: {GESTION_ESTRATEGICA, ADMINISTRADOR},
    # La unidad del indicador y Dirección; la U. de Información para la Gestión, no.
    VER_COMPROMISOS: {DIRECCION, REFERENTE, GESTION_ESTRATEGICA, ADMINISTRADOR},
    # El referente los ve, pero no los anota.
    ANOTAR_COMPROMISOS: {GESTION_ESTRATEGICA, ADMINISTRADOR},
}


@pytest.mark.parametrize("permiso", QUIEN_PUEDE)
def test_cada_permiso_lo_tienen_solo_sus_roles(permiso):
    assert {rol for rol in ROLES if puede(rol, permiso)} == QUIEN_PUEDE[permiso]


def test_no_hay_permisos_fuera_de_la_tabla():
    assert set().union(*PERMISOS_DEL_ROL.values()) == set(QUIEN_PUEDE)


def test_un_rol_que_no_existe_no_puede_nada():
    assert not puede("superusuario", VER_INDICADORES)


def test_cada_uno_entra_donde_trabaja():
    assert donde_entra(DIRECCION) == "sintesis"
    assert donde_entra(INFORMACION_PARA_LA_GESTION) == "libros"
    assert donde_entra(REFERENTE) == "indicadores"


def test_el_usuario_no_distingue_mayusculas():
    assert usuario_escrito("  AOrtiz ") == "aortiz"


def test_el_usuario_tiene_largo_y_caracteres_simples():
    assert problemas_del_usuario("aortiz") == []
    assert problemas_del_usuario("ao")
    assert problemas_del_usuario("alejandro ortiz")
    assert problemas_del_usuario("muñoz")


def test_el_correo_no_distingue_mayusculas():
    assert correo_escrito(" MPerez@CESFAM.cl ") == "mperez@cesfam.cl"


@pytest.mark.parametrize("correo", ["mperez@cesfam.cl", "m.perez+krishna@salud.gob.cl", "a@b.co"])
def test_un_correo_con_forma_de_correo_sirve(correo):
    assert problemas_del_correo(correo) == []


@pytest.mark.parametrize("correo", ["mperez", "mperez@", "@cesfam.cl", "mperez@cesfam", "m perez@cesfam.cl",
                                    "m@p@cesfam.cl", "a@" + "b" * 250 + ".cl"])
def test_un_correo_sin_forma_de_correo_no_sirve(correo):
    assert problemas_del_correo(correo)


def test_la_clave_corta_o_con_el_usuario_no_sirve():
    assert problemas_de_la_clave("una clave larga", "aortiz") == []
    assert problemas_de_la_clave("corta", "aortiz")
    assert problemas_de_la_clave("AOrtiz-2026!", "aortiz")


def test_el_quinto_fallo_seguido_bloquea_quince_minutos():
    intentos = Intentos(0, None)
    for _ in range(4):
        intentos = intentos.tras_un_fallo(AHORA)
        assert not intentos.bloqueado(AHORA)

    intentos = intentos.tras_un_fallo(AHORA)

    assert intentos.bloqueado(AHORA + timedelta(minutes=14))
    assert not intentos.bloqueado(AHORA + timedelta(minutes=15))
    assert intentos.fallidos == 0
