# Vuelve a calcular los indicadores de una carga ya guardada, sin leer de nuevo el
# Excel. Cada medicion nueva reemplaza a la vigente y deja anotado el motivo (RN3).
#
# Uso:  python -m krishna.comandos.recalcular CARGA_ID "MOTIVO"

import os
import sys

from dotenv import load_dotenv
from sqlalchemy import create_engine

from krishna.comandos.firma import quien_en_la_terminal
from krishna.servicio.cargas import LibroRechazado, describir, recalcular_carga


def main():
    if len(sys.argv) != 3 or not sys.argv[1].isdigit() or not sys.argv[2].strip():
        sys.exit('Uso: python -m krishna.comandos.recalcular CARGA_ID "MOTIVO"')

    carga_id = int(sys.argv[1])
    motivo = sys.argv[2].strip()

    load_dotenv()
    motor = create_engine(os.environ["KRISHNA_BD_URL"])

    try:
        resultados = recalcular_carga(motor, carga_id, motivo, quien=quien_en_la_terminal())
    except LibroRechazado as rechazo:
        sys.exit(f"No se recalculo nada: {rechazo}")

    print(f"Carga {carga_id} recalculada. Motivo: {motivo}")
    for resultado in resultados:
        print(describir(resultado))


if __name__ == "__main__":
    main()
