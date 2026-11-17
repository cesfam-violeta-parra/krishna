"""Regenera los gráficos de las pruebas de esfuerzo a partir de los registros."""

import csv
import json
import subprocess
from collections import Counter, defaultdict
from html import escape
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

BASE = Path(__file__).resolve().parent
SALIDA = BASE / "graficos"
SALIDA.mkdir(exist_ok=True)
COL = ("#17648C", "#A04723", "#206C55")


def texto(x, y, valor, tam=18, ancla="start"):
    return f'<text x="{x}" y="{y}" font-size="{tam}" text-anchor="{ancla}" fill="#203044">{escape(str(valor))}</text>'


def linea(x1, y1, x2, y2, color="#CBD5E1", ancho=1):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{ancho}"/>'


def rect(x, y, w, h, color):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>'


def guardar(nombre, titulo, subtitulo, elementos):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="545" font-family="Arial">'
        + rect(0, 0, 1000, 545, "#FFFFFF")
        + texto(48, 49, titulo, 30)
        + texto(48, 78, subtitulo, 17)
        + "".join(elementos)
        + "</svg>"
    )
    with TemporaryDirectory() as temporal:
        fuente = Path(temporal) / "figura.svg"
        fuente.write_text(svg, encoding="utf-8")
        subprocess.run(
            [
                "magick",
                "-font",
                "/System/Library/Fonts/Supplemental/Arial.ttf",
                "-background",
                "white",
                "-density",
                "192",
                str(fuente),
                str(SALIDA / f"{nombre}.png"),
            ],
            check=True,
        )


def jsonl(nombre):
    return [
        json.loads(fila)
        for fila in (BASE / nombre).read_text(encoding="utf-8").splitlines()
    ]


datos = defaultdict(list)
for fila in jsonl("pantalla-ampliada-2.jsonl"):
    if fila["resultado"] == "visible" and not fila["etapa"].startswith("despues"):
        datos[fila["clientes"], fila["accion"]].append(fila["ms"] / 1000)

niveles = (0, 60, 100, 150, 200)
xs = {n: 112 + n * 3.96 for n in niveles}
figura = []
for valor in range(0, 11, 2):
    y = 420 - valor * 29
    figura += [linea(99, y, 927, y), texto(85, y + 6, valor, 16, "end")]
figura += [
    texto(49, 111, "Segundos", 16),
    texto(510, 477, "Clientes adicionales", 17, "middle"),
]
for nivel, x in xs.items():
    figura.append(texto(x, 448, nivel, 17, "middle"))
for i, (accion, nombre) in enumerate(
    (
        ("sintesis", "Cuadro síntesis"),
        ("indice", "Índice IAAPS"),
        ("comparacion", "Comparación anual"),
    )
):
    prev = None
    for nivel, x in xs.items():
        muestras = datos[nivel, accion]
        if not muestras:
            continue
        y = 420 - median(muestras) * 29
        if prev is not None:
            figura.append(linea(*prev, x, y, COL[i], 3))
        figura.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{COL[i]}"/>')
        prev = (x, y)
    figura += [
        rect(230 + i * 210, 502, 13, 13, COL[i]),
        texto(249 + i * 210, 514, nombre, 17),
    ]
figura.append(texto(901, 121, "Síntesis sin muestra dentro de la ventana", 15, "end"))
guardar(
    "navegacion-bajo-carga",
    "Tiempo de navegación bajo carga",
    "Mediana desde la acción hasta los datos visibles · ventana de 38 s por escalón",
    figura,
)

resultados = []
for cantidad, archivo in ((64, "rafaga.csv"), (96, "rafaga-ampliada-2.csv")):
    with (BASE / archivo).open(newline="", encoding="utf-8") as f:
        cuenta = Counter(
            r["resultado"] for r in csv.DictReader(f) if r["tipo"] == "recepcion"
        )
    resultados.append((cantidad, cuenta))

figura = []
for i, (cantidad, cuenta) in enumerate(resultados):
    y = 150 + 115 * i
    figura.append(texto(48, y - 12, f"{cantidad} libros", 20))
    x = 48
    for k, estado in enumerate(("201", "TimeoutError", "URLError")):
        valor = cuenta[estado]
        w = 9.3 * valor
        figura += [
            rect(x, y, w, 57, COL[k]),
            f'<text x="{x + w / 2}" y="{y + 35}" font-size="17" text-anchor="middle" fill="#FFFFFF">{valor}</text>',
        ]
        x += w
for i, nombre in enumerate(
    ("Confirmación HTTP 201", "Espera agotada", "Error de conexión")
):
    figura += [
        rect(48 + i * 290, 407, 15, 15, COL[i]),
        texto(70 + i * 290, 421, nombre),
    ]
figura += [
    texto(
        48,
        472,
        "PostgreSQL confirmó 61 libros validados en la primera ráfaga y 55 en la segunda.",
        17,
    ),
    texto(
        48,
        500,
        "La ráfaga de 64 siguió a la saturación de consultas. La de 96 arrancó con la cola vacía.",
        16,
    ),
]
guardar(
    "resultados-rafagas-rem",
    "Resultado de las subidas en ráfaga",
    "Número de libros por resultado observado desde el cliente",
    figura,
)

datos_libro = {
    (r["clientes"], r["accion"]): r["ms"] / 1000
    for r in jsonl("pantalla-libros-final.jsonl")
}
figura = []
for valor in range(0, 31, 5):
    x = 290 + valor * 21
    figura += [linea(x, 130, x, 407), texto(x, 433, valor, 15, "middle")]
for i, (accion, nombre) in enumerate(
    (
        ("http_201", "Confirmación HTTP"),
        ("libro_visible", "Fila visible"),
        ("validacion", "Estado «Listo»"),
    )
):
    y = 145 + i * 90
    figura.append(texto(48, y + 30, nombre))
    for j, clientes in enumerate((0, 20)):
        valor = datos_libro[clientes, accion]
        fila = y + j * 31
        figura += [
            rect(290, fila, valor * 21, 23, COL[j]),
            texto(300 + valor * 21, fila + 17, f"{valor:.2f}".replace(".", ","), 16),
        ]
figura += [
    texto(610, 461, "Segundos desde la selección del archivo", 17, "middle"),
    rect(290, 490, 15, 15, COL[0]),
    texto(312, 504, "Navegador solo"),
    rect(500, 490, 15, 15, COL[1]),
    texto(522, 504, "20 clientes adicionales"),
]
guardar(
    "subida-rem-en-pantalla",
    "Espera al subir un libro desde el navegador",
    "Un libro sintético por condición",
    figura,
)
