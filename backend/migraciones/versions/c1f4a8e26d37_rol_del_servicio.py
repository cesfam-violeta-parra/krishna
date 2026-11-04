"""rol del servicio: KRISHNA entra a la base con los permisos justos, no como su dueño

Revision ID: c1f4a8e26d37
Revises: d9f2b6c4a8e1
Create Date: 2026-11-03 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c1f4a8e26d37'
down_revision: Union[str, Sequence[str], None] = 'd9f2b6c4a8e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# El usuario que crea la base es superusuario en la imagen de PostgreSQL, y el servicio
# entraba con el. Si alguna vez se colara una inyeccion de SQL, podria ejecutar programas en
# la maquina de la base (COPY TO PROGRAM), leer y escribir sus archivos, sacar los datos por
# la red sin pasar por las respuestas de KRISHNA y apagar los triggers que protegen la
# bitacora.
#
# Desde aqui el servicio y sus comandos entran con krishna_servicio. Lee todas las tablas y
# escribe solo lo que el codigo escribe: lo que nunca se cambia, como la bitacora, no se
# puede cambiar tampoco con SQL inyectado. Las migraciones siguen entrando con el dueño.
#
# Una tabla nueva no le queda disponible sola: su migracion tiene que darle los permisos.
# tests/test_inyeccion_sql.py falla si falta alguno o si sobra alguno.
#
# La clave no va aqui, porque quedaria en el historial: la pone el despliegue con la del
# .env de parra. Sin clave, el rol existe pero nadie puede entrar con el.

ROL = "krishna_servicio"
ESQUEMAS = "nucleo, cruda, curada, indicadores"

ESCRITURAS = {
    "cruda.carga": "INSERT, UPDATE, DELETE",
    "cruda.carga_eliminada": "INSERT",
    "cruda.observacion_validacion": "INSERT, DELETE",
    "cruda.registro_de_plantilla": "INSERT",
    "cruda.respuesta_de_plantilla": "INSERT",
    "curada.celda_origen": "INSERT, DELETE",
    "curada.seccion_rem": "INSERT, UPDATE",
    "curada.serie_rem": "INSERT, UPDATE",
    "indicadores.cierre_de_corte": "INSERT",
    "indicadores.componente_definicion": "INSERT",
    "indicadores.compromiso": "INSERT",
    "indicadores.definicion_indicador": "INSERT, UPDATE",
    "indicadores.indicador_cerrado": "INSERT",
    "indicadores.linaje_medicion": "INSERT, DELETE",
    "indicadores.medicion": "INSERT, UPDATE, DELETE",
    "indicadores.meta_indicador": "INSERT",
    "indicadores.seguimiento_de_compromiso": "INSERT",
    "nucleo.enlace_de_clave": "INSERT, UPDATE, DELETE",
    "nucleo.periodo": "INSERT",
    "nucleo.poblacion_inscrita_validada": "INSERT",
    "nucleo.poblacion_por_tramos": "INSERT",
    "nucleo.registro_auditoria": "INSERT",
    "nucleo.sesion": "INSERT, UPDATE, DELETE",
    "nucleo.tramo_de_poblacion": "INSERT",
    "nucleo.usuario": "INSERT, UPDATE, DELETE",
}

# Con estas se pregunta a ciegas por el tiempo: si la condicion se cumple, la respuesta
# demora. KRISHNA no las usa. Se le quitan a todos los que no son superusuario.
PARA_DORMIR = (
    "pg_catalog.pg_sleep(double precision)",
    "pg_catalog.pg_sleep_for(interval)",
    "pg_catalog.pg_sleep_until(timestamp with time zone)",
)

# Corta lo que se quede pegado, como una consulta hecha para agotar la base. No puede ser
# mucho menos: procesar un libro tiene consultas de 44 segundos en un computador de desarrollo
# ocupado, y una espera por un candado puede durar lo que el proceso entero de otro libro, unos
# tres minutos. Un limite corto rechazaria libros buenos.
LIMITE_DE_UNA_CONSULTA = "10min"


def upgrade() -> None:
    # El rol es de toda la instalacion de PostgreSQL y no de una base: en una instalacion con
    # varias bases, como la de las pruebas, puede existir ya.
    op.execute(f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{ROL}') THEN
                CREATE ROLE {ROL} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT
                    NOREPLICATION NOBYPASSRLS;
            END IF;
        END
        $$
    """)
    op.execute(f"ALTER ROLE {ROL} SET statement_timeout = '{LIMITE_DE_UNA_CONSULTA}'")

    op.execute(f"GRANT USAGE ON SCHEMA {ESQUEMAS} TO {ROL}")
    op.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA {ESQUEMAS} TO {ROL}")
    op.execute(f"GRANT USAGE ON ALL SEQUENCES IN SCHEMA {ESQUEMAS} TO {ROL}")
    for tabla, permisos in ESCRITURAS.items():
        op.execute(f"GRANT {permisos} ON {tabla} TO {ROL}")

    for funcion in PARA_DORMIR:
        op.execute(f"REVOKE EXECUTE ON FUNCTION {funcion} FROM PUBLIC")

    # Tablas temporales, que KRISHNA tampoco usa. El nombre de la base no se escribe porque
    # en las pruebas es otro.
    op.execute("""
        DO $$
        BEGIN
            EXECUTE format('REVOKE TEMPORARY ON DATABASE %I FROM PUBLIC', current_database());
        END
        $$
    """)


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            EXECUTE format('GRANT TEMPORARY ON DATABASE %I TO PUBLIC', current_database());
        END
        $$
    """)
    for funcion in PARA_DORMIR:
        op.execute(f"GRANT EXECUTE ON FUNCTION {funcion} TO PUBLIC")

    # Quita sus permisos en esta base. El rol se queda: otra base de la instalacion puede
    # seguir usandolo, y sin permisos no hace nada.
    op.execute(f"DROP OWNED BY {ROL}")
    op.execute(f"ALTER ROLE {ROL} RESET statement_timeout")
