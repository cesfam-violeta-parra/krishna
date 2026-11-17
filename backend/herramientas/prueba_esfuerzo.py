"""Mide consultas y ráfagas REM contra una instancia local de KRISHNA."""

import argparse
import csv
import json
import time
from concurrent.futures import ThreadPoolExecutor
from getpass import getpass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4

from medir_tiempos import abrir_sesion, percentil

PENDIENTES = {"recibida", "procesando"}


def pedir(navegador, base, ruta, datos=None, cabeceras=None):
    inicio = time.monotonic()
    try:
        with navegador.open(
            Request(base + ruta, datos, cabeceras or {}), timeout=10
        ) as respuesta:
            codigo = respuesta.status
            cuerpo = json.loads(respuesta.read())
    except HTTPError as error:
        codigo, cuerpo = error.code, None
        error.close()
    except (URLError, OSError, ValueError) as error:
        codigo, cuerpo = type(error).__name__, None
    return codigo, cuerpo, time.monotonic() - inicio


def subir(navegador, base, libro):
    nombre, contenido = libro
    limite = uuid4().hex
    cabecera = (
        f'--{limite}\r\nContent-Disposition: form-data; name="archivo"; filename="{nombre}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode()
    return pedir(
        navegador,
        base,
        "/libros",
        cabecera + contenido + f"\r\n--{limite}--\r\n".encode(),
        {"Content-Type": f"multipart/form-data; boundary={limite}"},
    )


def ejecutar(args, navegador, cesfam, libros, escritor):
    inicio = time.monotonic()

    def registrar(filas, fase):
        for tipo, objeto, codigo, segundos in filas:
            escritor.writerow(
                [
                    fase,
                    tipo,
                    objeto,
                    codigo,
                    f"{segundos:.6f}",
                    f"{time.monotonic() - inicio:.3f}",
                ]
            )

    def consultar(fin):
        filas = []
        while time.monotonic() < fin:
            for consulta in rutas:
                if time.monotonic() >= fin:
                    break
                codigo, _, segundos = pedir(navegador, args.url, consulta)
                filas.append(("consulta", consulta, codigo, segundos))
                time.sleep(args.pausa)
        return filas

    rutas = [f"/establecimientos/{cesfam}/sintesis"]
    if args.anio:
        rutas.extend(
            [
                f"/establecimientos/{cesfam}/indice?anio={args.anio}",
                f"/establecimientos/{cesfam}/indice/{args.anio}/comparacion?con={args.anio - 1}",
            ]
        )

    def consultas(pool, usuarios, duracion):
        fin = time.monotonic() + duracion
        return [pool.submit(consultar, fin) for _ in range(usuarios)]

    def rafaga(pool, archivos, fase):
        def cargar(libro):
            salida = time.monotonic()
            codigo, cuerpo, segundos = subir(navegador, args.url, libro)
            return libro[0], salida, codigo, cuerpo, segundos

        pendientes = {}
        for nombre, salida, codigo, cuerpo, segundos in pool.map(cargar, archivos):
            registrar([("recepcion", nombre, codigo, segundos)], fase)
            if codigo == 201:
                pendientes[cuerpo["carga"]] = nombre, salida

        limite = time.monotonic() + args.drenaje
        while pendientes and time.monotonic() < limite:
            vivos = 0
            for carga_id, (nombre, salida) in list(pendientes.items()):
                codigo, cuerpo, segundos = pedir(
                    navegador, args.url, f"/libros/{carga_id}"
                )
                registrar([("sondeo", carga_id, codigo, segundos)], fase)
                if codigo == 200 and cuerpo["estado"] not in PENDIENTES:
                    registrar(
                        [
                            (
                                "procesamiento",
                                f"{carga_id}:{nombre}",
                                cuerpo["estado"],
                                time.monotonic() - salida,
                            )
                        ],
                        fase,
                    )
                    del pendientes[carga_id]
                else:
                    vivos += 1
            registrar([("pendientes", fase, vivos, time.monotonic() - inicio)], fase)
            if pendientes:
                time.sleep(1)
        for carga_id, (nombre, salida) in pendientes.items():
            registrar(
                [
                    (
                        "procesamiento",
                        f"{carga_id}:{nombre}",
                        "sin_confirmar",
                        time.monotonic() - salida,
                    )
                ],
                fase,
            )
        return not pendientes

    def cerrar_consultas(trabajos, fase):
        filas = [fila for trabajo in trabajos for fila in trabajo.result()]
        registrar(filas, fase)
        sintesis = [
            s for _, ruta, codigo, s in filas if ruta == rutas[0] and codigo == 200
        ]
        errores = sum(codigo != 200 for _, _, codigo, _ in filas)
        p95 = f"{percentil(sintesis, 95):.3f} s" if sintesis else "sin éxitos"
        print(
            f"{fase}: {len(filas)} consultas, {errores} errores, p95 síntesis {p95}",
            flush=True,
        )

    subidas_simultaneas = max(args.niveles) if args.escenario != "usuarios" else 1
    with ThreadPoolExecutor(max_workers=subidas_simultaneas) as cargas:
        for nivel in args.niveles:
            fase = f"{args.escenario}-{nivel}"
            usuarios = nivel if args.escenario == "usuarios" else args.usuarios_mixtos
            with ThreadPoolExecutor(max_workers=max(usuarios, 1)) as lecturas:
                trabajos = consultas(lecturas, usuarios, args.segundos)
                drenado = True
                if args.escenario != "usuarios":
                    drenado = rafaga(cargas, libros[:nivel], fase)
                    del libros[:nivel]
                cerrar_consultas(trabajos, fase)
            if not drenado:
                break
        with ThreadPoolExecutor(max_workers=1) as lecturas:
            cerrar_consultas(
                consultas(lecturas, 1, args.segundos_recuperacion or args.segundos),
                "recuperacion",
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("escenario", choices=("usuarios", "libros", "mixta"))
    parser.add_argument("--usuario", required=True)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--niveles", nargs="+", type=int, required=True)
    parser.add_argument("--segundos", type=int, default=120)
    parser.add_argument("--segundos-recuperacion", type=int)
    parser.add_argument("--pausa", type=float, default=0.5)
    parser.add_argument("--usuarios-mixtos", type=int, default=5)
    parser.add_argument("--drenaje", type=int, default=240)
    parser.add_argument("--anio", type=int)
    parser.add_argument("--libros", nargs="*", type=Path, default=[])
    parser.add_argument("--salida", required=True, type=Path)
    args = parser.parse_args()
    destino = urlsplit(args.url)
    if destino.scheme != "http" or destino.hostname not in {
        "127.0.0.1",
        "::1",
        "localhost",
    }:
        parser.error("Usa una instancia de pruebas en loopback.")
    if (
        min(*args.niveles, args.segundos, args.drenaje) <= 0
        or args.pausa < 0
        or args.usuarios_mixtos < 1
        or (args.segundos_recuperacion is not None and args.segundos_recuperacion <= 0)
    ):
        parser.error("Revisa los niveles, duraciones y usuarios.")
    if args.escenario != "usuarios" and len(set(args.libros)) != sum(args.niveles):
        parser.error(
            "Entrega exactamente un libro distinto por cada subida de todos los niveles."
        )
    if len(set(args.libros)) != len(args.libros):
        parser.error("Entrega rutas de libros distintas.")
    archivos = [(ruta.name, ruta.read_bytes()) for ruta in args.libros]
    args.url = args.url.rstrip("/")
    sesion = abrir_sesion(
        args.url, args.usuario, getpass(f"Contraseña de {args.usuario}: ")
    )
    # La sesión se abre una vez. Cada consulta usa la misma credencial de prueba.
    jar = next(
        handler.cookiejar
        for handler in sesion.handlers
        if isinstance(handler, HTTPCookieProcessor)
    )
    cookie = "; ".join(f"{item.name}={item.value}" for item in jar)
    if not cookie:
        parser.error("El servicio no entregó una cookie de sesión.")
    navegador = build_opener()
    navegador.addheaders = [("Cookie", cookie)]
    codigo, establecimientos, _ = pedir(navegador, args.url, "/establecimientos")
    if codigo != 200 or not establecimientos:
        parser.error("La cuenta debe tener acceso a un establecimiento de prueba.")
    if args.escenario == "libros":
        args.usuarios_mixtos = 0
    with args.salida.open("x", newline="", encoding="utf-8", buffering=1) as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(
            ["fase", "tipo", "objeto", "resultado", "segundos", "segundo_corrida"]
        )
        ejecutar(args, navegador, establecimientos[0]["id"], archivos, escritor)


if __name__ == "__main__":
    main()
