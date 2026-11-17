# El SQL de los respaldos. No lo corre este codigo: comandos/respaldos.py lo imprime para el psql
# de la base desechable del simulacro, o lo busca en el pg_dump mientras lo guarda.
#
# El despliegue lo usa tal como viene en la imagen nueva, sobre la base de antes de migrar: tiene
# que servir para la base que hay antes de las migraciones de ese despliegue.

from krishna.almacen.auditoria import CADENA

# Lo que la seccion 7 de DESPLIEGUE-PARRA.md pide antes de restaurar en un servidor nuevo: el
# respaldo no trae el rol, que es de toda la instalacion, ni lo que se le quito a la base
# entera. El simulacro restaura como en un servidor nuevo, asi que prueba tambien estos pasos.
# Una prueba revisa que sean los mismos de la documentacion.
ROL_EN_UN_SERVIDOR_NUEVO = (
    "CREATE ROLE krishna_servicio LOGIN NOINHERIT",
    "ALTER ROLE krishna_servicio SET statement_timeout = '10min'",
    "REVOKE TEMPORARY ON DATABASE krishna FROM PUBLIC",
)

# Lo que el simulacro le pregunta a la base restaurada, en una sola respuesta. La bitacora se
# revisa con la misma consulta que usa el servicio.
CONSULTA_DEL_SIMULACRO = (
    "SELECT json_build_object("
    " 'migracion', (SELECT version_num FROM alembic_version),"
    " 'casillas', (SELECT count(*) FROM curada.celda_origen),"
    " 'mediciones', (SELECT count(*) FROM indicadores.medicion),"
    " 'cargas', (SELECT coalesce(json_agg(json_build_object("
    "   'id', id, 'huella', huella_sha256, 'ruta', archivo_ruta) ORDER BY id), '[]') FROM cruda.carga),"
    " 'cadena', (SELECT row_to_json(revisada) FROM (" + CADENA + ") revisada))"
)

# Como empieza en el pg_dump el bloque con las filas de cruda.carga: de ahi saca el respaldo el
# numero, la ruta y la huella de cada carga.
COPY_DE_LAS_CARGAS = b"COPY cruda.carga ("
