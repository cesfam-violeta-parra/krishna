# El comando de terminal para cargar un libro REM de la serie A o de la P.
#
# Aqui no hay reglas ni consultas: solo lee los argumentos, llama al paso a paso de
# servicio/cargas.py y escribe en pantalla lo que paso.
#
# Uso:  python -m krishna.comandos.cargar RUTA_DEL_LIBRO

import sys
from pathlib import Path

from dotenv import load_dotenv

from krishna.almacen.conexion import motor_de_la_base
from krishna.comandos.firma import quien_en_la_terminal
from krishna.comun.errores import FuenteNoDisponible
from krishna.ingesta.fuente_excel import LibroREM
from krishna.servicio.cargas import LibroRechazado, ProcesadoRechazado, cargar_libro, describir


def main():
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m krishna.comandos.cargar RUTA_DEL_LIBRO")

    ruta = Path(sys.argv[1])
    if not ruta.is_file():
        sys.exit(f"No existe el archivo {ruta}")

    load_dotenv()
    motor = motor_de_la_base()

    try:
        resultado = cargar_libro(motor, LibroREM(ruta), quien_en_la_terminal())
    except ProcesadoRechazado as rechazo:
        # Ya estaba guardado cuando fallo: queda anotado, con el motivo, para mirarlo.
        sys.exit(f"Libro rechazado al procesarlo: {rechazo}\nQueda guardado como la carga {rechazo.carga_id}.")
    except (LibroRechazado, FuenteNoDisponible) as motivo:
        # FuenteNoDisponible: no es un libro de Excel, no es un REM o descomprimido pesa
        # demasiado. Salta al abrirlo o al leer su hoja NOMBRE, antes de guardar nada.
        sys.exit(f"Libro rechazado, no se guardo nada: {motivo}")

    carga = resultado.carga
    print(f"Carga {carga['id']}: {carga['mes']}/{carga['anio']}, {resultado.casillas} casillas guardadas.")
    for linea in resultado.informe:
        print(linea)
    for medicion in resultado.mediciones:
        print(describir(medicion))


if __name__ == "__main__":
    main()
