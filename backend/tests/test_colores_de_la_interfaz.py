# Los colores de la interfaz que dicen algo (frontend/src/estilos; docs/TEMAS.md).
#
# Cada color dice siempre lo mismo. El rojo de Bajo es del estado de un indicador y del
# compromiso que no se cumplio; un error va en su propio color, --error, para que no se lea
# como una cifra mala. Estas pruebas revisan que el rojo no se use en otra regla, que cada
# tema traiga el color de los errores y que se lea (RNF06: 4,5:1), y que la columna
# Pendiente del tablero de compromisos tome los colores del tema y no unos fijos.
#
# No usan base ni navegador: leen las hojas de estilos como texto. El contraste se calcula
# como lo pide WCAG 2.1, contra el peor fondo de cada tema: el vidrio de las tarjetas, en
# su extremo mas claro, con blanco puro detras, que es lo mas claro que puede asomar del
# video.

import re
from pathlib import Path

import pytest

ESTILOS = Path(__file__).parents[2] / "frontend" / "src" / "estilos"
HOJAS_DE_LOS_TEMAS = ["oscuro.css", "tema-jinx.css", "tema-navidad.css", "tema-fiestas-patrias.css", "tema-halloween.css"]

# Las unicas reglas que pueden usar el rojo de Bajo: las del estado de un indicador y las
# del compromiso que no se cumplio.
CON_EL_ROJO_DE_BAJO = {
    ".chip.bajo",
    ".inicio-atencion-icono.bajo",
    ".sintesis-tramo.bajo, .sintesis-muestra.bajo",
    ".sintesis-brechas",
    ".tono-no_cumplido",
    "html.oscuro .tono-no_cumplido",
}

# Los errores que hay en pantalla, cada uno con su regla.
LOS_ERRORES = {".barra-error", ".panel-error", ".integridad.alterada", ".chip.falla"}

BLANCO = (255, 255, 255)
# Lo que flota en el diseno oscuro —el panel del recalculo, los menus de acciones— lleva la
# superficie de Medianoche en todos los temas (oscuro.css).
FLOTANTE = (15, 28, 44)

COMENTARIO = re.compile(r"/\*.*?\*/", re.S)
REGLA = re.compile(r"([^{}]+)\{([^{}]*)\}")


def reglas(css):
    """Cada regla de la hoja como (selector, lo que va entre llaves), sin comentarios."""
    for selector, cuerpo in REGLA.findall(COMENTARIO.sub("", css)):
        yield " ".join(selector.split()), cuerpo


def las_que_usan(css, variable):
    return {selector for selector, cuerpo in reglas(css) if f"var({variable}" in cuerpo}


def en_todas_las_hojas(variable):
    usan = set()
    for hoja in ESTILOS.glob("*.css"):
        usan |= las_que_usan(hoja.read_text("utf-8"), variable)
    return usan


def valor(css, variable):
    """El primer valor de la variable en la hoja, que es el del tema: va arriba."""
    encontrado = re.search(rf"(?<![\w-]){re.escape(variable)}:\s*([^;]+);", COMENTARIO.sub("", css))
    assert encontrado, f"la hoja no define {variable}"
    return encontrado.group(1).strip()


def color(texto):
    """#rgb, #rrggbb o rgb(r g b / a%), como (r, g, b) y su opacidad."""
    if texto.startswith("#"):
        cifras = texto[1:]
        if len(cifras) == 3:
            cifras = "".join(cifra * 2 for cifra in cifras)
        return tuple(int(cifras[i : i + 2], 16) for i in (0, 2, 4)), 1.0
    r, g, b, a = re.fullmatch(r"rgb\((\d+) (\d+) (\d+) / (\d+)%\)", texto).groups()
    return (int(r), int(g), int(b)), int(a) / 100


def encima(arriba, abajo):
    """Lo que se ve con un color translucido encima de otro, como lo pinta el navegador."""
    rgb, opacidad = arriba
    return tuple(opacidad * c + (1 - opacidad) * f for c, f in zip(rgb, abajo, strict=True))


def luminancia(rgb):
    def canal(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (canal(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(uno, otro):
    claro, oscuro = sorted((luminancia(uno), luminancia(otro)), reverse=True)
    return (claro + 0.05) / (oscuro + 0.05)


def colores_fijos(cuerpo):
    """Los colores escritos tal cual, que no cambian con el tema."""
    return re.findall(r"#[0-9a-fA-F]{3,8}\b|rgb\(\s*\d+", cuerpo)


def test_el_rojo_de_bajo_es_solo_de_los_estados():
    assert en_todas_las_hojas("--bajo") - CON_EL_ROJO_DE_BAJO == set()


def test_las_que_pueden_usar_el_rojo_lo_siguen_usando():
    """Si una deja de usarlo, sobra en la lista."""
    assert CON_EL_ROJO_DE_BAJO - en_todas_las_hojas("--bajo") == set()


def test_la_alarma_suena_si_un_error_usa_el_rojo_de_bajo():
    """Un caso armado a proposito: la revision tiene que encontrarlo, y no contar un comentario."""
    css = "/* .x { color: var(--bajo); } */\n.chip.bajo {\n  color: var(--bajo);\n}\n.barra-error { color: var(--bajo-bg); }\n"

    assert las_que_usan(css, "--bajo") - CON_EL_ROJO_DE_BAJO == {".barra-error"}


def test_cada_error_usa_el_color_de_los_errores():
    assert LOS_ERRORES - en_todas_las_hojas("--error") == set()


@pytest.mark.parametrize("hoja", HOJAS_DE_LOS_TEMAS)
def test_el_color_de_los_errores_se_lee_en_cada_tema(hoja):
    css = (ESTILOS / hoja).read_text("utf-8")
    error, _ = color(valor(css, "--error"))
    fondo_del_error = color(valor(css, "--error-bg"))
    valor(css, "--error-bd")
    superficie, _ = color(valor(css, "--superficie"))
    vidrio = encima(color(re.search(r"rgb\([^)]*\)", valor(css, "--vidrio")).group()), BLANCO)
    # El chip «Alterada»: su fondo va sobre el de la caja, que va sobre la tarjeta.
    chip_en_la_caja = encima(fondo_del_error, encima(fondo_del_error, vidrio))

    assert contraste(error, superficie) >= 4.5, "en los menus de la barra"
    assert contraste(error, FLOTANTE) >= 4.5, "en el panel del recalculo"
    assert contraste(error, chip_en_la_caja) >= 4.5, "en el chip de una bitacora alterada"


def test_el_color_de_los_errores_se_lee_en_el_diseno_claro():
    css = (ESTILOS / "base.css").read_text("utf-8")
    error, _ = color(valor(css, "--error"))
    for fondo in ("--superficie", "--fondo", "--error-bg"):
        assert contraste(error, color(valor(css, fondo))[0]) >= 4.5, fondo


def test_la_cuenta_de_contraste_es_la_de_wcag():
    """Los extremos de la escala y una cifra conocida: el gris #767676 sobre blanco da 4,54."""
    assert contraste((0, 0, 0), BLANCO) == pytest.approx(21)
    assert contraste(BLANCO, BLANCO) == pytest.approx(1)
    assert contraste((0x76, 0x76, 0x76), BLANCO) == pytest.approx(4.54, abs=0.01)


def test_la_columna_pendiente_toma_los_colores_del_tema():
    css = (ESTILOS / "oscuro.css").read_text("utf-8")
    cuerpo = dict(reglas(css))["html.oscuro .tono-pendiente"]

    assert colores_fijos(cuerpo) == []


def test_la_alarma_suena_con_un_color_fijo():
    cuerpo = "--tono: #6dbdff; --tono-fondo: rgb(62 166 255 / 6%); --tono-borde: rgb(var(--luz-clara, 143 211 255) / 22%);"

    assert colores_fijos(cuerpo) == ["#6dbdff", "rgb(62"]
