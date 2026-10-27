# El comando de terminal para cargar el catalogo de indicadores.
#
# Uso:  python -m krishna.comandos.catalogo [CARPETA]
#       python -m krishna.comandos.catalogo --revisar [CARPETA]
#
# Sin argumentos busca la carpeta catalogo/ del proyecto. Con --revisar solo lee los
# archivos y revisa su forma, sin tocar la base: eso es lo que conviene correr mientras
# se escribe una receta nueva.
#
# Cargar dos veces el mismo catalogo no cambia nada la segunda vez, asi que este
# comando se puede correr en cada despliegue.

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine

from krishna.comandos.firma import quien_en_la_terminal
from krishna.ingesta.catalogo_yaml import CatalogoInvalido
from krishna.servicio.catalogo import cargar_catalogo, describir, resumir, revisar_catalogo

# Donde esta el catalogo cuando no se dice. En el computador de quien programa, el
# paquete esta instalado como enlace al codigo y catalogo/ queda cuatro carpetas mas
# arriba; dentro del contenedor el paquete esta copiado y esa cuenta no lleva a ninguna
# parte, por eso ahi manda KRISHNA_CATALOGO.
EN_EL_REPOSITORIO = Path(__file__).parents[4] / "catalogo"


def donde_esta_el_catalogo():
    escrito = os.environ.get("KRISHNA_CATALOGO")
    return Path(escrito) if escrito else EN_EL_REPOSITORIO


def main():
    argumentos = sys.argv[1:]
    solo_revisar = "--revisar" in argumentos
    sobrantes = [a for a in argumentos if a != "--revisar"]

    if len(sobrantes) > 1:
        sys.exit("Uso: python -m krishna.comandos.catalogo [--revisar] [CARPETA]")

    load_dotenv()
    carpeta = Path(sobrantes[0]) if sobrantes else donde_esta_el_catalogo()
    if not carpeta.is_dir():
        sys.exit(
            f"No existe la carpeta del catalogo: {carpeta}."
            " Se dice como argumento o en KRISHNA_CATALOGO."
        )

    try:
        if solo_revisar:
            series, indicadores, metas = revisar_catalogo(carpeta)
            print(f"Catalogo revisado en {carpeta}: {resumir(series, indicadores, metas)}. Sin problemas.")
            return

        motor = create_engine(os.environ["KRISHNA_BD_URL"])
        resultado = cargar_catalogo(motor, carpeta, quien=quien_en_la_terminal())
    except CatalogoInvalido as mal:
        sys.exit(f"El catalogo no se cargo, no se guardo nada.\n{mal}")

    print(f"Catalogo cargado desde {carpeta}.")
    for linea in describir(resultado):
        print(linea)


if __name__ == "__main__":
    main()
