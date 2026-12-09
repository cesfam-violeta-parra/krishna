# Trabajo futuro

Lo que KRISHNA — Plataforma de Gobernanza de Indicadores para la APS — deja fuera de esta
tesis, y lo que ya se sabe para retomarlo.

## El alcance quedó en IAAPS

El 29 de octubre de 2026 el alcance del proyecto se redujo a la familia **IAAPS**.
**COMGES**, **Metas Sanitarias** y **PRAPS**, que eran parte del producto mínimo viable,
quedan como trabajo futuro: esta tesis no las calcula.

Las pantallas lo dicen así. Las tres aparecen en la pantalla «Indicadores», cada una con su
página, y en el cuadro síntesis, sin indicadores y marcadas como trabajo futuro, para que se
vea lo que falta.

## Los cuatro indicadores de IAAPS que no se calculan

IAAPS 2026 tiene 24 indicadores, y KRISHNA tiene la receta de 20: 17 salen de las casillas
del REM y 3 —IAAPS-1, 2.1 y 2.2— de plantillas, que alguien anota mirando un documento. Los
otros cuatro no salen del REM, sino de registros que KRISHNA no lee:

| Indicador | De dónde sale | En el índice del CESFAM en 2026 |
|---|---|---|
| IAAPS-10, cumplimiento de las garantías GES de ejecución en APS | El registro de garantías GES | No entra: se evalúa aparte, con su propia rebaja |
| IAAPS-11, vacunación anti-influenza | El Registro Nacional de Inmunizaciones, y la población objetivo que calcula el DEIS | Pesa 5 puntos, pero el Ord. N°255 dice que este año no se evalúa: sus puntos se reparten entre los demás |
| IAAPS-16, utilización de servicios de salud | La base del registro COMGES. Cuenta personas y no prestaciones, y según la orientación técnica, durante 2026 el Ministerio recién va a definir sus medios de verificación | Pesa 0: es línea base |
| IAAPS-19, hospitalizaciones evitables | Los egresos hospitalarios del DEIS y los GRD de DIGERA | Pesa 0: es línea base |

Están declarados en `catalogo/indicadores/iaaps-2026.yaml`, sin receta y con su
`no_calculable_porque`, que es lo que muestran sus fichas: esconderlos dejaría creer que veinte
son la familia entera (RN5). Por lo que dice la última columna, ninguno deja puntos sin saber
en el índice de 2026.

Para calcularlos hace falta su fuente. El diseño deja abierto otro adaptador del puerto
`FuenteDeCasillas` (RNF08), que ya se probó con una fuente en memoria; falta ver cómo se
declara en `catalogo/series/` un registro que no es un libro REM. La otra salida, anotar sus
cifras con una plantilla, necesita un tipo nuevo: las de hoy solo responden sí o no. En los dos
casos, su receta se escribe en el mismo archivo, en lugar de su `no_calculable_porque`.

En 2025 tampoco se calculan IAAPS-10 ni IAAPS-11, por lo mismo. La utilización de servicios y
las hospitalizaciones evitables no eran parte de IAAPS: la IAAPS-16 de 2025 es la caries.

## Por qué se pueden sumar después sin rehacer nada

El núcleo no sabe de familias. Un indicador es una receta escrita en `catalogo/`: de qué
hoja, sección, filas y columnas del REM sale su numerador, de dónde su denominador, sus
cortes y su meta. Sumar una familia es escribir sus recetas, no cambiar el cálculo
(RNF04 y RNF05). Lo que el núcleo ya resuelve y las tres van a necesitar:

- Leer las series A y P del REM, con su validación, su cuarentena y su linaje.
- Juntar en un indicador lo que se hizo en el mes con la población en control de la
  serie P, y llevar esa población mes a mes con ingresos y egresos.
- Restar partes, dividir por la población de un tramo o por los casos que se esperan
  según una prevalencia.
- Metas por establecimiento con su documento e historial, proyección al cierre del año,
  cierre de corte, bitácora de auditoría y exportaciones.

## Lo que se sabe de cada una

### Metas Sanitarias

Fuentes: las orientaciones técnicas de la Ley 18.834 (2026, v1.0) y de la Ley 19.664
(2025, v1.0), en «Indicadores CESFAM Violeta Parra/Metas sanitarias…». En una primera
lectura salen de las series A y P, sin un lector nuevo, y las secciones que nombran están
en los formatos de 2026:

- Lactancia materna exclusiva: REM A03, sección A.5, tipo de alimentación.
- Cobertura de PAP: REM P12, sección A1, población con tamizaje vigente.
- Personas con diabetes e hipertensión compensadas: REM P4, sección B, metas de
  compensación.

Las casillas exactas faltan verificarlas contra la orientación técnica, como se hizo con
el anexo de IAAPS. Su forma de evaluar —tramos de cumplimiento que deciden una asignación
para el personal— es distinta de la del índice IAAPS, y necesitaría su propia regla.

### COMGES

Fuente: Orientaciones Técnicas COMGES 2026, v1.1 (marzo de 2026), en
«Indicadores CESFAM Violeta Parra/COMGES». Son compromisos con el Servicio de Salud que se
informan por corte. Falta leer la orientación técnica entera: puede que varios no salgan
del REM —IAAPS-16 ya cita la base del registro COMGES—, y esos se anotarían con
plantillas, como IAAPS-1 y 2.

### PRAPS

Fuentes: el informe final PRAPS 2025 y el resumen de programas de julio de 2025, en
«Indicadores CESFAM Violeta Parra/PRAPS». Cada programa tiene su convenio, sus metas y su
calendario de evaluación, y habría que revisarlos uno por uno.

## Otras cosas que quedan fuera

- **Las series BS y D del REM.** RF01 pide leerlas, pero ningún indicador de IAAPS las
  usa. Sus formatos de 2026 ya están en `formatos-rem/2026/`; leerlas es declarar sus
  secciones en `catalogo/series/`, igual que la P.
- **El formato de la serie P de 2025.** Sin él, nueve indicadores de 2025 no se calculan
  —6.1.A, 7, 9.1, 9.2, 9.3, 13, 14, 15 y 17—, y de enero a mayo de 2026 los indicadores que
  se dividen por una foto de la serie P no tienen la de diciembre de 2025, y lo dicen.

## Lo que dejó pendiente la revisión del código

La revisión de diciembre de 2026 (`docs/REVISION-PARA-PRESENTAR.md`) arregló lo que se podía
probar aquí. Agregó una regla que el informe no tiene: el tope de cinco enlaces en 24 horas para
los que alguien pide para sí, que falta en el caso de uso de la contraseña. Lo que sigue quedó
para después por una de tres razones: cambia lo que el informe describe —el CI, los módulos del
anexo D o el diccionario de datos del anexo C—, solo se prueba de verdad en parra, o no cabía
antes de presentar.

### Seguridad

- **Revisar de dónde viene cada pedido que cambia algo.** La cookie de la sesión es
  `SameSite=Strict`, pero para el navegador el sitio de parra.chillan.ubiobio.cl es ubiobio.cl:
  una página de cualquier otro subdominio de ubiobio.cl es el mismo sitio, y sus pedidos a
  KRISHNA llevan la cookie. Falta un middleware en `backend/src/krishna/servicio/principal.py`
  que, en los POST, PUT, PATCH y DELETE, responda 403 si `Sec-Fetch-Site` dice `same-site` o
  `cross-site`, si `Origin` es `null` o si el host de `Origin` no es el de `KRISHNA_URL`,
  `localhost` ni `127.0.0.1` (Vite). Un pedido sin esos dos encabezados pasa: así llegan curl,
  las pruebas y el chequeo del CD. Se compara solo el host, porque en parra se entra con el mismo
  nombre por `/cvp` con HTTPS y por la 8006 sin cifrar; y hace falta mirar `Origin` porque por
  HTTP el navegador no manda `Sec-Fetch-Site`. Sale de `KRISHNA_URL`, sin variable nueva.

  Quedó fuera porque solo se prueba de verdad en parra: si allá alguien entra por otro nombre,
  como una IP u otro alias, la entrada y todo lo que cambia algo le responderían 403. Después de
  desplegarlo hay que entrar por `https://parra.chillan.ubiobio.cl/cvp` y por la 8006 y subir un
  libro, porque el chequeo del CD es un GET y no vería un 403.

  Mientras no esté, una página de otro subdominio de ubiobio.cl —por HTTPS hacia `/cvp`, o por
  HTTP hacia la 8006— puede hacer que el navegador de quien tiene la sesión abierta mande los
  pedidos que no llevan JSON: subir un libro, archivar todos los libros, reintentar, archivar o
  sacar del archivo uno por su número, y pedir el enlace de «Cambiar mi contraseña». La bitácora
  los anota a nombre de esa persona. Por HTTP no alcanza solo a quien entró por la 8006: con la
  llave de la cookie apagada, como en parra, la cookie de quien entró por `/cvp` va a todo el
  servidor y también sin cifrar, así que llega a la 8006 en los navegadores que no la atan al
  esquema ni a la puerta. Los que llevan JSON y los DELETE no pasan, porque el navegador pide
  permiso antes de mandarlos y KRISHNA no se lo da. Las exportaciones también se pueden provocar
  y quedan en la bitácora a su nombre; como son GET, este chequeo no las cubriría. Tampoco
  cubriría las páginas de otras aplicaciones de parra en otra carpeta, que son del mismo origen
  que KRISHNA: eso lo separa un nombre propio, que separa el origen pero no el sitio.
- **Un rol aparte para los comandos.** El servicio web entra a la base con `krishna_servicio`,
  que también puede escribir lo que solo escriben los comandos de terminal: las tablas del
  catálogo, y crear y eliminar usuarios. Con un rol aparte para los comandos, un SQL inyectado en
  el servicio ya no podría cambiar el catálogo. Los permisos por columna afinarían el resto,
  aunque no impiden falsificar una medición ni tomar una cuenta. La prueba de los permisos
  (`tests/test_inyeccion_sql.py`) tendría que revisarlos por punto de entrada y leer
  `column_privileges`.
- **Anclar la bitácora fuera de parra.** La cadena de huellas muestra si alguien cambió un
  registro, pero no alcanza al dueño de la base: puede apagar los disparadores, cambiar un
  registro y rehacer las huellas que lo siguen. Si el CD anotara en su registro, que queda en
  GitHub, la posición y la huella del último registro, habría con qué compararla desde afuera.
- **Nombres de usuario que se vuelven a usar.** La bitácora anota a cada persona por su nombre
  de usuario. Al renombrar o eliminar a alguien, ese nombre queda libre, y quien lo tome después
  aparecería como autor de lo que hizo el anterior. Crear y renombrar revisan solo los usuarios
  de hoy; tendrían que revisar también la bitácora.
- **Un usuario con un carácter que no se puede escribir en UTF-8**, como un sustituto UTF-16
  suelto, hace responder 500 a «¿Olvidaste tu contraseña?», y cada pedido deja su error en el
  registro. Esa ruta se usa sin sesión. El carácter NUL ya se rechaza en el modelo del pedido,
  con un 422; este se rechazaría igual.

### El servicio

- **Una sola entrada para los libros.** La pantalla y la terminal reciben un libro por caminos
  distintos, y la terminal no guarda una copia del libro, como sí hace la pantalla. Falta un caso
  de uso «recibir libro» que compartan. Además:
  - la carga por terminal (`cargar_libro`) y el recálculo (`recalcular_carga`) no toman el
    candado del procesador. Si la cola del servicio procesa a la vez el mismo libro, u otro del
    mismo mes y serie, una carga puede quedar rechazada, o el recálculo fallar con un error 500.
    Con el candado, y un mensaje si está tomado, esperarían su turno;
  - `marcar_rechazada` cambia el estado de cualquier carga, y debería hacerlo solo con una
    «recibida» o «procesando»;
  - el motivo obligatorio de un recálculo (RN3) lo revisan la ruta y el comando, y no
    `recalcular_carga`.
- **Los indicadores cruzados, en el núcleo.** IAAPS-6.1.A, 7, 9.1, 9.2 y 9.3 de 2026 juntan lo
  que se hizo en el mes, de la serie A, con la población en control de la serie P. Sus reglas ya
  están en `dominio`, pero el armado de la medición vive en `servicio/cargas.py`, junto a las
  consultas, y solo se prueba con base. Falta una función pura que reciba las partes con sus
  meses y valores y devuelva la medición, o lo que falta, y que la receta diga qué parte es una
  foto, en vez de deducirlo de si se suma. Con eso se juntaría lo que hoy está dos veces: la
  búsqueda de la población del año anterior (`_poblacion_del_tramo` y `_esperados`) y la suma de
  esa población con lo del REM en el denominador.
- **Archivos más chicos.** `servicio/principal.py` tiene 1376 líneas y 50 rutas, y
  `servicio/cargas.py`, 1066. Primero el motor, el correo, la carpeta de los libros y la cookie
  pasarían a `Depends`: hoy son variables del módulo, y las pruebas las cambian con
  `monkeypatch`. Después `principal.py` se partiría en varios `APIRouter`, y `cargas.py`, en la
  carga, los cruzados y la cola. Partir archivos desalinea el anexo D del informe, que enumera
  los módulos.
- **Los errores, en un solo lugar.** Los rechazos ya tienen una sola raíz, `ErrorDeDominio`, pero
  `principal.py` traduce cada uno a su código HTTP a mano, ruta por ruta. Unas pocas clases base,
  cada una con su `exception_handler`, lo harían una vez, y las cinco `NoExiste` —de metas,
  población, cierres, plantillas y compromisos— serían una. Lo mismo con «reemplazar sin pisar»:
  el registro nuevo apunta al que reemplaza, dentro de un punto de guardado, y eso está escrito
  cinco veces.
- **Una prueba para los cortes cerrados.** El índice y la síntesis de un corte cerrado se rearman
  desde lo que se guardó al cerrarlo (`servicio/cierres.py`). Ninguna prueba compara sus claves
  con las de un corte abierto: si se agrega un dato a uno, el otro no lo tendría y nadie lo
  notaría.
- **Tipos.** La mayor parte de `dominio` tiene anotaciones de tipos, y casi nada de `almacen` y
  `comandos`. Nada las revisa: no hay pyright ni mypy. Se empezaría con pyright básico sobre
  `dominio`.
- **El lector del catálogo.** Un YAML mal escrito, o un `anio_normativo` que no es número, sale
  como un error de Python y no como `CatalogoInvalido`, que dice el archivo y el problema.

### La base de datos

- **La vista `indicadores.medicion_a_la_vista`.** Se creó con `SELECT m.*` cuando la tabla
  `medicion` tenía 15 columnas, y PostgreSQL fija las columnas de una vista al crearla. La tabla
  tiene hoy 19 y la vista sigue con 15: le faltan `registro_de_plantilla_id`, `codigo`,
  `anio_normativo` y `es_primera`. Las consultas de hoy no se las piden, pero una que lo hiciera
  fallaría. Falta una migración que la recree, y una prueba que compare las columnas de cada
  vista con las de su tabla.
- **Restricciones que hoy cumple solo el código.** Por ejemplo, que una medición venga de un
  libro o de una plantilla, y no de los dos ni de ninguno, o que su corte esté entre 1 y 4. Se
  agregarían primero como `NOT VALID` y después con `VALIDATE`, contando antes en parra las filas
  que no las cumplen.
- **La versión de la definición.** `anotar_medicion` copia de la definición el código y el año,
  pero la versión la toma de quien llama. Debería tomarla también de la definición, en la misma
  consulta.
- **El programa del diccionario de datos.** El anexo C del informe dice que sus tablas las
  escribe un programa, `diccionario.py`, que lee el catálogo de PostgreSQL. Ese programa no está
  en el repositorio, ni el `descripciones.txt` de donde toma las descripciones: el
  `backend/herramientas/diccionario.py` que hay es otro, el diccionario de una familia de
  indicadores. Habría que versionarlo con otro nombre, como `diccionario_de_datos.py`. Cualquier
  cambio de esta lista a la base cambia las cifras de ese anexo.

### Los libros

- **Qué libro vale en un mes.** Los indicadores de una sola serie toman el último libro
  procesado o recalculado del mes; los cruzados, el último subido. Solo difieren si se reintenta
  o se recalcula un libro viejo cuando ya hay uno nuevo del mismo mes, pero debería ser una sola
  regla.
- **Eliminar un libro de la serie P.** Se borra el linaje de sus casillas, también el que
  llegaba a ellas desde las versiones anteriores de los cruzados de otros libros. Esas versiones
  quedan con el origen incompleto y nada lo dice: habría que marcarlas.
- **El detalle de un libro** (`GET /libros/{id}`) lista también las mediciones reemplazadas, y
  los cruzados de un libro P aparecen una vez por mes sin decir de cuál. Debería mostrar solo lo
  vigente, con su mes. Mientras tanto, en una demostración conviene no abrir el detalle de un
  libro recalculado.
- **Dos partes sobre la misma casilla.** Al leer el catálogo, nada revisa que dos partes con el
  mismo rol —dos del numerador, por ejemplo— no tomen la misma casilla, que se contaría dos veces.

### La subida

- **El tope descomprimido.** Un libro se rechaza si pesa más de 25 MB, o si descomprimido pasa de
  200 MB (`ingesta/excel.py`). El formato en blanco de la serie A pesa unos 11 MB descomprimido;
  cuando se sepa cuánto pesan los libros reales del CESFAM, ese tope puede bajar a unos 60 MB.
- **La memoria.** `compose.yaml` no le pone límite de memoria al servicio (`mem_limit`), y no hay
  un tope de casillas por hoja. Un libro armado para quedar justo bajo los topes ocupa al abrirse
  mucha más memoria que uno real. Desde esta revisión, al menos, los libros se abren de a uno.
- **Cuatro clases de libro dañado siguen respondiendo 500**, y no 409:
  - una parte comprimida con Zstandard y con datos malos;
  - una hoja de gráficos que se llama NOMBRE;
  - una celda de NOMBRE con un estilo que no existe;
  - un número de los estilos o de la hoja que trae texto.

  La ruta borra el archivo igual, y no queda ninguna carga. Tres de ellos lanzan TypeError,
  IndexError o AttributeError, que son también los de un error de programación: traducirlos a
  ciegas a un 409 lo escondería. Habría que reconocerlos por dónde se lanzan, dentro de
  openpyxl.

### El despliegue

- **Imágenes base al día.** El CD arma las imágenes sin `--pull`, así que `python:3.14-slim`,
  `node:24-alpine` y `nginx:1.29-alpine` —y `postgres:16`, que no se arma— se quedan en la
  versión que se bajó la primera vez, sin parches. Las salidas: `--pull=newer`, o fijarlas por
  digest y que Renovate o Dependabot las suban, con un escáner de imágenes. Mientras tanto, se
  pueden bajar a mano en parra, con `podman pull`, antes de un despliegue.
- **Sin root dentro de las cajas.** Los `Containerfile` no declaran `USER`, así que el servicio y
  nginx corren como root dentro de su caja. Como Podman corre sin root, ese root es la cuenta de
  parra y no el del servidor, pero igual sobra. Falta un usuario sin privilegios en las dos
  imágenes —con `nginx-unprivileged`, que escucha en la 8080— y dejar el volumen `krishna-libros`
  con el dueño que corresponda.
- **Un CD que no retroceda.** Cada commit de `develop` se despliega cuando termina su CI, en el
  orden en que terminan. Si un CI viejo termina después que uno nuevo —por ejemplo, porque se
  relanzó—, el CD despliega el commit viejo encima del nuevo. Falta que salga sin desplegar, con
  un aviso, si el commit es anterior al que ya está (`git merge-base --is-ancestor`), y su prueba
  en `tests/test_respaldos.py`.
- **El simulacro con la consulta de antes.** Cada despliegue restaura el respaldo de antes de
  migrar y le corre la consulta de la imagen nueva. Si una migración cambia lo que esa consulta
  lee, todos los despliegues se detienen hasta corregirlo; la falla es segura, porque no toca la
  base. Falta correrlo con la imagen anterior, o elegir la consulta según `alembic_version`, y una
  prueba que corra `CONSULTA_DEL_SIMULACRO` contra la base de pruebas: hoy solo se compara como
  texto.

### El CI

Tocar el CI cambia lo que el informe dice de él, en el anexo D y en la tabla de ramas de la
definición del proyecto. Por eso va todo junto, con el informe:

- **Auditar lo que llega al navegador.** `npm audit --audit-level=high` revisa también lo que
  solo sirve para armar la pantalla, y un aviso ahí deja el CI en rojo y sin despliegue. Con
  `npm audit --omit=dev` detendría solo lo que llega al navegador, y la auditoría completa
  quedaría como aviso.
- **Lo rápido primero.** Las auditorías, oxlint y el armado de la pantalla, antes de las pruebas
  del backend, como ya va ruff, para ver sus fallas sin esperar la suite.
- **No desplegar por un documento.** `paths-ignore` para `informe/`, `docs/` y `*.md` en el
  push: hoy cada fusión a `develop`, aunque toque solo el informe, despliega y reinicia KRISHNA
  en parra.
- **Acciones al día.** `actions/checkout` v5, `setup-python` v6 y `setup-node` v5, que corren con
  Node 24; las de hoy (v4, v5 y v4) corren con Node 20.
- **Más controles.** `timeout-minutes` en el trabajo, armar las imágenes también en el CI, `ruff`
  sobre `backend/herramientas/`, oxlint con `--deny-warnings` —hoy marca 9 avisos— y una corrida
  semanal o las alertas de Dependabot, para enterarse de una vulnerabilidad sin esperar un push.

### La pantalla

- **Pantalla que no avisa.** Si falla el pedido de los meses de un indicador, o el del estado del
  corte, la pantalla se queda en «Cargando…», sin aviso ni reintento. Los menús de la barra
  superior y de las acciones del mes, y las pestañas, declaran roles ARIA (`menu`, `tab`) sin el
  manejo con flechas que esos roles le prometen a un lector de pantalla —el menú de temas sí lo
  tiene—, y el buscador usa flechas sin el rol `combobox`. Con Tab y Enter todo funciona.
- **Foco y título.** Al cambiar de pantalla el foco no pasa al contenido nuevo, y el título de la
  pestaña del navegador dice siempre «KRISHNA».
- **Menos código repetido.** En `datos/api.ts`, un ayudante para los siete POST con JSON y una
  sola clase de error: hoy unos lanzan `Error` y otros `RechazoDelServicio`. Los ayudantes que
  están repetidos —cuánto cumple, tres veces; la fecha del documento, el orden y los tramos, dos
  veces cada uno— irían a `formatos.ts`. Un `usePedido` genérico reemplazaría el
  `let vigente = true` que repiten catorce archivos, y el establecimiento iría en un contexto, en
  vez de pedirlo en siete lugares.
- **Más liviana.** El logo (`logo-neon.png`) pesa 234 kB y mide 660×229 para mostrarse a 104×36;
  el ícono, 108 kB y 256×256 para mostrarse a 34×34. Y todo el código va en un solo archivo JS:
  con `React.lazy`, cada pantalla bajaría al abrirse.
- **Pruebas propias.** `package.json` no trae herramientas de prueba, y a la pantalla solo se le
  prueban sus colores, desde el backend (`tests/test_colores_de_la_interfaz.py`). Faltan Vitest y
  Testing Library para los componentes, y Playwright para recorrerla.

### Las pruebas

- **Rutas que solo recorre la prueba de permisos.** `tests/test_rutas_protegidas.py` llama a todas
  las rutas, pero mira si dejan pasar, no lo que responden. Varias no tienen otra: archivar todos
  los libros, borrar los archivados, el detalle de un libro, reintentar, archivar, sacar del
  archivo, eliminar y recalcular, los cierres de un corte, las plantillas de un corte y la de una
  medición. Varios de sus casos de uso se prueban directo; falta una prueba por familia de rutas.
- **Una suite más rápida.** Con `pytest --durations` se vería qué tarda. Un candidato:
  `test_repositorios.py` arma y carga un libro distinto para cada prueba de IAAPS-4, y podrían ir
  sobre uno solo.
- **Fixtures en un solo lugar.** `cesfam` está definida en 11 archivos, hay 36 importaciones de un
  archivo de pruebas a otro y dos `MotorPrestado`, uno con puntos de guardado y otro sin ellos.
  Irían a `conftest.py`.
- **Las acciones de la bitácora.** De las 32 que anota, 13 no aparecen en ninguna prueba:
  `libro_reintentado`, `libros_archivados`, `mediciones_recalculadas`, `plantilla_anotada`,
  `sesion_cerrada`, `clave_cambiada`, `usuario_desactivado`, `correo_puesto`, `enlace_de_clave`,
  `clave_puesta_con_enlace`, `rol_cambiado`, `usuario_renombrado` y `nombre_cambiado`.
- **`comun/tipos.py`.** Solo lo usa su prueba, `tests/test_tipos.py`. Se borran los dos cuando el
  anexo D del informe deje de nombrarlo como M03; la suite baja en 2 pruebas.

### Duplicaciones pequeñas

- Los mensajes de `servicio/acceso.py` escriben a mano números que `dominio/acceso.py` tiene como
  constantes: «cinco intentos» y «15 minutos» del bloqueo, «dos minutos» entre enlaces y «cinco
  enlaces en 24 horas». Si cambia una constante, el mensaje queda diciendo otra cosa.
- El servicio arma «25 MB» desde `TAMANO_MAXIMO`, pero se repite en
  `frontend/src/datos/api.ts:79`, `frontend/src/datos/useLibros.ts:142` —con su propia constante
  en `useLibros.ts:24`—, `frontend/src/pantallas/CargarLibro.tsx:464` y `frontend/nginx.conf:54`
  (`client_max_body_size 25m`). Si sube `TAMANO_MAXIMO` y nginx no, nginx rechaza antes, con 413.
- `MESES` está dos veces (`comun/tiempo.py` y `servicio/cargas.py`), igual que
  `establecimiento_por_deis` (`almacen/catalogo.py` y `almacen/repositorios.py`), y hay tres
  pluralizadores: `cantidad`, en `servicio/cargas.py`; `cuantos`, en `comandos/respaldos.py`, y
  `_cuantos`, en `dominio/auditoria.py`.
- La exportación de un indicador busca el establecimiento por su nombre y no por su id
  (`servicio/exportaciones.py`). Hoy hay uno solo, así que va junto con el soporte de varios.
