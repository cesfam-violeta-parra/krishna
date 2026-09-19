# Historial de versiones

Los numeros van `0.1.x` mientras dure el incremento 1: cada avance que se despliega
queda marcado con el siguiente. El incremento 2 —inicio de sesion y acceso por rol—
abre el `0.2.0`.

## v0.1.2 — 19 de septiembre de 2026

Dos cosas en la pantalla: el dashboard se puede recorrer, y la barra superior deja de
ser un rótulo para servir de algo.

### El dashboard se recorre como el árbol

Antes el panel lateral era la única forma de moverse y el dashboard mostraba siempre la
ficha de una medición. Ahora los dos llevan al mismo lugar, en cuatro pisos:

- **Indicadores** muestra las cuatro familias del producto mínimo viable como cuadros
  grandes, cada una con qué es y cuántos indicadores tiene. Aparecen siempre, también
  las que todavía no tienen ninguno: así se ve de una mirada lo que hay y lo que falta.
- **Una familia** muestra sus indicadores.
- **Un indicador** muestra su fórmula, la versión de su definición, su evolución entre
  meses, y los meses con medición agrupados por año.
- **Un mes** muestra lo de ese mes y nada más: la cifra con su numerador y denominador,
  las casillas de origen, el libro del que salió con su validación, y el historial de
  reemplazos.
- **Las migas de la barra son botones**: desde un mes se vuelve al indicador, a la
  familia o al comienzo. Abrir una rama en el panel lateral abre esa misma pantalla en
  el dashboard, y queda marcada.

### Barra superior

- **La cifra te sigue.** La ficha es larga: al bajar a mirar las 485 casillas del linaje,
  la cifra quedaba arriba y se perdía de vista. Ahora, cuando la tarjeta sale de pantalla,
  el valor aparece en la barra. Un mes no calculable se muestra con su ○, nunca con un cero.
- **Saltar de mes sin abrir el árbol.** Dos flechas en la barra van al mes anterior y al
  siguiente del mismo indicador, y se apagan cuando no hay ninguno al lado.
- **Cada medición tiene su dirección.** La barra del navegador ahora dice qué medición se
  está mirando, así que el enlace se puede copiar y mandar, y el botón de atrás vuelve a
  la medición anterior. El botón «Copiar enlace» avisa si el navegador no lo deja copiar,
  que es lo que pasa sin HTTPS en algunos casos.
- **Bajar al libro de origen** de un clic, desde la barra.
- **Recalcular desde la pantalla.** Lo que antes era un comando de terminal. Pide el
  motivo antes de hacer nada, porque la medición nueva reemplaza a la vigente y el motivo
  queda anotado junto a ella (RN3). La anterior no se borra: sigue en el historial.

Mientras no exista el inicio de sesión, cualquiera que abra la dirección puede recalcular.
Queda registrado qué cambió y por qué, pero no quién: eso llega con el incremento 2.

## v0.1.1 — 19 de septiembre de 2026

Mejoras dentro del incremento 1. No cambia nada de lo que el sistema calcula.

- **El árbol del panel se lee mejor.** La rama del indicador muestra su código y deja el
  enunciado completo en el título. Los períodos ya no cuelgan todos juntos del indicador:
  se agrupan por año, y el año se despliega en sus meses con una insignia de cuántos tiene.
- **Los comandos de terminal salen de `ingesta`.** `cargar` y `recalcular` viven ahora en
  `krishna/comandos/`, y la transacción de recalcular pasó a `servicio`, junto a la de
  cargar. Ninguna importación apunta hacia afuera: `dominio` no importa a nadie, `ingesta`
  y `almacen` solo miran hacia adentro.
- **Menos código muerto.** Se borran dos scripts de los primeros días que escribían en la
  base con identificadores fijos y reglas viejas. Si alguien los corría contra parra,
  se saltaban todo lo que vino después.
- **Despliegue verificado** tras el traslado del repositorio a la organización
  `cesfam-violeta-parra`.

## v0.1.0 — Incremento 1 · 18 de septiembre de 2026

Cierre del primer incremento: **un libro REM de la serie A se carga, se valida, y un
indicador IAAPS aparece en pantalla con sus celdas de origen.**

Todo corre en el servidor parra y se entra por `http://parra.chillan.ubiobio.cl:8006`.
Los datos son sintéticos: eso prueba que el flujo funciona, no que la cifra sea correcta
respecto del establecimiento. Lo segundo lo prueba el contraste contra el cálculo manual,
que es del incremento 4.

### Lo que se puede demostrar

- **Cargar un libro desde la pantalla.** Se arrastra el archivo y responde con la carga,
  el informe de validación y las mediciones calculadas. El archivo original se guarda tal
  cual y no se modifica nunca (RN4), y queda anotado quién lo cargó.
- **El mismo archivo no entra dos veces.** Lo avisa una consulta antes de empezar, y lo
  impide un índice único de la base.
- **Validación por reglas (RF02).** Texto donde va una cifra, números negativos y números
  con decimales dejan una observación bloqueante por casilla, con su celda. Una sección con
  observaciones bloqueantes no se calcula, y la medición vigente sigue publicada.
- **IAAPS-3 completo.** El numerador suma las cinco partes que pide la orientación técnica
  IAAPS 2026: A04 sección A, A07 A.1, A08 A.4, A23 D y A32 C. El denominador es la población
  inscrita validada del año anterior.
- **No calculable, nunca cero (RN5).** Sin denominador la medición se muestra como no
  calculable, con la causa a la vista.
- **Mediciones inmutables (RN3).** Una carga nueva del mismo período no pisa la anterior:
  la reemplaza con su motivo, y el historial completo queda a la vista.
- **Trazabilidad hasta la celda.** Cada cifra muestra su fórmula, sus 485 casillas de
  origen con hoja, sección, fila y columna, y el libro del que salieron con su validación.
- **Evolución por período.** Barras, puntos y línea, o tabla, con los meses que se elijan.
  Las barras parten en cero y un mes no calculable nunca se dibuja como cero.

### Cómo está construido

- **Arquitectura hexagonal.** `dominio` es Python puro y declara los puertos; `ingesta` y
  `almacen` son adaptadores; `servicio` orquesta y abre las transacciones. Una fuente de
  datos en memoria carga y calcula un período sin abrir ningún Excel: RNF08 demostrado con
  una prueba.
- **Catálogo semántico.** Las definiciones apuntan a lo que significa una celda —hoja,
  sección, etiqueta de fila y encabezado— y nunca a «fila 15, columna E».
- **Definiciones versionadas (RN2).** IAAPS-3 va en su versión 2; la 1 sigue en el catálogo
  con las mediciones que produjo.
- **37 pruebas automáticas**, 24 de ellas sin base de datos.
- **Despliegue automático.** Cada push a `develop` se prueba y se despliega solo en parra,
  migraciones incluidas.

### Lo que todavía no hay

- Inicio de sesión y acceso por rol: cualquiera que abra la dirección ve los indicadores y
  puede cargar un libro. Es lo primero del incremento 2 (RF14, RN7).
- Acumulación por corte: las cifras son de un mes, sin acumular.
- Metas, estados del indicador y proyección de cumplimiento.
- Las otras tres familias del producto mínimo viable: COMGES, Metas Sanitarias y PRAPS.
- HTTPS y respaldos automáticos en el servidor.
