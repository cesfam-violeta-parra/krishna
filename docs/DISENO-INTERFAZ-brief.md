# KRISHNA — brief de diseño de interfaz

Documento de entrada para **Claude Design**. Todas las decisiones de diseño están tomadas; no
hay preguntas abiertas. Lo que sigue es contexto, restricciones y dirección.

---

## 0. Dirección vigente desde el 5 de noviembre de 2026

El usuario pidió llevar KRISHNA — Plataforma de Gobernanza de Indicadores para la APS — a la
estética de dos videos de referencia: un tablero de vidrio oscuro y una verificación de código.
Se hizo en la v0.1.46, y **reemplaza lo que este documento dice más abajo sobre el tema claro, el
vidrio, el panel lateral y la pantalla de acceso**. Siguen en pie las reglas innegociables (§2),
el veredicto del corte (§4) y lo que hace cada pantalla (§6), salvo lo que dice la lista que
sigue.

**Lo que quedó histórico.** Estas partes cuentan lo que se pidió o lo que hubo antes, no lo que
hay hoy:

- §1, el alcance: desde el 29 de octubre de 2026 el sistema calcula solo IAAPS; COMGES, Metas
  Sanitarias y PRAPS quedan como trabajo futuro (`docs/TRABAJO-FUTURO.md`).
- §3, la dirección clara: el blanco, el panel, los tokens y la marca sobre el panel quedaron
  atrás en la v0.1.46, y las dos densidades conmutables no se hicieron. Siguen en pie lo que
  significan el rojo, el gris, el violeta, el cian y el magenta, y la regla del contraste.
- §4, los cinco estados con sus colores claros y la palabra «proyectado». El veredicto es el del
  corte, con los estados que el mismo §4 nombra después. La proyección va en gris, más chica y
  con «~»: «Proyección a diciembre» en la ficha y «a dic.» en la lista de la familia, que la
  explica en la «i» de su pie.
- §5, la entrada por rol, el árbol y «No hay barra superior»: todos menos la Unidad de
  Información para la Gestión entran al Inicio, y se navega con la barra de arriba.
- §6.3, la tabla densa y ordenable de la familia: no se hizo; cada fila lleva la cifra al corte,
  su estado con la proyección y el último mes.
- §6.4, las cifras del indicador: manda la del corte, acumulada desde enero y con su estado, que
  no es botón; al lado van cuatro —último mes, contra el anterior, el más alto y el más bajo— y
  las cuatro abren su mes. La de cuántos meses hay cargados se quitó.
- §6.10, los esqueletos de carga: mientras algo llega se ve una línea «Cargando…».

**Lo que falta.**

- Teclado: los menús («Más», el de la persona y el de las acciones del mes) y las pestañas
  (Libros REM, Índice y Plantillas) declaran roles ARIA, pero no se recorren con flechas. El
  buscador mueve la marca con flechas sin ser un combobox, así que el lector de pantalla no dice
  qué opción quedó marcada. Con Tab y Enter todo funciona.
- Avisos: si fallan los meses de un indicador o el estado del corte, la pantalla se queda en
  «Cargando…», sin decir que falló ni ofrecer volver a intentarlo.

**Tema oscuro.** De fondo, un video en bucle de ondas de luz azul sobre un azul casi negro,
con estrellas (`frontend/src/imagenes/fondo-paleta1.mp4`, desde la v0.1.47; antes era un dibujo
quieto de cintas); superficies de vidrio oscuro con un filo claro arriba, texto claro, acentos
en azul luminoso.
Es una capa sobre las hojas de siempre (`estilos/oscuro.css`, clase `oscuro` en `<html>`): casi
todo cambia con redefinir los colores generales, y sin la clase vuelve el diseño anterior.

| | |
|---|---|
| **Texto** | `#eaf4ff`, medio `#b3c4d6`, tenue `#9db0c4` |
| **Azul de acento** | `#6dbdff` para enlaces, líneas y bordes; el botón principal, azul hondo `#2470d6 → #1655b3` para que el blanco pase 4,5:1 |
| **Vidrio** | Degradado `rgb(20 37 60 / 90%) → rgb(8 15 27 / 94%)`, filo `rgb(143 211 255 / 16%)`. **Sin desenfoque en vivo**: el fondo queda quieto y las tarjetas se mueven, y recalcularlo en cada cuadro del scroll pesa en un computador modesto. Lo que flota (menús, ayudas, globos) es opaco |
| **Estados** | Los mismos, con su nombre y su glifo, en tonos claros sobre un fondo apenas teñido: alcanza `#86efac`, bajo lo esperado `#fca5a5`, en riesgo `#fcd34d`, sin dato `#b6c3cf` |
| **Matriz de meses** | La intensidad va de un azul hondo, el valor más bajo, a uno luminoso, el más alto |
| **Movimiento** | Cada pantalla entra de a poco, pieza por pieza. Con `prefers-reduced-motion`, nada; con `prefers-reduced-transparency`, superficies opacas y sin luces |

**El contraste se mide contra el peor fondo posible**: el punto más claro de todos los cuadros
del video asomando detrás del vidrio —desenfocado, en la entrada, que es la única tarjeta que
desenfoca—. En la v0.1.47, 13 vistas de adentro con 2.821 textos y las cuatro pantallas de la
entrada, todo sobre 4,5:1.

**Las «i» de ayuda** se abren mientras el cursor está sobre el círculo y se cierran al salir de
él (con teclado, mientras tienen el foco; en un teléfono, con un toque), y aparecen y desaparecen
como un holograma. **Decisión tomada (6 nov 2026):** se cierran al salir del círculo, por
decisión del usuario, sabiendo que así no se cumple el criterio 1.4.13 de WCAG 2.1 AA (ver §3),
que pide que la ventana siga abierta si el cursor pasa del círculo a ella, por quienes leen con
lupa de pantalla. Es una excepción a AA hecha a conciencia; volver a cumplirlo es dejar 150 ms
para alcanzar a pasar (`partes/Ayuda.tsx`).

**Navegación: una sola barra arriba.** Pegada arriba al hacer scroll: el logotipo (lleva al
Inicio), las secciones del rol en una pastilla —Inicio, Síntesis, Indicadores, Índice, Libros
REM, Compromisos, y en «Más» Metas, Población, Plantillas y Auditoría—, el buscador de
indicadores (tecla `/`) y el menú de la persona, con cambiar la contraseña y cerrar sesión.
**Ya no hay panel lateral ni árbol de indicadores**: con la barra solo repetía lo mismo, y el
recorrido de familias, indicadores y meses lo hacen las pantallas de Indicadores, con sus migas.
El contenido va a todo el ancho.

**Inicio**, donde entran todos menos la Unidad de Información para la Gestión, que sigue
entrando a Libros REM: saludo con el corte que se mira; cuatro indicadores con su última cifra,
cómo se movió y su año en una línea (primero los que quedaron bajo lo esperado); el mes a mes
del que se elija, con barras desde cero y el mes más nuevo encendido; lo que pide atención; un
anillo con los días al próximo corte; IAAPS en el corte, y hasta dónde llegan los datos. Como en
el cuadro síntesis, sin nota del establecimiento.

**Acceso** (v0.1.47, con un tercer video de referencia). Una tarjeta de vidrio sobre el fondo
de luces, con dos esquinas cortadas en diagonal —el corte mide casi un quinto del ancho— y, en
cada corte, un trozo de vidrio suelto. Es una sola pieza (`partes/VidrioCortado.tsx`) para la
entrada, la verificación del código y la página del enlace del correo. Esta tarjeta **sí lleva
desenfoque en vivo**: la pantalla no hace scroll, así que no cuesta.

- **Entrar** tiene de título solo «KRISHNA», en el azul de la luz, y debajo «Cuadro de Mando
  Integral», por decisión del usuario (6 nov 2026). Ojo para la defensa: ese es también
  el nombre de un método de gestión (Kaplan y Norton) que pondera indicadores por objetivos
  estratégicos, y `docs/NOMBRE-DEL-SISTEMA.md` dice que KRISHNA no pondera ni evalúa. Campos con ícono —persona, candado, sobre— y la contraseña con un
  ojo para verla; «¿Olvidaste tu contraseña?» a la derecha, bajo los campos; un botón azul claro
  con texto oscuro y una flecha, que se enciende cuando ya no falta nada; abajo, «¿Problemas para
  entrar?» con su «i». Sin logotipo dentro de la tarjeta.
- **Entrar y pedir el enlace son dos caras de la misma tarjeta**, apiladas: la tarjeta toma el
  alto de la más larga y no cambia de tamaño. El paso de una a otra está medido cuadro a cuadro
  en el video y escrito como una sola línea de tiempo (`estilos/vidrio-cortado.css`): lo de
  adentro se va desenfocándose (0–160 ms); los trozos se encienden y viajan en diagonal al
  centro (20–540 ms, lento al salir y al llegar); juntos son un cuadrado partido, del que salen
  dos anillos de luz (610 y 700 ms); se parte con un destello y los trozos vuelven, con un
  brillo al llegar (730–1.100 ms); lo nuevo aparece de arriba hacia abajo (780–1.360 ms). El
  paso al código de la app es el mismo cambio entre dos pantallas: una se va con los trozos
  juntos y la otra llega con ellos. Al abrir la página, la tarjeta se proyecta como un
  holograma: nace de una línea de luz al medio, se abre a lo alto con barrido y parpadeo
  (820 ms) y lo de adentro aparece después; ningún campo toma el foco. Con
  `prefers-reduced-motion`, todo es inmediato.
- **La tarjeta se inclina hacia el cursor** (hasta 7°, el lado del cursor se acerca, con un
  seguimiento suave) y **dos luces recorren su borde** como cometas, una vuelta cada 10 s. Sin
  foco en ningún campo al abrir; al cambiar de cara el foco va al título.
- **El código de la app** se escribe en seis casillas que, al completarse, forman una grilla, se
  conectan con líneas, se funden en un núcleo y estallan en un visto **verde**, o vuelven a su
  fila y tiemblan si el código no sirve. El verde del visto no es el de un indicador: en esa
  pantalla no hay indicadores.
- **No se tomó del video** lo que KRISHNA no tiene: entrar con Google o Apple, crear una cuenta
  —las crea el administrador— ni «Recordarme».
- **El contraste de la entrada se mide con el fondo desenfocado**, que es lo que de verdad queda
  detrás del vidrio: las luces desenfocadas como las ve la tarjeta, en su punto más claro, en
  pantallas de 375 a 2.560 px, bajo el relleno en su parte más clara. Todo sobre 4,5:1. Donde no
  hay desenfoque —un navegador que no lo hace, o menos transparencia pedida— el vidrio va opaco.

---

## 1. Qué es el producto

**KRISHNA — Plataforma de Gobernanza de Indicadores para la Atención Primaria de Salud**, para
el CESFAM Violeta Parra de Chillán, establecimiento público dependiente del Servicio de Salud
Ñuble, en Chile.

### El problema

El establecimiento debe responder a diez familias de indicadores con distintos evaluadores,
períodos de corte y consecuencias — algunas comprometen presupuesto, otras condicionan
certificaciones. Hoy esa información se produce a mano, dispersa entre jefaturas y referentes de
programa que llevan planillas personales. Llega tarde, no se puede reconstruir y nadie tiene la
vista completa. La consecuencia es una gestión reactiva: la atención directiva va donde apareció
el reclamo, no donde está la brecha mayor.

### Qué hace el sistema

```
Libros Excel (REM)  →  almacenamiento  →  validación  →  cálculo  →  dashboard
   series A, P,        capa cruda        contratos de   motor con    indicadores,
   BS y D              inmutable         esquema        linaje       métricas y
                                                                     trazabilidad
```

El **REM** (Resumen Estadístico Mensual) es el instrumento oficial obligatorio de la red pública
chilena: libros Excel de varias hojas, con encabezados jerárquicos y celdas combinadas, donde se
consolida toda la producción asistencial del mes. Hoy se cargan a mano; el sistema los ingiere,
los valida contra un contrato de esquema, los conserva inmutables y calcula los indicadores.

Lo distintivo: **cualquier cifra publicada se puede reconstruir hasta la celda exacta del
formulario de origen** — serie, hoja, sección, fila, columna y período.

### La promesa

No es exactitud. Es **reproducibilidad, trazabilidad y oportunidad**. El sistema no produce
mejores números que los actuales: produce los mismos, verificables, y antes del corte de
evaluación, cuando todavía se puede hacer algo.

### Trayectoria

La arquitectura separa la fuente de ingesta del motor de cálculo, de modo que la carga manual de
Excel pueda sustituirse por integración directa contra la ficha clínica electrónica sin
rediseñar nada aguas abajo. El horizonte declarado es escalar de un establecimiento a la red del
Servicio de Salud, y ocupar la capa de gobernanza sobre los sistemas clínicos existentes. **El
diseño debe estar preparado para eso sin exhibirlo todavía.**

### Alcance del producto mínimo viable

Cuatro familias de indicadores: **IAAPS, COMGES, Metas Sanitarias y PRAPS**.

### Usuarios

| Rol | Qué hace |
|---|---|
| **Dirección y Comité Directivo** | Ven el cuadro síntesis: estado de las familias, brechas mayores, proximidad del corte. Deciden dónde intervenir |
| **Subdirecciones** | Ven los indicadores de su ámbito, registran compromisos de gestión |
| **Referentes de programa** | Revisan sus indicadores, verifican la definición aplicada, explican discrepancias |
| **U. Información para la Gestión** | Carga los libros REM y resuelve observaciones de validación. Hoy está saturada |
| **U. Gestión Estratégica** | Administra el catálogo de definiciones. **Perfil no técnico, una sola persona.** Si no puede operarlo sola, el sistema se abandona |
| **Administrador** | Usuarios, roles, unidades y alcances |

---

## 2. Reglas innegociables

No son preferencias. Salen de la especificación del proyecto y varias son requisitos formales.

1. **Ninguna cifra aparece sola.** Siempre con su denominador y su período.
2. **Procedencia visible sin interacción.** Fuente y fecha de cálculo se ven sin hacer clic.
3. **El color nunca es el único canal de estado.** Siempre con etiqueta textual y forma.
4. **Una proyección jamás se ve como un valor observado.**
5. **Un indicador sin fuente disponible se muestra como «no calculable», con la causa.** Nunca
   como cero, nunca imputado.
6. **No existe un índice global agregado.** Las familias no son conmensurables entre sí. No hay
   puntaje único del establecimiento y no debe inventarse uno.
7. **No hay vistas por profesional individual.** El sistema audita procesos, no personas.
8. **Lenguaje de proceso, no de desempeño.** Nada de «ranking», «score» ni «cumplimiento del
   funcionario». El riesgo de uso punitivo está identificado y esta es su mitigación.
9. **Barras ordenadas y series temporales**, nunca gráficos circulares.
10. **Todo valor publicado se reconstruye** hasta la celda de origen.

---

## 3. Dirección visual: azul, blanco y rojo (anterior a la v0.1.46; ver §0)

La dirección es **limpia e institucional, reconocible como de un servicio de salud**. Reemplaza
a la primera dirección, «selva con niebla», que se descartó en septiembre de 2026.

### Un color, un significado

| Color | Rol |
|---|---|
| **Azul** | Identidad y navegación: panel lateral, títulos, acentos y botones |
| **Blanco** | Las superficies donde viven las cifras: tarjetas, fichas y tablas |
| **Rojo** | **Solo** el estado «bajo lo esperado» de un indicador y el compromiso que no se cumplió. Nunca decoración ni color de marca |
| **Gris** | «No calculable». La falta de dato no es un error del establecimiento |
| **Violeta** | Un tramo de serie que **baja**, frente al azul del que sube. Dirección, no estado |
| **Cian** | El compromiso cumplido, en el tablero de compromisos, junto al azul de Pendiente y el rojo de No se cumplió. No es verde porque el verde dice que un indicador alcanzó su meta, y cumplir un compromiso no lo asegura |
| **Magenta** | Los avisos de una línea que no resultaron —el enlace para cambiar la contraseña, un recálculo— y la bitácora alterada (`--error`). No es un estado y nunca se usa para una cifra. Las notas que dicen por qué no se pudo traer o guardar algo siguen en el gris de `.nota-rechazo`, como un libro rechazado (§6.6) |

Si el rojo fuera también color de marca, un chip rojo y una barra roja significarían cosas
distintas y nadie sabría cuál mirar.

**El ícono es la excepción, y es deliberada.** Lleva verde en sus hojas, y el verde significa
«en rango» en toda la aplicación. Un ícono de marca no es un estado: no aparece junto a una
cifra, no cambia nunca y está siempre en el mismo lugar —la pestaña del navegador y la esquina
del panel—, así que no se puede confundir con el estado de nada. Fuera de ahí, el verde sigue
reservado.

El violeta de la dirección existe justamente por esa regla: un gráfico que pinta las subidas
de verde y las bajadas de rojo estaría diciendo que subir es bueno, y en varios indicadores
subir es lo malo. La dirección es un hecho —la resta entre dos cifras publicadas—; el estado
es un juicio que necesita una meta. Donde se usa va siempre con su leyenda, y la flecha dice
lo mismo sin depender del color.

### El panel lateral (ya no existe desde la v0.1.46; ver §0)

- **Flota.** No se pega a los bordes de la ventana: se separa de ellos y el fondo de la página
  se ve alrededor, lo que le da el aire y deja que sus esquinas se redondeen. El contenido se
  recorta con esas esquinas, o se sale por ellas.
- **Abrir y cerrar se mueve**, en 320 ms y con una curva pareja: acelera al salir y frena al
  llegar. Lo que se anima es **la columna de la grilla**, no el ancho del panel: el panel es una
  celda de esa grilla, y ahí el navegador no anima el ancho de la celda. Arrastrar el borde no
  lleva transición, o el ancho se arrastra atrás del dedo.
- **Los controles del panel van al pie**, separados de lo que navega y en el mismo sitio en los
  dos estados, para que no se muevan de lugar al abrir y cerrar. Lo que manda sobre el panel no
  se mezcla con lo que lleva a una pantalla.

### La marca

- **Desplegado va el logotipo completo; colapsado, solo el ícono.** El ícono va además en la
  pestaña del navegador.
- **El logotipo va directo sobre el panel, sin fondo propio.** Se usa la versión dibujada para
  fondo oscuro —trazo claro y resplandor—, que es la que corresponde: la de tinta azul es para
  fondo claro y sobre el panel habría que ponerle una banda blanca detrás. La regla general es
  esa, y vale para cualquier marca que llegue después: **se elige la versión que corresponde al
  fondo, no se recolorea la que hay**.
- **El ícono con resplandor va también en los lugares chicos** —la pestaña del navegador y el
  panel colapsado—, y se dibuja algo más grande que el plano, porque el resplandor ocupa parte de
  la caja y el cuadrado queda más chico de lo que mide la imagen. No necesita el borde claro que
  sí necesitaba el plano: su propio resplandor lo despega del panel.
- **El ícono no necesita placa**: trae su propio cuadrado azul. Como es del mismo azul del panel,
  lleva un borde claro apenas marcado para no fundirse con el fondo.
- **La bajada va escrita debajo**, siempre con el nombre canónico de `NOMBRE-DEL-SISTEMA.md`:
  «Plataforma de Gobernanza de Indicadores para la APS».

### Tokens

| Token | Valor | Uso |
|---|---|---|
| `--azul` | `#0e5a9c` | Acentos, botones y rótulos |
| `--azul-oscuro` | `#0a4275` | Inicio del degradado del panel lateral y cifras principales |
| `--azul-profundo` | `#062a4a` | Final del degradado del panel lateral |
| `--azul-claro` | `#e8f1f9` | Notas y chips neutros |
| `--azul-borde` | `#c4dbef` | Bordes de elementos azules |
| `--fondo` | `#f4f7fa` | Fondo de la aplicación |
| `--superficie` | `#ffffff` | Tarjetas, fichas y tablas |
| `--borde` | `#dce5ed` | Bordes de tarjetas |
| `--texto` | `#16232e` | Texto principal |
| `--texto-medio` | `#4a5c6b` | Texto secundario |
| `--texto-tenue` | `#63737f` | Rótulos y fechas |
| `--direccion-sube` | `#0e5a9c` | El tramo de una serie que sube |
| `--direccion-baja` | `#7c3aed` | El tramo de una serie que baja |

Los colores de los estados están en la sección 4, y los de las familias en la sección 5.

### La regla del contraste

Texto, cifras, chips y controles cumplen **4,5:1 sin excepción** (RNF06). Íconos y demás
elementos gráficos, **3:1**. El contraste se mide, no se estima a ojo: en la primera versión de
esta paleta, el texto tenue y el chip de «no calculable» no llegaban al mínimo y se corrigieron.

### Resto del sistema

| | |
|---|---|
| **Tema** | Oscuro desde la v0.1.46 (§0). Antes, claro |
| **Tipografía** | Sans neutra moderna (Inter, o la del sistema). **Cifras tabulares obligatorias** |
| **Vidrio** | Oscuro y casi opaco en todas las superficies desde la v0.1.46 (§0); la tarjeta de la entrada, desde la v0.1.47, desenfoca lo de atrás |
| **Movimiento** | Transiciones cortas, de unos 160 ms, al pasar el mouse y al abrir ramas. Respetar `prefers-reduced-motion` |
| **Elevación** | Sombras suaves de baja opacidad. Tres niveles: base, tarjeta y flotante |
| **Radios** | 12 px tarjetas, 8 px controles, 6 px chips |
| **Densidad** | Dos densidades conmutables: cómoda (Dirección) y compacta (referentes y U. Información) |
| **Dispositivos** | Escritorio y tablet. Sin móvil en el MVP |
| **Accesibilidad** | WCAG 2.1 AA: 4,5:1 en texto, teclado completo con foco visible, textos alternativos, nada codificado solo por color |
| **Cifras** | Español de Chile: decimales con coma, miles con punto, fechas `31 ago 2026`, porcentajes con un decimal. Los indicadores IAAPS van con dos decimales, como pide su orientación técnica |

---

## 4. Estados del indicador

Cinco estados. El vocabulario evita «incumplido» y «fallido»: lenguaje de proceso.

**Cumplido · En rango · En riesgo · Bajo lo esperado · No calculable**

Codificación **triple y simultánea**, siempre: color de fondo del chip, **etiqueta textual**, y
una forma o glifo distinto por estado. Orden consistente en toda leyenda.

| Estado | Color | Fondo |
|---|---|---|
| **Cumplido** | verde azulado `#0e7c66` | `#e6f4f0` |
| **En rango** | verde `#2a7a4b` | `#e9f5ee` |
| **En riesgo** | ámbar `#a35c00` | `#fdf3e3` |
| **Bajo lo esperado** | rojo `#c0392b` | `#fcecea` |
| **No calculable** | gris `#56646f` | `#f1f4f7` |

En un indicador, el rojo indica distancia respecto de una meta, jamás falla de una persona, y
nunca se usa como alarma. «No calculable» usa gris neutro y nunca rojo: la falta de dato no es un error del
establecimiento.

**Un solo veredicto por indicador, el del corte** (25 de octubre de 2026). El estado sale del
último corte cerrado: lo acumulado desde enero contra lo esperado a esa fecha, como lo mide la
orientación técnica. Es el mismo en la familia, la ficha, el cuadro síntesis y el índice. La cifra
de un mes se muestra sin veredicto: una tasa al año comparada con un mes siempre quedaba «bajo lo
esperado», y la misma pantalla decía cosas distintas del mismo indicador. Los estados que se usan
son **Alcanza · Bajo lo esperado · A medio cargar · Sin dato · Sin meta · No se evalúa**, más
**No calculable** para el que todavía no tiene fuente.

**Las aclaraciones van en una «i».** Lo que explica cómo se lee una pantalla, un gráfico o un
campo no va escrito bajo el título: va en un círculo con una «i» que abre una ventana flotante al
pasar el mouse, al llegar con el teclado o al tocarlo. A la vista quedan las cifras, los estados,
los botones, los errores y la procedencia (regla 2).

### Proyección frente a valor observado
La distinción más importante del producto. Confundirlas es un riesgo identificado.

**Lo proyectado se ve atenuado.** Lo observado va nítido y con todo su peso; lo proyectado va con
menor peso tipográfico y color atenuado, con trazo punteado en los gráficos y la palabra
**«proyectado»** junto a la cifra, nunca escondida en un tooltip.

---

## 5. Estructura y navegación

**Entrada según rol.** Dirección aterriza en el cuadro síntesis; la U. Información para la
Gestión en las cargas pendientes; un referente en sus indicadores. Cada uno llega donde trabaja.

**Panel lateral en árbol**, sobre un degradado vertical que baja de azul oscuro a azul profundo. Sus
textos se midieron contra el extremo más claro. Así quedó implementado en el incremento 1:

- **Jerarquía:** Indicadores → familia → indicador → período. «Indicadores» es la primera rama y
  también se despliega; las demás secciones se sumarán a su mismo nivel.
- **Dos clics distintos en cada rama.** La flecha de la izquierda es un botón propio y solo
  despliega o contrae; el nombre, al lado, abre esa pantalla en el dashboard. Antes el clic hacía
  las dos cosas a la vez y no se podía recorrer el árbol sin cambiar lo que se estaba mirando. Las cuatro familias del
  MVP aparecen siempre, aunque no tengan indicadores: «Sin indicadores todavía».
- **Un ícono por nivel** (cuadrícula, carpeta, gráfico y calendario) y **un color por familia**: IAAPS celeste
  `#7fc8f8`, COMGES lila `#c3a6ff`, Metas Sanitarias rosado `#f0a6e0` y PRAPS gris azulado
  `#b9c8d8`. Indicadores y períodos heredan el color de su familia. Estos colores nunca significan
  estados, y se eligieron lejos del verde, el ámbar y el rojo.
- **Cada rama muestra cuántos indicadores contiene**, en una pastilla a la derecha.
- **En cada período se ve solo el mes.** La cifra está en la ficha.
- **El período elegido** se marca con fondo suave, una barra blanca a la izquierda y negrita.
- **Parte desplegado en pantallas anchas** (1.100 px o más) y colapsado en las más angostas; si
  alguien lo abre o lo cierra, se recuerda en ese navegador. Colapsado muestra los íconos con su
  nombre al pasar el mouse. En un teléfono se abre encima del contenido y se cierra solo al elegir.
  Al desplegarse, el árbol parte todo cerrado. (Antes partía siempre colapsado: ocho íconos sin
  nombre obligaban a adivinar.)
- **Colapsado**, el ícono de Indicadores abre un **menú flotante** con las familias y su árbol, y la
  lupa despliega el panel con el cursor en el buscador. Al colapsar se borra la búsqueda, para que
  el menú flotante no aparezca filtrado sin razón visible.
- **Desplegado**, el botón para colapsar va junto a la marca, y el ancho se ajusta arrastrando el
  borde derecho o con las flechas del teclado.
- **Buscador** sobre el árbol: filtra y abre lo que coincide, sin distinguir mayúsculas ni tildes.
  Al borrar la búsqueda, todo vuelve a cerrarse. La tecla `/` lo abre desde cualquier parte,
  salvo mientras se escribe en otro campo, y el buscador lo recuerda con una tecla dibujada.
- **Teclado en el árbol:** ↑ y ↓ recorren; → abre una rama o baja a su primer hijo; ← la cierra o
  sube a la rama padre; Inicio y Fin van al primero y al último.
- **Movimiento:** las ramas aparecen con un desvanecido corto al abrirse y desaparecen al instante
  al cerrarse, para que el recorrido con flechas nunca encuentre elementos a medio salir. Con
  `prefers-reduced-motion` no hay animación.
- **Pie** reservado para el usuario y el cierre de sesión, que llegan con el acceso por rol.

Con el acceso por rol se suman las demás secciones: Síntesis · Cargas · Biblioteca · Definiciones
· Auditoría · Administración.

**Jerarquía:** `síntesis → familia → indicador → trazabilidad`, con migas de pan. Así quedó
implementado al cierre del incremento 1:

- **No hay barra superior.** Se diseñó una —migas, selector de período y cuenta regresiva— y se
  construyó cinco veces con distinta forma, pero sin el selector ni la cuenta regresiva, que
  dependen de las metas y los cortes del incremento 2, quedaba como una franja fija que solo
  repetía lo que ya dice el árbol. Se eliminó el 19 de septiembre de 2026.
- **Cada pantalla trae su propio encabezado**, dentro del contenido y no fijo arriba: las migas
  como una línea pequeña, el título grande debajo, y a su lado las acciones de esa pantalla. Se
  va con el scroll, como cualquier otro título.
- **El recorrido es el mismo en el árbol y en el dashboard**, en cuatro pisos: las familias, los
  indicadores de una familia, un indicador con su evolución y sus meses, y un mes con todo su
  detalle. Abrir una rama del árbol abre esa misma pantalla, y las migas suben de piso.
- **La dirección del navegador nombra el piso** —`#/familia/IAAPS`, `#/indicador/IAAPS-3`,
  `#/medicion/903`—, así que el enlace de cualquier pantalla se puede compartir y el botón de
  atrás devuelve al piso anterior, no al mes anterior.
- **El período no es estado global todavía.** Se eligió pantalla por pantalla. El selector
  persistente y la **cuenta regresiva serena** del próximo corte —la promesa del producto hecha
  interfaz: llegar antes— siguen en pie como diseño y llegan con las metas y los cortes del
  incremento 2. El lugar donde vivirán se decidirá entonces, con contenido que justifique el
  espacio.

**Escala preparada pero oculta:** la estructura contempla múltiples establecimientos y el
selector existe en el diseño, pero permanece oculto mientras haya uno solo. Crece sin rediseño.

---

## 6. Las pantallas

### 6.1 Acceso
Diseñado en la v0.1.47: ver «Acceso» en §0.

### 6.2 Cuadro síntesis institucional
La vista de Dirección y del Comité Directivo.

Fila superior de contexto: período, próximo corte con su cuenta regresiva, fecha del último
cálculo. Debajo, **una barra apilada por familia** que muestra cuántos indicadores hay en cada
estado. De un vistazo se ve dónde está el problema, sin inventar una cifra agregada. Al costado,
lista corta de brechas mayores ordenada por magnitud.

**Sin número global. Sin puntaje del establecimiento.**

### 6.3 Familia
**Filas, no tarjetas: aquí se comparan.** Hoy es una lista de una fila por indicador con su
código, su enunciado, la última cifra y su período. Al llegar las metas del incremento 2 crece a
la **tabla densa y ordenable** que sigue: Una fila por indicador con
meta, avance acumulado, brecha, proyección y subdirección responsable, y la barra de avance
contra meta dentro de la propia celda. La meta se marca como una línea vertical; la brecha es el
espacio entre avance y meta, etiquetado en puntos porcentuales. Nunca un número negativo en rojo.

### 6.4 Ficha de indicador
Al cierre del incremento 1 son **dos pantallas**, porque mezclarlas obligaba a repetir la cifra
arriba para no perderla de vista:

- **El indicador** —su enunciado y todo lo que sirve para compararlo consigo mismo—. Es la
  pantalla donde se analiza.
- **El mes**, en dos columnas: a la izquierda el recorrido de trazabilidad, que es largo y se
  explora; a la derecha, fija mientras la izquierda hace scroll, la identidad del mes: el valor
  **con numerador y denominador explícitos como fracción legible**, su procedencia, y el
  historial de reemplazos. Así la cifra acompaña al recorrer las 485 casillas.

Con el incremento 2 se suman, en el indicador, la definición vigente con su año normativo, las
metas por corte y los compromisos de gestión asociados.

**La pantalla del indicador**, como quedó en el incremento 1: una tarjeta de cifras arriba y seis
gráficos debajo, del más mirado al más detallado.

- **Las cifras del indicador entero**, sin filtrar: el último mes, cuánto se movió respecto del
  anterior, el más alto, el más bajo y cuántos meses hay cargados. Resumen el indicador, no un
  dibujo, así que no dependen de ningún filtro. Las cuatro primeras **abren el mes del que
  hablan**; la de cuántos meses hay no abre nada, porque no habla de un mes. Cuando no hay mes
  que abrir, el botón queda apagado.
- **El resplandor de color de un botón sigue al mouse** por encima de él y vuelve a su esquina al
  salir. Decora y no informa —lo que hay que saber está escrito al lado, porque estos colores no
  alcanzan el contraste que exige un dato—, y con el dedo no se mueve, porque ahí el toque ya es
  el clic. Cuando hay varios botones seguidos, solo el principal va encendido en reposo y los
  demás se encienden al apuntarlos: los cuatro encendidos a la vez son un manchón y se quitan el
  suyo entre ellos. Se dibuja como un degradado que llega a transparente dentro de su propia caja
  —un círculo desenfocado deja un canto recto al recortarlo contra el borde— y se mueve con
  `transform`, sin transición: mover el centro del degradado obliga a repintarlo en cada cuadro y
  deja vetas, y la transición lo arrastra atrás del cursor.
- **Todos los meses, todos los años**: una matriz de doce columnas y un año por fila. El color es
  **intensidad, no estado** —sin metas no hay verde ni rojo—, y por eso cada celda lleva además su
  cifra escrita. Los seis pasos del azul están medidos: el peor queda en 4,75:1.
- **Un corte de la matriz, abierto debajo de ella.** El nombre de un mes abre ese mes a lo largo
  de los años; el año de una fila abre ese año mes a mes. Es el mismo dibujo con los ejes
  cambiados. **Abrir otro del mismo lado no cierra el anterior**: se encima, que es para lo que
  sirve. **Los dos lados sí se excluyen**: pinchar un mes cierra los años abiertos y al revés,
  porque con los dos abiertos quedaban dos paneles y no se entendía con cuál se estaba
  trabajando. Cada línea se cierra por su encabezado o por la equis de su fila; la equis del
  título las cierra todas.
  - **Flechas para moverse** solo cuando hay una línea a la vista: con dos o más no hay «la»
    línea que mover. Recorren lo que la matriz esté mostrando, no siempre los doce meses.
  - **El color no puede decir dos cosas.** Con una línea, cada tramo se pinta según su dirección;
    con dos o más, el color dice de qué línea se trata. La leyenda dice cuál de las dos cosas está
    diciendo. El relleno se queda siempre, más claro cuanto más líneas haya; lo que se va con
    varias son las flechas entre puntos y —pasadas las dos— las cifras sobre cada punto.
  - **Detrás de cada punto del eje, su franja**: en una columna, el año entero de su mes más bajo
    al más alto; en una fila, ese mes entre todos los años. Dice si la línea quedó arriba o abajo
    de lo que la rodea. El eje contiene las dos cosas, así que ninguna franja sale cortada.
  - **Al acercarse a un punto** sale una tarjeta con la cifra, la fracción de la que sale
    —numerador ÷ denominador—, cuánto se movió respecto del punto anterior y entre qué cifras
    anduvo su franja. Una guía vertical baja del punto al eje. Las fichas de abajo encienden lo
    mismo al recibir el foco: el teclado lee lo que lee el mouse.
  - **Lo que escucha al mouse es un círculo alrededor del punto**, no la columna entera, y un
    clic ahí mismo abre ese mes.

- **Evolución** entre meses, con el tipo de dibujo a elección: Barras, Puntos y línea, o Tabla.
  Mismo trato que el panel de año tras año: relleno degradado bajo la línea, el dibujo armándose
  de izquierda a derecha, guía punteada, y la tarjeta al acercarse a un mes con su cifra, la
  fracción de la que sale y cuánto se movió respecto del anterior. **Lo que escucha al mouse es
  una banda pegada a la marca** —el alto de la barra, o una banda centrada en el punto—, y esa
  misma banda es el botón que abre la ficha y el que recibe el foco del teclado.
  **Abre en el año corriente**, no en todos: con cuatro años cargados son casi cincuenta meses
  apretados en un gráfico, y lo que se mira a diario es el año en curso. Si el año corriente
  todavía no tiene meses —enero recién empezado, o el libro que no ha llegado—, abre en el
  último que sí los tiene, para no partir con el gráfico vacío.
- **Un año contra otro**, mes contra mes, con los dos años a elección, cada uno con su relleno
  degradado. Aquí lo que escucha al mouse **sí** es la columna del mes entera, a propósito: lo
  que se lee son los dos años en ese mes y la tarjeta muestra los dos con su diferencia;
  acercarse a uno de los puntos dejaría fuera al otro, que es con el que se compara.
- **De un mes al siguiente**: barras que salen de una línea central, hacia arriba si subió, con
  los colores de dirección —azul sube, violeta baja—. El lado al que sale la barra dice lo mismo
  sin depender del color.
- **Las consultas de cada mes**: el numerador sin dividir, que se mueve mucho más que la tasa.
- **Los cortes del año**, agrupados —no acumulados—. La cifra acumulada del corte es un cálculo
  que llega en el incremento 2, y mientras no exista no se dibuja.

**Un filtro por gráfico, no uno de la pantalla.** Cada tarjeta lleva el suyo en su cabecera, con
los grupos que le sirven: años, meses, cortes y los meses sin cifra. Lo que se apaga en uno no
toca a los demás, así uno puede quedar mirando un solo mes mientras el de al lado mira los cuatro
años enteros. El botón dice qué está recortado —«2 años · 3 meses»— y se marca cuando el gráfico
muestra menos que todo, también cuando lo recortó el sistema y no la persona: la evolución abre
diciendo «2026», así nadie confunde un año con la serie completa. Cada grupo se enciende y se apaga entero desde su rótulo, porque los años
se van sumando de a uno cada año y apagarlos de a uno sería una lata; ningún grupo puede quedar
vacío.

**Reglas comunes a todos los dibujos:**

- **Las barras parten siempre en cero.** El eje de una línea se ajusta a los datos para que se
  noten diferencias de centésimas, y la nota al pie lo dice cada vez.
- **Un mes no calculable** se marca con `○`, nunca como cero, y la línea se corta en él.
- **Un movimiento más chico que un centésimo** se escribe «menos de 0,01», no «0,00».
- **El mes abierto** va más oscuro y con un anillo. Un clic en cualquier mes, en cualquier
  gráfico, abre su ficha; mientras llega se sigue viendo la anterior, así la página no salta al
  comienzo.
- **Pasar el mouse por un mes lo resalta en todos los gráficos a la vez**: es la manera de
  seguirlo sin buscarlo a ojo en cada dibujo. En la matriz son dos niveles y dos sentidos: la
  columna del mes y la fila del año se levantan enteras —también al pasar por sus encabezados—,
  y la celda bajo el cursor se levanta más, con un aro que la despega de sus vecinas. El mes
  resaltado se comparte con los demás gráficos; el año se queda en la matriz, que es la única
  que tiene filas.

### 6.5 Trazabilidad
**La pantalla que distingue al producto. Es donde hay que invertir el mejor diseño.**

Recorrido visual descendente:

```
        cifra publicada
              ↓
        fórmula aplicada
              ↓
        celdas de origen
   serie · hoja · sección · fila · columna · período
```

Debe poder mirarla un referente de programa sin formación técnica y entender por qué el número
es ese.

### 6.6 Carga de libros REM
La pantalla de la Unidad de Información para la Gestión.

Zona de arrastre, y **procesamiento por etapas visibles**: leyendo hojas → validando secciones →
calculando indicadores → publicando. Cada etapa se marca al completarse. Convierte una espera
opaca en algo comprensible, y da confianza en un proceso que hoy se hace a mano.

Así quedó en el incremento 1:

- **Zona de arrastre** con su botón para elegir el archivo, y el límite dicho antes de subir:
  serie A, `.xlsm` o `.xlsx`, hasta 25 MB.
- **El resultado en la misma pantalla**: la carga con su mes, cuántas casillas se guardaron, el
  informe de validación por sección y las mediciones calculadas.
- **Un libro rechazado no deja nada** —ni carga ni archivo— y el aviso dice por qué, en gris y no
  en rojo: el rojo sigue reservado para «bajo lo esperado».
- **Falta** el avance por etapas mientras se procesa: hoy la espera se anuncia con una sola línea.

### 6.7 Informe de observaciones
**Dos bloques con la acción al lado.** Arriba, errores bloqueantes agrupados por sección del
formulario, con la celda exacta y qué hay que corregir. Abajo, advertencias plegadas. Debe
entenderse qué impide publicar y qué solo hay que revisar, sin leer un log.

### 6.8 Biblioteca de períodos
Todos los libros cargados por serie y período, con estado de validación, quién los cargó, cuándo
y descarga del original. Refuerza la trazabilidad a nivel de archivo, no solo de celda, y
sostiene una eventual auditoría.

### 6.9 Catálogo de definiciones
**La pantalla que decide si el sistema sobrevive.** La opera un profesional sin perfil de
desarrollo; si exige un desarrollador cada vez que cambia una orientación técnica anual, el
sistema se abandona por correcto que sea su cálculo.

**Constructor guiado por pasos**, no un editor de configuración. Una pregunta por pantalla: qué
mide, de dónde sale el numerador, de dónde el denominador, qué meta, qué cortes. Selección de
celdas desde una **representación visual del formulario REM**. Previsualización del cálculo sobre
un período conocido antes de guardar.

Diseñar esta pantalla como si fuera el producto entero.

### 6.10 Estados vacíos y de error
Explicativos y sin culpa, con la causa y la salida: «Sin padrón de población inscrita validada
para este período», con la acción al lado si existe. Esqueletos de carga, no spinners. Nunca un
mensaje técnico crudo frente a un usuario clínico.

---

## 7. Qué entregar

1. **Sistema de diseño**: la paleta clara con sus tokens (sección 3), escala tipográfica,
   elevaciones, radios y los cinco estados de indicador.
2. **Las diez pantallas** de la sección 6.
3. **Componentes**: barra apilada de familia, fila de indicador con barra de meta y brecha, chip
   de estado, bloque de trazabilidad, gráfico de evolución con sus menús, selector de período y
   corte, cuenta regresiva de corte, informe de observaciones, paso del constructor de definiciones.
4. **Estados**: vacío, cargando, error, sin permiso, y no calculable.

## 8. Qué evitar

- Un número grande de «cumplimiento general del establecimiento». No existe y no debe inventarse.
- Rojo para cualquier cosa que no sea «bajo lo esperado» o un compromiso que no se cumplió.
- Colores de familia usados como estados, o colores de estado usados para familias.
- Semáforos como único canal.
- Vidrio que deje leer el fondo a través de las cifras: va casi opaco y su contraste se mide (§0).
- Vocabulario de evaluación de personas.
- Gráficos circulares, donas, medidores tipo velocímetro, cualquier cosa en 3D.
- Barras que no parten en cero, o un eje recortado sin decirlo.
- Cifras sin denominador ni período.
- Proyecciones con el mismo tratamiento visual que valores observados.

## 9. Imágenes adjuntas

1. Hoja del REM serie A **en blanco** — muestra los encabezados jerárquicos y las celdas
   combinadas reales que la pantalla de trazabilidad debe representar.
2. Dashboards actuales en Power BI de la U. Gestión Estratégica — lo que existe hoy.
3. Organigrama de la Estructura Interna — roles y alcances.
4. Capturas de la pantalla actual de KRISHNA — el sistema visual y el panel lateral ya implementados.

> No se adjunta ninguna captura de sistemas clínicos ni archivo con datos de personas. Todo el
> material es de formatos oficiales en blanco y documentos normativos públicos.
