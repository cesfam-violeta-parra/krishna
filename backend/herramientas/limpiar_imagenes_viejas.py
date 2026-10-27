# Borra a mano las capas de las imagenes viejas de podman, cuando la cuota de la cuenta
# esta llena y podman no puede arrancar para borrarlas el mismo.
#
# Lo que paso: cada despliegue construia imagenes nuevas y las viejas quedaban sin
# nombre. El 27 de octubre de 2026 llenaron la cuota de la cuenta en parra, y con la
# cuota llena y el plazo de gracia vencido no se puede escribir nada: podman no arranca,
# ni siquiera para borrar sus propias imagenes. Borrar archivos si se puede.
#
# Lo que hace: lee el indice de podman —que imagenes tienen nombre, que contenedores
# existen, que capa esta encima de cual— y junta las capas que alguien usa: las de toda
# imagen con nombre y las de todo contenedor, cada una con todas las de abajo. Las demas
# son de imagenes viejas sin nombre que ningun contenedor usa: las mismas que borraria
# `podman image prune`. De esas borra solo el contenido —diff, work y merged— y deja el
# indice como esta; cuando podman vuelva a arrancar, `podman image prune -f` lo pone al
# dia.
#
# No toca los volumenes, donde vive la base de datos, ni el indice de podman, ni las
# capas de ninguna imagen con nombre o de ningun contenedor. Tampoco las carpetas que el
# indice no conoce: esas se muestran, pero no se borran.
#
# Sin --borrar no borra nada: muestra que borraria y cuanto liberaria.
#
# Se corre en parra sin copiar nada a la cuenta, que esta llena: el archivo viaja por
# ssh y python lo lee de la entrada. Desde la carpeta del repositorio, en el Mac:
#   ssh alejandroortiz2101@parra.chillan.ubiobio.cl 'python3 -' < backend/herramientas/limpiar_imagenes_viejas.py
#   ssh alejandroortiz2101@parra.chillan.ubiobio.cl 'python3 - --borrar' < backend/herramientas/limpiar_imagenes_viejas.py
#
# Usa solo la biblioteca estandar, y nada mas nuevo que Python 3.6.

import argparse
import json
import os
import re
import stat
import sys

ID_DE_CAPA = re.compile(r"^[0-9a-f]{64}$")
# Lo que podman guarda de cada capa en overlay/<id>. link y lower son archivos chicos que
# podman necesita para terminar de borrar la capa; se quedan.
CONTENIDO_DE_UNA_CAPA = ("diff", "work", "merged")
# Procesos que significan que podman esta trabajando con el almacen en este momento.
PROCESOS_DE_PODMAN = {"podman", "conmon", "buildah"}


def leer(ruta):
    """Una lista del indice de podman, o una lista vacia si ese archivo no existe."""
    if not os.path.exists(ruta):
        return []
    with open(ruta) as archivo:
        return json.load(archivo) or []


def peso(ruta):
    """Cuanto ocupa una carpeta en disco, en bytes. Lo que no se puede leer no se cuenta."""
    total = 0
    pendientes = [ruta]
    while pendientes:
        actual = pendientes.pop()
        try:
            datos = os.lstat(actual)
        except OSError:
            continue
        total += datos.st_blocks * 512
        if stat.S_ISDIR(datos.st_mode):
            try:
                pendientes.extend(entrada.path for entrada in os.scandir(actual))
            except OSError:
                pass
    return total


def borrar(ruta, fallas):
    """Borra un archivo o una carpeta entera. Lo que no se pudo borrar queda en fallas."""
    try:
        datos = os.lstat(ruta)
    except FileNotFoundError:
        return
    except OSError:
        fallas.append(ruta)
        return
    if not stat.S_ISDIR(datos.st_mode):
        try:
            os.unlink(ruta)
        except OSError:
            fallas.append(ruta)
        return
    # Una carpeta propia sin permisos —la de trabajo de overlay suele quedar en 000— se
    # abre antes de entrar.
    if datos.st_uid == os.getuid() and datos.st_mode & 0o700 != 0o700:
        try:
            os.chmod(ruta, datos.st_mode | 0o700)
        except OSError:
            pass
    try:
        entradas = [entrada.path for entrada in os.scandir(ruta)]
    except OSError:
        fallas.append(ruta)
        return
    for entrada in entradas:
        borrar(entrada, fallas)
    try:
        os.rmdir(ruta)
    except OSError:
        fallas.append(ruta)


def podman_trabajando(raiz, por_omision):
    """Si hay algun proceso de podman de este usuario trabajando ahora con este almacen.

    Usa este almacen el proceso que lo nombra en su linea de comando —conmon nombra la
    carpeta de su contenedor—, o el que no nombra ninguno cuando este es el de siempre.
    """
    mio = os.getuid()
    for proceso in os.listdir("/proc"):
        if not proceso.isdigit():
            continue
        try:
            if os.stat("/proc/" + proceso).st_uid != mio:
                continue
            with open("/proc/" + proceso + "/comm") as archivo:
                if archivo.read().strip() not in PROCESOS_DE_PODMAN:
                    continue
            with open("/proc/" + proceso + "/cmdline", "rb") as archivo:
                partes = archivo.read().decode("utf-8", "replace").split("\0")
        except OSError:
            continue
        if any(raiz in parte for parte in partes):
            return True
        nombra_otro = any(parte == "--root" or parte.startswith("--root=") for parte in partes)
        if raiz == por_omision and not nombra_otro:
            return True
    return False


def gb(bytes_):
    return "{:.2f} GB".format(bytes_ / 1024 ** 3).replace(".", ",")


def main():
    por_omision = os.path.abspath(os.path.expanduser("~/.local/share/containers/storage"))
    pedido = argparse.ArgumentParser(description="Borra las capas de las imagenes viejas de podman.")
    pedido.add_argument("--borrar", action="store_true", help="borrar de verdad; sin esto solo muestra")
    pedido.add_argument(
        "--raiz",
        default=por_omision,
        help="donde guarda podman sus imagenes (por omision, el de este usuario)",
    )
    argumentos = pedido.parse_args()
    raiz = os.path.abspath(argumentos.raiz)

    capas = leer(os.path.join(raiz, "overlay-layers", "layers.json"))
    capas += leer(os.path.join(raiz, "overlay-layers", "volatile-layers.json"))
    imagenes = leer(os.path.join(raiz, "overlay-images", "images.json"))
    contenedores = leer(os.path.join(raiz, "overlay-containers", "containers.json"))
    contenedores += leer(os.path.join(raiz, "overlay-containers", "volatile-containers.json"))
    if not capas or not imagenes:
        sys.exit("No se encontro el indice de podman en " + raiz + ". No se borro nada.")

    padre = {capa["id"]: capa.get("parent", "") for capa in capas}

    def con_las_de_abajo(capa):
        cadena = []
        while capa and capa not in cadena:
            cadena.append(capa)
            capa = padre.get(capa, "")
        return cadena

    # Lo que se usa: toda imagen con nombre, toda imagen de un contenedor y todo
    # contenedor, cada uno con sus capas hasta la base.
    de_contenedores = {contenedor.get("image", "") for contenedor in contenedores}
    usadas = set()
    con_nombre = []
    for imagen in imagenes:
        if imagen.get("names") or imagen["id"] in de_contenedores:
            for capa in [imagen.get("layer", "")] + list(imagen.get("mapped-layers") or []):
                usadas.update(con_las_de_abajo(capa))
        if imagen.get("names"):
            con_nombre.extend(imagen["names"])
    for contenedor in contenedores:
        usadas.update(con_las_de_abajo(contenedor.get("layer", "")))

    carpeta = os.path.join(raiz, "overlay")
    en_disco = sorted(nombre for nombre in os.listdir(carpeta) if ID_DE_CAPA.match(nombre))
    sobran = [capa for capa in en_disco if capa in padre and capa not in usadas]
    desconocidas = [capa for capa in en_disco if capa not in padre]

    print("Imagenes con nombre que se conservan:")
    for nombre in sorted(con_nombre):
        print("  " + nombre)
    print("Contenedores que se conservan: {}".format(len(contenedores)))
    print("Volumenes: no se tocan.")
    print()
    # Lo que se imprime va sin tildes ni simbolos: en parra la terminal puede no estar en
    # UTF-8, y un caracter que no sabe escribir detiene el programa.
    print("Capas en disco: {}, las usa alguien: {}, de imagenes viejas: {}".format(
        len(en_disco), len([capa for capa in en_disco if capa in usadas]), len(sobran)))

    pesos = {capa: peso(os.path.join(carpeta, capa)) for capa in sobran}
    print("Lo que ocupan las capas de imagenes viejas: " + gb(sum(pesos.values())))
    if desconocidas:
        print("Carpetas que el indice no conoce, y que no se borran: {} ({})".format(
            len(desconocidas), gb(sum(peso(os.path.join(carpeta, capa)) for capa in desconocidas))))

    if not argumentos.borrar:
        print()
        print("No se borro nada. Para borrar, vuelve a correrlo con --borrar.")
        return
    if not sobran:
        print("No hay nada que borrar.")
        return
    if podman_trabajando(raiz, por_omision):
        sys.exit("Podman esta corriendo. Mejor usa `podman image prune -f`, que si puede. No se borro nada.")

    fallas = []
    for capa in sorted(sobran, key=lambda capa: -pesos[capa]):
        for parte in CONTENIDO_DE_UNA_CAPA:
            borrar(os.path.join(carpeta, capa, parte), fallas)
    quedan = sum(peso(os.path.join(carpeta, capa)) for capa in sobran)
    print()
    print("Se liberaron " + gb(sum(pesos.values()) - quedan) + ".")
    if fallas:
        print("No se pudieron borrar {} archivos o carpetas; podman los borra despues.".format(len(fallas)))
    print("Ahora: `quota -s` para ver el espacio, y `podman image prune -f` para que podman")
    print("termine de limpiar su indice.")


if __name__ == "__main__":
    main()
