# Mide cuanto se demoran las consultas de las pantallas principales (RNF01): el cuadro
# sintesis tiene que responder en menos de 3 segundos en el percentil 95.
#
# Entra como un usuario de verdad, pide cada consulta varias veces y dice la mediana, el
# percentil 95 y la mas lenta. Sirve contra el servicio local y contra parra: lo que
# importa es lo que se mide donde va a funcionar.
#
# Uso:  python herramientas/medir_tiempos.py [DIRECCION] [USUARIO] [VECES]
#   sin nada: http://localhost:8000, usuario aortiz, 30 veces
#   en parra: python herramientas/medir_tiempos.py http://parra.chillan.ubiobio.cl:8006/api aortiz
#
# La contraseña se pide sin mostrarla. Nunca va en la linea del comando, donde quedaria en
# el historial de la terminal. Despues pide el codigo de su app de autenticacion, que se
# necesita siempre para entrar.

import json
import math
import os
import statistics
import sys
import time
from datetime import date
from getpass import getpass
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

LIMITE_DE_LA_SINTESIS = 3.0


def entrar(navegador, direccion, datos):
    pedido = Request(
        f"{direccion}/sesion",
        data=json.dumps(datos).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    return json.loads(navegador.open(pedido).read())


def abrir_sesion(direccion, usuario, clave):
    navegador = build_opener(HTTPCookieProcessor(CookieJar()))
    respuesta = entrar(navegador, direccion, {"usuario": usuario, "clave": clave})
    # Quien configuro su app de autenticacion entra en dos pasos: con la contraseña bien,
    # el servicio pide el codigo de seis digitos antes de abrir la sesion.
    if respuesta.get("falta_codigo"):
        codigo = input("Código de la app de autenticación: ")
        entrar(navegador, direccion, {"usuario": usuario, "clave": clave, "codigo": codigo})
    return navegador


def medir(navegador, direccion, ruta, veces):
    """Los segundos de cada pedido a una ruta, o None si la ruta no responde 200."""
    tiempos = []
    for _ in range(veces):
        inicio = time.perf_counter()
        try:
            navegador.open(f"{direccion}{ruta}").read()
        except HTTPError:
            return None
        tiempos.append(time.perf_counter() - inicio)
    return tiempos


def percentil(tiempos, cuanto):
    """El percentil por rango: el menor tiempo que deja debajo esa parte de los pedidos."""
    ordenados = sorted(tiempos)
    return ordenados[max(0, math.ceil(cuanto / 100 * len(ordenados)) - 1)]


def main():
    direccion = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
    usuario = sys.argv[2] if len(sys.argv) > 2 else "aortiz"
    veces = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    # Para correrla sin nadie al teclado, la clave puede venir en KRISHNA_CLAVE.
    clave = os.environ.get("KRISHNA_CLAVE") or getpass(f"Contraseña de {usuario}: ")

    navegador = abrir_sesion(direccion, usuario, clave)
    [establecimiento, *_] = json.loads(navegador.open(f"{direccion}/establecimientos").read())
    cesfam = establecimiento["id"]
    anio = date.today().year

    consultas = [
        ("Cuadro síntesis", f"/establecimientos/{cesfam}/sintesis"),
        ("Índice IAAPS", f"/establecimientos/{cesfam}/indice?anio={anio}"),
        ("Estado del corte", f"/establecimientos/{cesfam}/estado-del-corte"),
        ("Proyección", f"/establecimientos/{cesfam}/proyeccion"),
        ("Lista de indicadores", "/indicadores"),
        ("Compromisos", f"/establecimientos/{cesfam}/compromisos"),
        ("Comparar con el año anterior", f"/establecimientos/{cesfam}/indice/{anio}/comparacion?con={anio - 1}"),
    ]

    print(f"{veces} pedidos a cada consulta, en {direccion}, como {usuario}:\n")
    print(f"{'Consulta':32} {'mediana':>9} {'p95':>9} {'la peor':>9}")
    p95_de_la_sintesis = None
    for nombre, ruta in consultas:
        tiempos = medir(navegador, direccion, ruta, veces)
        if tiempos is None:
            print(f"{nombre:32} {'—  sin permiso o sin datos':>29}")
            continue
        p95 = percentil(tiempos, 95)
        if nombre == "Cuadro síntesis":
            p95_de_la_sintesis = p95
        print(f"{nombre:32} {statistics.median(tiempos):>8.3f}s {p95:>8.3f}s {max(tiempos):>8.3f}s")

    if p95_de_la_sintesis is not None:
        cumple = p95_de_la_sintesis < LIMITE_DE_LA_SINTESIS
        print(
            f"\nRNF01: el cuadro síntesis responde en {p95_de_la_sintesis:.3f} s en el percentil 95"
            f" ({'cumple' if cumple else 'no cumple'}: el límite es {LIMITE_DE_LA_SINTESIS:.0f} s)."
        )
        sys.exit(0 if cumple else 1)


if __name__ == "__main__":
    main()
