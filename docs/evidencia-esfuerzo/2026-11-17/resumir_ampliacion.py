"""Tablas Markdown de navegación y conciliación de la ráfaga ampliada."""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from sys import argv

directorio = Path(argv[1])
acciones = ("sintesis", "indice", "comparacion")


def estadistica(mediciones):
    return f"{median(mediciones):.3f} / {max(mediciones):.3f}" if mediciones else "—"


with (directorio / "pantalla-ampliada-2.jsonl").open() as archivo:
    etapas = defaultdict(list)
    for linea in archivo:
        muestra = json.loads(linea)
        etapas[muestra["etapa"]].append(muestra)

print(
    "| Etapa | Síntesis | Índice | Comparación | Visibles | Sin datos en 15 s | Error de acción | Fuera de ventana | Sin iniciar |"
)
print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
for etapa, muestras in etapas.items():
    tiempos = defaultdict(list)
    resultados = Counter(muestra["resultado"] for muestra in muestras)
    for muestra in muestras:
        if muestra["resultado"] == "visible":
            tiempos[muestra["accion"]].append(muestra["ms"] / 1000)
    valores = [estadistica(tiempos[accion]) for accion in acciones]
    valores += [
        str(resultados[resultado])
        for resultado in (
            "visible",
            "sin_datos_en_15s",
            "error_de_accion",
            "fuera_de_ventana",
        )
    ]
    valores.append(str(9 - len(muestras)))
    print(f"| {etapa} | " + " | ".join(valores) + " |")

rafaga = directorio / "rafaga-ampliada-2.csv"
if not rafaga.is_file():
    raise SystemExit

with rafaga.open(newline="") as archivo:
    eventos = list(csv.DictReader(archivo))
with (directorio / "estados-ampliada-2.csv").open(newline="") as archivo:
    estados = {fila["nombre_archivo"]: fila for fila in csv.DictReader(archivo)}

conciliacion = Counter()
for evento in eventos:
    if evento["tipo"] == "recepcion":
        estado = estados.get(evento["objeto"], {}).get("estado", "sin registro")
        conciliacion[evento["resultado"], estado] += 1

print()
print("| Resultado HTTP del cliente | Estado final en PostgreSQL | Libros |")
print("|---|---|---:|")
for (resultado, estado), cantidad in sorted(conciliacion.items()):
    print(f"| {resultado} | {estado} | {cantidad} |")

validaciones = [
    float(fila["segundos_desde_registro"])
    for fila in estados.values()
    if fila["estado"] == "validada" and fila["segundos_desde_registro"]
]
observados = [
    float(fila["segundos"])
    for fila in eventos
    if fila["tipo"] == "procesamiento" and fila["resultado"] == "validada"
]
recibidos = [
    float(fila["segundos"])
    for fila in eventos
    if fila["tipo"] == "recepcion" and fila["resultado"] == "201"
]
print()
print("| Tiempo en segundos | Mediana / máximo | Muestras |")
print("|---|---:|---:|")
for etiqueta, tiempos in (
    ("Inicio de subida → HTTP 201", recibidos),
    ("Inicio de subida → validación observada por el ejecutor", observados),
    ("Registro → validación, marcas de PostgreSQL", validaciones),
):
    print(f"| {etiqueta} | {estadistica(tiempos)} | {len(tiempos)} |")
