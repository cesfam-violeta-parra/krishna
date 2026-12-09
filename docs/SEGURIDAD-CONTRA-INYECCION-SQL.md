# Seguridad contra la inyección de SQL

Cómo se defiende KRISHNA — Plataforma de Gobernanza de Indicadores para la APS — de la inyección
de SQL en sus tres formas: en banda, a ciegas y fuera de banda. Qué se encontró al revisarla,
qué se cambió y cómo se comprobó. Escrito el 3 de noviembre de 2026, con la versión 0.1.44.
Revisado el 9 de diciembre de 2026 con la 0.1.60: los permisos que el servicio web tiene y no
usa (sección 10).

---

## 1 · En resumen

- **No se encontró ninguna entrada por donde inyectar SQL.** Todas las consultas ya iban con
  parámetros, y eso se revisó en el código y atacando cada entrada de cada ruta.
- **Pero si un día se colaba una, el daño era total.** KRISHNA entraba a la base como
  superusuario, y la base tenía salida a internet. Eso se corrigió.
- **Se encontró una fuga real en banda:** si la base fallaba al procesar un libro, la pantalla
  mostraba la consulta SQL con sus valores. Eso también se corrigió.
- **Ahora hay tres capas:** el SQL no se arma con datos, un ataque no cambia la respuesta, y aunque
  uno entrara, el usuario de la base no alcanza para sacar nada ni ejecutar nada.
- **En parra no hay nada que hacer a mano:** el despliegue crea el rol y su clave, y aísla la
  base. Se desplegó y se comprobó allá el 4 de noviembre de 2026 (sección 8).

---

## 2 · Las tres formas

La inyección de SQL es hacer que lo que alguien escribe en un campo se ejecute como una orden
en la base. Se distingue por cómo salen los datos:

| Forma | Cómo salen los datos | Ejemplo |
|---|---|---|
| **En banda** | Por la misma respuesta: pegados a los datos normales o en un mensaje de error | `' UNION SELECT clave FROM nucleo.usuario--` |
| **A ciegas** | No salen: se deducen. La respuesta no muestra nada, pero cambia si una condición se cumple, o demora | `' AND '1'='2`, o `pg_sleep(5)` si la primera letra es una «a» |
| **Fuera de banda** | Por otro canal: la base misma manda los datos a un servidor ajeno o los deja en un archivo | `COPY (…) TO PROGRAM 'curl …'` |

---

## 3 · Lo que se encontró

| Hallazgo | Qué significaba | Forma |
|---|---|---|
| Las 148 consultas del backend van con parámetros y ninguna se arma con datos | Bien, pero nada impedía que una consulta nueva se escribiera mal | Las tres |
| **KRISHNA entraba a la base como superusuario** | Se comprobó en la base de pruebas: ese usuario ejecuta programas en el servidor, lee sus archivos y puede apagar los triggers de la bitácora | Fuera de banda |
| **La base tenía salida a internet** | Se comprobó: un programa lanzado desde la base abrió una conexión hacia afuera | Fuera de banda |
| **El error de la base llegaba a la pantalla** | El motivo de un libro rechazado mostraba la consulta y sus valores, y quedaba igual en la bitácora | En banda |
| Los valores de las consultas iban al registro del servicio | Un error podía dejar ahí huellas de contraseñas y correos | En banda |
| `pg_sleep` disponible y sin límite de tiempo por consulta | Es la herramienta para preguntar a ciegas por el tiempo | A ciegas |
| La base publicaba la puerta `127.0.0.1:8005`, que ya no se usaba | Una entrada más, aunque solo desde parra | Las tres |
| El despliegue no notaba si el servicio perdía la base | La ruta que revisaba responde sin tocarla | Operación |
| Un año de treinta dígitos al cerrar un corte respondía 500 | No filtraba nada, pero responder distinto a un dato raro es una pista | A ciegas |

---

## 4 · Lo que se hizo

| Forma | Defensa | Dónde |
|---|---|---|
| Las tres | Consultas con parámetros, y una prueba que revisa todo el backend para que siga así | `tests/test_inyeccion_sql.py` |
| **En banda** | El motivo de un rechazo ya no incluye el texto de un error de la base | `servicio/cargas.py` |
| **En banda** | Los valores de las consultas no llegan al registro del servicio ni a la terminal de un comando (`hide_parameters`) | `almacen/conexion.py` |
| **En banda** | Un error de la base responde 500 sin detalle. Ya lo hacía: ahora una prueba lo exige | `tests/test_inyeccion_sql.py` |
| **A ciegas** | El rol no puede usar `pg_sleep`, y cada consulta tiene 10 minutos como máximo | La migración |
| **A ciegas** | Un ataque recibe la misma respuesta que un texto cualquiera. Ya era así: ahora una prueba lo exige | `tests/test_inyeccion_sql.py` |
| **Fuera de banda** | KRISHNA entra con un rol sin poderes, `krishna_servicio` | La migración, `compose.yaml` |
| **Fuera de banda** | La base está en una red sin salida a internet y sin ninguna puerta | `compose.yaml` |

**Lo que se decidió no hacer: limitar los pedidos por segundo.** Con una inyección que funcione,
sacar una huella de contraseña a ciegas toma unos 700 pedidos. Un límite que no moleste a las
pantallas, que hacen varios pedidos al abrirse, no frena eso, y detrás del proxy de la
universidad todos los usuarios podrían contar como una sola dirección. Sería una defensa que
se ve bien y no protege.

---

## 5 · El rol del servicio

El servicio y los comandos entran con `krishna_servicio`. De lo que corre con el código de
KRISHNA, solo las migraciones entran con el dueño de la base, porque son lo único que cambia su
estructura. El despliegue usa también al dueño para el `pg_dump` del respaldo y para ponerle su
clave al rol, los dos dentro de la caja de la base (`.github/workflows/cd.yml`).

**Puede:** leer todas las tablas, y escribir solo lo que el código escribe. Desde la v0.1.54,
el secreto de la app de autenticación lo lee cifrado, con una clave que no está en la base
(`docs/SEGURIDAD-DE-LA-AUTENTICACION.md`, §9).

**No puede:** ejecutar programas, leer o escribir archivos del servidor, crear extensiones,
tablas o funciones, hacerse pasar por el dueño, darse más permisos, ver las claves de otros
roles, borrar o vaciar tablas, apagar triggers, ni dormir.

**Lo que solo se agrega queda protegido dos veces.** La bitácora, los cierres y los compromisos
no se pueden cambiar ni borrar: los triggers ya lo impedían, pero un superusuario podía
apagarlos. Ahora el rol ni siquiera tiene el permiso, y tampoco puede apagarlos.

**Una tabla nueva hay que dársela al rol.** La migración que la crea tiene que decir qué puede
hacer con ella:

```sql
GRANT SELECT, INSERT ON nucleo.tabla_nueva TO krishna_servicio;
GRANT USAGE ON SEQUENCE nucleo.tabla_nueva_id_seq TO krishna_servicio;
```

Si se olvida, una prueba falla en el CI antes de llegar a parra. Lee el SQL del backend, deduce
qué escribe en cada tabla y exige que el rol tenga justo eso: ni menos, porque KRISHNA fallaría,
ni más, porque una inyección alcanzaría más.

---

## 6 · Las redes

```
   navegador
      │  una sola puerta: 8006
      ▼
   krishna_pantalla_1      red default, con salida a internet
      │
      ▼
   krishna_servicio_1      las dos redes. La default es para mandar correos
      │
      ▼
   krishna_base_1          red interna, sin salida a internet y sin ninguna puerta
```

Desde la pantalla no se ve la base. Y si alguien lograra ejecutar algo dentro de la base, no
tendría a dónde mandar los datos: ni siquiera resuelve nombres de internet.

---

## 7 · Qué cambia en parra

**No hay que hacer nada a mano.** El primer despliegue:

1. Crea `KRISHNA_DB_CLAVE_SERVICIO` en `~/krishna/.env`. Nadie la ve ni tiene que conocerla.
2. Respalda la base, como siempre.
3. Crea el rol con una migración, entrando con el dueño.
4. Le pone su clave al rol.
5. Carga el catálogo, ya con el rol. Si el rol no pudiera entrar, el despliegue se detiene aquí.
6. Levanta todo con la red nueva. La caja de la base se recrea, como en cada despliegue; los datos
   siguen en su volumen. KRISHNA se interrumpe unos segundos, también como siempre.
7. Comprueba que el servicio llega a la base. Antes esta revisión pasaba aunque no llegara.

**En pantalla no cambia nada,** salvo el mensaje de un libro rechazado por un problema con la
base. Los comandos de terminal (`crear-usuario` y los demás) funcionan igual.

**Lo que sí cambia al administrar:** ya no existe la puerta `8005`. Para mirar la base se entra
con `podman exec -it krishna_base_1 psql -U krishna -d krishna`.

**Para comprobarlo después del despliegue**, en parra. Primero, que la base no ve internet; tiene
que decir «sin salida»:

```bash
podman exec krishna_base_1 timeout 5 bash -c '</dev/tcp/smtp.gmail.com/587' 2>/dev/null && echo "CON SALIDA" || echo "sin salida"
```

Después, que el servicio entra con el rol, sin ser superusuario; tiene que decir
`krishna_servicio | False`:

```bash
podman exec krishna_servicio_1 python -c "import os; from sqlalchemy import create_engine, text; print(*create_engine(os.environ['KRISHNA_BD_URL']).connect().execute(text('SELECT current_user, usesuper FROM pg_user WHERE usename = current_user')).one(), sep=' | ')"
```

**Si algo sale mal,** se revierte el merge en `develop`. El despliegue vuelve al `compose.yaml`
anterior, que entra con el dueño y sigue funcionando: el rol y sus permisos pueden quedar en la
base sin molestar a nadie.

**Un cuidado solo en este primer despliegue.** Cuando cambia `compose.yaml`, `podman-compose` baja
las cajas apenas parte la migración y las levanta recién al final, según su código. Si el despliegue
fallara justo entre medio, KRISHNA quedaría caído hasta revertir. Los despliegues que no cambian ese
archivo no tienen este cuidado: si fallan, la versión anterior sigue en pie. Ese primer despliegue ya
se hizo y terminó bien.

---

## 8 · Cómo se comprobó

Los ataques se probaron **en el Mac, con datos sintéticos**. Lo comprobado en parra está al final de
esta sección.

| Qué se probó | Cómo | Resultado |
|---|---|---|
| Ningún SQL se arma con datos | Se revisa el código de todo el backend: 148 consultas | Ninguna armada con datos |
| El SQL vive en un solo lugar | Se revisan los imports, las llamadas y los textos de todo el backend | Solo en `almacen/` |
| Ataque a todas las rutas | 22 ataques en cada entrada de las rutas, con los permisos del rol: 3.048 pedidos | Ningún error 500, ninguna respuesta delata a la base y las lecturas no distinguen un ataque de un texto cualquiera |
| Ataque por el tiempo | Los mismos pedidos, con ataques que piden 4 segundos de espera | Ninguno pasó de 0,1 segundos |
| Lo guardado no se ejecuta después | Una orden SQL como compromiso, como nombre de libro y en una casilla | Queda como texto, tal cual |
| El rol no puede | Se entra de verdad con el rol e intenta 38 órdenes prohibidas | Las 38 responden «sin permiso» (`42501`) |
| El rol escribe justo lo necesario | Se compara el SQL del backend con los permisos del rol | Coinciden exacto, en las 25 tablas |
| Con el rol, KRISHNA sigue funcionando | Todas las pruebas de antes, con los permisos del rol | 618 de 629 pasan. Las otras 11 intentan a propósito cambiar lo protegido, como la bitácora, y el rol las frena antes que los triggers |
| Nada más se rompió | Todas las pruebas del backend | Pasan las 701. La corrida completa fue con 700; la última se agregó después y pasó con las de su archivo |
| Un error de la base | Cuatro tipos de error, en una ruta y al procesar un libro | No aparece ni la consulta ni sus valores |

**Cada alarma se probó también.** Una prueba de seguridad que nunca falla no dice nada, así que
cada capa tiene un caso armado para que falle: siete formas de armar SQL con datos que la
revisión tiene que reconocer, una consulta vulnerable real que el ataque a las rutas tiene que
descubrir, y dos de las órdenes prohibidas con el superusuario, que a él sí le funcionan.

**Antes de corregir, las pruebas fallaron,** que es lo que confirma las fugas: el motivo de un
libro rechazado traía `[SQL: SELECT clave FROM …]` y `[parameters: {'usuario': 'un-valor-secreto'}]`.

**El superusuario, antes del cambio,** en la base de pruebas: `COPY … TO PROGRAM` ejecutó un
programa, ese programa abrió una conexión a un servidor de internet, y `pg_read_file` leyó
`/etc/passwd`. Con el rol, `COPY … TO PROGRAM` y `pg_read_file` responden «sin permiso» (`42501`).

**Las redes** se ensayaron con la misma configuración que arma parra: Podman sin root, un pod sin
contenedor de infraestructura y las cajas con sus redes.

| Desde | Hacia | Resultado |
|---|---|---|
| El servicio | Un servidor de internet, `smtp.gmail.com:587` | Llega |
| La base | El mismo servidor, por su dirección IP | **No llega** |
| La base | Resolver un nombre de internet | **No puede** |
| El servicio | La base | Llega |
| La pantalla | El servicio | Lo ve |
| La pantalla | La base | **No la ve** |

**En parra, el 4 de noviembre de 2026.** Esta versión se desplegó a mano, con los mismos pasos del
CD, porque las máquinas de GitHub ya no alcanzaban a parra. La migración creó el rol, `podman-compose`
armó las redes `krishna_default` y `krishna_interna`, y el despliegue terminó con «KRISHNA responde y
llega a la base». Las comprobaciones salieron bien: la base no tiene salida a internet, el servicio
entra con el rol sin ser superusuario, y sigue llegando a `smtp.gmail.com:587` para mandar los correos.

---

## 9 · Lo que no está comprobado

- **Los ataques no se corrieron en parra.** Allá se comprobaron el rol y las redes; los 3.048 pedidos
  de la sección 8 corrieron en el Mac.
- **No es una auditoría externa.** Los ataques son una lista escrita aquí, no una herramienta como
  sqlmap, ni una persona buscando lo que a nadie se le ocurrió.

---

## 10 · Lo que falta

- **El servicio web tiene permisos que no usa.** El servicio y los comandos de terminal entran
  con el mismo rol, y hay escrituras que solo hacen los comandos:
  - las del catálogo, en `curada.serie_rem`, `curada.seccion_rem`,
    `indicadores.definicion_indicador` e `indicadores.componente_definicion`, que carga
    `krishna.comandos.catalogo`;
  - el INSERT y el DELETE de `nucleo.usuario`, que usa `krishna.comandos.usuarios`.

  Ninguna ruta llega a ellas, y la prueba que compara los permisos con el SQL no lo nota,
  porque lee todo el backend, comandos incluidos. Un rol aparte para el servicio web protegería
  de verdad las tablas del catálogo: con una inyección no se podría cambiar una receta ni dónde
  está una sección. Más no protegería. El servicio necesita INSERT y DELETE en
  `indicadores.medicion`, así que ni con permisos por columna se impide falsificar una
  medición. Y necesita INSERT en `nucleo.sesion`, donde una sesión vale si existe su huella,
  que es el sha256 del token, sin ningún secreto del servidor: una inyección que pueda escribir
  abre una sesión a nombre de cualquier cuenta activa sin tocar `nucleo.usuario`.
- **La clave del dueño se ve un momento.** Mientras corren las migraciones va en la línea de un
  comando, y en un servidor compartido otra cuenta podría verla con `ps`. `podman-compose` hace lo
  mismo con todas las variables, también con la clave del correo, así que ya pasaba antes de esto.
  Se resolvería con los secretos de Podman; no es parte de la inyección de SQL.
- **Otras familias de ataque no se revisaron aquí.** Esto cubre la inyección de SQL; no otros ataques
  a la pantalla, a los libros subidos ni a la sesión.
- **El límite de 10 minutos es una holgura, no una medición en parra.** Aquí la consulta más lenta de
  procesar un libro tardó 44 segundos, con dos corridas de pruebas a la vez y sin estadísticas de las
  tablas recién llenadas. Primero se puso un límite de 60 segundos y se subió por esto: habría podido
  rechazar libros buenos. Si en parra un libro bueno se rechaza «por un problema con la base», lo
  primero que hay que mirar es este límite, en el registro del servicio. Esa consulta merece revisarse
  aparte: es `SELECT DISTINCT o.carga_id…`, en `almacen/repositorios.py`.

---

## 11 · Dónde está cada cosa

| Qué | Dónde |
|---|---|
| El rol, sus permisos, `pg_sleep` y el límite de tiempo | `backend/migraciones/versions/c1f4a8e26d37_rol_del_servicio.py` |
| Las redes y la dirección de la base | `compose.yaml` |
| La clave del rol, las migraciones con el dueño y la revisión final | `.github/workflows/cd.yml` |
| Que un error de la base no llegue a la pantalla | `backend/src/krishna/servicio/cargas.py` |
| Que los valores no lleguen al registro ni a la terminal | `backend/src/krishna/almacen/conexion.py` |
| Todas las pruebas de esto | `backend/tests/test_inyeccion_sql.py` |
| Las cajas, sus redes y sus claves en parra | `docs/DESPLIEGUE-PARRA.md` |
| Qué se guarda de cada clave | `docs/SEGURIDAD-DE-LA-AUTENTICACION.md` |
