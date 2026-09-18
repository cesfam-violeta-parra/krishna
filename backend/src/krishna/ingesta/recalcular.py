# Vuelve a calcular los indicadores de una carga ya guardada, sin leer de nuevo el
# Excel. Cada medicion nueva reemplaza a la vigente y deja anotado el motivo (RN3).
#
# Uso:  python -m krishna.ingesta.recalcular CARGA_ID "MOTIVO"

import os
import sys

from dotenv import load_dotenv
from sqlalchemy import create_engine

from krishna.almacen import repositorios

from krishna.servicio.cargas import LibroRechazado, calcular_mediciones, describir


def main():
    if len(sys.argv) != 3 or not sys.argv[1].isdigit() or not sys.argv[2].strip():
        sys.exit('Uso: python -m krishna.ingesta.recalcular CARGA_ID "MOTIVO"')

    carga_id = int(sys.argv[1])
    motivo = sys.argv[2].strip()

    load_dotenv()
    motor = create_engine(os.environ["KRISHNA_BD_URL"])

    with motor.begin() as conexion:
        carga = repositorios.carga(conexion, carga_id)
        if carga is None:
            sys.exit(f"No existe la carga {carga_id}")

        # sys.exit dentro del with deshace la transaccion: no queda nada a medias.
        try:
            resultados = calcular_mediciones(conexion, dict(carga), motivo)
        except LibroRechazado as rechazo:
            sys.exit(f"No se recalculo nada: {rechazo}")

    print(f"Carga {carga_id} recalculada. Motivo: {motivo}")
    for r in resultados:
        print(describir(r))


if __name__ == "__main__":
    main()
