# El comando de terminal para cargar un libro REM de la serie A.
#
# Aqui no hay reglas ni consultas: solo lee los argumentos, llama al paso a paso de
# servicio/cargas.py y escribe en pantalla lo que paso.
#
# Uso:  python -m krishna.comandos.cargar RUTA_DEL_LIBRO

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine

from krishna.comandos.firma import quien_en_la_terminal
from krishna.ingesta.fuente_excel import LibroREM
from krishna.servicio.cargas import LibroRechazado, ProcesadoRechazado, cargar_libro, describir


def main():
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m krishna.comandos.cargar RUTA_DEL_LIBRO")

    ruta = Path(sys.argv[1])
    if not ruta.is_file():
        sys.exit(f"No existe el archivo {ruta}")

    load_dotenv()
    motor = create_engine(os.environ["KRISHNA_BD_URL"])

    try:
        resultado = cargar_libro(motor, LibroREM(ruta), quien_en_la_terminal())
    except ProcesadoRechazado as rechazo:
        # Ya estaba guardado cuando fallo: queda anotado, con el motivo, para mirarlo.
        sys.exit(f"Libro rechazado al procesarlo: {rechazo}\nQueda guardado como la carga {rechazo.carga_id}.")
    except LibroRechazado as motivo:
        sys.exit(f"Libro rechazado, no se guardo nada: {motivo}")

    carga = resultado.carga
    print(f"Carga {carga['id']}: {carga['mes']}/{carga['anio']}, {resultado.casillas} casillas guardadas.")
    for linea in resultado.informe:
        print(linea)
    for medicion in resultado.mediciones:
        print(describir(medicion))


if __name__ == "__main__":
    main()
