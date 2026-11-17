"""Resume las mediciones de pantalla por etapa y acción en Markdown."""

import json
from collections import defaultdict
from pathlib import Path
from statistics import median
from sys import argv

with Path(argv[1]).open(encoding="utf-8") as archivo:
    mediciones = defaultdict(lambda: defaultdict(list))
    for linea in archivo:
        fila = json.loads(linea)
        mediciones[fila["etapa"]][fila["accion"]].append(fila["ms"] / 1000)

acciones = dict.fromkeys(accion for grupo in mediciones.values() for accion in grupo)
print("| Etapa | " + " | ".join(acciones) + " |")
print("|---|" + "---:|" * len(acciones))
for etapa, grupo in mediciones.items():
    valores = []
    for accion in acciones:
        muestras = grupo.get(accion)
        if muestras:
            valor = f"{median(muestras):.3f} [{min(muestras):.3f}–{max(muestras):.3f}]"
            valores.append(f"{valor} ({len(muestras)})")
        else:
            valores.append("—")
    print(f"| {etapa} | " + " | ".join(valores) + " |")
