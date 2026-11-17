# Temas de KRISHNA

Medianoche, Jinx, Navidad y Fiestas Patrias están aplicados desde la v0.1.48, y Halloween desde la
v0.1.51. Lo que dice **por decidir** todavía no
está acordado.

Un tema cambia el aspecto de KRISHNA: sus colores y su fondo. No cambia qué se muestra, dónde
va cada cosa ni lo que dice cada pantalla.

## Qué trae cada tema

| Parte | Qué es |
|---|---|
| Nombre | El que aparece en la lista de temas |
| Fondo | Un video corto en bucle, sin sonido, con su primer cuadro como imagen. También puede ser solo una imagen. Los archivos se llaman `fondo-paleta{n}` |
| Cinco colores principales | Fondo, tarjetas, botón principal, acento y texto. Son la muestra que se ve en la lista |
| Colores derivados | Texto medio y tenue, bordes, y los menús y ventanas que flotan |
| Estados del indicador | Cumplido, en rango, riesgo, bajo y sin dato. Siempre van con su etiqueta y su glifo, nunca solo con el color |
| Gráficos | Sube y baja, y seis colores para comparar varios años |

**Cuántos colores.** Se eligen 16: cinco principales, cinco de estado y seis de gráficos. Los
dos primeros de gráficos sirven también para sube y baja. El código usa unos 40, pero los otros
24 salen de esos 16: tonos más suaves, bordes, transparencias, y el fondo y el borde de cada
estado.

**Lo que no cambia entre temas.** Cada estado tiene el mismo tono en todos los temas: turquesa
para cumplido, verde para en rango, ámbar para riesgo, rojo para bajo y gris para sin dato. Sube
y baja son siempre azul y violeta, que no son de ningún estado: subir no es bueno ni malo
mientras no haya una meta, y en varios indicadores subir es lo malo. Así, al cambiar de tema,
cada color sigue diciendo lo mismo.

**Los errores tienen su propio color.** Lo que no resultó —el enlace para cambiar la contraseña
que no se pudo mandar, un recálculo que falló, una bitácora alterada— va en magenta, `#ff8aff`,
el mismo en todos los temas (`--error`, con su fondo `--error-bg` y su borde `--error-bd`). No es
un estado: el rojo queda para Bajo lo esperado y el compromiso que no se cumplió, y un error en
rojo se leería como una cifra mala. Lo más justo es el chip «Alterada» de la bitácora, que va
sobre su fondo dos veces; contra el punto más claro de cada video queda en 4,93:1 en
Medianoche, 5,14 en Jinx, 5,27 en Navidad, 5,21 en Fiestas Patrias y 5,18 en Halloween.

**Contraste (RNF06).** Todo texto queda sobre 4,5:1, medido contra lo que de verdad queda
detrás en ese tema: en un tema oscuro, contra el punto más claro de su fondo; en uno claro,
contra el más oscuro. Las líneas de los gráficos, sobre 3:1. Un tema que no pasa no se publica.

## Cómo se elige

- Un botón de paleta en la esquina de abajo a la derecha de la entrada, de la verificación del
  código y de la página del enlace del correo (`partes/ElegirTema.tsx`).
- Al hacerle clic se abre hacia arriba la lista de temas, cada uno con su nombre y, al lado,
  una miniatura de su fondo. El que está puesto va marcado.
- Al elegir uno, la tarjeta se cierra hasta quedar en una línea de luz, el tema cambia en ese
  momento y la tarjeta se vuelve a proyectar con los colores y el fondo nuevos. Con «menos
  movimiento» en el sistema, cambia de inmediato. La lista queda abierta para comparar; se
  cierra con el mismo botón, tocando afuera o con Escape.
- Queda guardado en ese navegador (`temas/temas.ts`). La primera vez se ve el Tema 1.

**Cómo está hecho.** Cada tema enciende sus colores con el atributo `data-tema` de `<html>`.
Las hojas usan variables con el azul de Medianoche de respaldo, así que Medianoche no define
nada y cada tema nuevo define solo sus variables, en su propia hoja, como
`estilos/tema-jinx.css`.

## Tema 1 · Medianoche (el actual)

Azul luminoso sobre un azul casi negro, con tarjetas de vidrio oscuro.

**Fondo:** `frontend/src/imagenes/fondo-paleta1.mp4`, ondas de luz azul que se mueven lento
sobre un azul casi negro, con estrellas. Su primer cuadro es `fondo-paleta1.jpg`.

| Principal | Color |
|---|---|
| Fondo | `#050b14` |
| Tarjetas | `#14253c` a `#080f1b`, vidrio al 90 % |
| Botón principal | `#2470d6` a `#1655b3`, texto blanco |
| Acento | `#6dbdff` |
| Texto | `#eaf4ff` |

En la entrada, el botón es más claro: `#62c4ff` a `#2a98ef`, con texto `#04101c`.

Derivados: texto medio `#b3c4d6`, tenue `#9db0c4`; menús `#0f1c2c` y `#13243a`.

| Estado | Color |
|---|---|
| Cumplido | `#5eead4` |
| En rango | `#86efac` |
| Riesgo | `#fcd34d` |
| Bajo | `#fca5a5` |
| Sin dato | `#b6c3cf` |

Gráficos: sube `#5cb4ff` y baja `#b794f6`. Años: `#5cb4ff`, `#b794f6`, `#2dd4bf`, `#f0abfc`,
`#93c5fd` y `#fbbf24`.

El contraste de este tema se midió contra el video, en la v0.1.47.

## Tema 2 · Jinx

Inspirado en Jinx, de *League of Legends*: el azul de su pelo, el rosa neón y el violeta, sobre
azul noche. Paleta definida el 6 de noviembre de 2026 y reorganizada para que pase el contraste
y cada color siga diciendo lo mismo que en Medianoche.

**Fondo:** `frontend/src/imagenes/fondo-paleta2.mp4`, una pared con grafitis rosados y una X
de luz que late. Su primer cuadro es `fondo-paleta2.jpg`.

**Contra el video.** Este video llega a blanco puro, cinco veces más luminoso que el de
Medianoche. Por eso el vidrio de la entrada tapa el 76 % (Medianoche, 60 %) y las tarjetas de
adentro el 97 % (Medianoche, 90 %). Medido en el peor punto: el gris de la entrada queda en
5,82:1, el rosa del acento sobre una tarjeta en 4,52 y el título, letra grande, en 3,31.

| Principal | Color | Contraste |
|---|---|---|
| Fondo | `#101827` | |
| Tarjetas | `#202c40` | |
| Botón principal | `#00cfff`, con texto `#101827` | 9,62 |
| Acento | `#ff5cad` | Sobre una tarjeta: 4,94 |
| Texto | `#f2f7ff` | Sobre una tarjeta: 13,05 |

| Estado | Color | Sobre su fondo de estado |
|---|---|---|
| Cumplido | `#24d6a6` | 5,48 |
| En rango | `#8cf08a` | 6,86 |
| Riesgo | `#ffb347` | 5,80 |
| Bajo | `#ff8080` | 4,53 |
| Sin dato | `#a6b0c0` | 4,79 |

Gráficos: sube `#33b5ff` y baja `#b69aff`. Años: `#33b5ff`, `#b69aff`, `#ff5cad`, `#ffcb66`,
`#31d5b0` y `#7487ff`, todos sobre 4,4:1 contra una tarjeta.

**Qué cambió de la paleta original, y por qué**

| Color | Antes | Ahora | Por qué |
|---|---|---|---|
| Acento | `#f02d91` | `#ff5cad` | Como texto sobre una tarjeta quedaba en 3,67 |
| Texto del botón | blanco | `#101827` | Con texto blanco, el cian no se lee: 1,85 |
| En rango | `#48b9ff` | `#8cf08a` | Verde, como en Medianoche; el azul queda para sube |
| Bajo | `#ff5478` | `#ff8080` | Quedaba en 3,83 y se parecía al rosa del acento |
| Sin dato | `#8490a5` | `#a6b0c0` | Quedaba en 3,50 |
| Sube y año 1 | `#00d9ff` | `#33b5ff` | Más azul, para no confundirse con Cumplido |
| Baja y año 2 | `#f02d91` | `#b69aff` | Una bajada en rosa se leía como «bajo lo esperado» |
| Año 3 | `#b69aff` | `#ff5cad` | El violeta pasó a baja; el rosa queda como un año |

Se mantienen el fondo, las tarjetas, el botón cian, el texto, Cumplido, Riesgo y los años 4 a 6.

## Tema 3 · Navidad

Noche de pino, el dorado de las luces y blanco nieve. Paleta del 6 de noviembre de 2026; el
nombre es provisorio.

**Fondo:** `frontend/src/imagenes/fondo-paleta3.mp4`, un bosque de pinos nevado de noche, con
el árbol iluminado y nieve que cae. Su primer cuadro es `fondo-paleta3.jpg`.

**Contra el video.** La nieve iluminada y la estrella llegan a blanco puro. El vidrio de la
entrada tapa el 76 % y las tarjetas de adentro el 94 %. Medido en el peor punto: el gris de la
entrada queda en 5,51:1, el dorado del título en 4,58 y Bajo, sobre una tarjeta,
en 5,11.

**El rojo y el verde, fuera de los datos.** Son los colores de la Navidad y también los de dos
estados: rojo es Bajo y verde es En rango. Por eso el rojo y el verde navideños van solo en el
video, y todo lo demás —título, botones, acento, luces y gráficos— es dorado.
El dorado del acento queda cerca del naranjo de Riesgo, pero más pálido y amarillo.

| Principal | Color | Contraste |
|---|---|---|
| Fondo | `#0c1a14` | |
| Tarjetas | `#16291f` | |
| Botón principal | `#e8b13a`, con texto `#0c1a14` | 9,19 |
| Acento | `#f4cf6b` | Sobre una tarjeta: 10,20 |
| Texto | `#f7f4ea` | Sobre una tarjeta: 13,92 |

| Estado | Color | Sobre su fondo de estado |
|---|---|---|
| Cumplido | `#3ddcb8` | 6,29 |
| En rango | `#8fe388` | 6,82 |
| Riesgo | `#ff9a3c` | 5,51 |
| Bajo | `#ff7b7b` | 4,86 |
| Sin dato | `#a8b5ad` | 5,35 |

Gráficos: sube `#7cc4ff`, azul hielo, y baja `#b9a2ff`, violeta. Años: `#7cc4ff`, `#b9a2ff`,
`#f4cf6b` (dorado), `#f48fd6` (rosa baya), `#e0a070` (canela) y `#e3e9ef` (plata), todos
sobre 6,8:1 contra una tarjeta.

## Tema 4 · Fiestas Patrias

El azul de la bandera, el blanco de la estrella y el cielo de septiembre. Paleta del 6 de
noviembre de 2026.

**Fondo:** `frontend/src/imagenes/fondo-paleta4.mp4`, una fonda al atardecer con la bandera, la
cordillera, una chupalla, una manta y un volantín. Su primer cuadro es `fondo-paleta4.jpg`.

**Contra el video.** Es el fondo más claro de todos: el blanco de la bandera llega a blanco
puro. El vidrio de la entrada tapa el 84 % y las tarjetas de adentro el 94 %. Medido en el peor
punto: el gris de la entrada queda en 6,17:1, el rojo del título en 3,24 (letra grande) y Bajo,
sobre una tarjeta, en 5,12.

**El rojo, fuera de los datos.** El rojo de la bandera es también el de Bajo. Por eso va solo en
el título y en el video; los botones son blancos, como la estrella, y el acento, las luces y los
gráficos son azul cielo.

| Principal | Color | Contraste |
|---|---|---|
| Fondo | `#0b1433` | |
| Tarjetas | `#15204a` | |
| Botón principal | `#f4f6fb`, con texto `#0b1433` | 16,71 |
| Acento | `#8fbaff` | Sobre una tarjeta: 7,95 |
| Texto | `#f2f5fc` | Sobre una tarjeta: 14,39 |

| Estado | Color | Sobre su fondo de estado |
|---|---|---|
| Cumplido | `#3dd6c0` | 6,34 |
| En rango | `#8ee08f` | 7,02 |
| Riesgo | `#ffb547` | 6,66 |
| Bajo | `#ff7676` | 4,88 |
| Sin dato | `#a9b3c9` | 5,58 |

Gráficos: sube `#8fbaff`, azul cielo, y baja `#b8a3ff`, violeta. Años: `#8fbaff`, `#b8a3ff`,
`#e6ebf5` (plata), `#e8c37a` (chupalla), `#f27fb0` (copihue) y `#5fd3e0` (volantín), todos
sobre 6,3:1 contra una tarjeta.

## Tema 5 · Halloween

Noche morada, naranja calabaza y blanco hueso. Paleta del 6 de noviembre de 2026.

**Fondo:** `frontend/src/imagenes/fondo-paleta5.mp4`, un camino con niebla hacia un castillo,
con la luna, un farol, un gato blanco y calabazas encendidas. Su primer cuadro es
`fondo-paleta5.jpg`.

**Contra el video.** Es el fondo más oscuro después de Medianoche: lo más claro, desenfocado, es
la luna entre las nubes. El vidrio de la entrada tapa el 70 % y las tarjetas de adentro el 90 %,
como en Medianoche. Medido en el peor punto: el gris de la entrada queda en 6,00:1, el naranja
del título en 3,72 (letra grande) y Bajo, sobre una tarjeta, en 4,85.

**El naranja y el morado, sin confundirse con los datos.** El naranja de Halloween se parece a
Riesgo y el morado es el color de baja. Por eso el morado queda en el fondo y las tarjetas, muy
oscuro, y baja conserva su violeta; el naranja es el acento y Riesgo va en amarillo, como en
Medianoche. El acento y Riesgo quedan tan separados como el dorado y Riesgo en Navidad.

| Principal | Color | Contraste |
|---|---|---|
| Fondo | `#0f0a17` | |
| Tarjetas | `#1c1428` | |
| Botón principal | `#ff8a1f`, con texto `#0f0a17` | 8,28 |
| Acento | `#ff9a3c` | Sobre una tarjeta: 8,42 |
| Texto | `#f4eefb` | Sobre una tarjeta: 15,65 |

| Estado | Color | Sobre su fondo de estado |
|---|---|---|
| Cumplido | `#3ddbc0` | 7,59 |
| En rango | `#9be38a` | 8,33 |
| Riesgo | `#fcd34d` | 8,65 |
| Bajo | `#ff6b6b` | 5,15 |
| Sin dato | `#aea4bf` | 5,76 |

Gráficos: sube `#7ab8ff`, luz de luna, y baja `#c39bff`, violeta. Años: `#7ab8ff`, `#c39bff`,
`#ff9a3c` (calabaza), `#efe6d2` (hueso), `#c6f25a` (baba) y `#ff8fd1` (caramelo), todos sobre
8:1 contra una tarjeta.

## Tema 6 · Claro (por definir)

El mismo vidrio, pero blanco, sobre un fondo claro. Usa los colores del diseño claro anterior
de KRISHNA, que ya estaban medidos, y el mismo botón del Tema 1.

**Fondo:** por decidir. Propuesta: ondas de luz azul suave sobre blanco azulado, como el del
Tema 1 pero de día.

| Principal | Color | Contraste |
|---|---|---|
| Fondo | `#eef4fb` | |
| Tarjetas | `#ffffff`, vidrio | |
| Botón principal | `#2470d6` a `#1655b3` | Texto blanco: 4,81 |
| Acento | `#0e5a9c` | Sobre el fondo: 6,41 |
| Texto | `#16232e` | Sobre el fondo: 14,44 |

Derivados: texto medio `#4a5c6b` (6,25 sobre el fondo) y tenue `#5a6a76` (5,05); bordes
`#dce5ed`. El tenue del diseño anterior, `#63737f`, quedaba en 4,42 sobre este fondo y se
oscureció.

| Estado | Color | Sobre su fondo de estado |
|---|---|---|
| Cumplido | `#0e7c66` | 4,53 |
| En rango | `#2a7a4b` | 4,71 |
| Riesgo | `#a35c00` | 4,67 |
| Bajo | `#c0392b` | 4,75 |
| Sin dato | `#56646f` | 5,52 |

Gráficos: sube `#0e5a9c` y baja `#7c3aed`. Años: `#0e5a9c`, `#8b5cf6`, `#0e7c8f`, `#b45cc9`,
`#3f6fb5` y `#7a5a2e`, todos sobre 3,5:1 contra el fondo.

Estas cifras se midieron contra colores lisos. Cuando el fondo exista, se miden de nuevo
contra él.

## Para agregar un tema

1. Su nombre.
2. Su fondo: un video o una imagen, como `fondo-paleta6.mp4`.
3. Sus cinco colores principales, o una imagen de referencia de donde sacarlos.

Lo demás —derivados, estados y gráficos— sale de eso y se mide antes de publicarlo.

## Por decidir

- [x] Tema 1: «Medianoche».
- [x] Tema 2: «Jinx».
- [x] El fondo de Jinx: `fondo-paleta2.mp4`.
- [x] Jinx: la paleta reorganizada, aplicada en la v0.1.48.
- [x] El botón de los temas va en la esquina de abajo a la derecha de la entrada.
- [ ] El ícono: hoy es una paleta dibujada; se cambia por `paletaIcono.png` cuando esté.
- [ ] Si el botón va también adentro, en la barra de arriba.
- [ ] Dónde se guarda el tema elegido. Hoy, en el navegador. En la cuenta, el tema seguiría a
      la persona en cualquier computador, pero hay que guardarlo en la base.
- [x] Navidad: su fondo, `fondo-paleta3.mp4`, y su paleta, aplicados en la v0.1.48.
- [ ] Navidad: su nombre definitivo.
- [x] Fiestas Patrias: su fondo, `fondo-paleta4.mp4`, y su paleta, aplicados en la v0.1.48.
- [x] Halloween: su fondo, `fondo-paleta5.mp4`, y su paleta, aplicados en la v0.1.51.
- [ ] El Tema 6, claro: su aspecto primero, y después su nombre.
- [ ] Los temas que vengan después.
