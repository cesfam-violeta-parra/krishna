# Historial de versiones

Cada versión de KRISHNA — Plataforma de Gobernanza de Indicadores para la APS — es un avance
que se despliega, y lleva el número siguiente; los cambios del informe no llevan número.

Todas son `0.1.x`, desde la v0.1.0, que cerró el incremento 1 el 18 de septiembre de 2026. El
inicio de sesión y el acceso por rol llegaron en la v0.1.23, y el `0.2.0` nunca se abrió.
`backend/pyproject.toml` y `frontend/package.json` se quedaron en 0.1.2 hasta la v0.1.60, y de
la v0.1.2 a la v0.1.59 ninguna tiene etiqueta en git.

## v0.1.60 — 9 de diciembre de 2026

**Una revisión del código de punta a punta antes de presentarlo**, con 104 hallazgos y ninguno
grave. El detalle, y lo que quedó fuera con su motivo, está en `docs/REVISION-PARA-PRESENTAR.md`.

- **La suite pasa de 827 a 882 pruebas.** En el CI, sin la base de pruebas la corrida falla, en
  vez de saltarse 417 pruebas en silencio, y ruff vuelve a avisar de una prueba copiada.
- **Un archivo que no es un libro REM responde 409** con una frase, y no 500. Lo mismo un libro
  dañado, salvo cuatro casos raros que quedan en `docs/TRABAJO-FUTURO.md`.
- **Tres reglas del cálculo pasan a `dominio`**, con pruebas sin base. Ninguna cifra cambia.
- **La entrada y los enlaces, también con pedidos a la vez.** Los intentos simultáneos cuentan
  todos, y una cuenta bloqueada sigue haciendo las mismas consultas que una que no existe, así
  que el tiempo no la delata. «¿Olvidaste tu contraseña?» responde antes de buscar la cuenta y
  atiende de a uno los pedidos a una misma cuenta, un código de la app sirve una sola vez y los
  códigos equivocados de un enlace quedan en la bitácora.
- **Los enlaces que alguien pide para sí —con «¿Olvidaste tu contraseña?» o con «Cambiar mi
  contraseña»— tienen un tope de cinco en 24 horas.** Los que manda el administrador no cuentan.
- **Una subida ya no frena al servicio**, y los libros se abren de a uno: cada uno sale de la
  memoria antes de que se abra el siguiente.
- **El backend dice la verdad**: comentarios corregidos, una sola raíz para los rechazos y sin
  el código que nadie usaba. Se queda el que solo usan las pruebas, entre ello `comun/tipos.py`,
  que nombra el informe (`docs/STACK-Y-ARQUITECTURA.md`, sección 8).
- **La pantalla**: el aviso de error ya no se queda pegado, el lector de pantalla oye los errores
  y se quitó lo que no se usaba.
- **Las cajas**: nginx comprime el JS, el CSS y los SVG —el JS baja de 483 a 172 kB— e `informe/`
  ya no viaja al armado.
- **Los documentos dicen lo que hay**: las guías de seguridad, despliegue y migraciones, el README
  y la arquitectura. `docs/TRABAJO-FUTURO.md` suma lo pendiente, entre ello revisar de dónde viene
  cada pedido que cambia algo, que no se agregó.
- **`backend/pyproject.toml` y `frontend/package.json` dicen 0.1.60**; se habían quedado en 0.1.2.

Lo que cambia en pantalla: el aviso «No se pudo cargar…» ya no queda encima de otras pantallas, y
el indicador avisa si no pudo traer la ficha de su último mes; en el Índice, «A medio cargar» se
dibuja con ◐; la entrada, después de pedir un enlace, agrega «Si no llega, pídeselo al
administrador.», y «Cambiar mi contraseña» avisa cuando se llegó al tope. En «Libros REM», un
archivo que no es un REM dice por qué se rechaza, en vez de «Algo falló en el servidor». En el
indicador, «Contra el anterior» y los gráficos muestran = cuando la cifra no cambió, en vez de ↑.
Una medición sin casillas
ya no avisa «No existe esa medición o no tiene linaje». Lo demás se ve igual.

## v0.1.59 — 17 de noviembre de 2026

**El despliegue borra las imágenes viejas solo si KRISHNA responde, un libro que no se deja
rechazar ya no detiene la cola, los comandos de terminal tampoco muestran los valores de una
consulta que falla, los errores tienen su propio color y los documentos dicen lo que hay hoy.**

- **`podman image prune -f` va al final de `.github/workflows/cd.yml`**, después de la
  comprobación de `/api/sesion`. Antes corría entre levantar las cajas nuevas y esa comprobación:
  si fallaba, la imagen anterior ya se había borrado. Ahora un despliegue que no pasa la
  comprobación termina con error sin borrar nada, y la imagen anterior queda en parra, sin nombre,
  hasta el siguiente que pase. El espacio de la cuenta y el aviso de la cuota se anotan después de
  borrar, como antes; un despliegue que falla ya no los anota. Volver sola a la versión anterior
  queda en lo que falta (`docs/DESPLIEGUE-PARRA.md`, sección 8).
- **Lo que entra con el dueño de la base, dicho completo.** Los comentarios de `cd.yml` y
  `compose.yaml` y dos guías, `docs/DESPLIEGUE-PARRA.md` y
  `docs/SEGURIDAD-CONTRA-INYECCION-SQL.md`, decían que las migraciones eran lo único; también
  entran con él el `pg_dump` del respaldo y el `psql` que le pone su clave a `krishna_servicio`,
  los dos dentro de la caja de la base, donde no hace falta su clave. No cambia ningún permiso.
- **Dos pruebas nuevas del despliegue, con cuatro casos.** Una corre el final del despliegue con
  podman, curl y quota de mentira y tres respuestas de `/api/sesion` —401, 000 y 502—: si no
  responde 401, no se borra ninguna imagen, y si responde, se borran después. La otra revisa que
  el guion sea lo último de `cd.yml`, porque `desplegar-krishna` le pasa a bash todo lo que sigue
  a `run: |`. Con esos cuatro casos y los dos de más abajo, `test_respaldos.py` pasa de 45 a 51.
- **`opentelemetry-api` pasa de 1.45.1 a 1.45.2** (`requisitos.lock`), por la CVE-2026-126360,
  que la revisión de dependencias del CI encontró el 17 de noviembre. La trae FastAPI.
- **Un libro que no se deja rechazar ya no detiene a los que vienen detrás** (`servicio/cargas.py`).
  Si la base falla al procesarlo y otra vez al anotar el rechazo, hasta ahora la vuelta de la
  cola se cortaba ahí. Ahora el libro queda en «procesando», en el registro del servicio queda
  «quedó procesando: no se pudo anotar cómo terminó», y la cola sigue con los demás. Vuelve a la
  cola al arrancar el servicio, como antes; para no esperar el próximo despliegue, se reinicia el
  servicio (`docs/DESPLIEGUE-PARRA.md`, sección 4). Una vuelta de la cola no lo devuelve sola: si
  la base se reinicia a la mitad de un libro, suelta el candado del procesador sin que este se
  entere, y otra vuelta podría procesar el mismo libro y rechazarlo mientras el primero lo guarda.
- `test_libros.py` pasa de 30 a 32 pruebas: la base que se cae a la mitad de un libro, y un
  rechazo que no se pudo anotar con otro libro detrás. Las dos revisan que el libro vuelva a la
  cola al arrancar y no antes. La del otro procesador revisa además que no se toque lo que ese
  puede estar procesando.
- **Un solo lugar crea el motor de la base**, `backend/src/krishna/almacen/conexion.py`, con las
  opciones que ya tenía el servicio: `pool_pre_ping`, `pool_recycle` y `hide_parameters`. Los
  comandos `cargar`, `recalcular`, `catalogo` y `usuarios` creaban el suyo sin `hide_parameters`:
  un error de la base escribía en la terminal los valores de la consulta, como la huella de una
  contraseña nueva o un correo, y el del catálogo, en el registro del despliegue. Las migraciones
  arman su propio motor con Alembic (`migraciones/env.py`), y ahora también ocultan los valores.
- **Poner una meta revisa la unidad**, como las demás rutas que escriben sobre un indicador
  (`servicio/principal.py`). Hoy ningún rol que ve solo su unidad pone metas; una prueba nueva,
  `test_alcance_al_escribir.py`, le presta el permiso al referente y muestra que no pondría las de
  otra unidad.
- **Los comentarios dicen adónde entra cada rol**: el servicio manda la sesión con «síntesis» para
  Dirección, y la pantalla abre el Inicio para todos, salvo para la U. de Información para la
  Gestión (`dominio/acceso.py`, `pantallas/Sintesis.tsx`). Los de `dominio/acceso.py` ya no citan
  historias de usuario.
- **El SQL de los respaldos pasó a `backend/src/krishna/almacen/respaldos.py`**: lo que se le hace
  a una base nueva antes de restaurar, la consulta del simulacro y el comienzo del bloque de las
  cargas en el `pg_dump`. La revisión de la bitácora ya no está escrita dos veces: el simulacro usa
  la consulta del servicio, en `almacen/auditoria.py`. Lo que el despliegue le pasa a psql no
  cambia ni un carácter.
- **La prueba que revisa que el SQL viva solo en `almacen/` mira también las llamadas y los
  textos**, no solo los imports: el SQL de los respaldos la pasaba. Otra revisa que solo
  `almacen/conexion.py` cree un motor, y una tercera provoca un error de verdad con ese motor y
  busca el valor en el texto, y una cuarta, que las migraciones tampoco los muestren. Con sus casos
  de alarma, `test_inyeccion_sql.py` suma 14 pruebas;
  `test_respaldos.py` suma una, que fija lo que el simulacro le pasa a psql.
- **Un error ya no va en el rojo de «bajo lo esperado»**, que se leía como una cifra mala. El
  aviso de que no se pudo mandar el enlace para cambiar la contraseña, el de un recálculo que
  falló y la bitácora alterada van en magenta (`--error`, `#ff8aff`), el mismo en los cinco temas
  y lejos del rojo de Bajo, del violeta de baja y del acento de cada uno. El chip «Alterada» deja
  el ▼ de Bajo y lleva ⊘. Lo más justo, ese chip sobre el punto más claro de cada video, queda
  entre 4,93 y 5,27:1; con el rojo quedaba entre 3,5 y 3,9 en los cuatro temas nuevos. Un libro
  rechazado sigue en gris (`docs/DISENO-INTERFAZ-brief.md`, §6.6).
- **La columna Pendiente del tablero de compromisos toma el acento del tema**, como el chip de un
  compromiso pendiente en la ficha del indicador. Estaba fija en el azul de Medianoche.
- **Si una pantalla se cae, dice que se puede seguir «desde la barra de arriba»**: desde la
  v0.1.46 no hay panel lateral.
- **`partes/EstadoDeLaMeta.tsx` se borró**, con la regla `.chip-detalle`, que solo usaba él: nadie
  lo importa desde la v0.1.28, cuando el veredicto pasó a ser el del corte.
- **Las pruebas de los colores.** `test_colores_de_la_interfaz.py` lee las hojas de estilos: el
  rojo de Bajo lo usan solo los estados, cada error usa `--error`, el color de los errores pasa
  4,5:1 en cada tema y en el diseño claro, y la columna Pendiente no tiene colores fijos. Son trece
  pruebas nuevas.
- **`README.md`**: se entra por HTTPS, en `/cvp/`. `develop` es lo que se prueba y se despliega,
  y `main` quedó en la v0.1.1; qué se hace con ella está por decidir. La estructura nombra la barra
  de arriba, Inicio, Compromisos, los temas y `backend/herramientas/`.
- **`docs/DESPLIEGUE-PARRA.md`**: para saber si el servicio llega a la base, la sección 6 pide
  `/api/sesion` y espera un 401, como el despliegue desde la v0.1.44; un 200 de `/api/` no lo
  prueba. Los comandos de usuarios van con `--no-deps`, como los atajos desde la v0.1.56, y la
  guía nombra todos los avisos del catálogo: decía «Dos cosas» y listaba tres.
- **`docs/STACK-Y-ARQUITECTURA.md`**: la sección 5.3 dibuja los dos puertos que existen,
  `FuenteDeCasillas` y `Correo`, y la 8 dice qué falta verificar y qué se construyó distinto del
  diseño de agosto.
- **`docs/TRABAJO-FUTURO.md`**: nombra los cuatro indicadores de IAAPS 2026 que no se calculan
  —10, 11, 16 y 19—, de dónde saldrían y por qué hoy no dejan puntos sin saber en el índice.
- **Cambiar la contraseña desde adentro** está en el menú de arriba a la derecha: la guía de parra
  y `docs/SEGURIDAD-DE-LA-AUTENTICACION.md` ya no mandan a la llave del panel, y la segunda ya no
  apunta a `CambiarMiClave.tsx`, que se borró.
- **Las pruebas de los documentos.** Una nueva, en `test_catalogo.py`, revisa que los cuatro sin
  receta sean los que nombra `TRABAJO-FUTURO.md`; la del índice revisa también que IAAPS-19 no
  entre, y la de `--no-deps` lee también la guía de parra, con un caso más en `test_respaldos.py`.

Lo que cambia en pantalla: el aviso de que no se pudo mandar el enlace para cambiar la contraseña,
el de un recálculo que falló y la bitácora alterada pasan de rojo a magenta. En «Compromisos», lo
pendiente sigue el tema: la columna Pendiente del tablero y, en la lista, el filtro «Pendientes»,
el borde y el chip de cada pendiente, y el botón «Volver a pendiente» de las tarjetas. En Jinx,
Navidad, Fiestas Patrias y Halloween pasan del azul al acento del tema; en Medianoche siguen
azules, y su texto queda apenas más claro. La pantalla que se cae dice «la barra de arriba». Las
demás pantallas quedan igual.

## v0.1.58 — 16 de noviembre de 2026

**Cada cosa que se registra tiene un solo responsable.** La población la pone solo la U. de
Información para la Gestión, y las plantillas y los compromisos, con sus observaciones, los anota
solo Gestión Estratégica. El referente consulta los indicadores y los compromisos de su unidad, y
no anota nada. El administrador sigue pudiendo todo.

- **Gestión Estratégica deja de poner la población** (`dominio/acceso.py`): pierde
  `poner_poblacion`. La sigue viendo, con su historial.
- **El referente deja de anotar plantillas, compromisos, observaciones y seguimientos**: pierde
  `anotar_plantillas` y `anotar_compromisos`. Sigue viendo y exportando lo de su unidad.
- **Lo ya anotado queda como estaba**, a nombre de quien lo anotó. Si un referente dejó un
  compromiso pendiente, el seguimiento lo anota Gestión Estratégica.
- **Las rutas no cambian**: cada una pide el mismo permiso que antes. Al anotar se sigue
  revisando el alcance por unidad, por si algún día anota un rol que ve solo su unidad; dos
  pruebas le prestan el permiso al referente y muestran que sigue limitado a la suya.
- **Llegó a `develop` el 26 de noviembre de 2026**, con el PR #96 dentro del #98, después de la
  v0.1.59. Para pasar el CI, su rama subió `opentelemetry-api` a 1.45.2 el 17 de noviembre, lo
  mismo que trajo la v0.1.59.
- **Pruebas.** En la de punta a punta, Gestión Estratégica anota el compromiso de IAAPS-12 y el
  referente lo ve ya cumplido, después de que el servicio le rechazara anotarlo. Hay siete
  pruebas nuevas y dos menos, las que daban por hecho que el referente anotaba.

Lo que cambia en pantalla: para el referente, «Plantillas» y la ficha del indicador quedan sin los
botones para anotar, el tablero de «Compromisos» queda sin arrastre ni botones de seguimiento,
como lo ve Dirección, y el Inicio y la portada de «Indicadores» dejan de avisarle de plantillas
por anotar. Para Gestión Estratégica, «Población» queda sin los botones para ponerla. Una
pestaña que ya estaba abierta muestra los botones hasta recargar; si alguien los usa, el servicio
responde «Tu rol no permite hacer esto». Las demás pantallas quedan igual.

## v0.1.57 — 12 de noviembre de 2026

**Nadie entra sin la app de autenticación.** RF20 pide el código de la app siempre, y hasta
ahora quien se creó antes de los dos pasos, o tenía una contraseña puesta a mano, entraba solo
con la contraseña.

- **Con la contraseña bien y sin la app, la entrada no abre la sesión** (`servicio/acceso.py`).
  Dice «Antes de entrar tienes que configurar tu app de autenticación: pide un enlace con
  «¿Olvidaste tu contraseña?» o al administrador.», y ese enlace se la configura, porque no
  tiene una que le pida el código. No cuenta como intento fallido y queda en la bitácora. Con la
  contraseña mala la respuesta es la de siempre: no se sabe qué cuentas tienen app.
- **`usuarios clave` le pone contraseña a mano solo a quien ya tiene la app**, y lo revisa antes
  de pedirla. A los demás les sirve un enlace.
- **Antes de desplegar, conviene mandarle un enlace a cada cuenta sin app**: `listar-usuarios`
  las marca «sin app de autenticación» y `mandar-enlace` se lo manda. Si no, cada una pide el
  suyo al entrar.
- Las pruebas que entran sin tratar de los dos pasos dejan la app configurada en la base, como
  quien ya escaneó el código QR, y entran con su código (`tests/app_de_prueba.py`). Tres pruebas
  nuevas: sin la app no se entra, y a quien no la tiene no se le pone la contraseña a mano ni se
  le pide.
- **Llegó a `develop` el 26 de noviembre de 2026**, con el PR #95 dentro del #98, después de la
  v0.1.59. Para pasar el CI, su rama subió `opentelemetry-api` a 1.45.2 el 17 de noviembre, lo
  mismo que trajo la v0.1.59.

En pantalla cambia solo lo que lee, al entrar, quien todavía no configura su app.

## v0.1.56 — 12 de noviembre de 2026

**Una limpieza de podman ya no se lleva los respaldos, y la guía de parra ya no corre Python fuera
de las cajas.**

- **La base monta `krishna-respaldos`, de solo lectura** (`compose.yaml`). Hasta ahora lo montaban
  solo las cajas del respaldo y del simulacro, que se borran al terminar, y en Podman 5.8, el de
  parra, `podman volume prune` borra todo volumen que ninguna caja usa, tenga nombre o no: con un
  comando se iban los treinta respaldos. La base ya tiene todos los datos y no sale a internet, así
  que verlos desde ahí no le abre nada nuevo. Se probó en el Podman del Mac: la base arranca, lee
  los respaldos y no puede escribirlos, y `podman volume prune --all`, que en Podman 6 hace lo que
  el de parra hace sin `--all`, ya no los nombra.
- **Las migraciones, el catálogo y los atajos de usuarios corren con `podman compose run
  --no-deps`.** Cuando cambia `compose.yaml`, las cajas que ya andan quedan con la configuración
  anterior, y entonces podman-compose 1.5 baja todas las cajas antes de cada `run` y la base vuelve
  a partir justo cuando el comando se conecta. Se leyó en su código y se ve en el registro del
  despliegue de la v0.1.54, que falló así y dejó a KRISHNA caído; la espera de la v0.1.55 no
  alcanzaba, porque el `run` reiniciaba la base después de esperarla. Este despliegue cambia
  `compose.yaml`, así que es el primero que lo necesita: el servicio y la pantalla siguen
  atendiendo hasta el final.
- **`backend/herramientas/limpiar_imagenes_viejas.py` se borró.** Usaba el Python del servidor, y
  desde el 10 de noviembre en parra solo corren cajas. Con la cuota llena, la salida es pedir que
  la suban un rato para que podman borre él mismo sus imágenes viejas (`docs/DESPLIEGUE-PARRA.md`,
  sección 6).
- **El despliegue avisa antes de llenar la cuota.** Si la cuenta pasa del 75 % de la cuota blanda,
  queda un aviso en el resumen del despliegue en GitHub. El 11 de noviembre usaba 1,9 GB de 8.
- **La prueba que revisa que nada corra Python fuera de una caja lee también los comandos de
  `docs/DESPLIEGUE-PARRA.md`**, además del CD y los atajos. Otras revisan que la base monte los
  respaldos, que los `run` vayan con `--no-deps` y cómo se lee la cuota: `test_respaldos.py` pasa
  de 38 a 45 pruebas.

En pantalla no cambia nada.

## v0.1.55 — 10 de noviembre de 2026

**Los respaldos corren en cajas, y cada despliegue prueba el suyo antes de migrar.** Los
administradores de parra pidieron que en el servidor no se corra nada fuera de las cajas: el
runner sí, scripts no. El respaldo de la v0.1.53 corría con el Python del servidor.

- **El código del respaldo pasó a la imagen del servicio**, como
  `backend/src/krishna/comandos/respaldos.py`, y `backend/herramientas/respaldos.py` ya no
  existe. El `pg_dump` sale de la caja de la base y lo recibe una caja del servicio sin red, que lo
  guarda comprimido y copia los libros nuevos. Las cargas que revisa salen del mismo `pg_dump`,
  mientras pasa: son exactamente las de ese respaldo.
- **Los respaldos viven en el volumen `krishna-respaldos`**, y no en `~/respaldos/` del servidor.
  Los de antes quedaron ahí y ya no rotan: hay que borrarlos a mano, sobre todo los de antes de la
  v0.1.54, que tienen los secretos de la app tal cual.
- **El simulacro corre en cada despliegue, antes de las migraciones.** El respaldo recién hecho se
  restaura en un PostgreSQL desechable, sin red y en memoria; se revisan la bitácora y cada libro,
  que vuelve a un volumen desechable por el mismo camino que `devolver-libros`. Si algo no vuelve
  entero, el despliegue se detiene: la base no se toca sin un respaldo que se pueda usar. El
  resultado queda en `pruebas-de-restauracion.log`, dentro del volumen.
- **El despliegue espera a la base antes de respaldar y migrar.** El de la v0.1.54 falló con «the
  database system is starting up»: como cambió `compose.yaml`, la base se reinició dentro del
  `podman compose run` de las migraciones. Ahora `podman compose up -d base` la deja al día y un
  `pg_isready` espera hasta un minuto a que acepte conexiones.
- **Los atajos son comandos de podman**: `respaldar-krishna`, `listar-respaldos`, que es nuevo, y
  `devolver-libros`. `probar-respaldo` ya no hace falta: el simulacro va en cada despliegue.
- `backend/tests/test_respaldos.py`: 38 pruebas. Además de las de antes, revisan cómo se leen las
  cargas del `pg_dump`, lo que comprueba el simulacro, y que ni el CD ni los atajos corran Python
  fuera de una caja.

**Se ensayó en el Podman del Mac** con el mismo bloque de `cd.yml`, una imagen con el código, una
base y un volumen desechables y libros sintéticos procesados con el código del servicio. El
respaldo y el simulacro tardaron cinco segundos y medio. También se probó lo que tiene que fallar:
un libro cambiado en el volumen detiene el despliegue antes del simulacro, y `devolver-libros` lo
repone; un respaldo de la base cortado detiene el simulacro, y lo desechable se borra igual.

En pantalla no cambia nada.

## v0.1.54 — 10 de noviembre de 2026

**El secreto de la app de autenticación se guarda cifrado.** Era la única clave que quedaba tal cual
en la base: con una inyección de SQL o con un respaldo, alguien tenía el segundo paso de cada
persona (`docs/SEGURIDAD-DE-LA-AUTENTICACION.md`, §9).

- **AES-256-GCM, con una clave fuera de la base** (`servicio/cifrado.py`): `KRISHNA_CLAVE_DOS_PASOS`,
  32 bytes al azar que el despliegue crea en el `.env` de parra antes de migrar (`cd.yml`) y que
  `compose.yaml` le pasa al servicio. Se cifran las dos columnas: el secreto de cada persona y el que
  muestra el código QR de un enlace. Cada secreto lleva atado su lugar, así que uno copiado a otra
  fila o escrito a mano no abre nada: quien escribió bien la contraseña lee «Tu app de autenticación
  tiene que configurarse de nuevo. Pídele un enlace al administrador.».
- **Se descifra solo donde se calcula un código.** Si se pierde la clave, el enlace del administrador
  sigue funcionando y configura la app de nuevo. Un secreto del código QR que ya no se lee se
  reemplaza por otro, y el código confirmado con el anterior deja de valer (`almacen/acceso.py`).
- **Una migración cifra los que ya había** (`b5d9e3a7c214`), y la vuelta atrás los deja tal cual. Sin
  clave, y con secretos que cifrar, se detiene. Se ensayó con Alembic en una base desechable.
- **`cryptography` 50.0.2**, dependencia nueva, porque Python no trae AES. Rehace una vez la capa de
  librerías de la imagen.
- Los respaldos de antes tienen los secretos tal cual. Salen solos al cumplirse los treinta.

## v0.1.53 — 10 de noviembre de 2026

**Los libros originales se respaldan junto con la base, y un simulacro prueba que un respaldo
sirve.** Hasta aquí cada despliegue respaldaba solo la base. Los libros del volumen
`krishna-libros` no se respaldaban nunca, aunque la base guarda solo su ruta y su huella: sin el
libro no se puede volver a procesar ni revisar una carga (RN4).

- **`backend/herramientas/respaldos.py`** hace el respaldo. El CD lo corre en lugar del `pg_dump`
  que tenía escrito, y `desplegar-krishna`, que corre el mismo bloque, también. Cada respaldo deja
  la base (`.sql.gz`) y un manifiesto (`.libros`, en el formato de `sha256sum`) con la huella de
  cada libro del volumen, y copia a `~/respaldos/libros/` solo los que faltan. Un libro no cambia
  y su nombre es único, así que basta una copia: treinta copias completas ocuparían treinta veces
  el volumen, en una cuenta de 8 GB.
- **Se revisa al respaldar.** Cada copia se compara con el volumen, y cada libro que nombra la
  base con la huella que guardó. Si un libro falta en el volumen o cambió, el despliegue se
  detiene antes de migrar y dice de qué carga es; el respaldo conserva el libro como llegó, si
  alguna vez lo tuvo. Un `pg_dump` que no termina como termina uno entero tampoco pasa.
- **La rotación va por pares y solo toma los del despliegue**: quedan los treinta más nuevos,
  base y manifiesto juntos. Antes, el patrón `krishna-*.sql.gz` borraba también los respaldos a
  mano. De `libros/` sale lo que ya no nombra ningún manifiesto, así que un libro eliminado sigue
  respaldado mientras quede un respaldo de la base que lo tenga.
- **Tres atajos nuevos**: `respaldar-krishna`, un respaldo a mano de la base y los libros que no se
  borra solo; `probar-respaldo`, el simulacro, y `devolver-libros`, que vuelve a poner en el volumen
  los libros de un respaldo, sin borrar nada.
- **El simulacro** restaura un respaldo en un PostgreSQL desechable, sin red y en memoria, con la
  misma imagen de la base y los pasos de un servidor nuevo. Revisa que esté entero y que la cadena
  de la bitácora siga intacta, pasa los libros a un volumen desechable con `podman volume import` y
  compara cada uno con su huella. No toca la base ni el volumen de KRISHNA. Cada resultado queda en
  `~/respaldos/pruebas-de-restauracion.log`.
- **La restauración de la sección 7 lleva `ON_ERROR_STOP` y `--single-transaction`.** Sin eso, psql
  seguía de largo después de un error y una restauración rota parecía buena.
- **Lo que llega de afuera se revisa**, como pidió SonarCloud en el PR. Desde la terminal no se
  elige otra base, otro volumen ni otra carpeta, y un respaldo se nombra solo por su nombre: un
  valor torcido no llega a podman ni a los archivos que se borran. Un manifiesto que nombra un
  archivo fuera de la copia no se usa, y al volumen vuelven solo archivos comunes de la copia.
- `backend/tests/test_respaldos.py`: 28 pruebas sin base ni podman, de la rotación, la poda, el
  manifiesto, la copia de solo lo nuevo, lo que se conserva cuando el volumen cambió y lo que llega
  de afuera.

**Se ensayó en el Podman del Mac**, con Python 3.9 como el de parra, una base y un volumen
desechables y cinco libros sintéticos procesados con el código del servicio. Un respaldo tardó un
segundo y el simulacro, cinco. También se probó lo que tiene que fallar: una copia dañada, un libro
cambiado o borrado en el volumen, un respaldo cortado —también justo entre dos órdenes, que con el
comando de antes se habría restaurado sin un error—, uno vacío y uno con un error de SQL.

**Falta** correr `probar-respaldo` en parra: su resultado es lo que cambia la fila RNF09 del
informe. Los respaldos siguen todos en parra, en la misma cuenta (sección 8 de
`docs/DESPLIEGUE-PARRA.md`).

En pantalla no cambia nada.

## v0.1.52 — 10 de noviembre de 2026

**La entrada ya no deja saber qué cuentas existen, y la cookie de la sesión tiene su llave.**
Pendientes del relevamiento de seguridad para el informe (`docs/SEGURIDAD-DE-LA-AUTENTICACION.md`,
§7, §8, §10 y §12).

- **El quinto intento ya no avisa el bloqueo.** La quinta contraseña equivocada respondía
  «Demasiados intentos fallidos…», y una cuenta que no existe nunca lo responde: cinco intentos
  bastaban para saber si una cuenta existía. Bloqueada, además, la respuesta no pasaba por argon2 y
  salía antes. Ahora todo rechazo de contraseña dice «Usuario o contraseña incorrectos. Tras cinco
  intentos, espera 15 minutos.», también el quinto y durante el bloqueo, y la contraseña pasa por
  argon2 igual (`servicio/acceso.py`). El aviso queda en el quinto código equivocado de la app:
  quien llega al código ya escribió bien la contraseña.
- **La llave de la cookie.** Con `KRISHNA_COOKIE_SEGURA=1`, la cookie de la sesión viaja solo cifrada
  y solo a la carpeta de `KRISHNA_URL`, `/cvp` (`servicio/principal.py`). Con la llave, entrar y
  salir borran también la cookie de ruta `/`: si quedara, el navegador mandaría las dos y el
  servicio leería la vieja. Viene apagada, porque prenderla deja afuera a quien entra por la 8006
  (`docs/DESPLIEGUE-PARRA.md`, «La llave de la cookie»).
- **La variable llega al servicio.** `compose.yaml` no se la pasaba, así que escribirla en el `.env`,
  como decían los documentos, no hacía nada. Ahora se la pasa, y `tests/test_variables_de_entorno.py`
  revisa que cada variable que lee el backend le llegue al servicio.
- **El aviso del límite de nginx ya no culpa a «este computador»** (`datos/api.ts`): ahora dice
  «Hay demasiados intentos en este momento. Espera un minuto.». nginx cuenta por la dirección que ve,
  y en parra esa no es la de cada computador: por HTTPS todos llegan desde el servidor de la
  universidad, y según la documentación de Podman, sin root cambia la de origen por una interna,
  también por la 8006. Falta verlo en el registro de nginx. Contar por `X-Forwarded-For` no sirve
  mientras la 8006 esté abierta, porque cualquiera podría inventarla. Los documentos que decían
  «desde un mismo computador» quedaron corregidos.
- **Sin HSTS, a propósito** (`cabeceras-de-seguridad.conf`). Valdría para todo
  `parra.chillan.ubiobio.cl` y todas sus puertas: rompería la 8006 y las aplicaciones de otros que
  van por HTTP. Le toca a la universidad.

## v0.1.51 — 6 de noviembre de 2026

**Tema Halloween.** El quinto tema, elegido desde el botón de la entrada (`docs/TEMAS.md`).

- **Halloween** (`estilos/tema-halloween.css`): noche morada, naranja calabaza y blanco hueso,
  sobre un camino con niebla hacia un castillo, con la luna y calabazas encendidas
  (`fondo-paleta5.mp4`, de 2,4 MB a 0,9 MB). El naranja se parece a Riesgo y el morado es el
  color de baja: el morado queda en el fondo y las tarjetas, muy oscuro, el naranja es el acento
  y Riesgo va en amarillo, como en Medianoche. El título va del naranja intenso al naranja claro.
- Es el fondo más oscuro después de Medianoche: el vidrio de la entrada tapa el 70 % y las
  tarjetas de adentro el 90 %. El gris de la entrada queda en 6,00:1 y el título en 3,72.
- La lista de temas ya no pasa del borde de arriba en una ventana baja: se desplaza.

## v0.1.50 — 6 de noviembre de 2026

**Una cita al azar bajo el título de la entrada.**

- Bajo «KRISHNA» y «Cuadro de Mando Integral» va una frase corta del *Bhagavad Gita*, de
  donde sale el nombre del sistema (`docs/NOMBRE-DEL-SISTEMA.md`), con su capítulo y su verso
  (`partes/CitaAlAzar.tsx`). Hay nueve, sobre mirar con calma, actuar y que decida quien
  dirige. Se elige una al abrir la página y no cambia mientras se escribe. Las traducciones
  son propias, desde el sánscrito.
- Usa el gris medio de cada tema (`estilos/cita.css`). En los cuatro, ese gris es más claro
  que las pistas de los campos, que ya pasaban 4,8:1 sobre el vidrio de la entrada.
- La tarjeta toma el alto de su cara más larga, así que la de «¿Olvidaste tu contraseña?»
  queda con más espacio entre el título y el campo.

## v0.1.49 — 6 de noviembre de 2026

**Fondos nuevos para Jinx y Fiestas Patrias.**

- **Jinx** (`fondo-paleta2.mp4`): la misma pared con grafitis, pero ya no aparece el dibujo del
  personaje; en su lugar hay un afiche con una cara. Quedó en 2,4 MB, desde 9,5 MB.
- **Fiestas Patrias** (`fondo-paleta4.mp4`): la misma fonda, con otro movimiento; el volantín
  vuela más alto. Quedó en 0,55 MB, desde 2,3 MB.
- El contraste se midió de nuevo contra los dos videos y sigue pasando con el mismo vidrio. En
  Jinx, el gris de la entrada queda en 5,82:1 y el rosa del título en 3,31; en Fiestas Patrias,
  6,17 y 3,24. Adentro no cambia: los dos videos llegan a blanco puro, igual que antes.

## v0.1.48 — 6 de noviembre de 2026

**Temas: Medianoche, Jinx, Navidad y Fiestas Patrias.** Cada tema trae su paleta y su fondo de
video, y se elige en la entrada (`docs/TEMAS.md`).

- **El botón de los temas** va en la esquina de abajo a la derecha de la entrada, de la
  verificación del código y de la página del enlace del correo (`partes/ElegirTema.tsx`). Se
  abre hacia arriba con cada tema: su nombre y una miniatura de su fondo. Al elegir uno, la
  tarjeta se cierra hasta quedar en una línea de luz, el tema cambia ahí y la tarjeta se vuelve a
  proyectar con los colores nuevos, como al entrar al sitio (modo «se-cierra» de
  `partes/useCambioDelVidrio.ts`). La lista queda abierta, para comparar; se cierra con el mismo botón, tocando afuera o
  con Escape, y las flechas la recorren. El tema elegido queda guardado en el navegador
  (`temas/temas.ts`), y otra pestaña abierta cambia junto con esta.
- **Medianoche** es el diseño oscuro tal cual. Los azules que estaban escritos a mano en las
  hojas de la entrada, la verificación, la barra, el Inicio y las ayudas pasaron a variables
  (`--luz`, `--luz-media`, `--luz-clara`, `--luz-blanca`, los botones y el título), cada una
  con el azul de antes como respaldo. Sin otro tema puesto se compararon los 321 colores de la
  entrada antes y después, y ninguno cambió.
- **Jinx** (`estilos/tema-jinx.css`): rosa y cian neón sobre azul noche, con los 16 colores de
  `docs/TEMAS.md`, y de fondo una pared con grafitis (`fondo-paleta2.mp4`, de 120 a 30 cuadros
  por segundo y sin audio: de 8,9 MB a 2,5 MB). Las luces, el foco de los campos y los gráficos
  son rosados; el título va del cian al rosa; los botones son cian con el texto oscuro.
- **El contraste de Jinx se midió contra su video**, que llega a blanco puro: el vidrio de la
  entrada sube al 76 % y las tarjetas de adentro al 97 %. Así el gris de la entrada queda en
  5,77:1, el rosa del acento en 4,52 y el título, que es letra grande, en 3,28.
- **Navidad** (`estilos/tema-navidad.css`, nombre provisorio): noche de pino, el dorado de las
  luces y blanco nieve, sobre un bosque nevado con el árbol iluminado (`fondo-paleta3.mp4`, de
  5,3 MB a 1,6 MB). El rojo y el verde navideños son los de Bajo y En rango, así que quedan solo
  en el video y todo lo demás es dorado, también el título. Contra su video: vidrio de la entrada
  al 76 % y tarjetas al 94 %.
- **Fiestas Patrias** (`estilos/tema-fiestas-patrias.css`): el azul de la bandera, el blanco de
  la estrella y el cielo de septiembre, sobre una fonda al atardecer con la bandera y la
  cordillera (`fondo-paleta4.mp4`, de 2,5 MB a 0,6 MB). El rojo de la bandera es el de Bajo, así
  que va solo en el título; los botones son blancos y el resto, azul cielo. Es el fondo más
  claro: vidrio de la entrada al 84 % y tarjetas al 94 %.
- Las superficies que flotan y eran azul marino —la barra de arriba, los trozos de vidrio de la
  entrada, el botón de los temas— toman la noche de cada tema (`--noche`, `--noche-media`,
  `--noche-clara`), también con el valor de Medianoche de respaldo.
- El fondo toma el video y el primer cuadro del tema elegido (`partes/FondoEnMovimiento.tsx`).
  Al cambiar de tema se carga el video nuevo y, mientras tanto, se ve su primer cuadro.

## v0.1.47 — 6 de noviembre de 2026

**La entrada, como un tercer video de referencia, y un fondo de video para toda la
aplicación:** la tarjeta de vidrio con sus esquinas cortadas, el cambio animado entre entrar y
pedir el enlace, la inclinación hacia el cursor, la luz que recorre el borde y las «i» que se
abren como hologramas.

- **Una sola tarjeta de vidrio para toda la entrada** (`partes/VidrioCortado.tsx`), con las
  proporciones de la referencia: dos esquinas cortadas grandes, casi un quinto del ancho, y en
  cada corte un trozo de vidrio suelto. La usan el inicio de sesión, la verificación del código
  y la página del enlace del correo. Su forma se dibuja con las medidas reales de la tarjeta.
- **Entrar y «¿Olvidaste tu contraseña?» son dos caras de la misma tarjeta**, y el paso de una a
  otra copia el del video, medido cuadro a cuadro: lo de adentro se desenfoca y se va, de abajo
  hacia arriba; los trozos de las esquinas se encienden y viajan en diagonal al centro, donde se
  juntan en un cuadrado partido; salen dos anillos de luz, uno tras otro; el cuadrado se parte
  con un destello y los trozos vuelven a sus esquinas, con un brillo al llegar, mientras la otra
  cara aparece de arriba hacia abajo. Dura un segundo y medio. El paso al código de la app, y la
  vuelta, son el mismo cambio entre dos pantallas. Con «menos movimiento» en el sistema, el
  cambio es inmediato.
- **La tarjeta se inclina hacia el cursor** cuando pasa por encima —el lado donde está el
  cursor se acerca, hasta 7 grados— y vuelve sola al salir. Solo con mouse.
- **Dos luces recorren el borde** de la tarjeta, como cometas opuestos: una vuelta cada diez
  segundos, en el sentido del reloj.
- **Al entrar al sitio, la tarjeta se proyecta como un holograma:** nace como una línea de luz
  al medio, se estira a lo ancho, se abre a lo alto con líneas de barrido y un parpadeo, y lo de
  adentro aparece de arriba hacia abajo. Igual se abren el aviso de que KRISHNA no responde, el
  de un enlace que no sirve y la verificación del código cuando es lo primero que se abre.
- **Al abrir la página no hay foco en ningún campo**, tampoco en la del enlace del correo. Si el
  navegador lo deja en el primero por su cuenta —Safari lo hacía al cargar o al volver a su
  ventana—, se quita mientras la persona no haya tocado ni tecleado nada. Al cambiar de cara, el
  foco pasa al título, sin encender nada, para que quien usa el teclado siga desde ahí.
- **Los campos** llevan un ícono —persona, candado, sobre— y la contraseña, un ojo para verla
  mientras se escribe. El botón principal es azul claro con el texto oscuro y una flecha, y se
  enciende cuando ya no falta nada por escribir.
- El título es solo «KRISHNA», en el azul de la luz, y debajo «Cuadro de Mando Integral». El logotipo ya no va dentro de la tarjeta. El vidrio deja ver bastante
  del video de fondo, desenfocado.
- **La «i» de la entrada** se resumió a una línea —pedir un enlace al correo, o al
  administrador—; el bloqueo tras cinco intentos lo sigue diciendo el aviso de rechazo. Ya no
  se abre si el cursor pasa por donde
  estará mientras la tarjeta cambia de cara: durante el cambio, lo de adentro no responde al
  mouse.
- **Fondo de video en toda la aplicación**, en la entrada y adentro: ondas de luz azul que se
  mueven lento sobre un azul casi negro, con estrellas, en bucle (`partes/FondoEnMovimiento.tsx`).
  Reemplaza al dibujo quieto de cintas, que se borró. Se preparó desde `fondo-paleta1.mp4`
  (1920×1080 a 120 cuadros, 3,8 MB): a 30 cuadros y sin audio pesa 0,77 MB, y el bucle empalma
  sin salto. Su primer cuadro se ve mientras carga y es todo el fondo con «menos movimiento»;
  con «menos transparencia», el fondo es liso. Se monta una vez y no se recarga entre pantallas.
  En Safari quedaba quieto: React deja «muted» solo como propiedad y Safari exige el atributo
  para que un video arranque solo; ahora se pone a mano, y si el navegador igual no deja
  (ahorro de energía), arranca con el primer toque o tecla.
- **Las «i» de ayuda, en toda la aplicación:** con el mouse, la ventana se ve solo mientras el
  cursor está sobre el círculo y se cierra al salir de él; con el teclado, mientras el círculo
  tiene el foco; en un teléfono, con un toque, hasta tocar afuera. Se abre como un holograma
  —una línea de luz junto al círculo que se despliega con líneas de barrido, los colores
  corridos y un parpadeo— y se cierra igual, al revés.
- **Contraste medido** contra lo que de verdad queda detrás. En la entrada, el video
  desenfocado como lo ve la tarjeta, en el punto más claro de todos sus cuadros, en pantallas de
  375 a 2.560 px: las cuatro pantallas, con sus avisos y sus pasos, quedan sobre 4,5:1 (lo más
  justo, 4,6); para eso se aclararon los grises. Adentro, donde las tarjetas no desenfocan,
  con el punto más claro del video detrás: 2.821 textos en 13 vistas, todos sobre 4,5:1, después
  de aclarar el ícono de «Lo que pide atención» en Inicio. Donde no hay desenfoque, el vidrio de
  la entrada va opaco.

Lo que no se tomó del video: entrar con Google o Apple, crear una cuenta y «Recordarme», que
KRISHNA no tiene; las cuentas las crea el administrador.

Lo que cambia en pantalla: la entrada, el olvido de la contraseña, la verificación del código,
la página del enlace del correo y el aviso de que KRISHNA no responde. En todas las pantallas,
el fondo, que ahora se mueve, y las ventanas de las «i».

## v0.1.46 — 5 de noviembre de 2026

**Diseño oscuro, la navegación en una barra arriba y una pantalla de Inicio**, a partir de dos
videos de referencia:

- **Todo oscuro:** fondo casi negro con cintas de luz azul, tarjetas de vidrio oscuro con un
  filo claro, texto claro y acentos en azul luminoso. Es una capa sobre las hojas de siempre
  (`estilos/oscuro.css`, que cuelga de la clase `oscuro` de `<html>`): sin ella vuelve el
  diseño anterior. Los estados del indicador siguen siendo los mismos, con su nombre y su
  glifo, en tonos claros; la matriz de los meses brilla más donde el valor es más alto.
- **La barra de arriba es la navegación:** el logotipo, las secciones del rol en una pastilla
  (las de vez en cuando, en «Más»), el buscador de indicadores, que se abre con la tecla `/`, y
  el menú de la persona, con cambiar la contraseña y cerrar sesión. Se quitó el panel lateral
  con el árbol de indicadores: con la barra solo repetía lo mismo, y el recorrido de familias,
  indicadores y meses lo hacen las pantallas de Indicadores, con sus migas.
- **Inicio**, pantalla nueva: un saludo con el corte que se mira; cuatro indicadores con su
  última cifra, cómo se movió y su año en una línea; el mes a mes del que se elija, con el mes
  más nuevo encendido; lo que pide atención; los días que faltan para el próximo corte; IAAPS
  en el corte, y hasta dónde llegan los datos. Sin una nota del establecimiento, como en el
  cuadro síntesis.
- **La verificación del código de la app**, a pantalla completa: al escribir el sexto dígito,
  las casillas se ordenan en una grilla, se conectan, se funden y estallan en un visto verde, o
  vuelven a su fila y tiemblan si el código no sirve. Es la misma al entrar y en el enlace del
  correo. La entrada y el olvido de la contraseña llevan la misma tarjeta de esquinas cortadas.
- **El tablero de compromisos** conserva sus tres tonos —Pendiente azul, Cumplido cian, No se
  cumplió rojo—, ahora como acento: la cabeza de cada columna es del mismo vidrio que el resto,
  con un filo de luz de su tono arriba, y el círculo y la cuenta van teñidos de él.
- **Contraste medido** contra el peor fondo posible de cada texto, con el filo de luz más claro
  detrás: 14 pantallas, unos 2.700 textos, todos sobre 4,5:1.

Lo que cambia en pantalla: todo el aspecto. Dirección, Gestión Estratégica, la administración
y los referentes entran ahora a Inicio; la Unidad de Información para la Gestión sigue
entrando a Libros REM. Las secciones pasan del panel lateral a la barra de arriba, y el árbol
de indicadores ya no está.

## v0.1.45 — 4 de noviembre de 2026

**El despliegue corre en un runner instalado en parra.** Desde el 4 de noviembre, las máquinas de
GitHub no alcanzan a parra, que tampoco responde desde otros países, y el CD fallaba al conectarse:

- `cd.yml` ya no entra por SSH: corre en un runner que está en parra, le pide el trabajo a GitHub y
  lo ejecuta ahí. Los pasos del despliegue son los mismos, y no se abre ninguna puerta.
- **Dos candados** para que en ese runner no corra lo que no pasó por `develop`, como un pull request
  desde un fork: un guardia en parra rechaza cualquier otro trabajo, y los flujos de un fork esperan
  aprobación en GitHub.
- `backend/herramientas/instalar-runner.sh` lo instala sin permisos de administrador.
- `desplegar-krishna` despliega a mano lo último de `develop`, para cuando el runner no pueda.

En pantalla no cambia nada.

## v0.1.44 — 3 de noviembre de 2026

**Protección contra la inyección de SQL**, en banda, a ciegas y fuera de banda. El detalle está
en `docs/SEGURIDAD-CONTRA-INYECCION-SQL.md`:

- **KRISHNA ya no entra a la base como superusuario.** Entra con el rol `krishna_servicio`, que
  no puede ejecutar programas, leer archivos del servidor ni cambiar la estructura, y escribe
  solo lo que el código escribe. La bitácora, los cierres y los compromisos solo admiten agregar.
  El despliegue crea el rol y su clave; las migraciones siguen entrando con el dueño.
- **La base ya no tiene salida a internet ni puerta abierta.** Está en una red interna donde solo
  llega el servicio. Se quitó la puerta `127.0.0.1:8005`, que ya no se usaba.
- **Un error de la base ya no llega a la pantalla.** Si fallaba al procesar un libro, el motivo
  del rechazo mostraba la consulta SQL con sus valores, y quedaba igual en la bitácora. Ahora dice
  que hubo un problema con la base, y el detalle queda solo en el registro del servicio, sin los
  valores.
- **Sin `pg_sleep`**, con que se pregunta a ciegas por el tiempo, y con un límite de 10 minutos
  por consulta, para que nada se quede pegado.
- **Pruebas nuevas:** revisan que ningún SQL se arme con datos, atacan cada entrada de cada ruta
  y entran a la base con el rol para intentar lo que no debería poder. Una ruta o una tabla nueva
  entra sola en la revisión.
- El despliegue ahora comprueba que el servicio llega a la base: antes daba por bueno un servicio
  que respondía sin alcanzarla.
- Cerrar un corte con un año de treinta dígitos respondía 500; ahora explica el rango válido.

En pantalla cambia solo el mensaje de un libro rechazado por un problema con la base.

## v0.1.43 — 2 de noviembre de 2026

**Los compromisos en un tablero**, además de la lista (RF12):

- La pantalla «Compromisos» se puede ver como **tablero** o como **lista**, y cada navegador
  recuerda cuál se eligió. La lista es la de antes, con sus filtros y dos más: Cumplidos y
  No se cumplieron.
- El tablero tiene tres columnas: Pendiente en azul, Cumplido en cian y No se cumplió en
  rojo. Cumplido no es verde porque el verde dice que un indicador alcanzó su meta. Cada
  columna termina donde termina su última tarjeta, y mientras se arrastra todas llegan
  hasta abajo, para soltar sin subir. Un compromiso nuevo aparece solo en Pendiente. Vencido
  no es columna: es una etiqueta en la tarjeta, y en Pendiente lo que vence primero va
  arriba.
- **El título de una columna la abre como lista**: la lista queda filtrada por esa columna,
  con el mismo orden, y el botón Tablero vuelve.
- **Arrastrar una tarjeta a otra columna** anota su seguimiento. Al soltarla pide una nota
  opcional, y recién con Guardar queda anotado; Cancelar o Escape la devuelven. Se anota
  igual que antes: el compromiso no cambia, y queda en su historial y en la bitácora.
- El arrastre no funciona con teclado y en un teléfono es incómodo, así que cada tarjeta
  lleva también sus botones (RNF06).
- Mueven tarjetas los referentes, Gestión Estratégica y el administrador. Dirección ve el
  tablero, pero sin arrastre y sin botones.
- Las observaciones no tienen estado: en el tablero van en una lista debajo.

Lo que cambia en pantalla: «Compromisos» parte en el tablero, con el botón para pasar a la
lista, y en la lista cada compromiso lleva el color de su columna. En la ficha del
indicador, el chip «No se cumplió» pasa de gris a rojo y la nota del seguimiento ya no trae
un ejemplo; lo demás queda igual.

## v0.1.42 — 30 de octubre de 2026

**Administrar un usuario ya creado**, con el comando de usuarios y sus atajos:

- `rol` (`cambiar-rol`) le cambia el rol y cierra sus sesiones. Con otro rol que no sea
  referente se le quita la unidad, y quien pasa a referente queda avisado de que le falta.
- `renombrar` (`renombrar-usuario`) le cambia el usuario con que entra. Su correo, su
  contraseña y su app siguen iguales; lo registrado antes queda con el nombre de antes, y
  la bitácora anota el cambio.
- `nombre` (`cambiar-nombre`) le cambia el nombre de la persona.
- `eliminar` (`eliminar-usuario`) borra a quien nunca registró nada, con sus sesiones y
  sus enlaces, y pide escribir el usuario de nuevo antes. A quien registró algo no se lo
  borra, porque su nombre tiene que seguir en lo que hizo: se lo desactiva.
- Cambiar el correo ya se podía, con `correo` (`poner-correo`).

Cada cambio queda en la bitácora de auditoría. Las pantallas quedan igual.

## v0.1.41 — 30 de octubre de 2026

- **El enlace del correo va en dos pantallas.** Primero la app de autenticación —el código
  QR para configurarla, o solo el código si ya está—, y recién después la contraseña. El
  servicio revisa el código antes de pasar a la contraseña, y desde ahí hay diez minutos
  para ponerla. Antes iban juntos, y el código podía cambiar mientras se escribía la
  contraseña.
- **Menos texto** en las pantallas de la entrada: el código de la app, «¿Olvidaste tu
  contraseña?», la página del enlace y la llave del panel. Los mensajes de error del código
  también son más cortos.

Lo que cambia en pantalla: la página que abre el enlace del correo, en dos pasos, y los
textos de la entrada, de «¿Olvidaste tu contraseña?» y de la llave del panel.

## v0.1.40 — 30 de octubre de 2026

- **El código QR se ve en parra.** La regla de seguridad de nginx solo dejaba mostrar
  imágenes servidas por KRISHNA, y el QR llega incrustado en la página (`data:`): el
  navegador lo bloqueaba, y quedaba solo la clave para escribirla a mano. Ahora la regla
  permite las imágenes incrustadas, que no ejecutan nada. Se comprobó con el mismo nginx
  de parra: con la regla de antes el QR no se veía, y con la nueva sí.
- **Un registro de la seguridad de la autenticación**, en
  `docs/SEGURIDAD-DE-LA-AUTENTICACION.md`: cómo se entra, qué se propuso y por qué se
  decidió así, cómo se comprobó y qué falta.
- **Los atajos de la terminal quedan en el proyecto**, en `backend/herramientas/atajos.sh`:
  nombres cortos para el comando de usuarios, `ayuda`, y `correo-de-krishna`, que cambia la
  cuenta de Gmail por donde salen los correos. El `~/.bashrc` del servidor lo lee desde el
  proyecto, así que cada despliegue lo deja al día, y en un servidor nuevo basta una línea
  (`docs/DESPLIEGUE-PARRA.md`, «Los atajos»).

Lo que cambia en pantalla: la página que abre el enlace del correo muestra el código QR.

## v0.1.39 — 30 de octubre de 2026

**Se entra en dos pasos**: la contraseña, y el código de una app de autenticación en el
teléfono, como Google Authenticator.

- **El enlace del correo configura la app.** Además de la contraseña, la página muestra un
  código QR. Se escanea con la app y se escribe el código de 6 dígitos que muestra; la
  contraseña se guarda solo con un código que coincide, así se sabe que la app quedó bien.
  Si no se puede escanear, la página da la clave para escribirla a mano.
- **Al entrar**, con la contraseña bien, la pantalla pide el código de la app. Cambia cada
  treinta segundos, sirve una sola vez, y uno equivocado cuenta como un intento fallido:
  al quinto la cuenta se bloquea quince minutos, igual que con la contraseña.
- **Un enlace que pide uno mismo pide el código de su app**: quien entró a un correo ajeno
  sin tener el teléfono no puede cambiar la contraseña. Al quinto código equivocado, el
  enlace deja de servir.
- **Quien perdió el teléfono** le pide al administrador un `enlace`: con ese se vuelve a
  configurar la app.
- Quien se creó antes, o tiene una contraseña puesta a mano, entra solo con la contraseña
  hasta que use un enlace; `listar` lo marca «sin app de autenticación».
- El código QR lo arma `segno`, una librería nueva, sin dependencias propias. El cálculo
  del código sigue el RFC 6238, y se prueba con sus valores de referencia.
- `herramientas/medir_tiempos.py` pide el código cuando el usuario ya tiene la app.
- **KRISHNA funciona con HTTPS, en `https://parra.chillan.ubiobio.cl/cvp/`**, la dirección
  que dio la universidad. Ahí la página quedaba en blanco: pedía sus archivos a la raíz
  del servidor de la universidad, donde no están. Ahora la pantalla pide todo desde su
  propia carpeta, y funciona igual en esa dirección y en la 8006. Los enlaces del correo
  apuntan a la dirección con HTTPS.

24 pruebas más; pasan las 619.

Lo que cambia en pantalla: la página que abre el enlace del correo (el código QR y el
código de la app) y el inicio de sesión (un segundo paso para el código). Las demás
pantallas quedan igual, y ahora también se ven por la dirección con HTTPS.

## v0.1.38 — 30 de octubre de 2026

**Cada persona pone su propia contraseña**, y la puede cambiar sin pasar por el
administrador. Para eso cada usuario tiene ahora un correo.

- **Crear un usuario pide su correo y no una contraseña.** A ese correo le llega un enlace
  para poner la suya, que sirve una sola vez y vence en tres días. Así nadie más la
  conoce, y lo que la bitácora anota a su nombre lo hizo esa persona. Mientras no use el
  enlace, no puede entrar.
- **«¿Olvidaste tu contraseña?»** en la pantalla de inicio de sesión: se escribe el
  usuario o el correo y llega un enlace, que vence en una hora. La respuesta es la misma
  exista o no la cuenta, para que nadie averigüe quién tiene una, y entre un pedido y el
  siguiente hay que esperar dos minutos.
- **Cambiar la contraseña desde adentro**, con la llave del pie del panel: llega un enlace
  al correo. Tener la sesión abierta no basta, porque puede ser un computador que otro dejó
  abierto.
- Poner la contraseña con un enlace cierra las sesiones abiertas y desbloquea la cuenta.
  Si el enlace llegó al correo registrado, ese correo queda **verificado**.
- El comando de usuarios tiene dos órdenes nuevas: `correo`, para registrar o cambiar el
  correo, y `enlace`, para mandar uno nuevo. `listar` muestra el correo, si está
  verificado y si la persona ya puso su contraseña. `clave` sigue sirviendo para ponerla a
  mano cuando no hay otra salida.
- El correo sale por un servidor SMTP cifrado, que se configura en el `.env` de parra
  (`docs/DESPLIEGUE-PARRA.md`, «El correo»). Mientras no haya uno, el comando muestra el
  enlace para pasarlo a mano.
- En la base, como con las sesiones, queda solo la huella de cada enlace. El enlace lleva
  el token después de `#`, así que tampoco queda en los registros de nginx, y pedirlos
  tiene el mismo límite por computador que entrar.

47 pruebas más; pasan las 595.

Lo que cambia en pantalla: el inicio de sesión («¿Olvidaste tu contraseña?» y su ayuda),
el pie del panel (la llave para cambiar la contraseña) y una página nueva, la que abre el
enlace del correo. Las demás pantallas quedan igual.

## v0.1.37 — 29 de octubre de 2026

**Revisión completa**: el sistema probado de punta a punta, medido, y cada pantalla
recorrida con cada uno de los cinco roles. El detalle está en `docs/REVISION-COMPLETA.md`.

- **Una prueba que recorre el sistema entero**, rol por rol: Información para la Gestión
  sube los libros, Gestión Estratégica pone la meta y cierra el corte, el referente anota
  un compromiso, Dirección compara años y exporta, y el administrador encuentra cada
  acción en la bitácora a nombre de quien la hizo. Corre sola en cada push.
- **Los tiempos que pide RNF01**, con una herramienta nueva,
  `herramientas/medir_tiempos.py`. En el Mac, el cuadro síntesis responde en 0,037 s en
  el percentil 95 (el límite es 3 s), y un libro de la serie A completo se procesa en
  3,3 s (el límite es 3 minutos). Falta medirlo en parra.
- **Cinco arreglos en pantalla:**
  - Una sección que no es del rol, escrita a mano en la barra de direcciones, ahora dice
    «Esta sección no es de tu rol». Antes la barra cambiaba y la pantalla no.
  - La ficha de un indicador de otra unidad, abierta por un referente con un enlace, ya no
    dice «Todavía no tiene cifras»: dice que ese indicador no está entre los suyos.
  - Plantillas dice por qué está vacía cuando la unidad del referente no tiene ninguna.
  - Al comparar con un año sin metas puestas, el Índice dice que no se puede calcular la
    nota, en vez de «0,00 a 100,00 puntos».
  - En un teléfono, el aviso «Bajo lo esperado» del Índice ya no se sale de la tarjeta.
- La ayuda de la pantalla «Indicadores» ya no habla de cuatro familias.
- **Una segunda vuelta**, esta vez haciendo cada acción en pantalla —subir libros, poner
  la población y las metas, cerrar un corte, anotar y cumplir un compromiso, exportar— y
  midiendo cada pantalla en teléfono y en tablet. Encontró cinco cosas más:
  - Después de cerrar un corte, la ficha de un indicador seguía mostrando el cierre
    anterior hasta recargar la página. Ahora se entera al momento.
  - Cuando falta la población, la cifra del corte decía «3.020 / 0», como si se dividiera
    por cero. Ahora dice que falta el denominador.
  - En un teléfono, la ficha de un mes se salía de la pantalla: el estado del libro de
    origen no se partía en dos líneas, y la tabla del historial era más ancha que la
    tarjeta. El numerador y el denominador se leían una palabra por línea.
  - En un tablet, o con la ventana a media pantalla, las pestañas de Plantillas sacaban la
    página de la pantalla. Ahora la fila se desliza de lado, como en un teléfono.
  - Dos textos sin tilde: «¿Por qué se recalcula?» y «subió» o «bajó» al pasar sobre la
    variación de un mes.
- El README ahora explica cómo levantar el servicio en el computador, con su base y su
  carpeta de libros. Antes llegaba hasta la pantalla, que sin el servicio no muestra nada.

2 pruebas nuevas; pasan las 548.

Lo que cambia en pantalla: el Índice IAAPS (la línea del otro año al comparar, y el aviso
en un teléfono), Plantillas cuando está vacía y sus pestañas en una ventana angosta, la
ficha de un indicador que no es de la unidad, la ficha de un mes (la cifra del corte sin
denominador, y en un teléfono), y lo que se ve al escribir la dirección de una sección
ajena. Las demás pantallas quedan igual.

## v0.1.36 — 29 de octubre de 2026

**Comparar IAAPS completa entre dos años** (RF16, HU-07), para que el comité vea si lo que
decidió tuvo efecto.

- **En el Índice IAAPS**, un selector nuevo: «Comparar con el mismo corte de 2025». Al
  elegirlo, debajo de cada indicador aparece su cifra del mismo corte del otro año y cuánto
  cambió: «2025: 51,50 · baja 2,89». Arriba, la nota del corte de ese año. El cambio va sin
  color, como en la ficha: subir no es bueno ni malo por sí solo.
- **Cada cifra es la de su año, con la receta de su año**, y se dice cuando no es la misma:
  si el indicador se llamaba distinto («era IAAPS-16»), si no existía, si no se calculaba o
  si cambió lo que suma («con otra receta»).
- **Al lado, los compromisos** que tuvo entre los dos años y cómo terminaron: «1
  compromiso: 1 cumplido». Son las decisiones cuyo efecto se quiere ver.
- Un año cerrado se compara como quedó al cerrarlo.

6 pruebas nuevas; pasan las 546.

Lo que cambia en pantalla: el Índice IAAPS suma el selector «Comparar con», y con él una
línea debajo de cada indicador y la nota del otro año. Las demás pantallas quedan igual.

## v0.1.35 — 29 de octubre de 2026

**Compromisos de gestión** (RF12, HU-11, HU-12 y HU-28): cuando un indicador va mal, queda
anotado qué se va a hacer, quién lo hace y para cuándo, y después si se cumplió.

- **En la ficha de cada indicador**, un bloque «Compromisos» con el botón «Anotar un
  compromiso». Un compromiso lleva qué, quién y para cuándo, y queda en el corte que se
  está mirando. También se puede dejar una observación, por ejemplo si alguien cree que la
  cifra está mal: es solo un texto, sin responsable ni plazo.
- **El seguimiento**: «Se cumplió», «No se cumplió», o «Volver a pendiente» si se creyó
  cumplido y no lo estaba, con una nota. Un compromiso no se corrige ni se borra, y la base
  no lo deja: lo que pasa después queda anotado debajo, con quién y cuándo.
- **Una pantalla nueva, «Compromisos»**, con todos juntos para el comité: los pendientes
  primero, los que vencen antes arriba, y un filtro para ver solo los vencidos o todos con
  las observaciones. Un compromiso está vencido si sigue pendiente después de su plazo.
- **Quién ve y quién anota.** Los ve la unidad del indicador y Dirección; un referente,
  solo los de su unidad. Los anotan el referente de la unidad y Gestión Estratégica.
  Dirección los mira pero no los anota, y la U. de Información para la Gestión no los ve.
  Permisos nuevos: `ver_compromisos` y `anotar_compromisos`.
- Cada compromiso y cada seguimiento quedan en la bitácora de auditoría.

Migración `e8b0d2f4a637`. 24 pruebas nuevas; pasan las 540.

Lo que cambia en pantalla: la ficha del indicador suma el bloque «Compromisos» al final, y
el panel suma «Compromisos», con su pantalla. Las demás pantallas quedan igual, y la ficha
sigue comparando años.

## v0.1.34 — 29 de octubre de 2026

**El alcance queda en IAAPS.** COMGES, Metas Sanitarias y PRAPS, que eran parte del producto
mínimo viable, quedan como trabajo futuro. Lo que ya se sabe de cada una para retomarlas
está en `docs/TRABAJO-FUTURO.md`.

Lo que cambia en pantalla: la portada, el cuadro síntesis, la página de cada familia y el
panel dicen «trabajo futuro» de esas tres, en vez de que llegan en los próximos
incrementos. Siguen apareciendo, sin indicadores, para que se vea lo que falta. Las demás
pantallas quedan igual.

## v0.1.33 — 29 de octubre de 2026

**Los indicadores que juntan la serie A con la P.** De los 24 indicadores IAAPS, 20 tienen
cifra; antes eran 12. Los otros 4 no salen del REM: el GES, las vacunas, la base COMGES y
los egresos hospitalarios.

- **Ocho indicadores nuevos con cifra.**
  - IAAPS-7: las evaluaciones del desarrollo psicomotor del mes, contra los niños de 12 a
    23 meses en control del libro P.
  - IAAPS-6.1.A: el examen preventivo de las mujeres de 20 a 64 años; a las inscritas se
    les restan las embarazadas en control.
  - IAAPS-9.1, 9.2 y 9.3, salud mental: la población en control sale de la foto del libro P
    y se lleva mes a mes con los ingresos y los egresos de cada libro A.
  - IAAPS-13: adolescentes de 15 a 19 años en control de regulación de la fertilidad.
  - IAAPS-14 y 15, diabetes e hipertensión: se dividen por los casos que se esperan según
    la prevalencia de cada tramo de edad, la de la Encuesta Nacional de Salud que cita la
    orientación técnica.
- **Cada mes mira la foto que rige en él**: de enero a mayo, la de diciembre del año
  anterior; de junio a noviembre, la de junio; en diciembre, la de diciembre. Así arma la
  orientación técnica cada corte. El formato de la serie P de 2025 no está en el catálogo,
  así que de enero a mayo de 2026 estos indicadores dicen que les falta esa foto.
- **Una cifra que sale de dos libros se vuelve a armar sola.** Cuando llega, se archiva o
  se elimina uno de sus libros, KRISHNA rearma los meses que dependen de él, y anota una
  versión nueva solo si algo cambió. Cada versión dice por qué: «Llegó el libro P de junio
  de 2026».
- **Lo que se hizo en un mes cuenta aunque falte su denominador.** Las evaluaciones de
  marzo son parte del corte de julio, que se divide por la foto de junio, aunque marzo no
  tenga foto. Pasa igual con un mes que se calculó antes de registrar la población: antes
  quedaba fuera del corte, y la cifra salía más baja.
- **Una receta puede restar** (`operador: resta`), pedir varias columnas en una lista y
  dividir por casos esperados según prevalencia. Las casillas que restan quedan con su
  signo en el linaje.
- **El diccionario IAAPS** dice lo que resta y las prevalencias, y suma dos dudas para el
  referente: si IAAPS-7 descuenta a los niños a quienes no corresponde el test, y si
  IAAPS-9.1 divide por el 22 % de la población o por la población entera.
- **Los libros sintéticos** traen cifras en las hojas nuevas, cerca de las metas.

Migración `d4f6a8c0e215`. 31 pruebas nuevas; pasan las 516.

**Al desplegar:** los libros que ya están en parra se guardaron antes de que el catálogo
pidiera las secciones nuevas, y con ellos estos ocho indicadores dicen «hay que cargarlo
de nuevo». Hay que subirlos otra vez: archivar, eliminar y volver a subir, o generar
libros sintéticos nuevos.

Lo que cambia en pantalla: los ocho indicadores tienen cifra en la familia, el índice, el
cuadro síntesis y su ficha. En la ficha de un mes, la tabla de casillas dice de qué libro
sale cada una cuando son varios, y las que restan llevan «−»; el libro de origen nombra
también los otros libros de los que sale la cifra. IAAPS-9.1 dice «a septiembre, desde el
libro P de junio». Las demás pantallas quedan igual, y la ficha sigue comparando años.

## v0.1.32 — 27 de octubre de 2026

**Proyección al cierre del año y alcance por unidad**: lo que faltaba de software del
incremento 2.

- **La proyección** (A13). La ficha de cada indicador dice dónde cerraría el año si sigue
  como va: «~12,07 · meta 1,30». Lo que se cuenta mes a mes contra la población se estira a
  los doce meses; una proporción del mismo libro y una foto de la serie P quedan como están,
  porque no crecen con el año. Dice «en trayectoria», «en riesgo» o «ya cumplió la meta del
  año». Va en gris y con «~», sin verde ni rojo: es una estimación, no un veredicto. Un año
  terminado no se proyecta.
- **Un referente ve solo su unidad** (A10). La lista, las cifras, las casillas de origen,
  las metas, las plantillas, la proyección y las exportaciones de otra unidad no le llegan.
  Si pide una, responde «Ese indicador es de otra unidad: no está en tu alcance». Un
  referente sin unidad no ve ninguno, y la portada le dice por qué. Los demás roles siguen
  viendo todo el establecimiento.
- **De qué unidad es cada indicador** lo dice el catálogo, en `unidad_responsable`. Es una
  propuesta del equipo: falta que el CESFAM la confirme.
- **La unidad de cada usuario** se asigna por terminal, como la escribe el catálogo:
  `usuarios unidad USUARIO "Curso de Vida"`. Una unidad que no tiene indicadores se
  rechaza, y cada cambio queda en la bitácora.
- **El diccionario IAAPS** para validar con el referente (A9). `herramientas/diccionario.py`
  arma una planilla con cada indicador como lo define la orientación técnica, de qué
  casillas lo calcula KRISHNA, su unidad propuesta y las tres dudas abiertas —IAAPS-4, 12
  y 17—, con columnas para que el referente marque si está conforme. Sale del catálogo: lo
  que se valida es lo que el sistema calcula.
- **El guion y el acta de la demostración ante Dirección** (A15), en
  `docs/DEMOSTRACION-I2.md`.
- Una prueba fallaba según el orden: dos libros de prueba del mismo mes se guardaban en el
  mismo archivo y el segundo pisaba al primero. Ahora cada uno tiene el suyo.

Migración `b2d4f6a8c013`. 26 pruebas nuevas; pasan las 485.

Lo que cambia en pantalla: la ficha del indicador suma la proyección al cierre del año, y
la familia la muestra corta bajo el estado de cada indicador. La portada y el panel dicen la
unidad del referente. Un referente ve solo los indicadores de su unidad en todas las
pantallas. Las demás quedan igual, y la ficha sigue comparando años.

## v0.1.31 — 27 de octubre de 2026

**Cierre de corte y población total con historial**, para que lo informado no cambie solo.

Hasta ahora el veredicto de un corte —alcanza, bajo lo esperado— no se guardaba: se calculaba
cada vez con la meta de hoy. Corregir la meta en noviembre cambiaba lo que decía el corte de
mayo, y no quedaba cómo se había visto lo que se informó.

- **Cerrar un corte.** En el índice IAAPS, cada corte terminado tiene el botón «Cerrar el
  corte». Al cerrarlo queda fija la ficha de cada indicador del año: la cifra con su numerador
  y denominador, la meta y el documento que la fijó, la población y su documento, la versión de
  la receta, lo esperado, los puntos y el veredicto. Lo cierra quien lleva las metas: la U.
  Gestión Estratégica y el administrador (permiso nuevo `cerrar_cortes`).
- **Lo cerrado no cambia.** Desde ese momento el índice, el cuadro síntesis, la familia, la
  ficha de cada indicador y las exportaciones muestran lo cerrado. Si después llega un libro
  atrasado o se corrige una meta, se avisa: «Desde el cierre cambió un dato · IAAPS-12: la meta
  era 94,50 y hoy es 90,00». La ficha del indicador lo dice al lado de su cifra: «Cerrado el 27
  oct 2026 · hoy la meta es 90,00 %».
- **Cerrar de nuevo**, solo si algo cambió y diciendo por qué. El cierre nuevo reemplaza al
  anterior, que queda guardado y se puede ver. La base no deja cambiar ni borrar un cierre.
- Un corte que todavía corre no se cierra: el de julio se puede cerrar desde el 1 de agosto.
- Cada cierre queda en la bitácora de auditoría, con quién, qué corte y por qué.
- El Excel exportado dice si sus cifras son las de un cierre o las de hoy.
- **La población total tiene historial y pantalla.** Era un número por año que se escribía a
  mano en la base, y corregirlo lo pisaba. Ahora se pone en «Población» con su documento, una
  nueva reemplaza a la anterior sin borrarla, y cada cifra nombra la población que regía cuando
  se calculó, no la de hoy.
- «Corte cerrado» quería decir «corte que ya terminó». Ahora se dice «terminado», y «cerrado»
  es solo lo que cerró una persona.
- **Libros REM en pestañas**, en vez de una lista larga hacia abajo: primero la serie —A o P—,
  después el año, y abajo solo los meses de ese año. Cada pestaña dice cuántos faltan.

Migraciones `a3d5f7b9c104` y `f7a1c3e5b902`. 37 pruebas nuevas.

Lo que cambia en pantalla: el índice IAAPS suma, arriba de la nota de cada corte, si está
cerrado o no y el botón para cerrarlo. El cuadro síntesis dice si el corte que se mira está
cerrado. La ficha del indicador dice cuándo se cerró su corte y si hoy algo es distinto.
«Población» suma la población total, con su documento y su historial, y el panel la nombra
«Población». «Libros REM» pasa a pestañas de serie y año. Las demás pantallas quedan igual, y
la ficha sigue comparando años.

## v0.1.30 — 27 de octubre de 2026

**La serie P del REM** (A16): KRISHNA lee los libros de la serie P y calcula IAAPS-18 con
sus casillas de origen.

- **Se reconoce sola.** De qué serie es un libro se sabe por cómo se llaman sus hojas
  —A01, A02… o P1, P2…—, así que en «Libros REM» se sube igual que uno de la serie A, sin
  elegir nada. Un libro cuyas hojas no son de una sola serie se rechaza diciéndolo.
- **Se informa a junio y a diciembre.** Un libro P de otro mes se rechaza al subirlo: «La
  serie P se informa en junio y diciembre, y este libro dice marzo».
- **Sus cifras no se suman.** La serie P no cuenta lo que se hizo en el mes: cuenta
  cuántas personas hay en control a una fecha, y sumar junio con diciembre contaría dos
  veces a los mismos niños. Cada corte mira la foto que le toca, como dice la orientación
  técnica: el de julio y el de septiembre, junio; el de diciembre, diciembre. Si falta esa
  foto, el corte queda sin cifra y no toma la anterior. El de mayo no tiene foto en el
  año: la orientación técnica le hace mirar la de diciembre anterior, y eso todavía no se
  hace.
- **IAAPS-18**, la prevalencia de normalidad nutricional en menores de 2 años, se calcula
  con la sección A de P2: la fila «Normal» sobre la de niños en control, de 1 a 23 meses,
  hombres y mujeres. Son las casillas H a Y que nombra el anexo de la orientación técnica.
- Los ocho indicadores que decían «la serie P todavía no se lee» dicen ahora lo que de
  verdad les falta: juntar la serie A con la P en un mismo indicador (IAAPS-6.1.A, 7, 9.2
  y 9.3), su receta (IAAPS-13), o además una estimación de prevalencia (IAAPS-9.1, 14 y
  15). Los de 2025 dicen que el formato de la serie P de 2025 no está en el catálogo.
- Cada serie del catálogo declara en qué meses se informa y si sus cifras se suman
  (`meses` y `se_suma`). Formato nuevo: `catalogo/series/p-2026.yaml`, verificado contra
  `SP_26_V1.2.xlsm`.
- En las casillas de origen, la fila se nombra entera: «Estado nutricional · Normal», y en
  A01, «Preconcepcional · Médico/a». Antes decía solo la primera parte.
- La bitácora distingue el libro P del A del mismo mes: «Libro de junio 2026, serie P».
- El generador de datos sintéticos arma libros P de junio y diciembre
  (`datos_sinteticos.py junio 2026 P`), con cifras coherentes: los niños con estado
  normal nunca son más que los niños en control.

Migración `e5c3a7b1d904`. 29 pruebas nuevas.

Lo que cambia en pantalla: «Libros REM» va primero por serie y después por año: la serie
A, que se informa cada mes, y debajo la serie P, con junio y diciembre de cada año. El
libro P de junio no reemplaza al A de junio. La ficha de IAAPS-18 deja de decir que no se puede calcular y muestra su cifra con
«libro P de junio». El índice y el cuadro síntesis cuentan IAAPS-18 en los cortes de julio
y de diciembre. Las demás pantallas quedan igual, y la ficha sigue comparando años.

## v0.1.29 — 27 de octubre de 2026

**Bitácora de auditoría y exportaciones** (A18): RF13, RF15, RNF09 y RN9.

La bitácora:

- **Todo lo que cambia algo queda anotado**, con quién, cuándo y sobre qué: los libros que se
  suben, se procesan, se rechazan, vuelven a la cola, se archivan, se devuelven o se eliminan;
  las cifras que se publican y las que se recalculan; los cambios del catálogo; las metas, la
  población y las plantillas; las entradas y salidas del sistema, también los intentos
  rechazados; los usuarios que se crean, cambian su contraseña o se desactivan; y cada
  exportación.
- **Quién firma.** Lo que hace una persona, con su usuario. Lo que KRISHNA hace solo, como
  procesar un libro de la cola, «sistema». Lo que carga el despliegue, «despliegue». Los
  comandos de terminal, «terminal (usuario de la máquina)».
- **No se cambia ni se borra.** La base rechaza cualquier cambio, borrado o vaciado de la
  tabla. Además, cada registro guarda una huella hecha con su contenido y con la huella del
  anterior: si alguien con acceso directo a la base alterara un registro, la cadena se rompe
  desde ahí y la pantalla dice desde cuál.
- Un intento de entrada con un usuario que no existe se anota como «(desconocido)», sin lo
  escrito: podría ser una contraseña tecleada en el campo equivocado.
- **Pantalla «Auditoría»**, solo para el administrador (permiso nuevo `ver_auditoria`, HU-30):
  arriba si la bitácora está íntegra; debajo los registros, de lo más nuevo a lo más viejo, de
  a cien, con filtros por acción, persona y fechas. Cada registro dice en una frase lo que pasó
  y guarda el detalle completo en «Ver detalle».

Las exportaciones:

- **«Exportar» en el cuadro síntesis y en la ficha de cada indicador**, en Excel para leerlo o
  llevarlo a un acta, o en CSV para cargarlo en otro sistema.
- El Excel dice de qué establecimiento y qué corte es, quién lo exportó y cuándo. El del cuadro
  síntesis trae las familias, cada indicador con su estado y las brechas mayores, y tampoco
  tiene una cifra que resuma al establecimiento. El de un indicador trae su definición, su
  estado en el corte y la cifra de cada mes con su numerador y denominador.
- Las cifras van con dos decimales, como en la pantalla.
- Un texto que empieza con `=`, `+`, `-` o `@` se guarda como texto: Excel no lo ejecuta como
  fórmula al abrir la planilla.
- Cada exportación queda en la bitácora con quién la hizo, qué se exportó y en qué formato
  (RN9).

Rutas nuevas: `/establecimientos/{id}/sintesis/exportar`, `/indicadores/{codigo}/exportar`,
`/auditoria` y `/auditoria/integridad`. Migración `d2f8b6a4c917`. 26 pruebas nuevas.

Lo que cambia en pantalla: el panel lateral suma «Auditoría», después de Plantillas, solo para
el administrador. El cuadro síntesis y la ficha del indicador suman el botón «Exportar» arriba.
Las demás pantallas quedan igual.

## v0.1.28 — 25 de octubre de 2026

**Uso más fácil**, a partir de dos revisiones de todo el sistema como lo usaría alguien del
CESFAM.

Lo que confundía o hacía desconfiar:

- **Un solo veredicto por indicador, el del corte.** IAAPS-3 decía «Alcanza» en el cuadro
  síntesis y «Bajo lo esperado» en su familia, su ficha y su mes: la familia comparaba la cifra
  de un mes con la meta del año. Ahora la familia, la ficha, la portada y el cuadro síntesis
  muestran el mismo estado, el del último corte cerrado, con la cifra acumulada y lo esperado.
  La cifra de un mes se muestra sin veredicto. Ruta nueva: `/establecimientos/{id}/estado-del-corte`.
- **Las casillas de origen ya cuadran.** El detalle de un mes sumaba las del numerador con las
  del denominador bajo «del numerador» (156 donde el numerador era 53). Van en dos tablas.
- **Cada rol entra a su inicio.** La pantalla se quedaba en la del usuario anterior, y un
  referente caía en «Esta sección no es de tu rol». Cerrar sesión limpia la dirección, y una
  sección que el rol no tiene ya no se abre.
- **Libros REM por año y mes.** Un renglón por mes con el libro que rige; los que se subieron
  antes quedan plegados como «Reemplazado», y los meses que faltan se ven. «Archivar todos» pide
  confirmación, y en «Archivados» está «Devolver todos». El detalle de un libro lista lo
  calculado en orden, con su nombre, y cada cifra abre su medición.
- **Textos que ya no eran verdad**: «no queda registrado quién anotó» en Plantillas y Metas, «la
  cifra del corte todavía no se calcula» en la ficha, y «Las consultas de cada mes» en todos los
  indicadores, también en los que no cuentan consultas.
- **Indicadores sin cifras**: el buscador y el panel los muestran, marcados, y su ficha abre y
  dice qué les falta. Antes «diabetes» respondía «Nada coincide».

Más fácil de usar:

- **Las aclaraciones van en una «i»** que abre una ventana al pasar el mouse, al llegar con el
  teclado o al tocarla: subtítulos, notas, pies de los gráficos y ayudas de los formularios. A la
  vista quedan las cifras, los estados, los botones y los errores.
- **El panel lateral parte desplegado** en pantallas anchas y recuerda si se cerró. En un
  teléfono se abre encima y se cierra al elegir. El orden de las secciones es el mismo abierto y
  cerrado.
- **La portada dice lo que pide atención** según el rol: los indicadores bajo lo esperado, las
  plantillas por anotar y las metas que faltan. Las familias sin indicadores van en una línea.
- **La ficha del indicador** parte por el corte; los gráficos de detalle quedan en «Más gráficos»
  y «Un año contra otro» sigue a la vista. Desde el cuadro síntesis, el índice o un libro aparece
  «Volver» a esa sección.
- **Unidad junto a la cifra**: «51,46 %» y no «51,46».
- **Índice y Plantillas abren en el último corte cerrado**, no en el que corre. Las pestañas de
  Plantillas dicen cuántas faltan por anotar; el índice tiene nombres de columna y cada código
  abre su indicador.
- **Metas**: arriba «Faltan 17 de 24», con «Ver solo las que faltan»; los años anteriores
  plegados; el número acepta «30,5 %».
- **Población**: se puede pegar el bloque copiado de la planilla de FONASA.
- **Errores en palabras**: «KRISHNA no está respondiendo» en vez de «El servicio respondió 502»,
  y lo mismo sin red. El libro cuyo archivo se perdió dice «Súbelo de nuevo».
- En un teléfono los campos tienen letra de 16 px, para que la página no se acerque sola al
  tocarlos, y la lista de una familia se lee en tres líneas.
- **El despliegue borra las imágenes viejas.** Cada build dejaba la anterior sin nombre, y el
  27 de octubre llenaron la cuota de la cuenta en parra: 9,4 GB de imágenes contra 35 MB de
  base. Con la cuota llena podman no arranca y KRISHNA se cae. Ahora el CD corre
  `podman image prune -f` después de levantar y deja en el log cuánto espacio queda.
- **La imagen del servicio instala las librerías antes de copiar el código.** Con el código
  antes, cualquier cambio de una línea volvía a instalar las librerías enteras: 272 MB nuevos
  en cada despliegue, medido. Ahora las librerías se reutilizan mientras no cambien
  `pyproject.toml` ni `requisitos.lock`, y cada despliegue suma unos 3 MB. Probado
  construyendo dos veces con un cambio de código entre medio, aplicando las migraciones,
  cargando el catálogo y levantando el servicio desde la imagen.
- **`backend/herramientas/limpiar_imagenes_viejas.py`**, para cuando la cuota ya está llena y
  podman no arranca: lee el índice de podman y borra solo el contenido de las capas de
  imágenes viejas sin nombre que ningún contenedor usa. Sin `--borrar` solo muestra qué
  borraría. Se manda por ssh sin copiar nada a la cuenta. Probado en un almacén de podman
  aparte, con una imagen vieja, una que usa un contenedor y la actual.

Lo que cambia en pantalla: todas las pantallas cambian su forma de explicar —las notas pasan a
la «i»—. La lista de la familia, la ficha y el detalle del mes cambian el veredicto: ahora es el
del corte. La comparación entre años de la ficha queda igual.

## v0.1.27 — 25 de octubre de 2026

**Cuadro síntesis institucional** (A12): la pantalla donde entra Dirección.

- Arriba, el contexto: qué corte se mira, cuántos días faltan para el próximo y cuándo se
  calculó la última cifra. Se mira el último corte cerrado —a fines de octubre, el de
  septiembre—; de enero a mayo, cuando todavía no cierra ninguno, el que corre.
- Una barra por familia con cuántos indicadores hay en cada estado: alcanza, bajo lo
  esperado, a medio cargar, sin dato, sin meta y no se evalúa en ese corte. Las cuatro
  familias del producto mínimo viable aparecen aunque todavía no tengan indicadores.
  «Ver cuáles son» los lista por estado, y cada uno abre su pantalla.
- Al costado, las brechas mayores: los indicadores del índice que no alcanzan lo esperado,
  ordenados por cuántos puntos cuestan y no por cuán lejos está la cifra. Un 80 % de algo
  que pesa 6 importa más que un 50 % de algo que pesa 2.
- **Sin una cifra que resuma al establecimiento**, como pide el diseño de la interfaz. La
  nota del índice sigue en su propia pantalla.
- El estado de cada indicador sale del mismo cálculo del índice, para que las dos pantallas
  no digan cosas distintas. IAAPS-10, que no entra al índice, se lee por su última cifra
  hasta ese corte.
- Permiso nuevo, `ver_sintesis`: Dirección, U. Gestión Estratégica y administrador (RN7).
  Dirección entra ahora al cuadro síntesis y no al índice.

Lo que cambia en pantalla: el panel lateral suma «Cuadro síntesis» arriba, para los tres
roles que lo ven. Las demás pantallas quedan igual.

## v0.1.26 — 22 de octubre de 2026

**Arreglos de las dos revisiones del 22 de octubre**: todo lo que se puede arreglar en el
código. Lo que queda afuera, y por qué, está al final.

De la primera revisión:

- **Respaldo antes de cada despliegue.** El CD guarda un `pg_dump` en `~/respaldos/` de parra
  antes de migrar y de cargar el catálogo, y conserva los últimos treinta. Si falla, no
  migra.
- **La documentación de la API ya no es pública.** `/docs`, `/redoc` y `/openapi.json`
  repartían el mapa de todas las rutas sin sesión; ahora solo existen con
  `KRISHNA_DOCUMENTACION=1`.
- **Cabeceras de seguridad en nginx**: `nosniff`, no incrustar la pantalla en otro sitio,
  no mandar la dirección al salir, y una política de contenido que solo deja cargar lo que
  sirve el mismo KRISHNA. nginx tampoco dice su versión.
- **Cambiar la contraseña cierra las sesiones abiertas** de ese usuario.
- **«Hoy» es el día de Chile** al anotar una plantilla. El contenedor corre en UTC, y
  desde las 21:00 aceptaba documentos fechados mañana.
- **Un NaN o un infinito en una casilla** se marca como «no es una cifra». Antes un NaN
  pasaba por casilla en blanco, sin observación, y un infinito decía «tiene decimales».
- El servicio prueba cada conexión antes de usarla, así que un reinicio de la base no deja
  pedidos con error.
- Se corrige lo que decía `docs/STACK-Y-ARQUITECTURA.md` sobre la inmutabilidad: la base
  protege la cadena de versiones, pero un `UPDATE` directo no lo prohíbe, y eliminar un
  libro archivado borra sus mediciones a propósito.

De la segunda:

- **Un número imposible ya no responde «error del servidor».** Una cantidad o una edad
  enorme en «Población» llegaba a la base, que no la podía guardar, y respondía 500. Ahora
  la regla las ataja con un mensaje (edades de 0 a 120, hasta diez millones de personas
  por tramo, años de 2000 a 2100), y cualquier dato que igual no quepa responde 422.
- **Un año inválido ya no dice «otro la cambió mientras la editabas».** Población, metas
  y plantillas tomaban cualquier rechazo de la base por un conflicto de edición; ahora
  solo el de unicidad lo es.
- **Una meta de porcentaje no pasa de 100**, y ninguna meta pasa de un millón.
- **Las metas guardan quién las puso**, y el historial lo dice.
- **El acumulado del corte divide por la población del último mes**, que es la vigente, y
  no por la mayor.
- **Una pantalla que falla ya no deja la página en blanco**: dice que falló y ofrece volver,
  con el panel intacto.
- **La base no deja dos mediciones vigentes del mismo indicador y mes.** Hasta ahora lo
  cuidaba solo el procesador. La medición guarda su código y su año, y una restricción lo
  revisa; eliminar un libro archivado la revisa al final, cuando ya reenganchó la cadena.
  Si en una base ya hubiera dos, la migración lo dice y no sigue.
- **Límite de intentos de entrada por computador** en nginx: veinte por minuto, con diez
  de holgura. Pedir «quién soy» no cuenta.
- **Un libro que descomprimido pesa más de 200 MB no se abre**, y un archivo que no es
  Excel lo dice. Un REM pesa unos 12 MB por dentro; uno armado para inflarse podía tumbar
  el servidor.
- **Las sesiones que terminaron hace más de 90 días se borran** al entrar.
- **Versiones fijas.** `backend/requisitos.lock` tiene las versiones exactas con que pasan
  las pruebas, y la imagen y el CI instalan esas. Las acciones de GitHub van por commit.
- **El CI revisa más**: `ruff` sobre el backend, `pip-audit` sobre las versiones fijadas y
  `npm audit` sobre el frontend. Vite pasa a 8.3.5 por dos avisos de seguridad del
  servidor de desarrollo.
- Las partes de las recetas se traen en una sola consulta: el índice hacía una por
  indicador. Un índice para las observaciones por sección. Las pruebas ya no suponen una
  base vacía. Los temporizadores de la pantalla se cancelan y los formatos de número y
  fecha viven en un solo lugar.

**Lo que queda afuera:**

- **HTTPS.** Necesita un certificado para parra, y eso depende de la universidad. Hasta
  entonces la cookie no puede ser `Secure`.
- **La bitácora de auditoría** (RF15, RN9) es la tarea A18 del incremento 3.
- **El alcance por establecimiento y unidad** espera que el CESFAM diga de qué unidad es
  cada indicador.
- **Usuario sin privilegios y techo de memoria en los contenedores.** En parra Podman corre
  sin root, así que el root del contenedor ya es un usuario común. Cambiar el usuario
  obliga a cambiar el dueño de los libros guardados, y el techo de memoria necesita que
  parra delegue ese control a usuarios sin root; las dos cosas hay que probarlas en parra
  antes. El riesgo que motivaba el techo —un libro inflado— ya lo ataja el límite de 200 MB.
- **`curada.celda_origen` no se recorta**: es la trazabilidad de cada cifra hasta su casilla
  (RF07), y borrarla rompería eso.

Trae tres migraciones: quién puso la meta, una medición vigente y el índice de
observaciones.

## v0.1.25 — 22 de octubre de 2026

**Los indicadores vuelven a mostrar todos los años juntos.** La versión 0.1.24 los mostraba
de a un año, con un selector junto al título, y eso cortó lo que la pantalla del indicador
hace bien: comparar un mes con el mismo mes del año anterior. Se quita el selector y la
matriz «Todos los meses, todos los años» vuelve a tener una fila por año.

Para no mezclar indicadores que la orientación técnica renumeró, el catálogo de 2026 dice
qué código tenía cada uno en 2025 cuando no es el mismo, con `codigos_anteriores`:

- IAAPS-17, la caries, era IAAPS-16 en 2025.
- IAAPS-18, la normalidad nutricional, era IAAPS-17.
- IAAPS-16, la utilización de servicios, no existía.

Un código que no se declara es el mismo indicador en los dos años. Si dos indicadores
nuevos dijeran ser el mismo viejo —lo que pasaría si alguien olvida declarar una
renumeración—, el catálogo no se carga y dice cuál falta.

La pantalla del indicador avisa en qué años se llamaba distinto, y el detalle de un mes
de esos años dice su código de entonces y vuelve al indicador por el de hoy. La lista de
la familia muestra la última medición del indicador en cualquiera de sus años.

No trae migración; el catálogo cambia, y el CD lo vuelve a cargar solo.

## v0.1.24 — 19 de octubre de 2026

**KRISHNA lee los libros de 2025.** Entra un segundo año normativo sin tocar el motor de
cálculo, que es lo que pide RNF05: se declaró el formato y se escribieron las recetas.

- `catalogo/series/a-2025.yaml` declara el formato REM serie A 2025 (SA_25_V1.5, la
  última versión que publicó el DEIS, que queda en `formatos-rem/2025/`). Las dieciocho
  secciones están en las mismas filas que en 2026.
- `catalogo/indicadores/iaaps-2025.yaml` trae los veintidós indicadores de la orientación
  técnica IAAPS 2025 v2, con su numeración, sus metas nacionales, sus pesos y sus
  cortes. Pide las mismas celdas del REM que la de 2026, salvo un texto del formato: en
  A08 el encabezado de las edades dice «RANGO ETARIO (en años)», y las recetas de
  IAAPS-3 y 4 lo piden así.
- La orientación técnica renumera de un año al otro: en 2025 la caries es IAAPS-16 y la
  normalidad nutricional IAAPS-17; en 2026 son la 17 y la 18. Por eso Indicadores, la
  familia y el indicador se miran **un año a la vez**, con un selector de año junto al
  título: juntar los años por código mezclaría indicadores distintos bajo un mismo
  nombre. Comparar entre años queda para un paso siguiente.
- Una prueba nueva revisa que cada parte de cada receta encuentre sus casillas en el
  formato en blanco de su año, antes de que llegue un libro.
- El generador de libros sintéticos acepta el año: `datos_sinteticos.py MES 2025`.

Para calcular los indicadores de 2025 hace falta la población de 2024: la total para
IAAPS-3 y 5, y por sexo y edad para 6.1.B, 6.2, 8 y 16. Las metas del CESFAM para 2025
no están en ningún documento del proyecto: hasta ponerlas en «Metas», los indicadores de
2025 salen sin meta y el índice de 2025 queda como un rango.

Para el referente IAAPS: la orientación de 2026 dice que IAAPS-17 se evalúa solo en los
cortes 2 y 4, pero en la de 2025 esa misma frase hablaba de la normalidad nutricional,
que en 2025 era la 17. Parece un número que no se actualizó al renumerar.

No trae migración.

## v0.1.23 — 19 de octubre de 2026

**Inicio de sesión y acceso por rol.** Para entrar a KRISHNA ahora hay que iniciar
sesión, y cada usuario tiene uno de cinco roles: Dirección, referente de programa, U.
Información para la Gestión, U. Gestión Estratégica y administrador.

- El rol decide qué se puede hacer. Ver los indicadores es de todos. El índice IAAPS es
  de Dirección, Gestión Estratégica y el administrador (RN7). Los libros REM son de la
  U. Información para la Gestión; las metas, de Gestión Estratégica; las plantillas, de
  los referentes y Gestión Estratégica. El administrador puede todo.
- El servidor revisa el permiso en cada pedido: sin sesión responde 401, y sin permiso,
  403. La pantalla además esconde lo que el rol no puede usar.
- Cada uno entra donde trabaja: Dirección al índice, la U. Información a los libros y el
  resto a los indicadores. En el pie del panel van su nombre, su rol y el botón para
  cerrar sesión.
- Lo que se registra queda a nombre de quien lo hizo: los libros subidos, la población y
  las plantillas, que hasta ahora decían «pantalla».
- La contraseña se guarda procesada con argon2id. La sesión dura diez horas. Cinco
  intentos fallidos seguidos bloquean quince minutos, y a un usuario inexistente y a una
  contraseña mala se les responde lo mismo.
- Los usuarios se crean con `python -m krishna.comandos.usuarios` (ver
  `docs/DESPLIEGUE-PARRA.md`). **Después de desplegar nadie puede entrar hasta crear el
  primer administrador.**

Las pruebas recorren todas las rutas del servicio: sin sesión, todas responden 401, y
con cada rol, cada ruta que no le toca responde 403 (RNF02). Si mañana se agrega una
ruta sin proteger, fallan solas. Trae una migración que el CD aplica sola.

Todavía falta el alcance por unidad: un referente ve los indicadores de todos los
programas, porque el catálogo aún no dice de qué unidad es cada uno.

## v0.1.22 — 19 de octubre de 2026

**El índice IAAPS de cada corte.** La pantalla nueva **«Índice IAAPS»** muestra, para
cada uno de los cuatro cortes del año, la nota del establecimiento y lo que aportó cada
indicador, con la regla de la orientación técnica:

- Cada indicador aporta lo que cumple de lo esperado, por su peso. Los pesos van en el
  catálogo y suman 100; los de los que no entran al corte se reparten entre los demás.
- Los de cumplimiento total esperan la meta entera en cada corte; los progresivos, el
  30 % a mayo, el 50 % a julio, el 70 % a septiembre y el 100 % a diciembre.
- Pasarse no suma más de lo que pesa. Cero de cero en un corte completo cuenta como
  cumplido. IAAPS-10, las garantías GES, se evalúa aparte y no entra.
- La nota se ubica en su tramo de rebaja: sobre 90 sin rebaja, 80 a 90 un 4 %, 70 a 80
  un 8 % y bajo 70 un 12 %. En el cuarto corte no se rebaja.

Lo que no se sabe no se rellena: un indicador sin cifra, sin meta o con el corte a
medio cargar deja sus puntos sin saber, y la nota se muestra como un rango —lo que daría
si todos esos sacaran cero y si sacaran cien—. El tramo se dice solo cuando el rango
entero cae en uno.

Dos cosas cambian de paso. El mes cuyo denominador dio cero cuenta ahora en el acumulado
del corte, con sus ceros: el libro está y dice que no hubo nada que contar. Y queda
anotado para el referente IAAPS cómo se lee IAAPS-4, que se cumple hacia abajo: pasarse
de la meta se toma como la meta dividida por el resultado.

No trae migración, pero el catálogo cambió: el CD lo vuelve a cargar solo.

## v0.1.21 — 19 de octubre de 2026

**IAAPS-1, 2.1 y 2.2 se anotan en plantillas.** Con ellos, de los veinticuatro IAAPS se
calculan once, y los veinticuatro están declarados.

Estos tres no salen del REM sino de un documento: la plataforma de autoevaluación MAIS y
el formulario de la visita de supervisión del Servicio de Salud. La pantalla nueva
**«Plantillas»** deja anotar, por año y corte, lo que dice el documento, con su fecha:

- **IAAPS-1**, autoevaluación MAIS: sí o no, en los cortes 3 y 4.
- **IAAPS-2.1**, horario de 8 a 20: sí o no, en cada corte.
- **IAAPS-2.2**, fármacos trazadores: los 22 del anexo 2, uno por uno, de los que cuentan
  para el índice los 12 trazadores.

La plantilla es parte de la receta del catálogo, y cambiarla da otra versión. Al anotar
se calcula la medición del corte, en su último mes; cada corte vale por sí mismo y no se
acumula desde enero. Un punto que cuenta sin responder no es un no: no se puede guardar.
Una anotación nueva reemplaza a la anterior, que queda, y la ficha de la medición
muestra el documento, la fecha y cada respuesta, con las que faltaron primero.

La orientación técnica mide 1 y 2.1 por comuna; aquí se miden para un centro, así que
valen 100 % o 0 %, y lo dicen. Trae una migración que el CD aplica sola.

## v0.1.20 — 19 de octubre de 2026

**Los libros se pueden archivar y, archivados, eliminar.**

La pantalla «Libros REM» tiene ahora dos pestañas. En **Guardados**, cada libro se puede
archivar, o todos de una vez: sale de la lista, no se procesa ni se recalcula, y sus
cifras dejan de contar en todas las pantallas, pero no se borra nada y se puede
devolver. En **Archivados**, cada libro se puede devolver o **eliminar definitivamente**,
o todos de una vez, siempre después de confirmar. Son dos pasos a propósito, para que
nadie borre un mes de un clic.

- Eliminar borra las casillas, las observaciones, las mediciones con su linaje y el
  archivo del disco, este último solo si vive en la carpeta de los libros. Queda anotado
  qué libro se eliminó y cuándo.
- Si un libro más nuevo del mismo mes había reemplazado una cifra del eliminado, la
  cadena se reengancha a la anterior, como si el eliminado nunca se hubiera subido.
- Un libro eliminado deja de estar repetido: el mismo archivo se puede volver a subir.
- Cada medición dice ahora de qué carga salió; las que ya existían lo toman de su linaje.

Cada libro lleva el icono de Excel, y la lista se acomoda al ancho disponible, también en
un teléfono.

Trae una migración —archivar, y la carga de cada medición— que el CD aplica sola. Sin
inicio de sesión, cualquiera que entre puede eliminar: con datos reales, eso tiene que
esperar al acceso por rol.

## v0.1.19 — 19 de octubre de 2026

**Cuatro indicadores más, los que dividen por un tramo de la población.** Con ellos se
calculan ocho de los veinticuatro IAAPS.

- **IAAPS-6.1.B y 6.2, examen de medicina preventiva.** Los exámenes de A02 sección B,
  de los hombres de 20 a 64 años y de las personas de 65 y más, por esas mismas
  poblaciones. Cada examen cae en una sola de las cuatro filas de estado nutricional, así
  que entre ellas están todos.
- **IAAPS-8, control de salud integral de adolescentes.** A01 sección D, de 10 a 19 años,
  por los adolescentes inscritos de los dos sexos.
- **IAAPS-17, menores de 3 años libres de caries.** La fila del índice CEOD igual a cero
  de A09 sección C, por los niños de 0, 1 y 2 años. La tabla tiene otra fila con valor
  «0», la del número de dientes, y la receta nombra las dos celdas de la fila para no
  contarla.

Para verlos hace falta la población por sexo y edad del año anterior, escrita en la
pantalla «Población»; sin ella quedan no calculables y lo dicen. El generador de libros
sintéticos llena ahora A02, A09 y A01; A01 no se llenaba nunca, así que el denominador de
IAAPS-4 tampoco tenía sus controles de A01 en la demostración.

6.1.A sigue sin calcularse: el denominador de las mujeres descuenta a las embarazadas
bajo control, que vienen de la serie P.

## v0.1.18 — 19 de octubre de 2026

**La población inscrita por sexo y edad, y recetas que dividen por una parte de ella.**

Varios indicadores IAAPS no dividen por toda la población sino por un tramo: los hombres
de 20 a 64 años, las personas de 65 y más, los adolescentes de 10 a 19, los niños
menores de 3. Hasta ahora el sistema solo conocía la población total, escrita a mano en
la base.

- **La pantalla «Población».** Se escribe la población validada de un año en tramos por
  sexo, con el documento de FONASA del que sale, y se compara su suma con la total
  registrada. Cambiarla guarda un documento nuevo y deja el anterior en el historial,
  igual que las metas. Un tramo que no viene en el documento se deja vacío: nunca un
  cero por un dato que no se tiene.
- **Recetas por tramo.** Una receta puede declarar `denominador_fuente:
  poblacion_por_tramo_anio_anterior` y su `tramo_de_poblacion`. Se suman los tramos
  guardados que caben enteros; si uno queda partido o falta un pedazo, la medición queda
  no calculable y dice cuál de las dos cosas pasó. La ficha nombra el documento con que
  se calculó, aunque después llegue otro.
- **Un denominador cero ya no tumba el libro.** El motor dividía por cero y el error
  cortaba el procesado de todos los indicadores del libro; con IAAPS-12 bastaba un mes
  sin gestantes ingresadas. Ahora esa medición queda no calculable y lo dice.

Trae una migración, la población por tramos, que el CD aplica sola. Todavía ningún
indicador del catálogo divide por un tramo: 6.1.B, 6.2, 8 y 17 son lo que sigue.

## v0.1.17 — 18 de octubre de 2026

**Dos indicadores IAAPS más se calculan: el 5 y el 12.** Con ellos son cuatro de
veinticuatro.

- **IAAPS-5, tasa de visita domiciliaria integral.** Las visitas a familias de A26
  secciones A y A.1 y de A33 sección B, por familia. La orientación técnica estima las
  familias como la población inscrita dividida por 3,3, así que la receta divide por la
  población y multiplica por 3,3; la ficha lo explica en una advertencia. En A26 A.1 las
  mismas visitas vienen contadas por condición y por edad, y se toma solo un reparto.
- **IAAPS-12, ingreso precoz a control de embarazo.** De las gestantes ingresadas en A05
  sección A, las que llegaron antes de las 14 semanas, más la columna de control precoz
  extrasistema, como pide la orientación técnica. Lleva una advertencia: el formato no
  deja que esa columna supere a las precoces, lo que sugiere que podrían ser las mismas
  gestantes, y falta confirmarlo con el referente IAAPS.

Los dos se miden en los cuatro cortes. El generador de libros sintéticos llena ahora
A05, A26 y A33, y en A05 deja las ingresadas precoces por debajo de las ingresadas.

Los libros que ya estaban cargados no tienen esas tablas leídas, porque el catálogo no
las conocía cuando se procesaron; un libro ya cargado tampoco se puede volver a subir.
Para ver estos indicadores en parra hay que subir libros nuevos.

Los otros cuatro de la serie A —6.1.B, 6.2, 8 y 17— dividen por la población de un sexo
o un tramo de edad, y esa todavía no se registra.

## v0.1.16 — 18 de octubre de 2026

**Seis cargas viejas de parra dejan de verse rechazadas.**

Después de desplegar la v0.1.14, «Libros REM» mostró rechazadas seis cargas del 12 y
el 14 de septiembre, con el error de Python y una ruta del computador desde donde se
cargaron. Se habían procesado bien: tienen sus casillas y sus mediciones. Lo que pasó
es que en esos días el sistema guardaba y calculaba, pero todavía no validaba ni
anotaba en qué quedaba la carga, así que quedaron en «recibida». La v0.1.14 le cambió el
significado a «recibida» —ahora es «esperando su turno»— sin hacerse cargo de las que
ya estaban, y el procesador las tomó como pendientes. Buscó sus libros, que nunca
estuvieron en parra, y las rechazó. No se borró nada.

Ahora tienen su propio estado, **«sin validar»**: se procesaron y nadie revisó sus
casillas. No se reintentan ni se vuelven a procesar, y su detalle dice eso en vez de
«sin observaciones». Una migración las reconoce sola, sin mirar fechas, y el CD la
aplica.

Y si algún día falta el archivo de un libro, el rechazo lo dice con una frase —«No se
encuentra el archivo del libro»— en vez del error de Python.

## v0.1.15 — 18 de octubre de 2026

**Las metas se pueden poner desde la pantalla, con su documento y sin borrar la
anterior.**

El Servicio de Salud fija las metas de cada establecimiento por oficio, y llegan cuando
llegan. Hasta ahora solo se podían escribir en `catalogo/metas/`, así que cada oficio
esperaba a que alguien del equipo editara un archivo y desplegara. Ahora la pantalla
«Metas» muestra cada indicador con la meta que le rige, el documento que la fija y si
vino del catálogo o se puso a mano, y desde ahí se pone o se cambia el mismo día que
llega el documento (RNF04).

Tres reglas, que la pantalla no deja pasar y el servicio vuelve a revisar:

- **Ninguna meta sin el documento que la fija.**
- **Cambiar una meta no borra la anterior.** Se guarda otra que la reemplaza, igual que
  las mediciones, y la pantalla muestra el historial. Cada medición se compara con la
  que rige hoy.
- **No se pisa una meta que no se vio.** Si dos personas la cambian a la vez, la base
  deja pasar a una sola; a la otra la pantalla le muestra la que quedó y le pide
  revisarla antes de volver a guardar.

El catálogo sigue cargando sus metas en cada despliegue, pero ahora **no pisa una puesta
a mano**: llena lo que está vacío y corrige lo que él mismo puso. Si el archivo dice
otra cosa, el despliegue lo avisa.

Esto resuelve también lo que avisó el último despliegue: en parra las 24 metas del Ord.
N°255 no se guardaron porque son del código DEIS 117301, y el establecimiento
registrado allá es el sintético, 123456. Se pueden poner a mano para ese.

Trae una migración —el historial de metas— que el CD aplica sola. Todavía no queda
**quién** cambió una meta, porque no hay inicio de sesión: queda cuándo y con qué
documento.

## v0.1.14 — 18 de octubre de 2026

**Subir un libro deja de esperar a que se procese, y la pantalla deja de descargarlo
todo al abrir.**

### Guardar ahora, procesar después

Subir un libro esperaba a que se leyera, validara y calculara entero antes de soltar la
pantalla, y se subía de a uno. Ahora subirlo **solo lo guarda**, en menos de un segundo,
y el servicio lo procesa después, **de a uno y en orden de llegada**, aunque quien lo
subió ya haya cerrado la pestaña. La pantalla «Libros REM» acepta varios archivos de
una vez y muestra la lista de libros guardados con el estado de cada uno: en espera,
procesando, listo, en cuarentena o rechazado.

De a uno a propósito: la búsqueda de la medición vigente y el reemplazo no están
protegidos contra dos cargas simultáneas del mismo mes, que podrían dejar dos vigentes
del mismo período. Un candado de la base asegura un solo procesador.

Hay dos clases de rechazo. **Al guardar** —repetido, sin mes, de un establecimiento
desconocido— no queda nada, igual que antes. **Al procesar**, el libro ya estaba en
disco y se queda, rechazado y con su motivo, porque es evidencia de lo que llegó; sus
casillas no quedan a medias. Un rechazado se puede **reintentar** sin subirlo de nuevo.
Si el servicio se reinicia a la mitad, la cola se retoma sola al arrancar.

Con subidas en lote apareció un riesgo que antes no se notaba: el archivo se nombraba
con la hora al segundo y se escribía antes de revisar si estaba repetido, así que dos
libros con el mismo nombre subidos en el mismo segundo se habrían pisado en disco.
Ahora va al microsegundo y se crea en modo exclusivo.

### Los datos se piden cuando se abren

Al abrir el sistema se pedían todas las mediciones de todos los indicadores. Ahora se
pide solo el catálogo —una fila por indicador, con su última medición—, y los meses de
un indicador se piden cuando se abre, en el panel o en su pantalla, y quedan guardados.
Medido en pantalla: al abrir no se pide ninguna medición, y abrir un indicador pide sus
meses una sola vez.

### Arreglos

- **El denominador de IAAPS-4 se mostraba como la población inscrita de FONASA**,
  cuando sale del mismo libro. La ficha le pegaba la población a cualquier medición
  con denominador.
- **Los mensajes del servicio llegaban a la pantalla sin tildes**: «no hay una
  seccion», «ya se cargo», «Validacion».
- **La portada decía «2 indicadores»** mientras la familia listaba quince. Ahora dice
  «15 indicadores · 2 con cifra».

---

## v0.1.13 — 18 de octubre de 2026

**El sistema empieza a decir si un número alcanza.** Hasta aquí KRISHNA medía y no
juzgaba, porque sin meta no se puede decir si un número está bien.

### Las metas del Ord. N°255

El Ordinario N°255 del 8 de mayo de 2026 fija las veinticuatro metas IAAPS del CESFAM
Violeta Parra, y entra entero al catálogo. Van en su propia tabla y no dentro de la
definición: la meta es del establecimiento y la receta no, y cambian por documentos
distintos. Tres no traen número —la 11 «no aplica», la 16 y la 19 «línea base»— y se
guardan como lo que dicen, no como cero.

### Cuándo un número cumple

La regla vive en el dominio y es corta a propósito. **La meta 4 se cumple hacia
abajo**: derivar menos al nivel secundario es cumplir. Y sin meta que exija un número
no se emite veredicto. En pantalla, verde y rojo aparecen por primera vez, porque son
los dos colores reservados para esto; cada uno lleva además un glifo, y su contraste
supera el 4,5 que pide RNF06.

### La familia completa y la cifra del corte

La familia se lista desde el catálogo: los quince indicadores IAAPS declarados, los que
tienen cifra con su cifra y los demás diciendo qué les falta. Y cada mes muestra la
**cifra del corte** —lo acumulado desde enero, que es lo que se informa al Servicio de
Salud—; el corte muestra la cifra pero no emite estado, porque la orientación técnica
no dice si la meta anual se prorratea en los cortes intermedios.

### IAAPS-4 al catálogo, y libros más rápidos

IAAPS-4 había entrado como migración y en una instalación limpia no existía; ahora vive
en el catálogo. Y abrir un libro REM pasó de 3,8 a 0,85 segundos, leyendo en modo de
solo lectura: 158.433 celdas comparadas contra la lectura de antes, sin una diferencia.

---

## v0.1.12 — 17 de octubre de 2026

**La familia IAAPS deja de verse más chica de lo que es, y entra el primer indicador
con denominador del REM.** Dos trabajos que llegaron juntos a parra.

### Los trece que todavía no se pueden calcular

De los veinticuatro indicadores que el Ord. N°255 le fija al CESFAM para 2026, trece no
se pueden calcular con lo que el sistema lee hoy. Nueve esperan el lector de la serie P
del REM. Los otros cuatro no salen del REM en absoluto: la 10 del registro de garantías
GES, la 11 del Registro Nacional de Inmunizaciones, la 16 de la base del registro COMGES
y la 19 de los egresos hospitalarios del DEIS.

Quedan **declarados igual**, cada uno con su enunciado, su numerador, su denominador, su
medio de verificación y la razón por la que todavía no se calcula. Están porque
esconderlos sería peor: un cuadro que muestra once indicadores de una familia de
veinticuatro deja al que lo mira creyendo que vio la familia entera. Ninguno produce una
medición: no hay de dónde sacar el número y no se inventa uno.

Para esto el contrato del catálogo cambió: un indicador **dice de dónde sale su
numerador, o dice por qué todavía no se puede calcular**, nunca las dos cosas y nunca
ninguna. Las dos juntas dejarían al sistema calculando algo que el propio catálogo da
por imposible.

Las causas están verificadas una por una contra los medios de verificación de la
orientación técnica, no escritas de memoria.

### IAAPS-4

Trabajo de Antonia Merino. Es el primer indicador cuyo **denominador sale del REM** y no
de la población inscrita: divide las interconsultas generadas por el total de controles y
consultas médicas realizadas en APS, y las dos cifras están en el mismo libro, repartidas
en nueve secciones de siete hojas.

Trajo también el **selector de fila por significado**: en A01 una fila no es
«Preconcepcional» ni «Médico/a» por separado, es las dos cosas juntas, y la receta tiene
que poder elegir por eso. Es lo que aprovecha la `ruta_fila` que la versión 0.1.10 empezó
a guardar.

---

## v0.1.11 — 8 de octubre de 2026

**El catálogo deja de vivir escrito a mano en la base y pasa a ser archivos.** Agregar un
indicador era escribir una migración con su SQL adentro; ahora es editar un archivo de
texto que se lee, se revisa en un pull request y se vuelve a cargar cuantas veces haga
falta.

El problema que resuelve no era teórico. Ninguna migración creaba la versión 1 de
IAAPS-3: la que existe agrega la versión 2 y, si no encuentra la 1, no hace nada y no
avisa. En parra la versión 1 la escribió alguien a mano, y una base nueva quedaba sin
ningún indicador.

### Dos carpetas, porque son dos cosas

En `catalogo/series/` está dónde queda cada tabla dentro de un formato del REM; en
`catalogo/indicadores/`, la receta de cada indicador. Separadas porque el formato lo
cambia el Ministerio y las recetas la orientación técnica, y casi nunca el mismo año. Las
cinco secciones de IAAPS-3 están verificadas contra `SA_26_V1.2(19.02.26).xlsm`.

### Se revisa antes de tocar la base

Un catálogo mal escrito no falla: lee casillas que no corresponden y entrega un número
que parece bueno. Contra esa clase de error se rechazan, con la razón escrita en
español, un piso de encabezado sin su nombre —el lector los empareja de a uno y si sobra
uno lo ignora en silencio—, datos que empiezan antes del encabezado, una receta que pide
columnas por un nivel que su sección no declara, y una que apunta a una sección que no
existe.

### Qué cambia una receta y qué no

Cambiar lo que altera el número —el factor, de dónde sale el denominador, las partes del
numerador— guarda una **versión nueva** y deja intacta la anterior, porque las mediciones
ya calculadas apuntan a ella (RN2). Arreglar cómo está escrito un enunciado se corrige
donde está: el número es el mismo, y una versión nueva diría que hubo un cambio de regla
que no hubo. Tiene precedente: la migración `c4b8e2d1a930` corrigió así el «ano» de
IAAPS-3.

Cargar dos veces el mismo catálogo no cambia nada la segunda vez, y por eso el despliegue
lo corre siempre, después de las migraciones y antes de levantar el servicio. El primer
despliegue sobre parra lo confirmó: no nació ninguna versión, se corrigieron las tildes
de dos secciones y el medio de verificación de IAAPS-3.

---

## v0.1.10 — 2 de octubre de 2026

**El lector de la serie A entiende las filas de varias dimensiones.** Trabajo de Antonia
Merino, con ajustes de nombre antes de entrar.

Hasta ahora una fila del REM se identificaba con una sola etiqueta: la columna donde dice
cómo se llama. Hay secciones donde eso no alcanza. En A01 una fila no es «Preconcepcional»
ni «Médico/a» por separado, es las dos cosas juntas, y guardar solo una pierde la mitad del
significado de la casilla.

- **`ruta_fila`** guarda la identidad completa de la fila de cada casilla, como jsonb. Es
  para las filas lo que `ruta_encabezado` ya era para las columnas.
- **`dimensiones_de_fila`** dice, en el catálogo de secciones, qué columnas de la hoja
  forman esa identidad. Las secciones que no la definen siguen funcionando igual que antes:
  nace en NULL y el lector solo arma la ruta cuando la sección la tiene.
- **Lectura de etiquetas jerárquicas y celdas combinadas**, verificada sobre las 27 hojas
  de la serie A y con estructuras reales de distinta cantidad de dimensiones.

El dato se guarda desde ahora; la pantalla de trazabilidad todavía no lo muestra, porque la
consulta del linaje no lo pide. Eso llega después.

### Lo que se ajustó antes de entrar

- **`columnas_etiquetas` pasó a llamarse `dimensiones_de_fila`.** Convivía con
  `columna_etiquetas` —sin la «s»— en la firma del lector, en el dataclass y en la tabla
  `seccion_rem`. Uno es un número de columna y el otro un diccionario de columnas, y Python
  acepta los dos como argumento con nombre: escribir uno por otro no habría dado error, solo
  habría pasado el argumento equivocado en silencio.
- **El docstring de la migración decía `Revises: a7c25e10b9d4`** y el código decía otra cosa.
  Alembic usa la variable, así que funcionaba; el comentario quedó de cuando se creó el
  archivo, antes de ponerlo sobre `develop`.

46 pruebas pasan con la base de pruebas levantada, y `alembic heads` devuelve una sola.

## v0.1.9 — 21 de septiembre de 2026

El panel lateral deja de ser una franja pegada al borde. No cambia nada de lo que el
sistema calcula.

### Flota, con esquinas redondeadas

Se separa diez píxeles de los bordes de la ventana y el fondo de la página se ve
alrededor. Eso le da el aire y deja que sus esquinas se redondeen, con una sombra suave
debajo.

Tres cosas tuvieron que acompañarlo: el alto dejó de ser la ventana entera y pasó a ser la
ventana menos ese aire dos veces; el panel se pega a diez píxeles del borde de arriba al
hacer scroll, no a cero; y **el contenido se recorta con las esquinas**, porque sin eso las
esquinas se redondean pero lo de adentro no se entera y se sale por ellas.

### Abrir y cerrar se mueve

Antes saltaba de sesenta píxeles a doscientos noventa de un cuadro al siguiente. Ahora el
ancho recorre esa distancia en 320 milésimas, con una curva pareja: acelera al salir y
frena al llegar.

**Lo que se anima es la columna de la grilla, no el ancho del panel**, y está medido: el
panel es una celda de esa grilla, y cuando su columna se dimensiona sola el navegador no
anima el ancho de la celda —ni siquiera empieza la transición—. Tampoco sirve escribir el
ancho en una variable de CSS: cuando lo que cambia es la variable, la transición de la
propiedad que depende de ella tampoco arranca. Así que el ancho viaja del panel al armazón,
que lo escribe en la columna, que sí se anima.

Arrastrando el borde derecho no hay transición: con ella el ancho iría siempre unas
centésimas atrás del dedo y el arrastre se sentiría pegajoso. Y el contenido, que se cambia
de golpe porque son dos árboles distintos y no el mismo encogido, entra con un desvanecido
corto para que el cambio no se lea como un salto.

### Las flechas se fueron al pie

Contraído, la flecha de desplegar estaba metida entre el logotipo y la lupa, y ahí se leía
como un ícono de navegación más —uno que no lleva a ninguna parte—. Las dos flechas pasan al
pie del panel, separadas de lo que navega por el borde del pie de usuario, y **en el mismo
sitio en los dos estados**: así no se mueven de lugar al abrir y cerrar. Desplegado el botón
se estira y lleva su nombre escrito, «Colapsar»; contraído es solo el ícono. La lupa subió al
primer lugar del riel, que es lo que se busca primero.

## v0.1.8 — 20 de septiembre de 2026

**La marca de KRISHNA entra a la aplicación.** El ícono va en la pestaña del navegador, donde
hasta ahora había un rayo violeta que no era de nadie, y en la esquina del panel lateral
cuando está colapsado, donde había una letra K.

Los archivos venían en más de un mega cada uno, que para una marca de 38 píxeles es absurdo:
el ícono queda en 256 px y 108 kB, más una copia de 180 px para cuando se guarda en la
pantalla de inicio de un teléfono.

**El logotipo completo va en el panel desplegado**, y el ícono solo cuando está colapsado.
La lámina que había juntaba el logotipo y el ícono uno al lado del otro; se recortó el
logotipo, que sí venía sobre transparencia.

Va **directo sobre el panel, sin fondo propio**, porque se usa la versión dibujada para fondo
oscuro: trazo claro y resplandor. La primera versión que entró era de tinta azul, para fondo
claro, y necesitaba una banda blanca detrás para poder leerse; con la versión que corresponde
al fondo, esa banda deja de hacer falta. La regla queda escrita en el brief y vale para
cualquier marca que llegue después: se elige la versión que corresponde al fondo, no se
recolorea la que hay.

Del archivo se recortó el logotipo —la lámina traía también el ícono debajo— y se le quitó el
fondo azul que venía incrustado, rehaciendo la transparencia a partir del brillo: lo oscuro
pasa a transparente y lo luminoso se queda. No se tocó ningún color; solo se decidió qué era
fondo y qué era tinta, y como el resplandor es brillante y el fondo oscuro, la separación es
limpia y el halo se apaga solo.

**El ícono con resplandor va también en la pestaña del navegador y en el panel colapsado**, y
se le dio algo más de tamaño que al plano porque el resplandor ocupa parte de la caja y el
cuadrado queda más chico de lo que mide la imagen. No lleva el borde claro que sí necesitaba
el plano: su propio resplandor lo despega del panel. La bajada sigue escrita debajo, que
además es la forma de asegurar que el nombre sea siempre el canónico.

## v0.1.7 — 20 de septiembre de 2026

La matriz se abre por sus dos lados y lo abierto se encima. No cambia nada de lo que el
sistema calcula.

### Las filas se abren como las columnas

El nombre de un mes abría debajo ese mes año tras año. Ahora **el año de cada fila también
es un botón**, y abre ese año mes a mes: 2025 de enero a diciembre. Es el mismo dibujo con
los ejes cambiados, así que quedó un solo componente —`LineasEncimadas`— que sabe dibujar
un corte de la matriz en cualquiera de los dos sentidos, en vez de dos parecidos.

- **La franja gris se transpone con el resto.** En una columna va de mes más bajo al más
  alto de ese año; en una fila, de la cifra más baja a la más alta **de ese mes entre todos
  los años**, que es lo que dice si el año quedó arriba o abajo de lo que ese mes suele dar.
- **Los dos lados se excluyen.** Se pueden encimar varios meses, o varios años, pero no las
  dos cosas: pinchar un mes cierra los años abiertos y al revés. Tenerlos los dos dejaba dos
  paneles uno debajo del otro y no se entendía con cuál se estaba trabajando; ahora siempre
  hay un panel y se sabe si se está mirando por columnas o por filas.
- **La fila se levanta como la columna.** Pasar el mouse por el año de una fila la levanta
  entera, igual que el nombre de un mes levanta su columna. Y al pasar por una celda se
  levantan las dos, de modo que siempre se sabe de qué mes y de qué año es la cifra que se
  está mirando; la celda misma se levanta más que las dos.

### Abrir uno ya no cierra al anterior

Se hace clic en marzo y en abril, y los dos quedan en el mismo dibujo, uno sobre otro; lo
mismo con dos años. Cada línea se cierra por donde se abrió —su encabezado en la matriz— o
por la equis de su fila; la equis del título las cierra todas. Debajo del dibujo hay una
fila por línea, con su color, cuánto se movió de punta a punta, sus puntos para abrir la
ficha, y su equis.

**Flechas para moverse**, a la izquierda de la equis del título. Aparecen solo cuando hay
**una** línea a la vista: con dos o más no hay «la» línea que mover, y moverlas todas a la
vez no querría decir nada. Se apagan en el primero y en el último, y recorren lo que la
matriz esté mostrando, no siempre los doce meses ni todos los años.

### Las cifras del resumen abren su mes

«Contra el anterior», «El más alto» y «El más bajo» pasan a ser botones que abren el mes
del que hablan: no tenía sentido decir «el más alto fue agosto» y obligar a ir a buscarlo
en la matriz. «Meses cargados» se queda quieto, porque no habla de un mes sino de cuántos
hay. Cuando no hay mes que abrir —no hay anterior, o no hay ninguno calculable— el botón
queda apagado en vez de mentir con un enlace muerto.

Llevan el mismo resplandor que la cifra del último mes, **cada uno con su color**, y se
avivan al apuntarlos. «Meses cargados» va sin resplandor: no abre nada.

Los cuatro tonos son fríos y del mismo aire a propósito. El resplandor decora y no
informa: si «el más alto» fuera cálido y «el más bajo» frío, el color estaría diciendo que
uno es bueno y el otro malo, y eso no se puede decir sin metas. Van en una escala sin orden
de valor, que se lee como variedad y no como semáforo.

### El resplandor sigue al mouse

Los dos botones que llevan un resplandor de color —los cuadros de las familias y la cifra
del último mes— lo tenían fijo en una esquina. Ahora **sigue al cursor por encima del
botón** y vuelve a su esquina al salir.

Que se vea bien fue casi todo el trabajo, y son tres cosas:

- **El resplandor es un degradado que llega a transparente dentro de su propia caja**, no
  un círculo de color con desenfoque. Un círculo hay que recortarlo al llegar al borde de
  la tarjeta y el recorte se ve: queda un canto recto donde debería haber nada.
- **El degradado no cambia nunca: lo que se mueve es su caja, con `transform`.** Mover el
  centro del degradado obliga al navegador a repintarlo en cada cuadro, y ese repintado
  parcial dejaba vetas arrastradas detrás del cursor. Con `transform` corre una capa ya
  dibujada y no pinta nada.
- **La posición no lleva transición**, y se anota una sola vez por cuadro de animación. Con
  transición el resplandor va siempre unas centésimas atrás del cursor, y eso se lee como
  lentitud, no como suavidad; sin la espera de un cuadro, el mouse dispara muchos más
  eventos que cuadros dibuja la pantalla y cada uno obliga a medir el botón de nuevo.

Sigue decorando y no informando: lo que hay que saber está escrito al lado, porque estos
colores no alcanzan el contraste que exige un dato. Quedó en `partes/luz.ts`, que solo
anota dónde está el mouse; el resplandor lo pinta el CSS, que es el que sabe de qué tamaño
y de qué color es cada uno.

### El color no puede decir dos cosas

Con una línea sola, cada tramo se pinta según hacia dónde va: azul el que sube, violeta el
que baja. Con dos o más eso deja de poder ser: **el color pasa a decir de qué línea se
trata**. Si dijera las dos cosas a la vez no diría ninguna. El sentido del tramo se sigue
leyendo por dónde va la línea, y la leyenda dice en cada caso qué significa el color.

El relleno degradado bajo la línea se queda, con el color de su línea y **más claro cuanto
más haya encima** —dos rellenos superpuestos suman, y con el tono de uno solo quedarían
turbios—. Lo que sí se va con varias líneas son las flechas de cuánto se movió de un punto
al siguiente y, pasadas las dos, las cifras sobre cada punto: quedan en la tarjeta y en las
fichas de abajo.

## v0.1.6 — 20 de septiembre de 2026

- **La celda de la matriz vuelve a pasar por delante.** Al pasar el mouse por una celda,
  la de la fila siguiente se le ponía encima y le comía el borde. Lo trajo la animación de
  entrada de la versión anterior: al animar la celda, esta pasa a ser su propio contexto de
  apilamiento, y el `z-index` que subía al botón de adentro dejó de levantarla por sobre las
  celdas de abajo. El `z-index` va ahora en la celda.

## v0.1.5 — 20 de septiembre de 2026

Los seis gráficos del indicador se dibujan con el mismo trato. Y apareció un gráfico que
no dibujaba nada.

### El comparador nunca había dibujado una línea

«Un año contra otro» elegía sus dos años al montarse, cuando la lista de mediciones
todavía no había llegado y no había ningún año que elegir. Quedaban en nada y el gráfico
salía vacío: los ejes, los meses y la leyenda, pero ni una serie. Es el mismo error que
tenían los filtros —fijar algo antes de que existan los datos—, y se arregla igual: los
años se calculan recién, y mientras nadie los toca valen el más reciente y el anterior.

Se vio al verificar el trato nuevo. No estaba reportado.

### El mismo trato para los seis

- **Relleno degradado bajo las líneas** de la evolución y del comparador, cortándose donde
  se corta la línea: un mes no calculable deja su hueco, no un relleno hasta el suelo.
- **Los dibujos se arman al aparecer** —la línea trazándose, las marcas entrando una tras
  otra, la matriz llenándose de arriba a la izquierda hacia abajo a la derecha—. Con
  «reducir movimiento» activado en el sistema, todo sale puesto de una vez.
- **Una tarjeta al acercarse a una marca**, la misma pieza en los tres gráficos que la
  tienen: la cifra, la fracción de la que sale y cuánto se movió. En el comparador muestra
  los dos años con su diferencia, porque ahí lo que se lee es la columna del mes y no un
  punto: acercarse a uno dejaría fuera al otro, que es justamente con el que se compara.
- **Guía punteada** de la marca al eje, la marca realzada y las demás atenuadas.
- **Las barras de «De un mes al siguiente» toman los colores de dirección**: azul lo que
  sube, violeta lo que baja, los mismos de la línea de año tras año. El lado de la línea
  central al que sale la barra sigue diciendo lo mismo sin depender del color.
- **Las barras de las consultas y de los cortes** llevan el degradado de la evolución.

### Cuando el redondeo engaña

En el comparador, dos cifras que se muestran como 0,14 y 0,13 pueden estar a menos de un
centésimo: el redondeo a dos decimales las separa más de lo que están. La tarjeta lo dice
—«se llevan menos de 0,01: lo que se ve es el redondeo»— en vez de dejar al lector con dos
números que no cuadran.

## v0.1.4 — 20 de septiembre de 2026

La evolución abre en el año en curso, y el panel de un mes año tras año pasó a ser algo
que se puede leer de una mirada. No cambia nada de lo que el sistema calcula.

### «Año», no «ano»

La corrección de tildes de la versión anterior dejó dos cosas afuera. La primera se leía en
pantalla: las cuatro descripciones de las familias en la portada seguían sin ninguna tilde
—«Indice de Actividad de la Atencion Primaria de Salud. Se evalua cada ano»—. La segunda
estaba en los comentarios del código y en los mensajes de los commits, que escribían «ano»
donde va «año», que en español es otra palabra. Quedan corregidos los dos.

Se conservan a propósito los tres lugares que **citan** el texto malo: el comentario y el
diccionario de vuelta atrás de la migración `c4b8e2d1a930`, y la nota de la versión 0.1.3
que la explica. Ahí «ano» es el texto que se está corrigiendo, no un descuido.

### La evolución abre en el año corriente

Es el único gráfico que arranca recortado. Con cuatro años cargados son casi cincuenta
meses apretados en un dibujo, y lo que se mira a diario es el año en curso. Su filtro lo
dice desde que abre —«2026»—, y los demás años están a un clic. Si el año corriente todavía
no tiene meses cargados —enero recién empezado, o el libro que no ha llegado—, abre en el
último que sí los tiene, para no partir con el gráfico en blanco.

### La línea dice hacia dónde va

En el panel de un mes año tras año, **cada tramo se pinta según su dirección**: azul el que
sube, violeta el que baja, y el punto al que llega toma ese color.

No es verde y rojo a propósito. Esos dos ya significan «en rango» y «bajo lo esperado», y
pintar de verde una subida sería afirmar que subir es bueno: un juicio que el sistema no
puede hacer mientras no haya metas, y que en varios indicadores IAAPS sería justamente al
revés. El color dice la dirección, que es un hecho —la resta entre dos cifras publicadas—,
no el estado. Por eso va con su leyenda, y por eso cada tramo lleva además su flecha: quien
no distinga los dos colores lee exactamente lo mismo.

Los dos tonos quedaron como `--direccion-sube` y `--direccion-baja`, anotados en el brief
junto al resto del sistema visual.

### El panel se lee mejor

- **La franja del año, detrás de cada punto.** Va de su mes más bajo al más alto, así se ve
  si ese mes quedó arriba o abajo dentro de su propio año —algo que el punto solo no puede
  decir—. El eje se calcula conteniendo las franjas y las cifras del mes, para que ninguna
  salga cortada.
- **Una tarjeta al acercarse a un punto** con la cifra, la fracción de la que sale —«530
  consultas ÷ 3.600 inscritos»—, cuánto se movió respecto del año anterior y entre qué
  cifras anduvo ese año. Antes eso obligaba a abrir la ficha del mes. Las fichas de abajo
  encienden la misma tarjeta al recibir el foco, así que el teclado lee lo que lee el mouse.
  Lo que escucha es un círculo alrededor del punto y no la columna entera: así la tarjeta no
  se abre cuando el mouse pasa lejos del dato.
- **Un clic ahí mismo abre ese mes.** Antes solo lo hacían las fichas de abajo, y uno intenta
  hacer clic en el punto.
- **El relleno bajo la línea**, del color de cada tramo y desvanecido; la línea trazándose
  de izquierda a derecha al abrir; una guía punteada que baja del punto al eje, del color
  del tramo que llega hasta él; y ejes más livianos. Lo que se mueve es para que se lea el
  orden en que pasaron las cosas; con «reducir movimiento» activado en el sistema, todo
  aparece puesto de una vez.

## v0.1.3 — 20 de septiembre de 2026

La pantalla del indicador pasó a ser una herramienta de análisis, y la interfaz aprendió a
escribir con tildes. No cambia nada de lo que el sistema calcula.

### La pantalla del indicador

Tenía la evolución y poco más. Ahora tiene seis gráficos, del más mirado al más detallado:

- **Todos los meses, todos los años**: una matriz de doce columnas y un año por fila. El
  color es la intensidad de la cifra dentro de lo que se está mirando, **no el estado**:
  sin metas no hay verde ni rojo, y por eso cada celda lleva además su cifra escrita. Los
  seis pasos del azul están medidos contra su tinta; el peor queda en 4,75:1. Al pasar el
  mouse se levanta la columna entera del mes —para seguirlo en los cuatro años— y más
  todavía la celda que está debajo del cursor, para no perderla entre las de su columna.
- **Un año contra otro**, mes contra mes, con los dos años a elección.
- **De un mes al siguiente**: cuánto se movió, en barras que salen de una línea central.
- **Las consultas de cada mes**: el numerador sin dividir, que se mueve mucho más que la
  tasa y que en la tasa queda aplastado.
- **Los cortes del año**, agrupados. Sin acumular: esa cifra es un cálculo del incremento 2.
- **Las cifras de arriba** —último mes, contra el anterior, el más alto, el más bajo y
  cuántos meses hay cargados— resumen el indicador entero y no dependen de ningún filtro.

### Un mes año tras año

El nombre de un mes en la matriz **abre debajo ese mes a lo largo de los años** y lo vuelve
a cerrar; también se cierra con su equis. Dice cuánto se movió de un año al siguiente y de
punta a punta, y cada año abre la ficha de ese mes. Un año sin cifra corta la línea y se
marca con su ○: el resumen de punta a punta solo habla de los años que sí la tienen.

### Un filtro por gráfico

Antes había una barra de filtros que mandaba sobre todos los gráficos a la vez, y eso
obligaba a elegir: o se miraba un mes, o se miraban los cuatro años. Ahora **cada gráfico
lleva su filtro en su cabecera**, con los grupos que le sirven, y lo que se apaga en uno no
toca a los demás. El botón dice qué está recortado —«2 años · 3 meses»— y se marca cuando
el gráfico muestra menos que todo. Cada grupo se enciende y se apaga entero desde su
rótulo, porque los años se van sumando de a uno cada año; ninguno puede quedar vacío.

### Las tildes

La interfaz estaba escrita sin tildes: «Ultimo mes», «definicion version», «ANOS» en el
filtro de los años, que en español dice otra cosa. Quedó corregido en las diez pantallas.
Los nombres del código siguen sin tildes, como todo el repositorio: las tildes son para lo
que se lee en pantalla.

La última palabra mal escrita no era de la interfaz sino del catálogo: el enunciado de
IAAPS-3 decía «por habitante ano». Va en la migración `c4b8e2d1a930`, que corrige el
enunciado, el numerador y el denominador. No toca ninguna cifra ni ninguna regla, solo cómo
están escritos, y tiene su vuelta atrás.

### Debajo

- **La lista de mediciones trae el numerador y el denominador.** La pantalla del indicador
  dibuja la serie de las consultas, no solo la de la tasa, y antes habría necesitado una
  llamada por mes.
- **Las piezas compartidas de los gráficos** —la cabecera con sus controles, el menú que se
  despliega y el filtro— quedaron en un solo lugar, y sus estilos en `estilos/graficos.css`.

## v0.1.2 — 19 de septiembre de 2026

La pantalla se reestructuró entera: el dashboard se puede recorrer como el árbol, y la
barra superior dejó de existir.

### El dashboard se recorre como el árbol

Antes el panel lateral era la única forma de moverse y el dashboard mostraba siempre la
ficha de una medición. Ahora los dos llevan al mismo lugar, en cuatro pisos:

- **Indicadores** muestra las cuatro familias del producto mínimo viable como cuadros
  grandes, cada una con qué es y cuántos indicadores tiene. Aparecen siempre, también
  las que todavía no tienen ninguno: así se ve de una mirada lo que hay y lo que falta.
- **Una familia** muestra sus indicadores en filas, no en tarjetas: aquí se comparan.
- **Un indicador** muestra su evolución entre meses y los meses con medición agrupados por
  año.
- **Un mes** muestra lo de ese mes y nada más: la cifra con su numerador y denominador,
  las casillas de origen, el libro del que salió con su validación, y el historial de
  reemplazos.
- **Las migas de la barra son botones**: desde un mes se vuelve al indicador, a la
  familia o al comienzo. Abrir una rama en el panel lateral abre esa misma pantalla en
  el dashboard, y queda marcada.

### Se fue la barra superior

Se diseñó, se construyó y se rehízo cinco veces. Sin el selector de período ni la cuenta
regresiva al próximo corte —que dependen de las metas del incremento 2— era una franja
fija que solo repetía lo que ya dice el árbol. Lo que llevaba encontró mejor lugar:

- **Cada pantalla trae su encabezado**: las migas como una línea pequeña, el título grande
  debajo, y a su lado las acciones de esa pantalla. Se va con el scroll, como cualquier
  otro título.
- **La pantalla de un mes va en dos columnas.** A la izquierda el recorrido de
  trazabilidad, que es largo y se explora; a la derecha, fija mientras la izquierda hace
  scroll, la cifra con su procedencia y su historial. Así la cifra acompaña al recorrer
  las 485 casillas, que era lo único que la barra hacía falta que hiciera.
- **Saltar de mes** con dos flechas junto al título, que se apagan cuando no hay mes al lado.
- **Las acciones del mes** —copiar el enlace, bajar al libro de origen y recalcular— se
  juntaron detrás de un botón, al lado del título.

### El árbol: dos clics distintos

- **La flecha despliega, el nombre navega.** La flechita de cada rama pasó a ser un botón propio
  que solo abre y cierra esa rama, y el nombre abre esa pantalla en el dashboard. Antes el clic
  hacía las dos cosas a la vez y no se podía mirar el árbol sin cambiar lo que se estaba viendo.
  El teclado sigue igual: → abre la rama o baja al primer hijo, ← la cierra o sube al padre.

### Lo demás de la pantalla

- **Cada pantalla tiene su dirección.** `#/familia/IAAPS`, `#/indicador/IAAPS-3`,
  `#/medicion/903`: el enlace de cualquiera se puede copiar y mandar, y el botón de atrás
  del navegador devuelve al piso anterior, no al mes anterior. «Copiar enlace» avisa si el
  navegador no lo deja copiar, que es lo que pasa sin HTTPS.
- **Recalcular desde la pantalla.** Lo que antes era un comando de terminal. Pide el
  motivo antes de hacer nada, porque la medición nueva reemplaza a la vigente y el motivo
  queda anotado junto a ella (RN3). La anterior no se borra: sigue en el historial.
- **Un mes no calculable** se muestra con su ○ en todas partes, nunca como un cero.

### El código del frontend, por pantalla

`App.tsx` tenía 893 líneas y era el enrutador, la barra, la ficha, las llamadas al
servicio y el resto. Quedó en 130 como armazón, y lo demás se repartió: `datos/` para los
tipos y el acceso al servicio, `navegacion/` para las rutas y la dirección del navegador,
`pantallas/` una por piso del recorrido, `partes/` lo compartido, y `estilos/` con la hoja
de 1.588 líneas repartida en seis, una por pantalla.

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
