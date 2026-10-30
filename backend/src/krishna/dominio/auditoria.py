# La bitacora de auditoria: que se anota y como se cuenta cada cosa (RF15, RN9).
#
# Cada registro dice quien, que accion, sobre que objeto y con que detalle. Quien es el
# usuario que estaba adentro; lo que KRISHNA hace solo —procesar un libro de la cola,
# rechazarlo— lo hace «sistema»; lo que se corre en la terminal lo firma quien lo corrio,
# y lo que corre el despliegue, «despliegue».
#
# Aqui solo esta lo que no depende de la base: los nombres de las acciones y la frase con
# que se muestra un registro. Que la bitacora no se pueda alterar lo resguarda la base.

from krishna.comun.tiempo import MESES

SISTEMA = "sistema"
# Quien no se pudo identificar: un intento de entrada con un usuario que no existe. No se
# guarda lo que se escribio, porque a veces lo que se escribe en «usuario» es la clave.
DESCONOCIDO = "(desconocido)"

LIBRO_SUBIDO = "libro_subido"
LIBRO_PROCESADO = "libro_procesado"
LIBRO_RECHAZADO = "libro_rechazado"
LIBRO_REINTENTADO = "libro_reintentado"
LIBRO_ARCHIVADO = "libro_archivado"
LIBROS_ARCHIVADOS = "libros_archivados"
LIBRO_DEVUELTO = "libro_devuelto"
LIBRO_ELIMINADO = "libro_eliminado"
MEDICIONES_RECALCULADAS = "mediciones_recalculadas"
CATALOGO_CAMBIADO = "catalogo_cambiado"
META_PUESTA = "meta_puesta"
POBLACION_PUESTA = "poblacion_puesta"
POBLACION_TOTAL_PUESTA = "poblacion_total_puesta"
PLANTILLA_ANOTADA = "plantilla_anotada"
SESION_INICIADA = "sesion_iniciada"
SESION_RECHAZADA = "sesion_rechazada"
SESION_CERRADA = "sesion_cerrada"
USUARIO_CREADO = "usuario_creado"
CLAVE_CAMBIADA = "clave_cambiada"
USUARIO_DESACTIVADO = "usuario_desactivado"
UNIDAD_ASIGNADA = "unidad_asignada"
CORREO_PUESTO = "correo_puesto"
ENLACE_DE_CLAVE = "enlace_de_clave"
CLAVE_PUESTA_CON_ENLACE = "clave_puesta_con_enlace"
USUARIO_ELIMINADO = "usuario_eliminado"
ROL_CAMBIADO = "rol_cambiado"
USUARIO_RENOMBRADO = "usuario_renombrado"
NOMBRE_CAMBIADO = "nombre_cambiado"
EXPORTACION = "exportacion"
CORTE_CERRADO = "corte_cerrado"
COMPROMISO_ANOTADO = "compromiso_anotado"
COMPROMISO_SEGUIDO = "compromiso_seguido"

# Lo que alguien hace solo con su cuenta: entrar, salir y poner su contraseña. Quien no hizo
# nada mas se puede eliminar. Quien registro algo —un libro, una meta, una exportacion— no:
# su nombre esta en lo que hizo y tiene que seguir diciendo quien fue.
ACCIONES_DE_LA_CUENTA = frozenset({
    SESION_INICIADA, SESION_RECHAZADA, SESION_CERRADA, ENLACE_DE_CLAVE, CLAVE_PUESTA_CON_ENLACE,
})

# Como se nombra cada accion en la pantalla.
NOMBRE_DE_LA_ACCION = {
    LIBRO_SUBIDO: "Subió un libro REM",
    LIBRO_PROCESADO: "Publicó las cifras de un libro",
    LIBRO_RECHAZADO: "Rechazó un libro",
    LIBRO_REINTENTADO: "Volvió a poner un libro en la cola",
    LIBRO_ARCHIVADO: "Archivó un libro",
    LIBROS_ARCHIVADOS: "Archivó todos los libros",
    LIBRO_DEVUELTO: "Devolvió un libro del archivo",
    LIBRO_ELIMINADO: "Eliminó un libro",
    MEDICIONES_RECALCULADAS: "Recalculó las cifras de un libro",
    CATALOGO_CAMBIADO: "Cambió el catálogo de definiciones",
    META_PUESTA: "Puso una meta",
    POBLACION_PUESTA: "Puso la población por sexo y edad",
    POBLACION_TOTAL_PUESTA: "Puso la población total",
    PLANTILLA_ANOTADA: "Anotó una plantilla",
    SESION_INICIADA: "Entró al sistema",
    SESION_RECHAZADA: "Intento de entrada rechazado",
    SESION_CERRADA: "Salió del sistema",
    USUARIO_CREADO: "Creó un usuario",
    CLAVE_CAMBIADA: "Cambió una contraseña",
    USUARIO_DESACTIVADO: "Desactivó un usuario",
    UNIDAD_ASIGNADA: "Asignó una unidad",
    CORREO_PUESTO: "Puso el correo de un usuario",
    ENLACE_DE_CLAVE: "Pidió un enlace para poner la contraseña",
    CLAVE_PUESTA_CON_ENLACE: "Puso su contraseña con un enlace",
    USUARIO_ELIMINADO: "Eliminó un usuario",
    ROL_CAMBIADO: "Cambió el rol de un usuario",
    USUARIO_RENOMBRADO: "Cambió un nombre de usuario",
    NOMBRE_CAMBIADO: "Cambió el nombre de una persona",
    EXPORTACION: "Exportó",
    CORTE_CERRADO: "Cerró un corte",
    COMPROMISO_ANOTADO: "Anotó un compromiso o una observación",
    COMPROMISO_SEGUIDO: "Anotó el seguimiento de un compromiso",
}



def _mes(detalle):
    """«junio 2026», y la serie si no es la A: el libro P de junio es otro que el A."""
    if detalle.get("mes") and detalle.get("anio"):
        serie = detalle.get("serie")
        return f"{MESES[int(detalle['mes']) - 1]} {detalle['anio']}" + (
            f", serie {serie}" if serie and serie != "A" else ""
        )
    return ""


def _cuantos(n, uno, varios):
    return f"1 {uno}" if n == 1 else f"{n} {varios}"


def resumir(accion, objeto, detalle):
    """La frase que dice que paso, con lo que importa del detalle."""
    detalle = detalle or {}
    mes = _mes(detalle)
    if accion == LIBRO_SUBIDO:
        return f"Libro de {mes}" + (f" ({detalle['archivo']})" if detalle.get("archivo") else "")
    if accion == LIBRO_PROCESADO:
        publicadas = detalle.get("publicadas", [])
        return f"Libro de {mes}: {_cuantos(len(publicadas), 'cifra publicada', 'cifras publicadas')}"
    if accion == LIBRO_RECHAZADO:
        return f"Libro de {mes}: {detalle.get('motivo', '')}"
    if accion in (LIBRO_REINTENTADO, LIBRO_ARCHIVADO, LIBRO_DEVUELTO, LIBRO_ELIMINADO):
        return f"Libro de {mes}" if mes else str(objeto or "")
    if accion == LIBROS_ARCHIVADOS:
        return _cuantos(detalle.get("cuantos", 0), "libro", "libros")
    if accion == MEDICIONES_RECALCULADAS:
        return f"Libro de {mes}: {detalle.get('motivo', '')}"
    if accion == CATALOGO_CAMBIADO:
        return _cuantos(len(detalle.get("cambios", [])), "cambio", "cambios")
    if accion == META_PUESTA:
        valor = detalle.get("valor")
        cifra = valor if valor is not None else detalle.get("clase", "")
        return f"{detalle.get('codigo')} {detalle.get('anio_normativo')}: {cifra} ({detalle.get('fuente', '')})"
    if accion == POBLACION_PUESTA:
        return f"Población {detalle.get('anio')}: {detalle.get('total')} personas ({detalle.get('fuente', '')})"
    if accion == POBLACION_TOTAL_PUESTA:
        return (
            f"Población total {detalle.get('anio')}: {detalle.get('cantidad')} personas"
            f" ({detalle.get('fuente', '')})"
        )
    if accion == PLANTILLA_ANOTADA:
        return (
            f"{detalle.get('codigo')}, corte {detalle.get('corte')} de {detalle.get('anio')}"
            f" ({detalle.get('fuente', '')})"
        )
    if accion == SESION_RECHAZADA:
        return detalle.get("motivo", "")
    if accion in (USUARIO_CREADO, CLAVE_CAMBIADA, USUARIO_DESACTIVADO):
        return str(objeto or "").removeprefix("usuario:")
    if accion == USUARIO_ELIMINADO:
        return f"{str(objeto or '').removeprefix('usuario:')} ({detalle.get('nombre', '')})"
    if accion == ROL_CAMBIADO:
        return f"{str(objeto or '').removeprefix('usuario:')}: de {detalle.get('antes')} a {detalle.get('rol')}"
    if accion == USUARIO_RENOMBRADO:
        return f"{detalle.get('antes')} pasa a llamarse {str(objeto or '').removeprefix('usuario:')}"
    if accion == NOMBRE_CAMBIADO:
        return f"{str(objeto or '').removeprefix('usuario:')}: {detalle.get('nombre', '')}"
    if accion == UNIDAD_ASIGNADA:
        usuario = str(objeto or "").removeprefix("usuario:")
        unidad = detalle.get("unidad")
        return f"{usuario}: {unidad}" if unidad else f"{usuario}: sin unidad"
    if accion == CORREO_PUESTO:
        return f"{str(objeto or '').removeprefix('usuario:')}: {detalle.get('correo', '')}"
    if accion in (ENLACE_DE_CLAVE, CLAVE_PUESTA_CON_ENLACE):
        para = "crear la contraseña" if detalle.get("tipo") == "activacion" else "cambiar la contraseña"
        app = ", y configuró la app de autenticación" if detalle.get("app") else ""
        return f"{str(objeto or '').removeprefix('usuario:')}, para {para}{app}"
    if accion == CORTE_CERRADO:
        corte = f"Corte {detalle.get('corte')} de {detalle.get('anio')}"
        if detalle.get("motivo"):
            return f"{corte}, de nuevo: {detalle['motivo']}"
        return f"{corte}: {_cuantos(detalle.get('indicadores', 0), 'indicador', 'indicadores')}"
    if accion == COMPROMISO_ANOTADO:
        que = "Observación" if detalle.get("tipo") == "observacion" else "Compromiso"
        return f"{que} sobre {detalle.get('codigo')}, corte {detalle.get('corte')} de {detalle.get('anio')}"
    if accion == COMPROMISO_SEGUIDO:
        estado = {"cumplido": "cumplido", "no_cumplido": "no cumplido", "pendiente": "pendiente"}.get(
            detalle.get("estado"), detalle.get("estado", "")
        )
        return f"Compromiso sobre {detalle.get('codigo')}: {estado}"
    if accion == EXPORTACION:
        que = "Cuadro síntesis" if detalle.get("que") == "sintesis" else f"Indicador {detalle.get('codigo', '')}"
        formato = "Excel" if detalle.get("formato") == "xlsx" else "CSV"
        return f"{que} en {formato}, {_cuantos(detalle.get('filas', 0), 'fila', 'filas')}"
    return ""
