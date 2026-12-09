# Despliegue de KRISHNA en parra

Dónde vive KRISHNA — Plataforma de Gobernanza de Indicadores para la APS — en parra, cómo
llega el código hasta allá y qué mirar cuando algo falla. Escrito el 18 de septiembre de 2026 y
revisado el 9 de diciembre de 2026, con la v0.1.60.

> **Esto no es producción todavía.** Todos los datos son sintéticos. Por la dirección con
> HTTPS la pantalla viaja cifrada; por la 8006, todavía no. Lo que falta está al final.

---

## 1 · Dónde vive

| | |
|---|---|
| **Servidor** | `parra.chillan.ubiobio.cl`, de la Universidad del Bío-Bío |
| **Usuario** | `alejandroortiz2101`, sin permisos de administrador |
| **Sistema** | Rocky Linux 9.8, Podman 5.8 sin root, `Linger=yes` |
| **Se entra por** | `https://parra.chillan.ubiobio.cl/cvp/`, con HTTPS |
| **También** | `http://parra.chillan.ubiobio.cl:8006`, directo y sin cifrar |
| **Código** | `~/krishna`, clonado con una llave de despliegue de solo lectura |

El nombre público apunta a **146.83.196.166**, que es la entrada de la red de la
universidad. Parra, por dentro, es **10.10.6.22**. La universidad deja pasar la 22 (SSH)
y la 8006 (la pantalla).

Desde el 4 de noviembre de 2026, parra no responde desde fuera de Chile. Se probó desde las
máquinas de GitHub y desde más de 30 lugares de más de 20 países: no abren la 22, la 80, la 443
ni la 8006, aunque `www.ubiobio.cl` y otro servidor de la misma red de parra sí responden. Desde
Chile funciona igual que antes. La causa no está confirmada.

Desde el 30 de octubre de 2026 la universidad publica además KRISHNA con HTTPS, en una
carpeta de su servidor: `https://parra.chillan.ubiobio.cl` es la página del laboratorio, y
lo que va después de `/cvp` se lo pasa a la 8006 de parra sin el `/cvp`. Por eso la
pantalla pide todo con direcciones relativas —`assets/…`, `api/…`—, que funcionan en la
carpeta y en la raíz. Con direcciones que empezaban en `/`, la página quedaba en blanco:
pedía sus archivos a la raíz de la universidad.

> Desde el propio parra, pedir su nombre público no funciona: la entrada de la
> universidad no devuelve al que sale por ella. Para saber si la puerta está abierta hay
> que probar **desde afuera**.

---

## 2 · Las tres cajas

`compose.yaml` levanta tres contenedores:

```
   navegador
      │  http://parra.chillan.ubiobio.cl:8006
      ▼
   krishna_pantalla_1     nginx: entrega la pantalla y pasa /api/ al servicio
      │
      ▼
   krishna_servicio_1     FastAPI: responde los datos y recibe los libros
      │
      ▼
   krishna_base_1         PostgreSQL 16
```

| Caja | Puerta | Volumen |
|---|---|---|
| `krishna_base_1` | ninguna: solo la alcanza el servicio, por la red interna | `krishna-datos`, los datos, y `krishna-respaldos`, de solo lectura (sección 7) |
| `krishna_servicio_1` | ninguna: solo la alcanza la pantalla | `krishna-libros`, los libros REM originales |
| `krishna_pantalla_1` | `8006`, abierta a la red | — |

La base está en una red sin salida a internet (`interna`), y solo el servicio está en esa red
y en la normal. Para mirarla, **en parra**:

```bash
podman exec -it krishna_base_1 psql -U krishna -d krishna
```

Hay dos claves, las dos en `~/krishna/.env`, que no está en git. `KRISHNA_DB_CLAVE` es la del
dueño de la base, que solo usan las migraciones, porque llegan a la base desde otra caja. Lo
demás que entra con el dueño corre dentro de la caja de la base, donde la imagen de PostgreSQL no
le pide clave: el `psql` de arriba, `respaldar-krishna`, la vuelta a un respaldo (sección 7) y,
en cada despliegue, el respaldo y la clave del rol. `KRISHNA_DB_CLAVE_SERVICIO` es la del rol
`krishna_servicio`, con el que entran el servicio y los comandos: la crea el despliegue y nadie
tiene que conocerla. El porqué está en
[SEGURIDAD-CONTRA-INYECCION-SQL.md](SEGURIDAD-CONTRA-INYECCION-SQL.md).

---

## 3 · Cómo llega el código

Cada push a `develop` se prueba y se despliega solo. Son dos flujos de GitHub Actions:

```
   push a develop
        │
        ▼
   .github/workflows/ci.yml        en una máquina de GitHub
        │   pruebas del backend contra un PostgreSQL desechable
        │   revisión y armado del frontend
        │
        │  si queda en verde
        ▼
   .github/workflows/cd.yml        en el runner instalado en parra
        1. git reset --hard al commit que pasó el CI
        2. crea en el .env la clave del servicio y la de los secretos de la app, si no están
        3. podman compose build servicio pantalla
        4. levanta la base al día con compose.yaml y espera a que acepte conexiones
        5. respalda la base y los libros, y prueba el respaldo en un simulacro
        6. alembic upgrade head, con el dueño de la base
        7. le pone su clave al rol krishna_servicio
        8. python -m krishna.comandos.catalogo, ya con ese rol
        9. podman compose up -d --force-recreate servicio pantalla
       10. comprueba que 127.0.0.1:8006/api/sesion responde 401, que exige llegar a la base
       11. si respondió, borra las imágenes que ya no usa ninguna caja y anota el espacio
```

Todo lo que corre en parra va en cajas: el runner solo llama a podman. Así lo pidieron los
administradores del servidor el 10 de noviembre de 2026, y una prueba
(`backend/tests/test_respaldos.py`) revisa que ni el CD, ni los atajos, ni los comandos de esta
guía corran Python fuera de una caja.

En un pull request hacia `develop` corre solo el CI. Así el PR queda revisado antes de
tocar parra.

**Un PR a la vez.** El CD despliega el commit de cada CI que termina bien, en el orden en que
terminan, y no revisa si en parra ya hay uno más nuevo. Si se fusionan dos PR seguidos y el CI
del más viejo termina después, parra queda en el más viejo hasta la próxima fusión. Por eso:

- a `develop` se fusiona un PR a la vez, y se espera su CD antes de fusionar el siguiente;
- nunca se relanza el CI de un commit que no sea el último de `develop`: al terminar bien,
  el CD desplegaría ese commit viejo;
- el commit que quedó en parra se lee en el registro del CD: en la línea «HEAD is now at» del
  `git reset --hard`, y en el nombre del respaldo, «Respaldo de la base:
  krishna-AAAA-MM-DD-HHMM-<commit>», con los siete primeros caracteres del commit. Tiene que
  ser el último de `develop`.

**Cada fusión reinicia KRISHNA.** El CI corre con cualquier push a `develop`, aunque solo
toque el informe, y si pasa, el CD recrea las cajas en el paso 9, también la de la base:
KRISHNA deja de responder unos segundos. No hay que fusionar nada durante una demostración.

**El runner.** Un runner es el programa que ejecuta los trabajos de GitHub Actions. El del CD
está instalado en parra: se conecta a GitHub, pide trabajo y lo ejecuta ahí mismo. Hasta el 4 de
noviembre de 2026, una máquina de GitHub entraba a parra por SSH; desde entonces no lo alcanza
(sección 1), pero parra sí alcanza a GitHub. Por eso no abre ninguna puerta. Es el servicio
`krishna-runner` de la cuenta, y `Linger=yes` lo hace partir solo si parra se reinicia. El código
lo sigue trayendo la llave de solo lectura de parra.

**Sus dos candados.** El runner tiene a su disposición la cuenta entera de parra, y el repositorio
admite pull requests desde forks, cuyos flujos podrían pedirlo. Para que no corra lo que no pasó
por `develop`:

- **Un guardia en parra.** `~/.config/krishna-runner/guardia.sh` corre antes de cada trabajo y solo
  deja pasar `cd.yml` de `develop`. Si rechaza uno, cierra el proceso que lo ejecuta: según el
  código del runner, salir con error no basta, porque un paso con `if: always()` correría igual.
- **La aprobación en GitHub.** Los flujos de un PR desde un fork no parten hasta que alguien con
  permiso de escritura los aprueba. Antes de aprobar hay que mirar si el PR toca `.github/workflows/`.

**Para instalarlo**, en un servidor nuevo o si se pierde. Son dos comandos desde el Mac; el permiso
de registro dura una hora y no se muestra. Se detiene si ya hay un runner instalado:

```bash
ssh alejandroortiz2101@parra.chillan.ubiobio.cl 'cat > ~/instalar-runner.sh' < backend/herramientas/instalar-runner.sh
```

```bash
gh api -X POST repos/cesfam-violeta-parra/krishna/actions/runners/registration-token --jq .token | ssh alejandroortiz2101@parra.chillan.ubiobio.cl 'bash ~/instalar-runner.sh'
```

**Las migraciones.** El paso 6 las aplica dentro de parra, con el dueño de la base, porque son lo
único que cambia su estructura. Con el dueño entran también el respaldo del paso 5, que lee la base
entera, y el paso 7, que le pone su clave al rol; el catálogo y el servicio entran con
`krishna_servicio`. Nadie corre las migraciones a mano, y nunca se baja una migración en parra.

**Sin bajar las cajas.** Las migraciones y el catálogo corren con `podman compose run --no-deps`.
Cuando un despliegue cambia `compose.yaml`, las cajas que ya andan quedan con la configuración
anterior, y con eso podman-compose 1.5, sin `--no-deps`, baja todas las cajas antes de correr el
comando: la base vuelve a partir justo cuando el comando se conecta. Así falló el despliegue de la
v0.1.54, y KRISHNA quedó caído hasta relanzarlo. Con `--no-deps` corre solo el comando: la base ya
quedó al día en el paso 4, y el servicio y la pantalla siguen atendiendo hasta el paso 9. Los
atajos de usuarios también lo usan. El paso 9 sí va sin `--no-deps`, así que recrea también la
caja de la base; los datos siguen en su volumen.

**Las imágenes de base no se renuevan solas.** El paso 3 arma las cajas sobre `python:3.14-slim`,
`node:24-alpine` y `nginx:1.29-alpine`, y la base corre en `postgres:16`. Podman baja una imagen
solo si no la tiene, así que se quedan como llegaron la primera vez, sin los arreglos de
seguridad que salgan después. Para renovarlas, en parra; el siguiente despliegue las usa:

```bash
podman pull docker.io/library/postgres:16 && podman pull docker.io/library/python:3.14-slim && podman pull docker.io/library/node:24-alpine && podman pull docker.io/library/nginx:1.29-alpine
```

**El catálogo.** El paso 8 carga en parra lo que dice `catalogo/`: dónde está cada
tabla del REM y la receta de cada indicador. Va en cada despliegue y no hace falta
decidir si corresponde, porque si el catálogo no cambió no cambia nada. Va **después**
de las migraciones, que son las que dejan las tablas al día, y **antes** de levantar el
servicio, para que nadie alcance a pedir un indicador con media receta guardada.

Lo que ese paso puede avisar, y que hay que leer en el registro del despliegue:

- **Una sección cambió de posición y ya tenía casillas leídas con la anterior.** Esas
  casillas quedaron guardadas donde estaban: corregir el formato no corrige lo que ya
  se leyó con el formato equivocado. Hay que volver a cargar los libros de esos
  períodos.
- **Una receta cambió y ya había mediciones con la versión vieja.** Esas mediciones no
  se mueven solas —apuntan a la versión con que se calcularon, y eso es RN2—; para que
  pasen a la nueva hay que recalcular sus cargas.
- **Una meta del archivo no es la que se puso a mano.** La puesta a mano se queda: el
  despliegue corre sin que nadie lo mire y no puede deshacer lo que alguien guardó a
  propósito, con su documento. El aviso dice las dos. Desde que una meta se pone a
  mano, se cambia en la pantalla; el aviso desaparece cuando el archivo dice lo mismo.
- **Unas metas no se guardaron.** Las de un establecimiento que la base no tiene, o las de
  un indicador que el catálogo no declara. El aviso dice el código DEIS o los indicadores, y
  esas metas se guardan en el primer despliegue en que ya existan.

Si el catálogo está mal escrito, el paso falla, no guarda nada y dice qué línea está
mal. El despliegue se detiene ahí, con la versión anterior todavía en pie.

---

## 4 · Los libros cargados

Un libro que llega por la pantalla se guarda **tal cual** en el volumen
`krishna-libros`, con la fecha y la hora —hasta el microsegundo— en el nombre. No se
modifica nunca (RN4): si hay que corregir algo, se carga un libro nuevo y el anterior
queda como estaba. La base guarda solo su ruta y su huella, así que los libros se respaldan
junto con ella en cada despliegue (sección 7).

**Subir un libro y procesarlo son dos pasos.** Subirlo solo lo guarda y responde en
menos de un segundo. Leer sus casillas, validarlas y calcular los indicadores lo hace
el servicio después, **de a uno y en orden de llegada**, aunque quien lo subió ya haya
cerrado la pestaña. La pantalla «Libros REM» muestra en qué va cada uno: en espera,
procesando, listo, en cuarentena o rechazado.

Hay un sexto estado que ya no se produce: **sin validar**. Lo tienen las cargas del 12
y el 14 de septiembre de 2026, que se procesaron con un código que todavía no validaba.
Sus casillas y mediciones están; nadie revisó esas casillas.

De a uno a propósito. Dos cargas del mismo mes procesadas a la vez buscarían la misma
medición vigente para reemplazarla. La base no deja que queden dos vigentes, así que la
segunda chocaría y quedaría rechazada aunque su libro estuviera bien. Un candado de la base
asegura que haya un solo procesador, y así ninguna carga de la cola choca con otra.
Recalcular no toma ese candado: si coincide con el procesado de otro libro del mismo mes y
serie, uno de los dos falla —el libro queda rechazado, o el recálculo responde con un error— y
hay que repetirlo.

**Si el servicio se reinicia a la mitad**, lo que estaba procesándose vuelve a la cola
y la cola se retoma sola al arrancar. Su transacción se había deshecho con la caída,
así que no queda nada a medias.

**Si la que falla es la base** —se reinicia sola, o la cuenta se queda sin espacio— y
tampoco deja anotar el rechazo, el libro se queda en «procesando» hasta que el servicio
vuelva a arrancar, y los que venían detrás no lo esperan. En el registro del servicio
queda «quedó procesando: no se pudo anotar cómo terminó». Para que vuelva a la cola sin
esperar el próximo despliegue, se reinicia el servicio: `cd ~/krishna && podman compose
restart servicio`. Una vuelta de la cola no lo devuelve sola porque no puede saber si otra
lo sigue procesando: si la base se reinicia a la mitad, suelta el candado sin que la
primera se entere.

**Hay dos clases de rechazo, y dejan cosas distintas:**

- **Al guardar** —el mismo archivo otra vez, un libro que no dice el mes, o de un
  establecimiento que no existe—: no queda nada, ni la carga en la base ni el archivo
  en el disco.
- **Al procesar** —por ejemplo, una sección que no está donde dice el catálogo—: el
  libro ya estaba guardado y **se queda, rechazado y con su motivo**, porque es
  evidencia de lo que llegó. Sus casillas y mediciones no quedan: el procesado entero
  se deshace. Se puede **reintentar** desde la pantalla sin subirlo de nuevo, que sirve
  cuando la falla era del catálogo y ya se corrigió.

**Archivar y eliminar.** Un libro se puede archivar desde la pantalla: sale de la lista,
no se procesa y sus cifras dejan de contar, pero no se borra nada y se puede devolver.
Solo un libro archivado se puede eliminar, y eso sí borra sus casillas, sus mediciones y
su archivo del volumen `krishna-libros`; queda anotado en `cruda.carga_eliminada` qué
libro era y cuándo se eliminó. Archivar y eliminar solo lo pueden hacer la U. Información
para la Gestión y el administrador.

**Eliminar un libro puede recortar el linaje de mediciones de otros libros.** Los
indicadores que juntan la serie A con la P guardan su medición con el libro A del mes, pero
apuntan también a casillas del libro P de la foto y de los libros A de los meses entre la
foto y ese mes. Al eliminar uno de esos libros se borran sus casillas y lo que apuntaba a
ellas: las versiones anteriores de esas mediciones quedan con su cifra, pero sin esa parte de
su linaje. Las vigentes que se ven ya se habían vuelto a calcular sin él al archivarlo, salvo
las de un mes que entonces no se pudo calcular por observaciones bloqueantes en otro libro:
esas siguen publicadas y también pierden esa parte de su linaje.

Los errores que nadie previó también terminan como rechazo con motivo, y el detalle
completo queda en el registro del servicio:

```bash
podman logs krishna_servicio_1 | grep -A20 "No se pudo procesar la carga"
```

---

## 5 · Usuarios

Para entrar a KRISHNA hay que iniciar sesión. Cada usuario tiene un rol, y el rol decide
qué ve y qué puede hacer:

| Rol | Al entrar llega a | Además de ver los indicadores, puede |
|---|---|---|
| `direccion` | Inicio | ver el índice, el cuadro síntesis y los compromisos |
| `referente` | Inicio | ver los compromisos. Ve solo los indicadores y los compromisos de su unidad, y no anota nada |
| `informacion_para_la_gestion` | Libros REM | subir, archivar, eliminar y recalcular libros; poner la población |
| `gestion_estrategica` | Inicio | ver el índice y el cuadro síntesis; poner metas; anotar plantillas, compromisos y observaciones; cerrar cortes |
| `administrador` | Inicio | todo lo anterior, y ver la bitácora de auditoría |

Cada cosa que se registra tiene un solo responsable: la población la pone la U. de
Información para la Gestión, y las plantillas y los compromisos los anota Gestión
Estratégica. El administrador puede todo.

Mientras no exista la pantalla de usuarios, se crean con un comando, **en parra**:

```bash
cd ~/krishna && podman compose run --rm --no-deps servicio python -m krishna.comandos.usuarios crear mperez --rol referente --nombre "María Pérez" --correo mperez@ejemplo.cl
```

Crear un usuario no le pone contraseña: le manda a su correo un enlace para que ponga la
suya, y nadie más la conoce; con el mismo enlace configura la app de autenticación (ver
«Los dos pasos», más abajo). El enlace sirve una sola vez y vence en tres días. Mientras
no lo use, la persona no puede entrar, y `listar` dice «todavía no pone su contraseña».
Si KRISHNA no tiene cómo mandar correos (ver «El correo», más abajo), o el correo no sale,
el comando muestra el enlace para pasárselo por otro medio.

La contraseña tiene que tener al menos 10 caracteres y no puede contener el nombre de
usuario. Cada usuario tiene un correo distinto.

Un referente ve solo los indicadores de su unidad, y **sin unidad no ve ninguno**. Después
de crearlo se le asigna, escrita como la escribe el catálogo:

```bash
podman compose run --rm --no-deps servicio python -m krishna.comandos.usuarios unidad referente1 "Curso de Vida"
```

Las unidades que tienen indicadores son Gestión Estratégica, Farmacia, Cuidados
Integrales, Curso de Vida, Condiciones de Salud y Vacunatorio. Qué indicador es de cuál es
una propuesta del catálogo que falta confirmar con el CESFAM. El mismo comando sin nombre
de unidad se la quita.

Los otros usos del mismo comando:

```bash
podman compose run --rm --no-deps servicio python -m krishna.comandos.usuarios listar
```

```bash
podman compose run --rm --no-deps servicio python -m krishna.comandos.usuarios correo aortiz aortiz@ejemplo.cl
```

```bash
podman compose run --rm --no-deps servicio python -m krishna.comandos.usuarios enlace aortiz
```

```bash
podman compose run --rm --no-deps servicio python -m krishna.comandos.usuarios clave aortiz
```

```bash
podman compose run --rm --no-deps servicio python -m krishna.comandos.usuarios desactivar aortiz
```

`listar` muestra cada usuario con su rol, su unidad, su correo y si ya puso su
contraseña. `correo` le registra o le cambia el correo; los usuarios creados antes de que
hubiera correo no tienen, y lo necesitan para cambiar su contraseña solos. `enlace` le
manda un enlace nuevo, de tres días, si el anterior se le venció o si olvidó la
contraseña y no puede pedirlo él mismo. `clave` le pone una contraseña a mano, cuando no
hay otra salida, y la pide dos veces sin mostrarla; solo a quien ya tiene la app, porque sin
ella nadie entra: a los demás les sirve un `enlace`. Poner la contraseña, a mano o con un
enlace, desbloquea al usuario: tras cinco intentos fallidos seguidos queda bloqueado
quince minutos. La entrada no le dice que está bloqueado: le responde lo mismo que a una
contraseña equivocada, para no contarle a nadie qué cuentas existen. Cada bloqueo queda en
la bitácora. `desactivar` no deja
entrar más y cierra las sesiones y los enlaces que tenga abiertos.

Para cambiar algo de un usuario ya creado:

```bash
podman compose run --rm --no-deps servicio python -m krishna.comandos.usuarios rol mperez gestion_estrategica
```

```bash
podman compose run --rm --no-deps servicio python -m krishna.comandos.usuarios renombrar mperez maria.perez
```

```bash
podman compose run --rm --no-deps servicio python -m krishna.comandos.usuarios nombre mperez "María Pérez Soto"
```

```bash
podman compose run --rm --no-deps servicio python -m krishna.comandos.usuarios eliminar mperez
```

`rol` le cambia el rol y cierra sus sesiones, para que vuelva a entrar con el nuevo. La
unidad es solo del referente: con otro rol se le quita, y quien pasa a referente queda sin
unidad hasta que se la asignen. `renombrar` le cambia el usuario con que entra; su correo,
su contraseña y su app siguen iguales. Lo que registró antes queda con el nombre de antes,
y la bitácora anota el cambio para seguirle la pista. `nombre` le cambia el nombre de la
persona, el que se muestra.

`eliminar` borra solo a quien **nunca registró nada** —lo creado por error o para probar—,
y antes pide escribir el usuario de nuevo. Entrar al sistema o poner la contraseña no
cuentan. A quien registró algo —un libro, una meta, una exportación— no se lo borra: su
nombre está en lo que hizo y tiene que seguir diciendo quién fue, así que se lo desactiva.

Cada persona puede cambiar su contraseña sin pasar por el administrador. Si la olvidó,
con «¿Olvidaste tu contraseña?» en la pantalla de inicio de sesión; si está adentro, con
«Cambiar mi contraseña», en el menú de sus iniciales, arriba a la derecha. En los dos casos
le llega un enlace al correo, que vence en una hora. Pedirlo responde lo mismo exista o no
la cuenta, y entre un pedido y el siguiente hay que esperar dos minutos. Un correo queda
**verificado** cuando su dueño usa un enlace que le llegó ahí; cambiarlo lo deja sin
verificar.

**El tope de enlaces.** Desde la v0.1.60, en 24 horas una persona puede pedirse a lo más cinco
enlaces, sumando los dos caminos. Cualquiera que sepa su usuario o su correo puede gastárselos
sin entrar, y dejarla un día sin poder pedirse uno. La salida es `enlace`: los que manda el
administrador no cuentan para el tope y salen siempre. «¿Olvidaste tu contraseña?» no dice que
se llegó al tope, porque diría que la cuenta existe; «Cambiar mi contraseña» sí lo dice, y
pide acudir al administrador.

### Los dos pasos

Con el enlace, primero la persona configura una app de autenticación en su teléfono
—Google Authenticator, Microsoft Authenticator u otra parecida—: escanea un código QR y
escribe el código de 6 dígitos que muestra la app. Después, en otra pantalla, pone su
contraseña; tiene diez minutos desde el código. Desde ahí entra en dos
pasos: la contraseña, y el código que la app muestra en ese momento, que cambia cada
treinta segundos. Un código sirve una sola vez, y uno equivocado cuenta como un intento
fallido, igual que una contraseña.

- Un enlace que pide la persona misma —«¿Olvidaste tu contraseña?» o «Cambiar mi contraseña»—
  le pide el código de su app: quien entró a su correo sin tener su teléfono no puede
  cambiarle la contraseña. Al quinto código equivocado, el enlace deja de servir. Cada código
  equivocado queda en la bitácora como una entrada rechazada.
- Un enlace que manda el administrador con `enlace` vuelve a configurar la app. Es la
  salida de quien **perdió el teléfono**.
- **Sin la app no se entra**, desde la v0.1.57. Quien se creó antes de los dos pasos, o
  tiene una contraseña puesta a mano, ve al entrar que tiene que configurar su app: el
  enlace que se pida con «¿Olvidaste tu contraseña?» se la configura. `listar` marca esas
  cuentas «sin app de autenticación». A las que no tienen correo, el administrador les da
  un `enlace`, que se muestra en la terminal para pasarlo a mano.

La herramienta que mide los tiempos (`herramientas/medir_tiempos.py`) pide también el código
de la app.

### El correo

KRISHNA manda los correos por un servidor SMTP, siempre cifrado: por el puerto 465 desde
el comienzo, o por otro con STARTTLS. Se configura en el `.env` de parra (`~/krishna/.env`,
que no está en git), y compose se lo pasa al servicio:

```
KRISHNA_CORREO_SERVIDOR=smtp.gmail.com
KRISHNA_CORREO_PUERTO=587
KRISHNA_CORREO_USUARIO=la-cuenta@gmail.com
KRISHNA_CORREO_CLAVE=la-clave-de-aplicacion
KRISHNA_CORREO_REMITENTE=KRISHNA <la-cuenta@gmail.com>
```

Con Gmail, la clave no es la de la cuenta: es una «contraseña de aplicación», que Google
da solo a cuentas con verificación en dos pasos. Para que el cambio llegue al servicio hay
que recrearlo: `podman compose up -d --force-recreate servicio`. `KRISHNA_URL` dice dónde
se abre la pantalla, y de ahí sale la dirección de los enlaces; si no se dice, es
`https://parra.chillan.ubiobio.cl/cvp`, para que el enlace viaje cifrado.

Sin `KRISHNA_CORREO_SERVIDOR`, KRISHNA no manda correos: el comando de usuarios muestra
los enlaces, y «¿Olvidaste tu contraseña?» dice que hay que pedírselo al administrador.

Con los atajos de la terminal (ver «Los atajos»), `correo-de-krishna` hace todo esto de una
vez: pide el Gmail y su contraseña de aplicación sin mostrarla, reemplaza la cuenta que
había en el `.env` y recrea el servicio. Sirve también para cambiar solo la contraseña,
escribiendo el mismo Gmail. La contraseña de aplicación no vence: deja de servir solo si se
borra en Google o si cambia la contraseña de esa cuenta de Google.

### Los atajos

El comando de usuarios es largo de escribir. `backend/herramientas/atajos.sh` le da nombres
cortos —`crear-usuario`, `listar-usuarios`, `mandar-enlace`, `correo-de-krishna` y los
demás—, y `ayuda` los muestra todos con cómo se usan. Para tenerlos en el servidor se
agrega una sola vez esta línea al `~/.bashrc`:

```bash
echo '[ -f ~/krishna/backend/herramientas/atajos.sh ] && . ~/krishna/backend/herramientas/atajos.sh' >> ~/.bashrc && source ~/.bashrc
```

El archivo se lee desde el proyecto, así que cada despliegue lo deja al día. En un
servidor nuevo basta con clonar el proyecto en `~/krishna` y agregar la misma línea.

nginx acepta veinte intentos de entrada por minuto desde una misma dirección, con diez de
holgura, contando también los pedidos de enlaces; pasado eso responde «demasiados
intentos» por un rato. En parra esa dirección sería la misma para todos (ver «Qué falta»).
La sesión dura diez horas. La cookie no la puede leer la página, y el navegador no la manda
desde otro sitio. Pero para el navegador el sitio es ubiobio.cl: una página de cualquier otro
subdominio de ubiobio.cl es el mismo sitio, y puede hacer que el navegador mande a KRISHNA
pedidos con la cookie de quien tiene la sesión abierta. KRISHNA todavía no revisa de dónde
viene cada pedido (`docs/SEGURIDAD-DE-LA-AUTENTICACION.md`, §8). Con su llave, la cookie
viaja además solo cifrada y solo a `/cvp` (ver «La llave de la cookie»).

### La llave de la cookie

Con `KRISHNA_COOKIE_SEGURA=1` en el `.env` de parra, la cookie de la sesión viaja solo
cifrada y solo a `/cvp`, la carpeta de `KRISHNA_URL`, así que no les llega a las otras
aplicaciones que la universidad publica con el mismo nombre. Desde ahí, por
`http://parra.chillan.ubiobio.cl:8006` se ve la entrada pero no se puede quedar adentro.
Viene apagada, y se prende cuando se cierre la 8006 o cuando todos entren por
`https://parra.chillan.ubiobio.cl/cvp/`:

```bash
cd ~/krishna && sed -i '/^KRISHNA_COOKIE_SEGURA=/d' .env && printf '\nKRISHNA_COOKIE_SEGURA=1\n' >> .env && podman compose up -d --force-recreate servicio
```

Para comprobar que el servicio la recibió, tiene que decir `1`:

```bash
podman exec krishna_servicio_1 printenv KRISHNA_COOKIE_SEGURA
```

Quien ya estaba adentro sigue adentro hasta que salga o venza su sesión. Para apagarla se
borra la línea del `.env` (el mismo `sed`) y se recrea el servicio igual. Hasta la v0.1.52,
escribirla en el `.env` no hacía nada, porque `compose.yaml` no se la pasaba al servicio.
El porqué de cada cosa está en `docs/SEGURIDAD-DE-LA-AUTENTICACION.md`, §8.

### Los libros de otros años

KRISHNA lee los libros de 2025 y de 2026: cada año tiene su formato declarado en
`catalogo/series/` y sus recetas en `catalogo/indicadores/`. Un libro de un año sin
formato declarado se rechaza al subirlo, con ese motivo.

Los indicadores de un año dividen por la población del año anterior. Para los de 2025
hace falta la de 2024, la total y la de sexo y edad, que la U. de Información para la
Gestión pone en la pantalla «Población».

---

## 6 · Qué mirar cuando algo falla

Todo esto se corre **en parra**.

```bash
podman ps --format "{{.Names}}  {{.Status}}  {{.Ports}}"
```

Las tres cajas tienen que estar `Up`, y la pantalla en `0.0.0.0:8006->80/tcp`.

```bash
podman logs --tail 50 krishna_servicio_1
```

Lo último que dijo el servicio. Los errores de una carga aparecen aquí.

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8006/api/sesion
```

Un `401` significa que la pantalla alcanza al servicio y el servicio a la base: sin una sesión,
el servicio responde 401 solo después de abrir una conexión con su rol. Es lo mismo que
comprueba el despliegue en el paso 10 de la sección 3, antes de borrar las imágenes viejas.
`/api/` no sirve para esto: responde `200` aunque el servicio no llegue a la base.

**Si parra se reinicia**, las cajas sin root no se levantan solas, aunque el runner sí. Hay
que volver a entrar y correr `cd ~/krishna && podman compose up -d`. Si el último despliegue se
detuvo antes de migrar y cambió `compose.yaml` o una variable del `.env` que este use, eso
recrea las cajas con la versión nueva sobre la base sin migrar (sección 7): primero hay que
desplegar bien. Si no cambiaron, vuelven a partir las cajas de antes, con la versión anterior.

**Si un despliegue queda esperando**, el runner no está conectado. GitHub espera hasta 24 horas
a que vuelva, y después da el despliegue por fallido. Primero, si el servicio está andando:

```bash
systemctl --user status krishna-runner
```

Lo que dijo el runner:

```bash
journalctl --user -u krishna-runner -n 30
```

Para reiniciarlo, sin tocar las cajas:

```bash
systemctl --user restart krishna-runner
```

**Si hace falta desplegar sin el runner**, el comando `desplegar-krishna` corre los mismos pasos
del CD con lo último de `develop`. No espera a que pasen las pruebas.

**Si el CI queda en rojo por un aviso de una dependencia**, el CD no corre y parra se queda en la
versión anterior. El CI revisa todas las versiones fijadas, también las que solo sirven para
probar o para armar la pantalla: las del backend con `pip-audit -r requisitos.lock`, y las del
frontend con `npm audit --audit-level=high`. Primero se mira en qué paso falló y si el paquete
llega a parra:

- Del backend, la imagen instala solo las dependencias del proyecto en `pyproject.toml`.
  `pytest`, `httpx` y `ruff` están en `requisitos.lock` pero no llegan, y tampoco lo que solo
  ellos traen.
- Del frontend, la caja de la pantalla lleva solo lo que arma `npm run build`. Adentro va el
  código de `react` y `react-dom`, y el de `scheduler`, que trae `react-dom`: eso llega al
  navegador. Las de `devDependencies`, como `vite` o `typescript`, y lo que ellas traen, sirven
  solo para armarla.

Si el aviso ya tiene una versión corregida, se sube en un PR. Si no la tiene, se espera: cuando
salga, se sube en un PR; si antes se retira el aviso, basta relanzar el CI del último commit de
`develop`. El CD no se relanza: su condición mira el CI que lo lanzó, y ese sigue en rojo. Si el
paquete no llega a parra y urge desplegar, `desplegar-krishna` lo hace sin esperar las pruebas.
Los pasos del CI que venían después del aviso no corrieron: después de `pip-audit`, todo lo del
frontend; después de `npm audit`, la revisión y el armado de la pantalla.

**Si podman dice `disk quota exceeded`**, la cuenta se quedó sin espacio. La cuota es de
8 GB blandos y 10 GB duros; pasado el blando hay un plazo de gracia, y cuando se vence no
se puede escribir nada, así que podman no arranca y KRISHNA se cae. Pasó el 27 de octubre
de 2026: 9,4 GB eran imágenes viejas que cada despliegue dejaba sin nombre, y la base
pesaba 35 MB. La receta del servicio copiaba el código antes de instalar las librerías, así
que cada cambio de código las reinstalaba enteras: 272 MB por despliegue. Desde entonces
la receta instala las librerías primero —se reutilizan mientras no cambien `pyproject.toml`
ni `requisitos.lock`, y cada despliegue suma unos 3 MB—, y el CD borra las imágenes que ya
no usa ningún contenedor (`podman image prune -f`) y deja en el log cuánto espacio queda.
Lo hace al final, solo si KRISHNA respondió (paso 11 de la sección 3): si la comprobación falla,
el despliegue no borra nada ni anota el espacio, y la imagen anterior queda en parra, sin nombre,
hasta el siguiente despliegue que pase. Si la cuenta pasa del 75 % de la cuota blanda, el
despliegue lo avisa además en su resumen de GitHub, sin tener que abrir el registro.

```bash
quota -s
```

Si ya se pasó y podman no arranca, no se borra a ojo dentro de
`~/.local/share/containers/storage`, y nunca con `podman system reset`, que se lleva también
el volumen de la base. Tampoco se limpia con un programa corrido fuera de las cajas: en parra no
se permite (sección 3). La salida es pedirle al administrador de parra que suba la cuota un rato,
para que podman arranque y borre él mismo las imágenes que ya no usa:

```bash
podman image prune -f
```

Después, `quota -s` para confirmar que se bajó de los 8 GB, y `cd ~/krishna && podman compose up -d`.

---

## 7 · Respaldos

**Cada despliegue respalda la base y los libros, y prueba el respaldo, antes de tocar nada.**
Todo va en cajas, como todo en parra: el `pg_dump` sale de la caja de la base y lo guarda una caja
del servicio, sin red, que copia también los libros nuevos. El código está en
`backend/src/krishna/comandos/respaldos.py`, dentro de la imagen del servicio. Los respaldos
quedan en el volumen `krishna-respaldos`: un par por respaldo, con la fecha y el commit en el
nombre, y una sola copia de cada libro.

| | |
|---|---|
| `krishna-2026-11-12-1030-1a2b3c4.sql.gz` | la base, con `pg_dump` |
| `krishna-2026-11-12-1030-1a2b3c4.libros` | qué libros había en el volumen, con la huella de cada uno |
| `libros/` | una copia de cada libro |
| `pruebas-de-restauracion.log` | el resultado de cada simulacro |

**Una limpieza de podman no se los lleva.** La caja de la base monta `krishna-respaldos`, de solo
lectura: así el volumen siempre tiene una caja que lo usa. En Podman 5.8, `podman volume prune` y
`podman system prune --volumes` borran todo volumen sin caja, tenga nombre o no. Igual, en parra
no se corre ninguno de los dos: después de un `podman compose down`, que saca las cajas, se
llevarían también la base y los libros.

La base guarda solo la ruta y la huella de cada libro (sección 4): sin el libro no se puede
volver a procesar ni revisar. Como un libro no cambia nunca y su nombre lleva la hora hasta el
microsegundo, cada respaldo copia solo los que faltan. Igual compara cada copia con el volumen, y
cada carga del mismo `pg_dump` con la huella de su libro.

**El simulacro.** Enseguida, el respaldo recién hecho se restaura en un PostgreSQL desechable, sin
red y en memoria, con la misma imagen de la base y los pasos de un servidor nuevo (más abajo). Se
revisa que el respaldo esté entero, que la cadena de la bitácora siga intacta y que cada libro
vuelva idéntico a un volumen desechable, por el mismo camino que `devolver-libros`. Lo
desechable se borra aunque falle. Prueba que el respaldo vuelve entero en este servidor; no
prueba que vuelva en otro, ni que reprocesar un libro dé las mismas cifras: solo que el archivo
es idéntico, que es lo que hace falta para reprocesarlo.

**El respaldo y el simulacro corren con el código nuevo sobre la base de antes de migrar.**
Leen la versión de las migraciones, de cada carga su número, su huella y su ruta, cuántas
casillas y mediciones hay, y la bitácora entera. Una migración que renombre o borre algo de eso
va en dos despliegues: primero la migración, con el respaldo y el simulacro como estaban, y en
uno siguiente el código que lee lo nuevo. Si van juntos, el código nuevo no encuentra lo que
busca en la base sin migrar, y cada despliegue se detiene antes de migrar. El detalle, y por qué
con la bitácora van tres despliegues, está en `backend/migraciones/README`.

**Si algo falla, el despliegue se detiene antes de migrar**, con la versión anterior en pie: la
base no se toca sin un respaldo que se pueda usar. Si el problema es un libro —falta en el
volumen o cambió desde que llegó—, el registro del despliegue dice de qué carga es. El respaldo
queda hecho igual, y si alguna vez tuvo ese libro lo sigue guardando como llegó:
`devolver-libros` lo pone de vuelta (más abajo).

**Pero queda a medio camino.** El servicio y la pantalla siguen en sus cajas con la versión
anterior, y la base sin migrar. Lo demás ya es nuevo: el código de `~/krishna`, `compose.yaml`,
los atajos y las imágenes con su nombre. Los comandos de usuarios correrían con el código nuevo
contra la base sin migrar. Un `podman compose up -d` recrea las cajas solo si cambió
`compose.yaml` o una variable del `.env` que este use, y entonces levantaría la versión nueva
sobre ella. Hasta que un despliegue termine bien no se corre ninguno de los dos: se arregla lo
que lo detuvo y se despliega de nuevo.

**Cuántos quedan.** Los treinta respaldos de despliegue más nuevos, base y libros juntos. De
`libros/` sale lo que ya no nombra ningún manifiesto: un libro eliminado desde la pantalla sigue
respaldado mientras quede un respaldo de la base que lo tenga. Cada despliegue dice en su
registro cuánto ocupan los respaldos; el que termina bien anota además el `quota -s` de la
cuenta (sección 6).

**No cubre los libros cargados por terminal**: su carga guarda la ruta del archivo en el
computador de quien la cargó, no una del volumen. El respaldo dice cuántas cargas son así.

**El secreto de la app va cifrado** desde la v0.1.54, con la clave `KRISHNA_CLAVE_DOS_PASOS` del
`.env`, que el respaldo no trae. Para volver a un respaldo hace falta la misma clave: con otra, la
base vuelve entera, pero nadie entra con su app hasta recibir un enlace del administrador
(`mandar-enlace`).

**Los de antes de la v0.1.55** quedaron en `~/respaldos/`, fuera del volumen, y ya no rotan: se
quedan ahí hasta que alguien los borre. Los de antes de la v0.1.54 tienen los secretos de la app
tal cual (`docs/SEGURIDAD-DE-LA-AUTENTICACION.md`, §9). Los de antes de los automáticos siguen
en `~/krishna-respaldo-parra.sql` y `~/krishna-respaldo-antes-iaaps3-v2.sql`.

### Los atajos

```bash
respaldar-krishna
```

Respalda ahora la base y los libros, con el nombre `krishna-a-mano-…`. Esos no se borran solos, y
el siguiente respaldo suelta los libros que solo ellos tenían cuando alguien los borra.

```bash
listar-respaldos
```

Muestra los respaldos, lo que pesan y lo que dijeron los últimos simulacros.

### Volver a un respaldo

En parra, con el servicio detenido para que nadie escriba mientras:

```bash
cd ~/krishna && podman compose stop servicio
```

La base se restaura sobre una base vacía: antes hay que borrar y volver a crear la base, o
restaurarla en una base nueva y cambiar a ella. El respaldo sale del volumen por una caja y entra
a la de la base. Con `ON_ERROR_STOP` y `--single-transaction`, el primer error la detiene sin dejar
nada a medias; sin ellos, psql sigue de largo y una restauración rota parece buena:

```bash
podman run --rm --network none -v krishna-respaldos:/respaldos:ro "$(k-imagen)" cat /respaldos/krishna-2026-11-12-1030-1a2b3c4.sql.gz | podman exec -i krishna_base_1 bash -o pipefail -c "gunzip | psql -v ON_ERROR_STOP=1 --single-transaction -U krishna -d krishna"
```

Los libros vuelven con su manifiesto: se agregan a lo que ya está, sin borrar nada, y se compara
cada uno con su huella.

```bash
devolver-libros krishna-2026-11-12-1030-1a2b3c4
```

**En un servidor nuevo**, el respaldo no trae el rol, porque los roles son de toda la instalación
de PostgreSQL y no de una base. Hay que crearlo antes de restaurar; si no, el respaldo no puede
darle sus permisos. El respaldo tampoco trae el límite de tiempo del rol ni lo que se le quitó a
la base entera, y por eso van en el mismo comando. La clave se la pone el siguiente despliegue:

```bash
podman exec krishna_base_1 psql -U krishna -d krishna -c "CREATE ROLE krishna_servicio LOGIN NOINHERIT" -c "ALTER ROLE krishna_servicio SET statement_timeout = '10min'" -c "REVOKE TEMPORARY ON DATABASE krishna FROM PUBLIC"
```

**Todo esto vive en parra**, en la misma cuenta y el mismo disco: sirve si una migración sale
mal o se borra algo por error, no si se pierde el servidor. Y solo se respalda al desplegar. Las
dos cosas están en «Qué falta».

---

## 8 · Qué falta para que esto sea producción

- **Solo HTTPS.** Por `https://parra.chillan.ubiobio.cl/cvp/` todo viaja cifrado, pero
  la 8006 sigue abierta y sin cifrar. Falta que la universidad la cierre hacia afuera, y
  entonces prender la llave de la cookie (ver «La llave de la cookie»), para que la
  sesión no viaje nunca sin cifrar. Mientras alguien entre por la 8006, la llave lo deja
  afuera. HSTS no lo manda KRISHNA: valdría para todo el nombre y todas sus puertas, y le
  toca a la universidad (`docs/SEGURIDAD-DE-LA-AUTENTICACION.md`, §10).
- **La sesión, solo para KRISHNA.** El servidor de la universidad aloja otras
  aplicaciones de estudiantes bajo el mismo nombre. La llave de la cookie la limita a
  `/cvp`, pero una página de otra aplicación con ese nombre es del mismo origen y puede
  pedirle cualquier cosa con ella. Un nombre propio para KRISHNA la deja en otro origen, y
  eso lo da la universidad. Bajo ubiobio.cl seguiría siendo el mismo sitio, así que no basta.
- **Revisar de dónde viene cada pedido que cambia algo.** Hoy una página de cualquier otro
  subdominio de ubiobio.cl puede hacer que el navegador de quien tiene la sesión abierta suba,
  archive o reintente libros a su nombre. Revisar `Origin` y `Sec-Fetch-Site` es trabajo
  futuro (`docs/TRABAJO-FUTURO.md`; el detalle, en `docs/SEGURIDAD-DE-LA-AUTENTICACION.md`, §8).
- **El límite de intentos, uno solo para todos.** nginx cuenta los intentos por la
  dirección que ve. Por HTTPS todos llegan desde el servidor de la universidad, y según la
  documentación de Podman 5.8, Podman sin root cambia la dirección de origen por una
  interna suya, también por la 8006. Para verlo:
  `podman logs --since 15m krishna_pantalla_1 | tail -n 20`. Cada línea empieza con la
  dirección que ve nginx y termina con el `X-Forwarded-For` que llegó (`"-"` si no llegó).
  Contar por esa cabecera
  sirve solo cuando a la 8006 le llegue nada más que el servidor de la universidad: con la
  8006 abierta, cualquiera la inventaría.
- **Una cuenta de correo para KRISHNA**, para que los enlaces salgan solos (ver «El
  correo»). Mientras no esté, el administrador los pasa a mano.
- **Confirmar las unidades.** El alcance por unidad funciona, pero qué indicador es de
  qué unidad lo propuso el equipo: falta que el CESFAM lo confirme.
- **La pantalla de usuarios** para el administrador, en vez del comando.
- **Respaldos fuera de parra.** La base y los libros se respaldan en el mismo servidor, en la
  misma cuenta y el mismo disco: sirven si una migración sale mal o se borra algo por error, no
  si se pierde parra. Y solo se respalda al desplegar, no todos los días.
- **Volver sola a la versión anterior** si la comprobación del paso 10 falla. Hoy el despliegue
  se detiene con error y deja arriba los contenedores nuevos; la imagen anterior queda en
  parra, sin nombre, y volver a ella o al respaldo del paso 5 es a mano.
- **Que las cajas se levanten solas** después de un reinicio del servidor.
- **Que el despliegue renueve las imágenes de base.** Hoy se bajan a mano (sección 3).
- **El servicio, sin root.** Ni su receta ni `compose.yaml` le dan otro usuario, así que corre
  como root dentro de su caja, igual que el proceso principal de nginx. Con Podman sin root, ese
  root es la cuenta de parra y no el del servidor, pero igual sobra.
- **Un límite de memoria.** `compose.yaml` no le pone límite de memoria a ninguna caja, y un
  libro armado a propósito ocupa mucha más que uno real. El tope de 200 MB descomprimidos no
  alcanza: en el Mac, un libro con la hoja NOMBRE de 20 MB descomprimida, y menos de 50 KB
  comprimido, tardó 8 segundos y ocupó 430 MB solo en abrirse; con las casillas vacías, 18
  segundos y 1,3 GB. Crece en proporción al tamaño (se midió con 10, 20 y 40 MB), así que
  justo bajo el tope serían cerca de 80 segundos y 4 GB, o 3 minutos y 12 GB. Lo puede subir
  quien maneja libros, o una página de otro subdominio de ubiobio.cl con su sesión. Al menos
  no se abren más de dos a la vez: uno que se sube y otro que se procesa.
- **Lo necesario para montarlo en otro servidor.** No se ha hecho nunca; según el código, hace
  falta:
  - Podman sin root, con `Linger=yes` en la cuenta para que el runner parta solo.
  - Una llave de despliegue de solo lectura y el proyecto clonado en `~/krishna`.
  - El `.env` con `KRISHNA_DB_CLAVE`; `KRISHNA_URL`, con la dirección donde se abrirá la
    pantalla, y, si se mandan correos, las variables de «El correo». Sin `KRISHNA_URL`, los
    enlaces llevan a parra, se manden correos o no, y con la llave prendida la cookie va solo a
    `/cvp`, la carpeta de parra. Las otras dos claves las crea el despliegue. Si se traen los
    datos de parra, `KRISHNA_CLAVE_DOS_PASOS` se copia de allá: con otra, nadie entra con su
    app hasta recibir un enlace (sección 7).
  - El runner con su guardia (sección 3), y los atajos en el `~/.bashrc` (sección 5).
  - Las tablas antes del primer despliegue. Sin ellas, el simulacro restaura una base vacía,
    no encuentra lo que busca y detiene el despliegue antes de migrar. Para empezar de cero, se
    corren a mano los pasos 3, 4 y 6 de la sección 3, con sus comandos de
    `.github/workflows/cd.yml`: el 4 usa la función `esperar_a_la_base`, que se define antes, y
    el 6, la línea que define `clave_del_dueno`. Para seguir con los datos de parra, se corren
    los pasos 3 y 4, se copia entero el volumen `krishna-respaldos` y se vuelve a un respaldo con
    sus libros (sección 7); sin los libros, el respaldo del primer despliegue también se detiene.
    Como todavía no existe la caja del servicio, en el comando que restaura y en el de
    `devolver-libros` (`backend/herramientas/atajos.sh`) va `localhost/krishna_servicio`, la
    imagen que deja el paso 3, en vez de `"$(k-imagen)"`.
  - El establecimiento. Ningún comando lo crea, y un libro de un establecimiento que no está
    en `nucleo.establecimiento` se rechaza al subirlo. Se inserta con su código DEIS, su
    nombre, su servicio de salud, su tipo de dependencia y quién lo administra.
- **Datos reales fuera de aquí.** El informe exige que los datos del CESFAM vivan en la
  infraestructura de la Unidad TIC del establecimiento, no en un servidor de la
  universidad.
