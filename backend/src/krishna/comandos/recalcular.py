# Vuelve a calcular los indicadores de una carga ya guardada, sin leer de nuevo el
# Excel. Cada medicion nueva reemplaza a la vigente y deja anotado el motivo (RN3).
#
# Uso:  python -m krishna.comandos.recalcular CARGA_ID "MOTIVO"

import sys

from dotenv import load_dotenv

from krishna.almacen.conexion import motor_de_la_base
from krishna.comandos.firma import quien_en_la_terminal
from krishna.servicio.cargas import LibroRechazado, describir, recalcular_carga


def main():
    if len(sys.argv) != 3 or not sys.argv[1].isdigit() or not sys.argv[2].strip():
        sys.exit('Uso: python -m krishna.comandos.recalcular CARGA_ID "MOTIVO"')

    carga_id = int(sys.argv[1])
    motivo = sys.argv[2].strip()

    load_dotenv()
    motor = motor_de_la_base()

    try:
        resultados = recalcular_carga(motor, carga_id, motivo, quien=quien_en_la_terminal())
    except LibroRechazado as rechazo:
        sys.exit(f"No se recalculo nada: {rechazo}")

    print(f"Carga {carga_id} recalculada. Motivo: {motivo}")
    for resultado in resultados:
        print(describir(resultado))


if __name__ == "__main__":
    main()
