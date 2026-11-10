# Lo que el codigo lee del entorno tiene que llegarle al servicio en parra.
#
# compose.yaml le pasa al servicio solo las variables que nombra. El .env de parra sirve
# para rellenar los ${...} de compose.yaml, y no llega solo al contenedor: una variable que
# el codigo lee y compose no nombra no existe en parra, aunque este escrita en el .env.

import re
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
CODIGO = RAIZ / "backend" / "src"

# Las que el codigo lee pero en parra no tienen que llegarle al servicio.
FUERA_DE_COMPOSE = {
    # Guarda los correos en una carpeta en vez de mandarlos: es para programar.
    "KRISHNA_CORREO_CARPETA",
    # Abre /docs, que muestra todas las rutas sin sesion: solo en el computador de quien programa.
    "KRISHNA_DOCUMENTACION",
    # Quien firma lo que hace un comando. El despliegue se la pasa con -e al cargar el catalogo.
    "KRISHNA_QUIEN",
}


def leidas_por_el_codigo():
    nombres = set()
    for archivo in CODIGO.rglob("*.py"):
        nombres |= set(re.findall(r"[\"'](KRISHNA_[A-Z_]+)[\"']", archivo.read_text("utf-8")))
    return nombres


def test_compose_le_pasa_al_servicio_cada_variable_que_lee_el_codigo():
    servicio = yaml.safe_load((RAIZ / "compose.yaml").read_text("utf-8"))["services"]["servicio"]

    assert leidas_por_el_codigo() - set(servicio["environment"]) - FUERA_DE_COMPOSE == set()


def test_las_que_quedan_afuera_el_codigo_las_sigue_leyendo():
    """Si el codigo deja de leer una, sobra en la lista."""
    assert FUERA_DE_COMPOSE <= leidas_por_el_codigo()
