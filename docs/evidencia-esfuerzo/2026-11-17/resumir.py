import csv
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

base = Path(sys.argv[1])


def filas(nombre):
    with (base / f"{nombre}.csv").open() as archivo:
        return list(csv.DictReader(archivo))


def tiempos(grupo):
    return sorted(float(fila["segundos"]) for fila in grupo)


def percentil(valores):
    return valores[math.ceil(len(valores) * 0.95) - 1] if valores else float("nan")


print("### Consultas autenticadas")
print()
print(
    "| Escenario y etapa | Consultas | Errores | Síntesis HTTP 200 | p95 síntesis (s) | p95 IAAPS (s) | p95 comparación (s) |"
)
print("|---|---:|---:|---:|---:|---:|---:|")
for nombre in ("libros", "usuarios", "mixta", "saturacion", "rafaga"):
    if not (base / f"{nombre}.csv").is_file():
        continue
    grupos = defaultdict(list)
    for fila in filas(nombre):
        if fila["tipo"] == "consulta":
            grupos[fila["fase"]].append(fila)
    for fase, grupo in grupos.items():
        rutas = defaultdict(list)
        errores = Counter()
        for fila in grupo:
            if fila["resultado"] == "200":
                objeto = fila["objeto"]
                ruta = (
                    "sintesis"
                    if objeto.endswith("/sintesis")
                    else "indice"
                    if "?anio=" in objeto
                    else "comparacion"
                )
                rutas[ruta].append(fila)
            else:
                errores[fila["resultado"]] += 1
        ps = [
            percentil(tiempos(rutas[ruta]))
            for ruta in ("sintesis", "indice", "comparacion")
        ]
        valores = " | ".join(f"{p:.3f}" if math.isfinite(p) else "—" for p in ps)
        errores_md = ", ".join(f"{k} × {v}" for k, v in sorted(errores.items())) or "0"
        print(
            f"| {nombre} / {fase.removeprefix(nombre + '-')} | {len(grupo)} | {errores_md} | {len(rutas['sintesis'])} | {valores} |"
        )

print()
print("### Libros REM")
print()
print(
    "| Etapa | Aceptados | Estados finales | Recepción mediana / máx. (s) | Procesamiento mediana / máx. (s) | Máx. pendientes observados |"
)
print("|---|---:|---|---:|---:|---:|")
for nombre in ("libros", "mixta", "rafaga"):
    if not (base / f"{nombre}.csv").is_file():
        continue
    grupos = defaultdict(list)
    for fila in filas(nombre):
        if fila["tipo"] != "consulta":
            grupos[fila["fase"]].append(fila)
    for fase, grupo in grupos.items():
        entradas = tiempos(
            f for f in grupo if f["tipo"] == "recepcion" and f["resultado"] == "201"
        )
        proceso = [f for f in grupo if f["tipo"] == "procesamiento"]
        finales = tiempos(f for f in proceso if f["resultado"] != "sin_confirmar")
        estados = ", ".join(
            f"{k} × {v}" for k, v in Counter(f["resultado"] for f in proceso).items()
        )
        pendientes = max(
            (int(f["resultado"]) for f in grupo if f["tipo"] == "pendientes"), default=0
        )

        def resumen(valores):
            return f"{median(valores):.3f} / {max(valores):.3f}" if valores else "—"

        print(
            f"| {fase} | {len(entradas)} | {estados or '—'} | {resumen(entradas)} | {resumen(finales)} | {pendientes} |"
        )
