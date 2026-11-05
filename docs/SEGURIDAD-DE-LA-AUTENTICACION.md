# Seguridad de la autenticación

Cómo se entra a KRISHNA — Plataforma de Gobernanza de Indicadores para la APS, qué protege
cada parte y por qué se eligió así. Escrito el 30 de octubre de 2026, con las versiones
0.1.38 (la contraseña por un enlace al correo), 0.1.39 (los dos pasos con una app de
autenticación) y 0.1.40 (el código QR visible en parra).

---

## 1 · En resumen

- Cada persona pone su propia contraseña con un enlace que le llega al correo. Nadie más
  la conoce, tampoco el administrador.
- Para entrar hacen falta dos cosas: la contraseña, y el código de 6 dígitos que muestra
  una app de autenticación en su teléfono.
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
| El secreto de la app de autenticación | En la base, `nucleo.usuario.secreto_dos_pasos`; mientras se configura, `nucleo.enlace_de_clave.secreto_propuesto` | **Tal cual**: hace falta para calcular el código |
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
  y que el navegador no manda desde otro sitio (`SameSite=Strict`). En la base queda solo
  su huella sha256. Cerrar sesión o desactivar al usuario la corta al instante. Dura diez
  horas.
- **Usuario o contraseña equivocados reciben el mismo mensaje, y tardan lo mismo**: así no
  se puede averiguar qué usuarios existen.
- **Cinco intentos fallidos seguidos bloquean la cuenta quince minutos.**
- **nginx acepta veinte intentos de entrada por minuto desde un mismo computador**, con
  diez de holgura.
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

- Responde lo mismo exista o no la cuenta, y el correo sale después de responder: no se
  puede averiguar quién tiene cuenta, ni por lo que dice ni por lo que tarda.
- Entre un pedido y el siguiente hay que esperar dos minutos, para que nadie llene de
  enlaces el correo de otro.
- Cuenta para el mismo límite de intentos por computador que la entrada.

**Cambiarla desde adentro**, con la llave del pie del panel, manda también un enlace al
correo. Tener la sesión abierta no basta: puede ser un computador que otro dejó abierto.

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
se prueba con los valores de referencia del RFC.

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
- Cada código sirve una sola vez, ni siquiera el que se usó al configurar la app.
- Un código equivocado cuenta como un intento fallido: al quinto, la cuenta se bloquea
  quince minutos, igual que con la contraseña.

**Qué pide cada enlace:**

| Enlace | Con la app |
|---|---|
| El primero, o uno que manda el administrador | La configura de nuevo. Es la salida de quien perdió el teléfono |
| Uno que pide la persona misma, si ya tiene la app | Pide el código de su app: quien entró a un correo ajeno sin el teléfono no puede cambiar la contraseña. Al quinto código equivocado, el enlace deja de servir |

**La transición.** Quien se creó antes de los dos pasos, o tiene una contraseña puesta a
mano, entra solo con la contraseña hasta que use un enlace. `usuarios listar` lo marca
«sin app de autenticación».

**El secreto se guarda en la base tal cual.** A diferencia de la contraseña, no se puede
guardar solo su huella, porque KRISHNA lo necesita para calcular el código. Lo protege lo
mismo que protege la base.

**El QR es una imagen incrustada** (`data:`). La regla de seguridad de las imágenes las
permite desde la v0.1.40; antes las bloqueaba, y en parra el QR no se veía.

---

## 7 · HTTPS

Desde el 30 de octubre de 2026 la universidad publica KRISHNA con HTTPS en
`https://parra.chillan.ubiobio.cl/cvp/`, y le pasa a parra lo que va después de `/cvp`.
Los enlaces de los correos apuntan a esa dirección, así que viajan cifrados. La pantalla
pide sus archivos con direcciones relativas para funcionar dentro de esa carpeta
(`docs/DESPLIEGUE-PARRA.md`). La dirección `http://parra.chillan.ubiobio.cl:8006` sigue
abierta, sin cifrar.

---

## 8 · Cómo se comprobó

- **619 pruebas automáticas** del backend, que corren en cada push: los valores del RFC
  6238, la vida de cada enlace, los bloqueos, los códigos repetidos, qué rutas atienden
  sin sesión y cuáles con ella.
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

## 9 · Lo que falta

- **Mandarle un enlace a cada usuario que ya existía** (`usuarios enlace`), para que todos
  entren en dos pasos.
- **Solo HTTPS.** Que la universidad cierre la 8006 hacia afuera, y agregar
  `KRISHNA_COOKIE_SEGURA=1` para que la sesión nunca viaje sin cifrar. Mientras alguien
  entre por la 8006, esa variable lo dejaría afuera.
- **La cookie, solo para KRISHNA.** El servidor de la universidad aloja otras aplicaciones
  bajo el mismo nombre, y la cookie de la sesión, con ruta `/`, también les llega a ellas.
  Con solo HTTPS conviene limitarla a `/cvp/`.
- **El límite de intentos detrás de la universidad.** Por HTTPS todos los pedidos llegan
  desde el servidor de la universidad, y el límite por computador pasa a ser uno solo para
  todos. Falta saber si la universidad manda la dirección de origen (`X-Forwarded-For`)
  para contar por persona.
- **Una cuenta de correo propia de KRISHNA.** La contraseña de aplicación del Gmail
  personal da acceso a todo ese correo: cuando se deje de usar, hay que revocarla en la
  cuenta de Google.
- **Códigos de respaldo**, opcionales. Hoy, quien pierde el teléfono depende del
  administrador.
- **El secreto de la app cifrado en la base**, opcional.
- **En producción**, todo esto vive en la infraestructura TIC del CESFAM. Lo natural ahí
  sería entrar con las cuentas de la institución.

---

## 10 · Dónde está cada cosa

| Qué | Dónde |
|---|---|
| Reglas: roles, contraseña, correo, vigencias de los enlaces | `backend/src/krishna/dominio/acceso.py` |
| El código de la app (TOTP) | `backend/src/krishna/dominio/dos_pasos.py` |
| Entrar, enlaces, dos pasos y los correos que se mandan | `backend/src/krishna/servicio/acceso.py` |
| Las rutas de la sesión y de la contraseña | `backend/src/krishna/servicio/principal.py` |
| El SQL de usuarios, sesiones y enlaces | `backend/src/krishna/almacen/acceso.py` |
| Mandar el correo (SMTP o carpeta) | `backend/src/krishna/salida/correo.py` |
| Dibujar el QR | `backend/src/krishna/salida/codigo_qr.py` |
| El comando de usuarios | `backend/src/krishna/comandos/usuarios.py` |
| Las tablas | `backend/migraciones/versions/b7d4e1a9c362_correo_y_enlaces_de_clave.py` y `c3e8a5d1f7b4_dos_pasos_con_app.py` |
| La entrada y «¿Olvidaste tu contraseña?» | `frontend/src/pantallas/IniciarSesion.tsx` |
| La página del enlace, con el QR | `frontend/src/pantallas/PonerClave.tsx` |
| La llave del panel | `frontend/src/partes/CambiarMiClave.tsx` |
| Límite de intentos y cabeceras de seguridad | `frontend/nginx.conf` y `frontend/cabeceras-de-seguridad.conf` |
| Configuración del correo y de la dirección | `compose.yaml` y el `.env` de parra |
| Las pruebas | `backend/tests/test_dos_pasos.py`, `test_enlaces_de_clave.py`, `test_comando_usuarios.py`, `test_correo.py` y `test_acceso*.py` |
