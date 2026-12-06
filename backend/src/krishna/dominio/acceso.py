# Quien puede hacer que: los roles, sus permisos y las reglas de la contraseña.
#
# Los roles son los usuarios del sistema que describe el diseño de la interfaz:
# Dirección y su comité, los referentes de programa, la Unidad de Información para la
# Gestión que tabula los REM y registra la poblacion, la Unidad de Gestión Estratégica que
# administra el catálogo y las metas y anota las plantillas y los compromisos, y el
# administrador. Cada usuario tiene uno.
#
# Un permiso nombra algo que se hace en el sistema, no una pantalla: la pantalla puede
# cambiar de nombre y la regla sigue siendo la misma. El servicio revisa el permiso en
# cada ruta; la pantalla solo lo usa para no ofrecer lo que despues se va a rechazar.
#
# El indice IAAPS y el cuadro sintesis miran al establecimiento entero, y el informe
# los reserva a Dirección, al Comité Directivo y a la Unidad de Gestión Estratégica (RN7).
# Son dos permisos aunque hoy los tengan los mismos roles: el cuadro sintesis no da una
# nota, y alguien podria necesitar uno sin el otro.
#
# Ademas del rol esta el alcance por unidad (RN7): un referente de programa ve los
# indicadores de su unidad y no los de otras. El catalogo dice de que unidad es cada
# indicador, y el usuario, de cual es la persona. Los demas roles miran al establecimiento
# entero.

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

DIRECCION = "direccion"
REFERENTE = "referente"
INFORMACION_PARA_LA_GESTION = "informacion_para_la_gestion"
GESTION_ESTRATEGICA = "gestion_estrategica"
ADMINISTRADOR = "administrador"

NOMBRE_DEL_ROL = {
    DIRECCION: "Dirección",
    REFERENTE: "Referente de programa",
    INFORMACION_PARA_LA_GESTION: "U. Información para la Gestión",
    GESTION_ESTRATEGICA: "U. Gestión Estratégica",
    ADMINISTRADOR: "Administrador",
}
ROLES = frozenset(NOMBRE_DEL_ROL)

# Ver indicadores incluye todo lo que los explica: la ficha, las casillas de origen, el
# historial, el libro del que salio una cifra, las metas, la poblacion y las plantillas.
VER_INDICADORES = "ver_indicadores"
VER_INDICE = "ver_indice"
VER_SINTESIS = "ver_sintesis"
# La bitacora de auditoria la consulta quien administra el sistema (RF15).
VER_AUDITORIA = "ver_auditoria"
# Cada cosa que se registra tiene un solo responsable: los libros y la poblacion, la U. de
# Información para la Gestión; las metas, las plantillas y los compromisos, Gestión
# Estratégica. El referente consulta lo de su unidad y no registra nada. El administrador
# puede todo.
MANEJAR_LIBROS = "manejar_libros"
PONER_METAS = "poner_metas"
PONER_POBLACION = "poner_poblacion"
ANOTAR_PLANTILLAS = "anotar_plantillas"
# Cerrar un corte deja fijo lo que se informa de el: la cifra, la meta y la poblacion con
# que se juzgo cada indicador. Lo hace quien lleva las metas y le informa a Dirección.
CERRAR_CORTES = "cerrar_cortes"
# Los compromisos de gestion los ve la unidad del indicador y Dirección, no todo el que ve
# indicadores: la U. de Información para la Gestión tabula los libros, pero lo que una
# unidad se comprometio a hacer no es asunto suyo. Los anota Gestión Estratégica, que les
# hace seguimiento con el comite; el referente de la unidad los ve.
VER_COMPROMISOS = "ver_compromisos"
ANOTAR_COMPROMISOS = "anotar_compromisos"

PERMISOS_DEL_ROL = {
    DIRECCION: frozenset({VER_INDICADORES, VER_INDICE, VER_SINTESIS, VER_COMPROMISOS}),
    REFERENTE: frozenset({VER_INDICADORES, VER_COMPROMISOS}),
    INFORMACION_PARA_LA_GESTION: frozenset({VER_INDICADORES, MANEJAR_LIBROS, PONER_POBLACION}),
    GESTION_ESTRATEGICA: frozenset({
        VER_INDICADORES, VER_INDICE, VER_SINTESIS, PONER_METAS, ANOTAR_PLANTILLAS, CERRAR_CORTES,
        VER_COMPROMISOS, ANOTAR_COMPROMISOS,
    }),
    ADMINISTRADOR: frozenset({
        VER_INDICADORES, VER_INDICE, VER_SINTESIS, MANEJAR_LIBROS, PONER_METAS, PONER_POBLACION,
        ANOTAR_PLANTILLAS, VER_AUDITORIA, CERRAR_CORTES, VER_COMPROMISOS, ANOTAR_COMPROMISOS,
    }),
}

# Donde trabaja cada uno: Dirección, en la sintesis; la unidad que tabula, en los libros por
# procesar; el resto, en sus indicadores. El servicio lo manda con la sesion, y la pantalla
# decide que abre (App.tsx, VISTA_DE_ENTRADA): el Inicio para todos, salvo para la U. de
# Información para la Gestión, que entra a Libros REM.
SINTESIS = "sintesis"
LIBROS = "libros"
INDICADORES = "indicadores"
ENTRADA_DEL_ROL = {DIRECCION: SINTESIS, INFORMACION_PARA_LA_GESTION: LIBROS}

LARGO_MINIMO_DE_CLAVE = 10
INTENTOS_ANTES_DE_BLOQUEAR = 5
BLOQUEO = timedelta(minutes=15)
# Una jornada: quien entra en la mañana no tiene que volver a entrar en la tarde, y una
# sesion olvidada abierta no sirve al dia siguiente.
DURACION_DE_LA_SESION = timedelta(hours=10)
# Cuanto se guarda una sesion que ya termino. Quien entro y cuando queda para siempre en
# la bitacora de auditoria; la sesion solo sirve mientras esta abierta, y despues de tres
# meses solo ocupa lugar.
RETENCION_DE_SESIONES = timedelta(days=90)

# Los enlaces para poner la contraseña. El de activacion es para quien todavia no tiene
# una; el de recuperacion, para quien la olvido o la quiere cambiar.
#
# El que manda el administrador dura tres dias: la persona puede no mirar el correo el
# mismo dia. El que alguien pide para si mismo dura una hora, porque lo esta esperando.
#
# Cualquiera que sepa un usuario puede pedir enlaces a su nombre, sin entrar. Cada pedido
# es un correo que sale por la cuenta que los manda, y un enlace mas donde probar codigos.
# Por eso entre un pedido y el siguiente hay que esperar dos minutos, y en 24 horas se
# piden a lo mas cinco: con la espera sola serian hasta 720 al dia por usuario. El tope
# tiene un costo: quien pida esos cinco deja a la persona sin enlaces propios por 24 horas.
# Los que manda el administrador no cuentan para el tope, y son la salida.
#
# La espera y el tope cuentan los pedidos ya guardados. Los que llegan en el mismo instante
# no se ven entre si y pasan todos; desde ahi el tope ya los cuenta.
ACTIVACION = "activacion"
RECUPERACION = "recuperacion"
VIGENCIA_DEL_ENLACE_DEL_ADMINISTRADOR = timedelta(days=3)
VIGENCIA_DEL_ENLACE_PEDIDO = timedelta(hours=1)
ESPERA_ENTRE_ENLACES = timedelta(minutes=2)
ENLACES_PEDIDOS_POR_DIA = 5
PLAZO_DEL_TOPE_DE_ENLACES = timedelta(hours=24)
# Un enlace pide el codigo de la app. Quien lo tiene sin tener el telefono podria probar
# codigos hasta acertar; al quinto equivocado el enlace deja de servir.
CODIGOS_FALLIDOS_POR_ENLACE = 5
# El codigo se escribe en una pantalla y la contraseña en la siguiente. Confirmado el
# codigo, hay diez minutos para poner la contraseña; despues hay que escribir otro.
VIGENCIA_DEL_CODIGO_CONFIRMADO = timedelta(minutes=10)

CARACTERES_DEL_USUARIO = frozenset("abcdefghijklmnopqrstuvwxyz0123456789._-")
# Algo antes de la arroba, y despues un dominio con punto. Si el correo existe no lo dice
# su forma: lo dice el enlace, que llega o no llega.
FORMA_DEL_CORREO = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s.]+")
LARGO_MAXIMO_DEL_CORREO = 254


def puede(rol: str, permiso: str) -> bool:
    return permiso in PERMISOS_DEL_ROL.get(rol, frozenset())


# Los roles que ven solo lo de su unidad. Un referente sin unidad asignada no ve ningun
# indicador: es mas seguro que mostrarle todos mientras alguien se la asigna.
ROLES_POR_UNIDAD = frozenset({REFERENTE})


def ve_solo_su_unidad(rol: str) -> bool:
    return rol in ROLES_POR_UNIDAD


def ve_el_indicador(rol: str, su_unidad: str | None, unidad_del_indicador: str | None) -> bool:
    """Si alguien de ese rol y esa unidad puede ver un indicador de esa unidad.

    Un indicador que no dice de que unidad es no lo ve ningun referente: no se le puede
    atribuir a nadie.
    """
    if not ve_solo_su_unidad(rol):
        return True
    return su_unidad is not None and unidad_del_indicador is not None and su_unidad == unidad_del_indicador


def donde_entra(rol: str) -> str:
    return ENTRADA_DEL_ROL.get(rol, INDICADORES)


def usuario_escrito(texto: str) -> str:
    """El nombre de usuario como se guarda: sin espacios alrededor y en minusculas.

    Asi «AOrtiz» y «aortiz» son el mismo usuario, y nadie queda fuera por la mayuscula.
    """
    return texto.strip().lower()


def problemas_del_usuario(usuario: str) -> list[str]:
    problemas = []
    if not 3 <= len(usuario) <= 40:
        problemas.append("El usuario tiene que tener entre 3 y 40 caracteres.")
    if set(usuario) - CARACTERES_DEL_USUARIO:
        problemas.append("El usuario solo puede tener letras sin tilde, números, punto, guion y guion bajo.")
    return problemas


def correo_escrito(texto: str) -> str:
    """El correo como se guarda: sin espacios alrededor y en minusculas.

    En la practica las mayusculas no cambian a quien le llega, y asi nadie queda con dos
    cuentas por escribirlo distinto.
    """
    return texto.strip().lower()


def problemas_del_correo(correo: str) -> list[str]:
    if len(correo) > LARGO_MAXIMO_DEL_CORREO or not FORMA_DEL_CORREO.fullmatch(correo):
        return [f"«{correo}» no es un correo: tiene que ser como nombre@dominio.cl."]
    return []


def problemas_de_la_clave(clave: str, usuario: str) -> list[str]:
    problemas = []
    if len(clave) < LARGO_MINIMO_DE_CLAVE:
        problemas.append(f"La contraseña tiene que tener al menos {LARGO_MINIMO_DE_CLAVE} caracteres.")
    if usuario and usuario in clave.lower():
        problemas.append("La contraseña no puede contener el nombre de usuario.")
    return problemas


@dataclass(frozen=True)
class Intentos:
    """Los intentos fallidos seguidos de un usuario, y hasta cuando esta bloqueado."""

    fallidos: int
    bloqueado_hasta: datetime | None

    def bloqueado(self, ahora: datetime) -> bool:
        return self.bloqueado_hasta is not None and ahora < self.bloqueado_hasta

    def tras_un_fallo(self, ahora: datetime) -> "Intentos":
        """El quinto fallo seguido bloquea, y la cuenta vuelve a cero para despues."""
        fallidos = self.fallidos + 1
        if fallidos >= INTENTOS_ANTES_DE_BLOQUEAR:
            return Intentos(0, ahora + BLOQUEO)
        return Intentos(fallidos, None)
