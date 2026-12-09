# Seguridad de la autenticación

Cómo se entra a KRISHNA — Plataforma de Gobernanza de Indicadores para la APS, qué protege
cada parte y por qué se eligió así. Escrito el 30 de octubre de 2026, con las versiones
0.1.38 (la contraseña por un enlace al correo), 0.1.39 (los dos pasos con una app de
autenticación) y 0.1.40 (el código QR visible en parra). Revisado el 10 de noviembre de
2026 con la 0.1.52, en que la entrada ya no deja saber qué cuentas existen y la cookie de
la sesión tiene una llave para viajar solo cifrada (§7 y §8), y con la 0.1.54, en que el
secreto de la app se guarda cifrado (§9). Revisado el 12 de noviembre de 2026 con la 0.1.57,
en que nadie entra sin la app (§6). Revisado el 9 de diciembre de 2026 con la 0.1.60, en que
los intentos que llegan a la vez se cuentan de a uno, «¿Olvidaste tu contraseña?» tiene un
tope y los códigos equivocados de un enlace quedan en la bitácora (§5 a §7), y se corrigió lo
que esta guía decía de `SameSite` (§3, §8 y §12).

---

## 1 · En resumen

- Cada persona pone su propia contraseña con un enlace que le llega al correo. Nadie más
  la conoce, tampoco el administrador.
- Para entrar hacen falta siempre dos cosas: la contraseña, y el código de 6 dígitos que
  muestra una app de autenticación en su teléfono. Quien todavía no configura la app no
  entra hasta usar un enlace.
- Quien olvida la contraseña se pide un enlace a sí mismo. Quien pierde el teléfono le
  pide un enlace al administrador.
- Cada paso queda en la bitácora de auditoría, a nombre de quien lo dio.

---

## 2 · Qué se guarda de cada clave

**KRISHNA no guarda la contraseña de nadie: guarda una huella**, hecha con argon2id. Al
entrar, procesa lo que la persona escribió y lo compara con esa huella. Con la huella no se
puede ver la contraseña, solo probar una por una, y argon2id hace que eso sea demasiado
lento. Por eso nadie puede leerla, ni el administrador ni quien abra la base. Y por eso
quien la olvida no la recupera: pone una nueva con un enlace al correo.

| Clave | Dónde queda | Cómo queda |
|---|---|---|
| La contraseña de cada persona | En la base, `nucleo.usuario.clave` | Solo su huella argon2id |
| El token de la sesión | En la cookie del navegador y en la base, `nucleo.sesion.huella` | En la base, solo su huella sha256 |
| El token del enlace del correo | En el enlace y en la base, `nucleo.enlace_de_clave.huella` | En la base, solo su huella sha256 |
| El secreto de la app de autenticación | En la base, `nucleo.usuario.secreto_dos_pasos`; mientras se configura, `nucleo.enlace_de_clave.secreto_propuesto` | **Cifrado** con AES-256-GCM, desde la v0.1.54 (§9): hace falta tal cual para calcular el código, así que no puede ser una huella |
| La clave que cifra los secretos de la app | En `~/krishna/.env` de parra (`KRISHNA_CLAVE_DOS_PASOS`), fuera de git y de la base. La crea el despliegue | **Tal cual**: hace falta para descifrarlos |
| La contraseña de aplicación de Gmail | En `~/krishna/.env` de parra (`KRISHNA_CORREO_CLAVE`), fuera de git | **Tal cual**: hace falta para mandar los correos |
| La clave del dueño de la base | En `~/krishna/.env` de parra (`KRISHNA_DB_CLAVE`), fuera de git | **Tal cual**: la usan las migraciones |
| La clave con que el servicio entra a la base | En `~/krishna/.env` de parra (`KRISHNA_DB_CLAVE_SERVICIO`), fuera de git. La crea el despliegue | **Tal cual**: hace falta para conectarse a la base |
| La credencial con que el runner de parra se conecta a GitHub | En `~/actions-runner/` de parra, fuera de git, en una cuenta que solo su dueño puede leer | **Tal cual**: la usa para pedir trabajo |

Las que quedan tal cual no se pueden cambiar por una huella, porque el sistema tiene que
usarlas y no solo compararlas. Las protege lo mismo que protege a la base y al servidor.

**El navegador es otra cosa.** Los campos de la entrada y de la página del enlace están
marcados como usuario, contraseña y código de un solo uso (`autocomplete`), para que Chrome
o Firefox ofrezcan guardar la contraseña. Si la persona acepta, queda en su navegador y no
en KRISHNA. Todavía no se ha probado que lo ofrezcan. El código de la app no sirve
guardarlo, porque cambia cada 30 segundos.

---

## 3 · Lo que ya había

Desde el incremento 2, antes de este trabajo:

- **La contraseña se guarda procesada con argon2id**, hecho para ser lento: probar
  millones de contraseñas contra una base filtrada cuesta demasiado.
- **La sesión es un token al azar** en una cookie que la página no puede leer (`HttpOnly`)
  y que el navegador no manda desde otro sitio (`SameSite=Strict`). Para el navegador, el
  sitio de parra.chillan.ubiobio.cl es ubiobio.cl: una página de cualquier otro subdominio
  de ubiobio.cl es el mismo sitio, y sus pedidos llevan la cookie (§8). En la base queda solo
  su huella sha256. Cerrar sesión o desactivar al usuario la corta al instante. Dura diez
  horas.
- **Usuario o contraseña equivocados reciben el mismo mensaje**: así no se puede averiguar
  qué usuarios existen. Hasta la v0.1.52 eso valía solo hasta el cuarto intento (§7). Todos
  los intentos pasan por argon2, que es casi todo lo que tarda la respuesta. Una cuenta sin
  bloquear, con la contraseña equivocada, hace dos consultas más que una que no existe: esa
  diferencia se puede medir solo hasta que la cuenta se bloquea.
- **Cinco intentos fallidos seguidos bloquean la cuenta quince minutos.**
- **nginx acepta veinte intentos de entrada por minuto desde una misma dirección**, con
  diez de holgura. En parra esa dirección no es la de cada computador (§12).
- **Cabeceras de seguridad** en cada respuesta: la página solo carga lo que sirve el mismo
  KRISHNA (Content-Security-Policy), no se puede incrustar en otro sitio, y el navegador no
  adivina el tipo de un archivo.
- **La bitácora de auditoría** anota cada entrada, cada intento rechazado y cada salida.

---

## 4 · Lo que se propuso y lo que se decidió

La primera idea fue esta: registrar un correo principal, uno de respaldo y un teléfono;
mandar por correo una contraseña generada; pedir el teléfono al entrar y compararlo con el
registrado; y, para cambiar la contraseña, mandar un código por SMS y otro por correo. Se
revisó parte por parte:

| Propuesta | Decisión | Por qué |
|---|---|---|
| Escribir el teléfono al entrar y compararlo con el registrado | No | El número lo sabe cualquiera que conozca a la persona: no prueba que sea ella |
| Mandar por correo una contraseña generada | Un enlace, para que la persona ponga la suya | La contraseña quedaría guardada en la bandeja, y el administrador la conocería: la bitácora ya no podría afirmar que lo que hizo un usuario lo hizo él |
| Códigos por SMS | No: el segundo paso es una app | Los SMS cuestan, obligan a pasarle los teléfonos del personal a una empresa externa y se pueden desviar con un duplicado de la tarjeta SIM. La app es gratis y funciona sin señal |
| Correo de respaldo | No | Si alguien pierde su correo, la salida es el administrador. Un segundo correo, muchas veces personal, es otra puerta para robar la cuenta |
| Dos pasos | Sí, con una app de autenticación | Quien sabe la contraseña pero no tiene el teléfono no entra |

---

## 5 · La contraseña con un enlace (v0.1.38)

**Crear un usuario** pide su correo y no una contraseña (`usuarios crear … --correo …`). A
ese correo le llega un enlace que sirve una sola vez y vence en tres días. Mientras no lo
use, la persona no puede entrar. En la página del enlace escribe su contraseña dos veces:
al menos 10 caracteres, sin el nombre de usuario.

**«¿Olvidaste tu contraseña?»**, en la entrada, pide el usuario o el correo y manda un
enlace que vence en una hora:

- Responde antes de buscar la cuenta (desde la v0.1.60): buscarla, abrir el enlace y mandar
  el correo van después de responder. Así responde lo mismo exista o no la cuenta, y no se
  puede averiguar quién tiene cuenta, ni por lo que dice ni por lo que tarda.
- Entre un pedido y el siguiente hay que esperar dos minutos, y en 24 horas se piden a lo
  más cinco (desde la v0.1.60). Cualquiera que sepa un usuario o un correo puede pedirlos
  sin entrar, y cada pedido es un correo más y un enlace más donde probar códigos: con la
  espera sola serían hasta 720 al día.
- **El tope tiene un costo.** Quien pida esos cinco deja a la persona 24 horas sin poder
  pedirse un enlace. La salida es el administrador: sus enlaces no cuentan para el tope, y
  siempre puede mandar uno. La pantalla no dice que se llegó al tope, porque diría que la
  cuenta existe: responde lo de siempre, que termina en «Si no llega, pídeselo al
  administrador.».
- Los pedidos a una misma cuenta se atienden de a uno (desde la v0.1.60): el que llega
  espera a que el anterior termine y ve su enlace. Así la espera y el tope valen también
  para pedidos seguidos o a la vez.
- Cuenta para el mismo límite de intentos de nginx que la entrada.

**Cambiarla desde adentro**, con «Cambiar mi contraseña» en el menú de sus iniciales, arriba
a la derecha, manda también un enlace al correo. Tener la sesión abierta no basta: puede ser
un computador que otro dejó abierto. Cuenta para la misma espera y el mismo tope, y pasado el
tope responde «Se llegó al tope de cinco enlaces en 24 horas. Pídele uno al administrador del
sistema.». No espera el turno de la cuenta: dos pedidos suyos en el mismo instante pueden
pasar los dos, pero cada uno pide la sesión.

**Cada enlace**:

- Es un token de 256 bits al azar. En la base queda solo su huella sha256, como con las
  sesiones.
- Lleva el token después de `#`. El navegador no lo manda al abrir la página, así que no
  queda en los registros de nginx; y la página lo manda en el cuerpo de un POST, que los
  registros tampoco guardan.
- Deja de servir cuando se usa, cuando vence y cuando se pide otro. Desactivar al usuario o
  cambiarle el correo también lo cierra.
- Al usarlo se cierran las sesiones abiertas de la persona y se desbloquea la cuenta.
- Si se mandó al correo registrado, usarlo deja ese correo **verificado**.

**El correo sale por SMTP siempre cifrado**: por el puerto 465 desde el comienzo, o por otro
con STARTTLS obligatorio. Las credenciales viven en el `.env` de parra, que no está en git.
Hoy sale por una cuenta personal de Gmail, con una contraseña de aplicación. Sin servidor
de correo, el comando muestra el enlace para pasarlo a mano. Los `.eml` que se guardan
mientras se programa están fuera de git, porque llevan enlaces que sirven para entrar.

El comando de usuarios tiene además `correo`, `enlace` y, como último recurso, `clave`,
que pone una contraseña a mano (`docs/DESPLIEGUE-PARRA.md`, «Usuarios»).

---

## 6 · Los dos pasos (v0.1.39)

**El código es el TOTP del RFC 6238**: HMAC-SHA1, 6 dígitos, uno nuevo cada 30 segundos.
Lo calculan KRISHNA y la app con un secreto de 160 bits al azar que comparten. El cálculo
se prueba con los valores de referencia del RFC. SonarCloud marca el SHA1 como inseguro, y es
un falso positivo: es el del RFC y el que leen todas las apps, y la debilidad conocida de
SHA1, encontrar dos textos con la misma huella, no alcanza a un HMAC.

**El enlace va en dos pantallas** (desde la v0.1.41). Primero la app: si toca configurarla,
un código QR (`otpauth://totp/KRISHNA:usuario?…`) y la clave para escribirla a mano si no se
puede escanear; si ya está, solo el código que muestra. Sirven Google Authenticator,
Microsoft Authenticator y otras parecidas. El servicio revisa ese código, y recién entonces
se pasa a la contraseña, con diez minutos para ponerla. Así se sabe que la app quedó bien
antes de que la persona dependa de ella para entrar, y el código no alcanza a cambiar
mientras se escribe la contraseña. Antes iban las dos cosas en la misma pantalla.

**Entrar.** Con la contraseña bien, la pantalla pide el código de la app:

- Se acepta el de los 30 segundos anteriores y el de los siguientes, porque los relojes del
  teléfono y del servidor nunca van exactos.
- Cada código sirve una sola vez, ni siquiera el que se usó al configurar la app. Tampoco
  si llega dos veces a la vez, en dos entradas o en una entrada y un enlace: solo uno de los
  dos lo usa, y la marca del último código usado nunca retrocede.
- Un código equivocado cuenta como un intento fallido: al quinto, la cuenta se bloquea
  quince minutos, igual que con la contraseña.
- **Los intentos que llegan a la vez se cuentan de a uno** (desde la v0.1.60). argon2
  compara la contraseña sin candado; después la fila de la cuenta se relee con candado, y el
  bloqueo, el contador y el último código usado salen de esa relectura. Antes, varias
  contraseñas equivocadas mandadas a la vez podían contar como una, y un mismo código mandado
  dos veces a la vez podía abrir dos sesiones, o confirmar un enlace y además abrir una sesión.

**Qué pide cada enlace:**

| Enlace | Con la app |
|---|---|
| El primero, o uno que manda el administrador | La configura de nuevo. Es la salida de quien perdió el teléfono |
| Uno que pide la persona misma, si ya tiene la app | Pide el código de su app: quien entró a un correo ajeno sin el teléfono no puede cambiar la contraseña. Al quinto código equivocado, el enlace deja de servir |

Cada código equivocado que se escribe en un enlace queda en la bitácora como una entrada
rechazada, con su motivo, y el quinto dice además que el enlace se cerró (desde la v0.1.60).
Cuenta solo para el enlace, no para el bloqueo de la cuenta.

**Sin la app no se entra** (desde la v0.1.57). Hasta esa versión, quien se creó antes de
los dos pasos, o tenía una contraseña puesta a mano, entraba solo con la contraseña, y RF20
pide el código siempre. Ahora, si escribe bien la contraseña, se le dice que configure su app
con un enlace: el que se pida con «¿Olvidaste tu contraseña?» se la configura, porque no tiene
una que le pida el código, y a quien no tiene correo se lo da el administrador. Eso no cuenta
como intento fallido, y con la contraseña mala la respuesta es la de siempre, así que no se
sabe qué cuentas tienen app. Por lo mismo, `usuarios clave` le pone contraseña a mano solo a
quien ya tiene la app. `usuarios listar` marca a las demás «sin app de autenticación».

**El secreto se guarda cifrado**, desde la v0.1.54 (§9). A diferencia de la contraseña, no
se puede guardar solo su huella, porque KRISHNA lo necesita para calcular el código. Hasta
esa versión quedaba tal cual en la base.

**El QR es una imagen incrustada** (`data:`). La regla de seguridad de las imágenes las
permite desde la v0.1.40; antes las bloqueaba, y en parra el QR no se veía.

---

## 7 · La entrada no dice si una cuenta existe (v0.1.52)

Al relevar la seguridad para el informe, el 10 de noviembre de 2026, se encontró que cinco
intentos bastaban para saber si una cuenta existía:

- **La quinta contraseña equivocada avisaba el bloqueo**: respondía «Demasiados intentos
  fallidos…». Una cuenta que no existe nunca se bloquea, así que siempre respondía
  «Usuario o contraseña incorrectos.».
- **Bloqueada, la respuesta salía antes**, porque no pasaba por argon2, que en el Mac tarda
  38 ms. Esa diferencia se mide desde afuera: cambiar solo el mensaje no bastaba.

**Ahora todo rechazo de contraseña dice lo mismo**, también el quinto y durante el
bloqueo:

> Usuario o contraseña incorrectos. Tras cinco intentos, espera 15 minutos.

El mensaje dice la regla para que la entienda quien de verdad quedó bloqueado, sin que
nadie más sepa si lo está. Durante el bloqueo la contraseña pasa por argon2 igual, y la
respuesta no dice si coincidía: si lo dijera, se podrían seguir probando contraseñas
mientras dura. Hace además las mismas consultas que una cuenta que no existe: una lectura y la
bitácora. No pasa por la relectura con candado que agregó la v0.1.60 (§6), porque esa consulta
de más se notaría en el tiempo.

**El código de la app sí avisa.** Al quinto código equivocado responde «Demasiados intentos
fallidos…», porque quien llega al código ya escribió bien la contraseña. La bitácora anota
cada bloqueo, con su motivo, como antes.

**Lo que no se corrigió: cualquiera puede bloquear a otro.** Basta saber su nombre de
usuario y mandar cinco contraseñas equivocadas cada quince minutos. Tiene dos salidas: el
enlace de «¿Olvidaste tu contraseña?» desbloquea la cuenta, aunque obliga a poner otra
contraseña, y el administrador puede mandar uno. Desde la v0.1.60, quien bloquea puede además
gastarle los cinco enlaces del día (§5), y entonces queda solo el del administrador. Lo que lo
corrige de verdad es contar los
intentos por cuenta y por dirección de origen, y por HTTPS KRISHNA todavía no conoce esa
dirección (§12).

**Cómo se comprobó:** pruebas que exigen que el quinto intento y una cuenta bloqueada
respondan lo mismo que una que no existe, y que las dos pasen por argon2. Eso se cuenta, no
se mide el tiempo. Cada prueba falla si se deshace su parte del cambio.

---

## 8 · La llave de la cookie (v0.1.52)

Con `KRISHNA_COOKIE_SEGURA=1`, la cookie de la sesión viaja solo cifrada (`Secure`) y solo
a la carpeta de `KRISHNA_URL`, que en parra es `/cvp`. Así no les llega a las otras
aplicaciones que la universidad publica con el mismo nombre: ni a las de otras carpetas
por HTTPS, ni a las de otras puertas por HTTP, porque las cookies no distinguen puertas.
Sin la llave, la cookie es como antes: para todo el servidor y también sin cifrar.

**Viene apagada, porque deja afuera a quien entra por la 8006.** Las dos cosas van juntas
porque las dos lo dejan afuera:

| Entrada | Con la llave |
|---|---|
| `https://parra.chillan.ubiobio.cl/cvp/` | Igual que antes |
| `http://parra.chillan.ubiobio.cl:8006` | Se ve la entrada, pero no se puede quedar adentro: el navegador no guarda una cookie `Secure` que llega sin cifrar, y una de `/cvp` no la manda a `/api/…` |

Con la llave prendida, quien entra por la 8006 igual manda su contraseña y su código sin
cifrar, y el token de la sesión le vuelve sin cifrar aunque el navegador lo descarte. La
llave no protege la 8006: la deja inservible. Por eso se prende cuando la universidad la
cierre, o cuando todos entren por HTTPS (`docs/DESPLIEGUE-PARRA.md`, «La llave de la
cookie»).

**La cookie de antes.** Quien entró sin la llave tiene una cookie de ruta `/`, que dura
diez horas. Con la llave, el navegador mandaría las dos, primero la de `/cvp`, y el
servicio se queda con la última, que es la vieja. Quien saliera y volviera a entrar
quedaría rebotando en la entrada hasta que venciera. Por eso, con la llave, entrar y salir
borran también la de ruta `/`.

**Antes de la v0.1.52, la variable no llegaba.** `compose.yaml` le pasa al servicio solo
las variables que nombra, y no nombraba esta: escribirla en el `.env` de parra, como decían
estos documentos, no hacía nada. Ahora la nombra, y una prueba
(`tests/test_variables_de_entorno.py`) revisa que cada variable que lee el backend le llegue
al servicio, salvo tres que en parra no van, cada una con su razón.

**Ni la carpeta ni el nombre aíslan del todo.** Una página de otra aplicación con el mismo
nombre, por HTTPS, es del mismo origen que KRISHNA: puede pedirle cualquier cosa a
`/cvp/api/…`, el navegador le agrega la cookie y la página lee la respuesta. Una página de
cualquier otro subdominio de ubiobio.cl es de otro origen pero del mismo sitio, y
`SameSite=Strict` tampoco la frena: sus pedidos llevan la cookie, aunque no pueda leer las
respuestas.

**No hay chequeo de origen.** KRISHNA no revisa de dónde viene un pedido que cambia algo: no
mira `Origin` ni `Sec-Fetch-Site`. Revisarlos queda como trabajo futuro
(`docs/TRABAJO-FUTURO.md`), porque solo se puede probar de verdad en parra. Mientras tanto, una
página de otro subdominio de ubiobio.cl puede hacer que el navegador de quien tiene la sesión
abierta mande los pedidos que no llevan JSON: subir un libro, archivar todos los libros,
reintentar, archivar o sacar del archivo uno por su número, y pedir el enlace de «Cambiar mi
contraseña». La bitácora los anota a nombre de esa persona. Los pedidos con JSON y los DELETE
no pasan: el navegador pide permiso antes de mandarlos, y KRISHNA no se lo da. Las
exportaciones, que son GET, también se pueden provocar, y quedan en la bitácora a su nombre.

**Cómo se comprobó:** pruebas que miran la cookie que responde el servicio, con la llave y
sin ella, al entrar y al salir, y que `compose.yaml` pase la variable. Cada una falla si se
deshace su parte del cambio. Todavía no se ha prendido en parra.

---

## 9 · El secreto de la app, cifrado (v0.1.54)

El secreto de la app de autenticación estaba tal cual en la base, y el rol del servicio
puede leer todas las tablas. Con una inyección de SQL, o con uno de los respaldos que deja
cada despliegue, alguien tendría el segundo paso de cada persona. La
contraseña seguiría protegida por argon2id, pero los dos pasos quedarían en uno.

**Ahora se guarda cifrado** con AES-256-GCM (`backend/src/krishna/servicio/cifrado.py`), en
las dos columnas: la del secreto de cada persona y la del que muestra el código QR de un
enlace. La clave son 32 bytes al azar en `KRISHNA_CLAVE_DOS_PASOS`, en el `.env` de parra:
no vive en la base ni en los respaldos. El despliegue la crea antes de migrar, y una
migración cifra los secretos que ya había.

- **Cada vez sale distinto**: mirando la base no se sabe si dos personas tienen el mismo
  secreto.
- **Cada secreto lleva atado su lugar**: tabla, columna y fila. Copiado a la fila de otra
  persona no se puede leer, y uno escrito a mano en la base sin la clave tampoco. En los dos
  casos no se entra solo con la contraseña: a quien la escribió bien se le dice que pida un
  enlace al administrador.
- **Se descifra solo donde se calcula un código.** Lo demás que se hace con un usuario no lo
  necesita, así que funciona aunque su secreto no se pueda leer. Eso incluye mandarle un
  enlace.

**Lo que protege y lo que no.** Protege de quien lea las tablas sin la clave: una inyección
de SQL con el rol del servicio, o un respaldo que salga de parra. No protege de quien tenga
la cuenta de parra, que tiene el `.env` y los respaldos, ni de quien ejecute código dentro
del servicio, que tiene la clave. Quien pueda escribir en la base y borre el secreto de una
persona no le abre la cuenta: desde la v0.1.57, sin secreto no se entra, y esa persona
necesita un enlace.

**Si se pierde la clave**, los secretos guardados ya no se leen y nadie entra con su app.
La salida es la misma de quien pierde el teléfono: un enlace del administrador
(`mandar-enlace`), que configura la app de nuevo con la clave nueva. Por eso el despliegue
nunca la cambia, y por eso restaurar un respaldo en otro servidor pide también esta clave.

**Los respaldos de antes.** Los que dejaron los despliegues anteriores tienen los secretos
tal cual, y el despliegue de esta versión deja uno más así, porque respalda antes de migrar.
Desde la v0.1.55 los respaldos nuevos van al volumen `krishna-respaldos`, y estos, que
quedaron en `~/respaldos/`, ya no salen solos: hay que borrarlos a mano, o mandarle un
enlace nuevo a cada usuario, que le cambia el secreto.

**Cómo se comprobó:** pruebas del cifrado solo (otro lugar, otra clave, un cambio en lo
guardado, un secreto sin cifrar, la clave que falta o está mal escrita) y en la base (lo
guardado no es el secreto y se entra igual; uno copiado o escrito a mano no abre nada; con
otra clave, la salida es el enlace del administrador). La migración se ensayó con Alembic
en una base desechable con secretos tal cual: sin clave se detiene y deja la base como
estaba; con clave cifra las dos columnas, y el servicio las lee; hacia atrás las deja tal
cual. Todavía no se ha desplegado en parra.

---

## 10 · HTTPS

Desde el 30 de octubre de 2026 la universidad publica KRISHNA con HTTPS en
`https://parra.chillan.ubiobio.cl/cvp/`, y le pasa a parra lo que va después de `/cvp`.
Los enlaces de los correos apuntan a esa dirección, así que viajan cifrados. La pantalla
pide sus archivos con direcciones relativas para funcionar dentro de esa carpeta
(`docs/DESPLIEGUE-PARRA.md`). La dirección `http://parra.chillan.ubiobio.cl:8006` sigue
abierta, sin cifrar.

**Sin HSTS, a propósito.** HSTS le dice al navegador que use siempre HTTPS con un nombre.
KRISHNA no lo manda. Por la 8006 el navegador lo ignoraría, porque llega sin cifrar. Por
`/cvp/` valdría para todo `parra.chillan.ubiobio.cl` y todas sus puertas, no solo para la
carpeta: el navegador pasaría `http://…:8006` a `https://…:8006`, que no habla HTTPS, y no
abriría, igual que cualquier otra aplicación de ese nombre que vaya por HTTP. No hay cómo
saltárselo, y dura lo que diga la cabecera. Esa decisión le toca a quien administra el
nombre, la universidad (`frontend/cabeceras-de-seguridad.conf`). No se ha revisado si ya
lo manda.

---

## 11 · Cómo se comprobó

- **882 pruebas automáticas** del backend, que corren en cada push: los valores del RFC
  6238, la vida de cada enlace, el tope de enlaces, los bloqueos, los códigos repetidos, los
  intentos que llegan a la vez, qué rutas atienden sin sesión y cuáles con ella.
- **En el navegador**, en el Mac, de punta a punta:
  - Crear un usuario y recibir el enlace.
  - Configurar la app con el QR, con un código equivocado y con uno bueno, y recién
    después poner la contraseña.
  - Entrar en dos pasos, con un código ya usado y con el siguiente.
  - Pedir un enlace a uno mismo, que pide el código y no muestra el QR.
  - Ver cada pantalla en el ancho de un teléfono.
- **El QR se leyó** con el lector de códigos del navegador: dice `otpauth://totp/KRISHNA:…`
  con la misma clave que muestra la página.
- **Detrás de un servidor que imita al de la universidad** en `/cvp`: la página, sus
  archivos y cada llamada al servicio.
- **La regla de las imágenes, con el mismo nginx de parra**: con la de antes el QR no se
  veía, y con la nueva sí.
- **En parra, con un teléfono de verdad**: el correo llegó a Gmail con su enlace, el QR se
  escaneó con Google Authenticator y se entró en dos pasos.

---

## 12 · Lo que falta

- **Mandarle un enlace a cada cuenta sin app** (`listar-usuarios` las marca, `mandar-enlace`
  lo manda). Desde la v0.1.57 no entran hasta usarlo; las que tienen correo también pueden
  pedirlo con «¿Olvidaste tu contraseña?».
- **Solo HTTPS.** Que la universidad cierre la 8006 hacia afuera, y prender la llave de la
  cookie (§8). Mientras alguien entre por la 8006, la llave lo deja afuera. Cuando nada de
  ese nombre vaya por HTTP, la universidad puede mandar HSTS (§10).
- **Un nombre propio para KRISHNA.** La llave limita la cookie a `/cvp`, pero una página de
  otra aplicación con el mismo nombre es del mismo origen y puede pedirle cualquier cosa con
  ella (§8). Un nombre propio la deja en otro origen, y eso lo da la universidad. Bajo
  ubiobio.cl seguiría siendo el mismo sitio: no reemplaza al punto siguiente.
- **Revisar de dónde viene cada pedido que cambia algo** (`Origin` y `Sec-Fetch-Site`). Hoy
  no se revisa (§8), y una página de otro subdominio de ubiobio.cl puede subir, archivar o
  reintentar libros con la sesión de otro. Lo que falta, y por qué quedó fuera, está en
  `docs/TRABAJO-FUTURO.md`.
- **Que nadie pueda bloquear a otro.** Con cinco contraseñas equivocadas cada quince
  minutos, cualquiera puede tener bloqueada una cuenta ajena (§7), y con cinco pedidos de
  «¿Olvidaste tu contraseña?» dejarla un día sin enlaces propios (§5). Para contar los
  intentos por cuenta y por dirección hace falta lo del punto siguiente.
- **El límite de nginx, uno solo para todos.** nginx cuenta los intentos por la dirección
  que ve, y en parra esa no es la de cada computador. Por HTTPS todos llegan desde el
  servidor de la universidad, y según la documentación de Podman 5.8, Podman sin root
  cambia la dirección de origen por una interna suya, también por la 8006. Falta verlo en
  el registro de nginx (`podman logs krishna_pantalla_1`: cada línea empieza con la
  dirección que ve). Si se confirma, cualquiera puede dejar sin entrada a todos con unos
  veinte intentos por minuto. Contar por `X-Forwarded-For` sirve solo cuando a la 8006 le
  llegue nada más que el servidor de la universidad, y si ese servidor la manda: con la
  8006 abierta, cualquiera la inventaría y se saltaría el límite.
- **Una cuenta de correo propia de KRISHNA.** La contraseña de aplicación del Gmail
  personal da acceso a todo ese correo: cuando se deje de usar, hay que revocarla en la
  cuenta de Google.
- **Códigos de respaldo**, opcionales. Hoy, quien pierde el teléfono depende del
  administrador.
- **Los respaldos con los secretos tal cual**, de antes de la v0.1.54: borrarlos, o
  mandarle un enlace nuevo a cada usuario (§9). Quedaron en `~/respaldos/` y ya no rotan.
- **Decidir si se guarda una copia de `KRISHNA_CLAVE_DOS_PASOS` fuera de parra.** Sin ella,
  un respaldo restaurado en otro servidor deja a todos sin su app hasta recibir un enlace;
  con ella, esa copia hay que cuidarla como a la base.
- **La bitácora nombra a cada persona por su nombre de usuario, y ese nombre se puede volver
  a usar.** Al renombrar a alguien, el nombre anterior queda libre para otra persona. A quien
  se renombró se lo puede además eliminar, porque eliminar mira solo lo que registró con su
  nombre de ahora. Si otra persona recibe el nombre viejo, la bitácora mezcla a las dos. El
  cambio de nombre queda anotado, así que el rastro se puede seguir a mano. Lo corrige no dar
  un nombre que ya aparezca en la bitácora.
- **Un referente ve las observaciones de todo el libro.** En el mes de un indicador de su
  unidad, «Libro de origen» muestra las observaciones de validación de todas las hojas del
  libro, también las de secciones que alimentan indicadores de otras unidades. Son cifras
  agregadas, sin datos de personas.
- **En producción**, todo esto vive en la infraestructura TIC del CESFAM. Lo natural ahí
  sería entrar con las cuentas de la institución.

---

## 13 · Dónde está cada cosa

| Qué | Dónde |
|---|---|
| Reglas: roles, contraseña, correo, vigencias de los enlaces | `backend/src/krishna/dominio/acceso.py` |
| El código de la app (TOTP) | `backend/src/krishna/dominio/dos_pasos.py` |
| Entrar, enlaces, dos pasos y los correos que se mandan | `backend/src/krishna/servicio/acceso.py` |
| Las rutas de la sesión y de la contraseña | `backend/src/krishna/servicio/principal.py` |
| La llave de la cookie | `backend/src/krishna/servicio/principal.py` y `compose.yaml` |
| El cifrado del secreto de la app | `backend/src/krishna/servicio/cifrado.py`; la clave, en `compose.yaml` y `.github/workflows/cd.yml` |
| El SQL de usuarios, sesiones y enlaces | `backend/src/krishna/almacen/acceso.py` |
| Mandar el correo (SMTP o carpeta) | `backend/src/krishna/salida/correo.py` |
| Dibujar el QR | `backend/src/krishna/salida/codigo_qr.py` |
| El comando de usuarios | `backend/src/krishna/comandos/usuarios.py` |
| Las tablas | `backend/migraciones/versions/b7d4e1a9c362_correo_y_enlaces_de_clave.py`, `c3e8a5d1f7b4_dos_pasos_con_app.py` y `b5d9e3a7c214_secreto_de_la_app_cifrado.py` |
| La entrada y «¿Olvidaste tu contraseña?» | `frontend/src/pantallas/IniciarSesion.tsx` |
| La página del enlace, con el QR | `frontend/src/pantallas/PonerClave.tsx` |
| El código de la app, a pantalla completa | `frontend/src/partes/VerificacionDelCodigo.tsx` |
| «Cambiar mi contraseña», en la barra de arriba | `frontend/src/partes/BarraSuperior.tsx` |
| Límite de intentos y cabeceras de seguridad | `frontend/nginx.conf` y `frontend/cabeceras-de-seguridad.conf` |
| Configuración del correo y de la dirección | `compose.yaml` y el `.env` de parra |
| Las pruebas | `backend/tests/test_dos_pasos.py`, `test_enlaces_de_clave.py`, `test_comando_usuarios.py`, `test_correo.py`, `test_acceso*.py`, `test_entradas_a_la_vez.py`, `test_rutas_protegidas.py`, `test_variables_de_entorno.py` y `test_secreto_cifrado.py` |
