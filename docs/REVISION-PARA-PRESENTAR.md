# Revisión del código para presentarlo

Revisión de punta a punta del código de KRISHNA — Plataforma de Gobernanza de Indicadores para
la APS, hecha desde el 5 de diciembre de 2026 para dejarlo ordenado y verificado antes de
presentarlo. Mira la arquitectura hexagonal, la base de datos, la seguridad, el backend, la
pantalla, las pruebas y la operación. El informe (`informe/`) queda fuera: lo escribe otra
sesión.

Este documento se escribe a medida que avanza la revisión: qué se miró, qué se encontró, qué se
cambió y con qué se comprobó. Lo que se encuentra y no se cambia queda dicho, con su motivo.

> **Todo opera sobre datos sintéticos.** Las pruebas muestran que el flujo funciona, no que las
> cifras sean las del CESFAM: eso solo lo prueba el contraste contra el cálculo manual.

---

## 1 · Punto de partida

- **Rama:** `limpieza/para-presentar`, desde `develop` en `f8f382f` (fusión del PR #98, 26 de
  noviembre de 2026). La última versión del CHANGELOG es la v0.1.59.
- **Dónde se trabajó:** el worktree `krishna-arreglos.nosync`. El checkout principal tenía trabajo
  sin commit de otra sesión (rama `codex/pruebas-de-esfuerzo`) y no se tocó.

**Tamaño del código** (líneas, con comentarios):

| Parte | Archivos | Líneas |
|---|---|---|
| `backend/src/krishna/comun` | 4 | 70 |
| `backend/src/krishna/dominio` | 14 | 2 067 |
| `backend/src/krishna/ingesta` | 5 | 1 375 |
| `backend/src/krishna/almacen` | 13 | 2 838 |
| `backend/src/krishna/servicio` | 19 | 5 494 |
| `backend/src/krishna/comandos` | 7 | 1 253 |
| `backend/src/krishna/salida` | 4 | 210 |
| `backend/tests` | 51 | 12 287 |
| `backend/migraciones/versions` | 45 migraciones | |
| `frontend/src/pantallas` | 15 | 5 890 |
| `frontend/src/partes` | 29 | 5 314 |
| `frontend/src/datos` | 16 | 1 853 |
| `frontend/src/estilos` | 26 | 9 357 |
| `frontend/src/navegacion` y `temas` | 4 | 425 |

**Cómo partió, comprobado en el Mac el 5 de diciembre:**
- `ruff check src tests`, con las reglas del CI, no encuentra nada.
- Pasan las 827 pruebas del backend, en 12 min 43 s, contra la base de pruebas local.
- La más lenta, con 66 s, es `test_un_libro_atrasado_rearma_los_meses_que_vienen_despues`. Después
  vienen otras dos de `test_dos_series_en_la_base.py`, con 26 y 21 s.

## 2 · Cómo se revisó

En tres etapas, cada una con revisores que trabajan por separado y no ven lo que encontraron los
demás:

1. **Auditoría, solo leyendo.** Siete revisores, uno por frente:
   - la arquitectura hexagonal, con el grafo real de imports entre paquetes;
   - la base de datos, desde las 45 migraciones;
   - la seguridad, con ojo de atacante y la auditoría de dependencias;
   - la calidad del backend, con reglas de ruff más estrictas que las del CI;
   - la pantalla, con oxlint, tsc y la búsqueda de lo que no se usa;
   - la operación y el orden del repo: CI, despliegue, cajas, herramientas y documentos;
   - las pruebas: qué rutas y reglas no tienen prueba, y qué puede vencer con el tiempo.

   Cada hallazgo alto o medio lo revisa después un escéptico, que intenta refutarlo leyendo el
   código por su cuenta. Lo que no resiste se descarta. Al final, un agente junta los duplicados
   y separa lo que conviene arreglar ahora de lo que se documenta o queda como trabajo futuro.
2. **Arreglos, por lotes.** Cada lote se aplica y se prueba por separado, en commits propios, y
   después lo revisan dos revisores distintos de quien lo aplicó.
3. **Verificación final.** La suite completa del backend, con las versiones exactas del CI; ruff,
   oxlint, tsc y el armado de la pantalla; nginx con la imagen de parra; el servicio de verdad en
   el navegador; y una revisión adversarial del diff completo, cuyos arreglos se revisaron a su
   vez (sección 6).

Reglas que se respetaron en todas las etapas:
- Nada contra parra.
- Las pruebas solo contra la base de pruebas del Mac (`krishna_prueba`, en el Podman local).
- Nada en `informe/`.
- Ningún commit con coautoría.

## 3 · Lo que se encontró

**Ningún hallazgo grave.** Son 104 en total: 28 de severidad media y 76 bajos. Los revisores
dejaron además 130 comprobaciones de cosas que están bien, con su evidencia. De los medios, un
escéptico revisó hasta tres por frente, 17 en total, y no refutó ninguno. La lista completa está
en el anexo A.

| Frente | Hallazgos | Medios | Bajos | Comprobado bien |
|---|---|---|---|---|
| Arquitectura | 11 | 3 | 8 | 11 |
| Base de datos | 13 | 1 | 12 | 17 |
| Seguridad | 8 | 5 | 3 | 26 |
| Backend | 16 | 3 | 13 | 18 |
| Pantalla | 17 | 1 | 16 | 22 |
| Operación y repo | 22 | 5 | 17 | 20 |
| Pruebas | 17 | 10 | 7 | 16 |
| **Total** | **104** | **28** | **76** | **130** |

### Lo que está bien

- **La arquitectura hexagonal se cumple.** Un script recorrió los imports de los 63 módulos del
  backend y no encontró ningún ciclo. Todas las dependencias van hacia adentro:
  - `dominio` importa solo `comun` y la biblioteca estándar, sin entrada ni salida;
  - `comun` no importa nada del proyecto;
  - ningún adaptador (`ingesta`, `almacen`, `salida`) importa a `servicio` ni a `comandos`, ni a
    otro adaptador;
  - todo el SQL vive en `almacen`, y `tests/test_inyeccion_sql.py` lo vigila;
  - FastAPI vive en un solo archivo, `servicio/principal.py`, y los casos de uso de `servicio` no
    saben de HTTP: la terminal los reutiliza.
- **Los puertos tienen adaptadores de verdad.** La fuente de casillas tiene dos: el Excel REM y uno
  en memoria, en `tests/test_fuente_alternativa.py`, que calcula un período sin Excel. El correo
  tiene dos (SMTP y carpeta) y dos dobles en las pruebas.
- **El núcleo se prueba sin base.** Las 14 pruebas del dominio suman 257 de las 827, y el motor de
  cálculo es determinista. Una medición sin denominador queda «no calculable» con su causa, nunca
  en cero (RN5).
- **La base calza con su diccionario.** El anexo del informe coincide exacto con las 45
  migraciones: 26 tablas, 267 columnas, 5 vistas, 5 funciones, 11 disparadores, 64 índices,
  38 foráneas y 48 CHECK. Las 45 migraciones tienen un downgrade con contenido.
- **El rol del servicio tiene los permisos justos.** `krishna_servicio` tiene permisos sobre las
  25 tablas que escribe el código; una prueba lo vigila, y la base está en una red sin salida a
  internet.
- **La entrada es pareja.** Una cuenta bloqueada y una inexistente pasan igual por argon2 y
  responden lo mismo. Cinco fallos bloquean la cuenta, los códigos del enlace se cuentan de forma
  atómica y la pantalla manda el código una sola vez.
- **La subida de libros se defiende.** Revisa la extensión, el tope de 25 MB y el tamaño
  descomprimido contra bombas ZIP. El archivo se crea en modo exclusivo y se borra si se rechaza:
  ni con un error queda un archivo o una fila a medias.
- **El borde de la red está cerrado.** Cada respuesta lleva una CSP estricta, X-Frame-Options DENY,
  nosniff y Referrer-Policy. nginx limita los intentos por dirección, y la documentación de la API
  está apagada.
- **Los pedidos desde otro sitio se frenan.** Las rutas con cuerpo JSON exigen ese tipo de
  contenido, y con eso el navegador hace una consulta previa que no pasa. Las DELETE, igual.
- **El despliegue se cuida.**
  - Trae el código con una llave de solo lectura.
  - Respalda la base y prueba el respaldo antes de migrar.
  - Comprueba que KRISHNA responde y llega a la base antes de borrar imágenes.
  - Nunca corren dos despliegues a la vez.
- **El repo no tiene datos reales.** `.gitignore` bloquea `*.xlsx` y `*.xlsm`, salvo los formatos en
  blanco del DEIS, y ningún archivo `._*` de macOS entró al historial.
- **Las pruebas pasan siempre enteras.** En 175 corridas del CI nunca hubo pruebas saltadas.

### El plan

El último agente juntó los duplicados y armó once lotes, ordenados por valor y riesgo. Cada uno se
aplica y se prueba por separado.

| Lote | Qué arregla | Riesgo | Se hace |
|---|---|---|---|
| 1 | Pruebas que prueban lo que dicen; el CI ya no puede saltarse en silencio las pruebas con base | bajo | sí |
| 2 | Subir un archivo que no es un REM responde 409 con una frase, no 500 | bajo | sí |
| 3 | Pantalla: el aviso de error ya no se queda pegado; mejoras para el lector de pantalla | bajo | sí |
| 4 | Backend: comentarios ciertos, sin historias de usuario, una sola raíz de errores, sin código muerto | bajo | sí |
| 5 | Cuentas: los intentos simultáneos cuentan, y «¿Olvidaste tu contraseña?» tiene un tope diario | bajo a medio | sí |
| 6 | La API: pedidos que nacen en otras páginas de ubiobio.cl, y una subida que no frena al resto | medio | en parte |
| 7 | Las guías de seguridad, despliegue y migraciones dicen lo que hay | nulo | sí |
| 8 | Las reglas del cálculo pasan al núcleo (`dominio`), con pruebas sin base | bajo | sí |
| 9 | Pantalla: lo que sobra (código, CSS, íconos y archivos sin uso) | bajo | sí |
| 10 | Las cajas: lo que viaja al armado y la pantalla comprimida | bajo | sí |
| 11 | README, arquitectura, documentos de entrada, CHANGELOG y versión | nulo | sí |

**Del lote 6 queda fuera el chequeo de origen.** Es un filtro que rechazaría los pedidos que
nacen en otras páginas de ubiobio.cl. Para eso compara el origen del pedido con el nombre de
KRISHNA, y eso solo se prueba de verdad en parra. Si allá se entra por un nombre que no calza, el
filtro rechazaría también la entrada, y el despliegue no lo notaría: su comprobación final no
manda ningún POST. Antes de presentar no se arriesga la entrada. La subida sí cambia, porque es
independiente. El chequeo de origen queda escrito como trabajo futuro, con el riesgo que cubre:
otra aplicación de ubiobio.cl podría mandar pedidos con la sesión de quien la visita.
SameSite=strict no lo frena, porque toda ubiobio.cl cuenta como el mismo sitio.

## 4 · Lo que se cambió

### Lote 1 · Pruebas que prueban lo que dicen

- **Una prueba estaba copiada dos veces** en `test_repositorios.py`, idéntica:
  `test_denominador_iaaps_4_a01_a_selecciona_91_celdas`. pytest junta solo una, así que la copia no
  probaba nada. Se borró.
- **ruff vuelve a avisar de una prueba copiada.** El aviso (F811) estaba apagado para todas las
  pruebas porque las que reciben una fixture importada lo disparan a propósito. Ahora está
  encendido, y la excepción va en la línea de esos parámetros, no en la del `def`: así una copia
  sí se detecta. Se reescribieron 103 firmas con un programa, y se comprobó enviándole a ruff un
  archivo con una prueba copiada. Además, RUF100 avisa de una excepción que ya no apaga nada.
- **El CI ya no puede quedar en verde sin las pruebas con base.** Antes, si faltaba la base de
  pruebas, 417 pruebas se saltaban en silencio. Ahora, en GitHub (`GITHUB_ACTIONS=true`), la corrida
  termina con error; en el Mac sigue como antes. Se probaron los cinco casos posibles.
- **Una prueba pasaba por otro motivo.** `test_la_base_no_deja_reemplazar_sin_motivo` decía probar
  que la base exige el motivo de un reemplazo. Fallaba antes, por una columna obligatoria que su
  INSERT no llenaba desde la migración `a6c4e8f2d153`. Al exigir el nombre de la restricción en
  cada `pytest.raises(IntegrityError)` (8 en total), apareció. Ahora llega a la regla que dice.
- **Pruebas que iban a vencer:**
  - `test_inyeccion_sql.py` usaba una fecha fija de 2030, y dos pruebas habrían fallado desde el
    2 de enero de ese año. Ahora es hoy más un año.
  - La de alcance en el estado del corte y la proyección habría pasado vacía al terminar 2026.
    Ahora fija el día y exige que aparezca el indicador de la unidad.
- **Afirmaciones que no probaban nada.** Un `count(*) >= 0`, que se cumple siempre, pasó a exigir
  que la tabla exista. La prueba del recálculo afirma ahora el historial de versiones (RF06).
- **Cabeceras sin historias de usuario** ni códigos de la carta Gantt; se quitaron también la marca
  de orden de bytes (BOM) y espacios sobrantes.
- **La cuenta de pruebas no cambia: 827.**

### Lote 4 · El backend dice la verdad, con una sola raíz de errores y sin código muerto

- **Comentarios corregidos contra el código:**
  - `servicio/cargas.py`:
    - la pantalla y la terminal no cargan igual;
    - el denominador se arma ahí y el motor lo recibe hecho;
    - el candado del procesador evita que una carga de la cola quede rechazada (dos mediciones
      vigentes ya las impide la base);
    - ni la terminal ni el recálculo toman ese candado.
  - La lectura del catálogo, las consultas, las fotos de la serie P y el libro que cuenta en cada
    mes, en `almacen/` e `ingesta/`.
- **Sin historias de usuario en el backend.** Donde había una HU queda el requisito del informe
  (RF12, RF13, RF15, RF16 o RN7). Las cuatro de `servicio/principal.py` las quita el lote 6.
- **Una sola raíz de errores.** Las 12 clases de rechazo (`LibroRechazado`, `MetaRechazada`,
  `PoblacionRechazada` y las demás) heredan ahora de `ErrorDeDominio`, como dice el diseño. Ningún
  `except` cambia lo que atrapa.
- **Código muerto borrado:** `CeldaNoEncontrada` y `como_version`, que nadie usaba. `comun/tipos.py`
  queda, porque el anexo D del informe lo nombra.
- **`datos_sinteticos.py` ya no ofrece libros de 2024**, cuyo formato no está en el repo.
- **Las pruebas que tocan estos archivos** (618) pasan antes y después.

### Lo que corrigieron los revisores de la primera ronda

Dos revisores miraron el resultado por separado y encontraron seis cosas, todas de comentarios o de
formato:
- la excepción de F811 en la línea del `def`, que ya se movió;
- tres comentarios de la carga, que no nombraban al recálculo y no decían dónde se arma el
  denominador;
- la regla de correr la suite de a una, que es por servidor de PostgreSQL y no por base;
- la guía de arquitectura, que todavía nombra `CeldaNoEncontrada`. Esto lo arregla el lote 11.

### Lote 2 · Un archivo que no es un REM responde 409, no 500

Antes, subir algo que no era un libro REM —una planilla sin la hoja NOMBRE, un `.docx` o un ZIP
renombrados— hacía caer la ruta con un error 500. Ahora responde 409 con una frase que se entiende
y no deja ni archivo ni fila. Desde la terminal, igual: se rechaza con su motivo, sin traza.

- **El lector se probó archivo por archivo.** Se miró qué lanza openpyxl con cada tipo de archivo
  que no es un libro: un ZIP, un `.ods`, un `.docx`, un `.xlsb`, partes que no son XML y partes
  dañadas. Todo eso pasa a «El archivo no es un libro de Excel que se pueda leer.».
- **No se tapan los errores del sistema.** Un archivo que falta, sin permiso o un disco que falla
  siguen siendo errores, no rechazos.
- **El adaptador cumple el contrato del puerto.** Sin la hoja NOMBRE responde «no parece un libro
  REM», y si le piden una hoja que no tiene, lanza `SeccionNoEncontrada`, como promete
  `dominio/puertos.py`. Una prueba de contrato lo revisa con los dos adaptadores: el Excel y el que
  está en memoria.
- **Siete pruebas nuevas.** Fallan con el código de antes.

### Lote 8 · Las reglas del cálculo pasan al núcleo

Tres reglas puras vivían en `servicio`, junto a la lectura de la base, y solo se probaban con base
de datos. Pasaron a `dominio` sin cambiar ninguna cifra:
- la cifra del corte, que decide si el denominador se suma o vale el del último mes;
- la clase de proyección de un indicador;
- por qué un indicador no se evalúa en un corte.

Cada una tiene ahora pruebas sin base, también para un caso que antes no probaba nadie: una foto
que divide por otra foto. `dominio` sigue sin importar nada de afuera. Con esto, la frase del
informe de que el núcleo concentra las reglas es más cierta.

### Lote 5 · La entrada y los enlaces, también con pedidos a la vez

- **Los intentos simultáneos cuentan todos.** Antes, dos contraseñas equivocadas enviadas a la vez
  podían contarse como una. Ahora argon2 sigue fuera de cualquier candado, como antes. Después se
  relee la fila de la cuenta con `FOR UPDATE`, y con esa relectura se decide el bloqueo y el
  contador. Se comprobó con hilos de verdad: once contraseñas malas a la vez cuentan cinco fallos y
  la cuenta queda bloqueada.
- **Una cuenta bloqueada sigue haciendo las mismas consultas que una que no existe.** La relectura
  con `FOR UPDATE` la hace solo una cuenta sin bloquear, así que el tiempo no delata a una
  bloqueada.
- **Los enlaces que alguien pide para sí tienen un tope: cinco en 24 horas.** Cuentan los de
  «¿Olvidaste tu contraseña?» y los de «Cambiar mi contraseña». Los que manda el administrador no
  cuentan, y él siempre puede mandar uno. La pantalla dice ahora «Si no llega, pídeselo al
  administrador.».
- **Cada código equivocado escrito en un enlace queda en la bitácora**, con su motivo.
- **El código usado en un enlace ya no se puede reusar.** La marca del último código usado es ahora
  atómica y nunca retrocede. Antes, un código podía confirmar el enlace y además abrir una sesión, o
  hacer que un código más nuevo volviera a servir. Se cuidó el orden en que se toman los candados
  para que no se trabe con un enlace nuevo, y se comprobó con dos conexiones.
- **Pruebas nuevas:** `test_entradas_a_la_vez.py`, con dos conexiones y sin esperas, y cuatro más en
  `test_enlaces_de_clave.py`.

### Lote 6, en parte · Una subida no frena al resto

- **La subida de un libro dejó de frenar el servicio.** Era la única ruta `async`: mientras se abría
  un libro, el servicio entero esperaba. Ahora es una ruta común, que FastAPI corre en un hilo
  aparte, y las demás pantallas siguen respondiendo.
- **Los libros se abren de a uno.** Un candado de Python hace que solo la apertura vaya de a una. Así
  la memoria es la de un libro, no la de todos los que llegan juntos, y las demás rutas no lo
  esperan. Lo encontró un revisor: sin el candado, ocho subidas a la vez abrían ocho libros.
- **Del rechazo se guarda solo el texto.** Si se guardara la excepción, su traceback retendría el
  libro. Lo encontró el verificador. Que el libro salga de la memoria antes de que se abra el
  siguiente lo asegura recién la revisión final (más abajo).
- **El aviso de un archivo demasiado grande** se arma desde el tope, para que no diga un número
  distinto.
- **Se corrigió el comentario sobre SameSite.** Ahora dice que no separa los subdominios de
  ubiobio.cl. El chequeo de origen no se agregó (sección 3) y queda escrito como trabajo futuro.
- **Pruebas nuevas:** `test_subir_un_libro.py`, con seis pruebas. Incluyen dos subidas a la vez que
  nunca tienen dos libros abiertos, y el servicio respondiendo mientras se abre un libro.

### Lo que corrigieron los revisores de la segunda ronda

Tres revisores encontraron nueve cosas, una media y ocho bajas. La media era la del candado de la
subida. Las bajas:
- en el lote 5, la cuenta bloqueada que tardaba distinto, la carrera del código en el enlace y el
  aviso de la pantalla después del tope;
- dos docstrings del núcleo que no decían la verdad;
- la prueba que faltaba para una foto que divide por otra foto;
- dos comentarios de la subida.

Después, un verificador independiente revisó las tres más delicadas: el candado, la cuenta
bloqueada y la carrera del código. Las tres están bien. Agregó el arreglo del libro que quedaba en
memoria.

### Lote 3 · La pantalla: el aviso de error ya no se queda pegado

- **El aviso se quedaba pegado.** Si un mes no cargaba, por ejemplo por el enlace a un mes de otra
  unidad o a uno de un libro eliminado, «No se pudo cargar…» seguía encima de todo. Se quedaba en
  Inicio y también en otro mes que cargaba bien, y solo se iba al recargar la página.
  - Ahora el error se guarda junto con su medición y solo se muestra con ella.
  - Al dejar el mes se olvida, y si se vuelve, se pide de nuevo.
- **Las casillas van aparte.**
  - Si «Ver las casillas» falla, el aviso sale solo en ese mes, y un reintento que sale bien lo
    quita.
  - Lo que llega tarde de un mes que ya se dejó no se muestra en otro: ni sus casillas ni su
    error.
- **El indicador avisa si falta su ficha.** Antes, si fallaba la ficha de su último mes, faltaba
  la advertencia y la pantalla no decía nada.
- **Para el lector de pantalla:**
  - los avisos de error llevan `role="alert"`;
  - «Enlace copiado» se anuncia desde una región que está siempre en la página;
  - «Contra el anterior» dice con palabras si la cifra subió o bajó, no solo con la flecha;
  - la miga se llama «Ubicación».
- **En el Índice**, «A medio cargar» se dibuja con ◐.
- **Las exportaciones pasan por `datos/api.ts`.** Ya no queda ninguna dirección del servicio fuera
  de ese archivo.
- **Los comentarios dicen lo que hace el código**, sin historias de usuario.

### Lote 9 · La pantalla sin lo que sobra

- **Código sin uso:**
  - en `useNavegacion.ts`, `laMasReciente` y una rama de entrada al mes que nunca se alcanzaba;
  - en `Icono.tsx`, siete dibujos y la prop `color`.
- **Un archivo sin uso:** `public/icons.svg`, que venía de la plantilla de Vite.
- **CSS sin uso:**
  - siete clases;
  - las variables `--panel` y `--cumplido*` en los seis archivos de colores;
  - lo que quedaba de la columna del panel lateral.
- **Cuatro `export` que nadie importaba.** Los avisos de oxlint bajan de 13 a 9.
- **Comentarios corregidos.** Ya no queda ninguna historia de usuario en `frontend/src`.
- **Documentos:**
  - el §0 del brief de la interfaz dice qué secciones quedaron históricas;
  - `TEMAS.md` y `frontend/README.md` quedan corregidos.
- **Lo que se ve no cambia.** Un revisor comparó regla por regla las 26 hojas de estilo, en los
  cinco temas.

### Lo que corrigieron los revisores de la tercera ronda

Dos revisores, uno del comportamiento y otro de lo que se ve, encontraron siete cosas:
- tres medias, todas del aviso:
  - el error de las casillas pisaba el del mes;
  - un mes que había fallado no se volvía a pedir al regresar a él;
  - el indicador no avisaba si faltaba su ficha;
- una de accesibilidad: el anuncio de «Enlace copiado»;
- tres de textos: el brief y dos comentarios de CSS.

Después, un verificador independiente reprodujo cada caso en el navegador, con un servicio falso,
contra el armado de antes y el de ahora. Todos fallaban antes y pasan ahora. Encontró además dos
problemas bajos, que ya se corrigieron:
- un fallo de las casillas que llegaba estando en Inicio reaparecía al volver al mes;
- el fallo de las casillas se avisaba también en el indicador, que no las usa.

Con ese arreglo entró también un resguardo: unas casillas que llegan tarde de otro mes ya no
reemplazan a las del mes en pantalla.

**Revisión con el servicio real.** El servicio de esta rama se levantó contra una copia de la base
de las capturas, con 628 mediciones y un usuario por rol:
- Dirección recorrió las diez secciones. No apareció ningún aviso y ninguna se quedó en
  «Cargando…».
- Un mes que no existe muestra su aviso con `role="alert"`. El aviso no sigue en Inicio ni en un
  mes que sí existe.
- Información para la Gestión entra a Libros REM.
- El administrador ve la bitácora, y su revisión de integridad no encuentra ningún registro
  alterado.
- En los cinco temas, las variables quitadas ya no existen y los colores en uso siguen definidos.
- Con capturas, una pantalla distinta en cada tema: Inicio en Medianoche, IAAPS-3 en Jinx, la
  síntesis en Navidad, un mes con sus casillas en Fiestas Patrias y el Índice en Halloween. Todas se
  ven bien, sin avisos y sin pedidos fallidos. Las casillas de noviembre de IAAPS-3 llegan
  completas: 485 del numerador, que suman 6 488.
- «A medio cargar» (◐) no aparece, porque ningún indicador de esa base está en ese estado. Lo
  comprobó en el navegador quien aplicó el lote, con un servicio falso.

Herramientas: tsc sin errores, oxlint con 9 avisos y el armado sin errores.

### Lote 10 · La pantalla viaja comprimida

- **nginx comprime el JS, el CSS y los SVG.** El JS baja de 483 a 172 kB, y el CSS, de 125 a 33 kB.
  El JSON del servicio no se comprime.
  - Por HTTPS, los pedidos llegan a través del servidor de la universidad, que los marca como
    pasados por un proxy.
  - nginx no comprime esos pedidos salvo que se lo pida `gzip_proxied any`.
  - Se comprobó las dos cosas: sin esa línea, un pedido con `Via` recibe los 483 kB enteros.
- **Se probó con la misma imagen que usa parra**, `nginx:1.29-alpine`, sirviendo el armado de esta
  rama:
  - `nginx -t` pasa;
  - `/` mantiene la CSP, X-Frame-Options, nosniff y Referrer-Policy.
- **`informe/` ya no viaja al armado del servicio.** Son unos cien archivos que el Containerfile
  no copia, así que la imagen no cambia: solo copia rutas fijas de `backend/` y `catalogo/`.
- **`.gitignore` deja fuera los `._*` de macOS**, como pide la regla del proyecto. Se comprobó con
  `git check-ignore`.

### La revisión final · Siete detalles

Con todo aplicado, tres revisores independientes leyeron el diff completo de la rama: la entrada
y la subida, el núcleo y el resto del backend, y la pantalla. Encontraron siete detalles, todos de
gravedad baja; cuatro ya existían antes de la rama. En el núcleo no encontraron nada. Se
arreglaron los siete. Cada arreglo lo revisó otro revisor, y lo que encontró también se corrigió.

**La entrada y la subida**

- **El comentario de la entrada decía que todos los intentos tardan lo mismo.** No es así: una
  cuenta sin bloquear, con la contraseña equivocada, hace dos consultas más que una que no existe.
  Ahora dice lo que pasa. Todo pasa por argon2, que en el Mac tarda unos 32 ms; las dos consultas,
  menos de 1 ms. Esa diferencia se puede medir solo hasta que la cuenta se bloquea. Ya existía.
- **Un libro rechazado no salía de la memoria antes de abrir el siguiente.** openpyxl deja ciclos
  de referencias entre el libro y sus hojas, y esa memoria vuelve recién cuando pasa el recolector
  de ciclos.
  - La subida llama ahora a `gc.collect()` con el candado tomado, se acepte o se rechace el libro.
    Tarda unos 40 ms.
  - Sin eso, un REM abierto retiene 16 MB.
  - Una prueba nueva, con openpyxl de verdad y el recolector apagado, comprueba que ningún libro
    anterior sigue vivo al abrir el siguiente.
- **Cinco formas de libro dañado respondían 500:**
  - un ZIP con una versión del formato que Python no conoce;
  - una parte comprimida con Deflate64, el de 7-Zip;
  - una parte que dice venir cifrada;
  - una celda de NOMBRE que dice ser fecha y no lo es;
  - una posición dañada dentro del ZIP.

  Ahora responden 409 con la frase de siempre, y la causa queda en el registro. Una falla del
  sistema, como un permiso o un disco que falla, sigue siendo un error. En 12.000 libros chicos con
  bytes cambiados al azar, antes había 123 errores 500; ahora, ninguno. Ya existía.
- **«¿Olvidaste tu contraseña?» tardaba distinto según existiera la cuenta**, porque abría el
  enlace antes de responder. Ahora responde enseguida, y busca la cuenta y manda el correo en
  segundo plano. Ya existía.

Lo que corrigieron sus revisores:

- **Dos pedidos seguidos a una cuenta se saltaban la espera y el tope.** Al responder antes de
  buscar la cuenta, los dos podían estar a la vez en la base sin ver el enlace del otro. Ahora los
  pedidos a una misma cuenta van de a uno, con un turno en la base. Con tres pedidos seguidos por
  la misma conexión, antes salían tres enlaces y tres correos; ahora, uno.
- **Un usuario con el carácter NUL dejaba su error completo en el registro**, por cada pedido y sin
  sesión. Ahora el pedido se rechaza con un 422, que no dice si la cuenta existe.
- **La traducción a 409 quedó solo en la subida.** Si falla una hoja de datos al procesar un libro
  ya aceptado, la pantalla y la bitácora vuelven a decir la causa, como antes.
- **Cuatro clases raras de libro dañado siguen en 500.** Quedan en `docs/TRABAJO-FUTURO.md`, «La
  subida».

**La pantalla**

- **El fallo tardío de las casillas volvía a avisar.** Pasaba si se subía del mes a su indicador
  mientras se pedían. Ahora, salir del mes descarta lo que estaba en camino.
- **Una medición sin casillas avisaba «No existe esa medición o no tiene linaje».** Pasa, por
  ejemplo, con una no calculable porque falta el libro P. El servicio busca el libro por las
  casillas y responde 404. Como la ficha ya llegó, la medición existe y ese 404 no es un error. Ya
  existía.
- **«Contra el anterior» decía «subió» cuando la cifra no cambió.** Ahora muestra «=», y el lector
  de pantalla oye «no cambió». Un revisor vio que pasaba lo mismo con las variaciones que se ven
  0,00 y con los gráficos del indicador. Ahora sus textos usan la regla del resto de la pantalla:
  menos de medio centésimo es «=». El dibujo no cambia.

## 5 · Lo que queda, y por qué

De los 104 hallazgos, lo que no se cambió en el código quedó escrito en uno de dos lugares:

- en las guías, si hay que saberlo para operar KRISHNA;
- en `docs/TRABAJO-FUTURO.md`, si hay que arreglarlo después.

Al final está lo que solo puede hacer el equipo.

### Lo que se decidió no hacer ahora

- **El chequeo de origen.** El porqué está en la sección 3. Queda en `docs/TRABAJO-FUTURO.md`,
  «Seguridad».
- **Los cambios del CI.** Son tres: no desplegar cuando una fusión solo toca documentos
  (`paths-ignore`), acciones con Node 24, y `npm audit --omit=dev` como el paso que detiene. Cambian
  el CI que describe el informe. Quedan en «El CI».
- **Un tope descomprimido menor para la subida.** Falta saber cuánto pesan los REM reales. Queda en
  «La subida».
- **La exportación que busca el establecimiento por su nombre, y el detalle de un libro.** Quedan
  escritos, no arreglados, en «Duplicaciones pequeñas» y «Los libros».

### Lo que quedó escrito en las guías

- **`docs/DESPLIEGUE-PARRA.md`:**
  - el orden de los despliegues;
  - que cada fusión reinicia KRISHNA en parra, aunque solo toque el informe;
  - qué hacer con un aviso en una dependencia;
  - el simulacro con la consulta nueva;
  - lo que el CD deja a medias si falla;
  - las imágenes base que no se actualizan y las cajas que corren como root;
  - la memoria de una subida;
  - una lista para montar un servidor nuevo;
  - lo que pasa al eliminar un libro P.
- **`docs/SEGURIDAD-DE-LA-AUTENTICACION.md`:**
  - que la bitácora nombra por nombre de usuario, que se puede volver a usar;
  - que un referente ve las observaciones de todo el libro;
  - por qué el HMAC-SHA1 del TOTP es el correcto.
- **`docs/SEGURIDAD-CONTRA-INYECCION-SQL.md`:** los permisos de más que tiene el rol del servicio.
- **`backend/migraciones/README`:** las bajadas que pierden datos o fallan con datos, y las reglas
  para escribir una migración.
- **`docs/STACK-Y-ARQUITECTURA.md`:**
  - los indicadores cruzados y la foto;
  - la carga por terminal sin candado;
  - la vista de 15 columnas;
  - las restricciones que la base no tiene;
  - qué libro vale en un mes;
  - el detalle de un libro;
  - el código que solo usan las pruebas;
  - el tipado;
  - el diccionario de datos del anexo.
- **`README.md`:**
  - que las pruebas corren de a una por servidor de PostgreSQL;
  - la auditoría de dependencias;
  - SonarCloud.
- **`docs/TRABAJO-FUTURO.md`:** además de su lista, la pantalla que se queda en «Cargando…».

### Trabajo futuro

El resto está en `docs/TRABAJO-FUTURO.md`, sección «Lo que dejó pendiente la revisión del código».
Va por tema: seguridad, servicio, base de datos, libros, subida, despliegue, CI, pantalla, pruebas y
duplicaciones pequeñas. Al comienzo, la sección dice por qué quedó para después.

### Lo que solo puede hacer el equipo

1. **SonarCloud.** Marcar como falso positivo el hallazgo de `dos_pasos.py:39`, en la vista de
   develop. Sin eso, develop sigue reprobando.
2. **Fusionar este PR solo, y esperar su CD.** No fusionar durante una demostración: el CD reinicia
   KRISHNA en parra.
3. **Probar en parra después del despliegue.** Entrar por `/cvp` y por el puerto 8006, y subir un
   libro.
4. **La versión.** Etiquetar la v0.1.60, publicar su release y decidir qué hacer con `main`.
5. **Ordenar git.** Correr `git fetch --prune` y `git worktree prune`, y borrar las ramas ya
   fusionadas, locales y remotas.
6. **`docs/evidencia-esfuerzo/`.** develop tiene tres imágenes sin sus datos ni su método. Esos están
   en la rama `codex/pruebas-de-esfuerzo`, sin PR. Hay que juntarlos o sacar las imágenes.
7. **El repositorio de la tesis** (`tesis-cesfam-violeta-parra`) está público. Tiene resoluciones
   exentas y convenios, así que hay que pasarlo a privado.
8. **Opcional.** Activar las alertas de Dependabot, y hacer `podman pull` de las imágenes base en
   parra antes del próximo despliegue.

### Lo que cambia para el informe

`informe/` no se tocó. Esto es lo que la rama vuelve falso, o vuelve cierto, en el informe:

- **La cuenta de pruebas.** El informe dice 827, la de la v0.1.59. Con esta rama son 882.
- **El 98 % «que se espera en la industria»** (`pruebas.tex` y `conclusiones.tex`) no tiene
  fuente.
- **«La interfaz no tiene pruebas automáticas»** (`pruebas.tex`). `test_colores_de_la_interfaz.py`
  revisa sus colores.
- **La clave del dueño de la base** (`seguridad.tex`). La usa también el CD, para el respaldo y
  para la clave del rol del servicio.
- **SameSite** (`casos-de-uso.tex`). No frena los pedidos de otros subdominios de ubiobio.cl.
- **Los casos de uso de la contraseña** (`casos-de-uso.tex`). Les falta el tope de cinco enlaces en
  24 horas, y «¿Olvidaste tu contraseña?» responde ahora antes de buscar la cuenta.
- **El anexo D.** El M01 (`errores.py`) pasa a ser cierto: `ErrorDeDominio` es ahora la raíz de los
  rechazos. El M03 (`tipos.py`) nombra un módulo que solo usa su prueba.
- **Las reglas del cálculo.** Lo que dicen `base-de-datos.tex` y `modulos.tex` de las reglas en
  `dominio` pasa a ser cierto.

## 6 · Verificación

Todo en el Mac. La suite y las herramientas corrieron sobre la versión final de la rama. nginx y
el navegador, antes de la revisión final: después de eso nginx no cambió, y la pantalla cambió
solo en lo que cuenta «La revisión final», en la sección 4.

**El backend, con las versiones exactas del CI.** El venv local iba atrasado en 26 de los 53
paquetes de `requisitos.lock`. Por eso la suite se corrió también con un venv armado desde el
lock, con ruff 0.17.1, FastAPI 0.159.1, SQLAlchemy 2.1.6 y pytest 9.1.1:

| Cuándo | Pruebas | Resultado | Tiempo |
|---|---|---|---|
| Al partir (`f8f382f`), venv local | 827 | todas pasan | 12 min 43 s |
| Antes de la revisión final (`02887a8`), venv local | 871 | todas pasan | 12 min 25 s |
| Lo mismo, venv del lock | 871 | todas pasan | 12 min 06 s |
| Versión final, venv del lock | 882 | todas pasan | 12 min 54 s |

- Ninguna se salta: corren contra `krishna_prueba`, en el Podman del Mac.
- El único aviso viene de las dependencias: Starlette avisa que su cliente de pruebas dejará
  `httpx`.
- `ruff check src tests`, con las reglas del CI, no encuentra nada.
- Las pruebas que leen documentos (`test_catalogo.py` y `test_respaldos.py`) se volvieron a correr
  después de los últimos cambios a `docs/`: pasan.

**La pantalla.**

- `tsc -b`: sin errores.
- `oxlint src`: 9 avisos, que eran 13 al partir, y ningún error.
- `vite build`: sin errores.
- Los tres arreglos de la pantalla de la revisión final se comprobaron en el navegador, con un
  servicio falso. Lo que corrigieron después sus revisores, solo con estas herramientas.

**nginx**, con la imagen que usa parra (`nginx:1.29-alpine`) sirviendo el armado de la rama:

- `nginx -t` pasa;
- se mantienen las cabeceras de seguridad;
- el JS y el CSS llegan comprimidos, también a través del proxy de la universidad (lote 10).

**El servicio de verdad, en el navegador**, contra una copia de la base de las capturas, con un
usuario por rol y los cinco temas (sección 4, después del lote 9).

**Revisiones.**

- Cada lote lo revisaron dos revisores distintos de quien lo aplicó.
- Al final, tres revisores leyeron el diff completo. Sus siete hallazgos se arreglaron, y cada
  arreglo lo revisó otro revisor (sección 4).
- Los documentos de los lotes 7 y 11 los revisaron tres revisores, frase por frase, contra el
  código: 33 observaciones, todas corregidas.

**Lo que no se pudo comprobar aquí.**

- El despliegue en parra: lo hace el CD al fusionar.
- La entrada por `/cvp` y por la 8006 después de desplegar (sección 5).
- El chequeo de origen: no se agregó.

---

## Anexo A · Los 104 hallazgos de la auditoría

Uno por línea, como los dejó cada revisor. De los altos y medios, un escéptico revisó hasta tres
por frente (17 en total) y no refutó ninguno. La columna «Cuándo» es la propuesta del revisor; lo
que se decidió está en las secciones 4 y 5.

### Arquitectura

| Severidad | Hallazgo | Cuándo |
|---|---|---|
| media | El adaptador Excel no cumple el contrato del puerto: subir un .xlsx que no es un REM responde 500 | ahora |
| media | Reglas puras del cálculo viven en servicio y no en dominio, y solo se prueban con base | ahora |
| media | Los indicadores que juntan series y la clasificación de «foto» se deciden mezclados con la lectura de la base | documentar |
| baja | Comentarios y guía de despliegue que describen la carga de antes | ahora |
| baja | Las entradas no son delgadas: reglas del caso de uso viven en principal.py, y la terminal ya hace otra cosa | documentar |
| baja | Código sin uso: comun/tipos.py, CeldaNoEncontrada y como_version (sigue igual) | ahora |
| baja | La guía y el README dibujan entradas y capas que no son las del código | ahora |
| baja | Los puertos son solo documentación: nada comprueba que los adaptadores los cumplan | ahora |
| baja | Números de reglas del dominio repetidos como texto fuera de dominio | ahora |
| baja | Cinco archivos .py empiezan con marca de orden de bytes (BOM) | ahora |
| baja | principal.py (1325 líneas, 50 rutas) conviene partirlo después de la defensa, no ahora | trabajo futuro |

### Base de datos

| Severidad | Hallazgo | Cuándo |
|---|---|---|
| media | El servicio web tiene los permisos de los comandos de catálogo y de usuarios | documentar |
| baja | La migración de la bitácora dice que la cadena de huellas alcanza al dueño de la base, y no lo alcanza | ahora |
| baja | indicadores.medicion_a_la_vista sigue con 15 de las 19 columnas de la tabla | documentar |
| baja | Un rechazo puede pisar una carga ya validada (la carga por terminal procesa sin candado) | ahora |
| baja | Restricciones que la base no tiene y que hoy solo cumple el código | documentar |
| baja | El simulacro corre la consulta de la imagen nueva sobre la base de antes de migrar | documentar |
| baja | El libro que vale en un mes no es el mismo para los indicadores cruzados que para los demás | documentar |
| baja | docs/STACK-Y-ARQUITECTURA.md dice que cruda es inmutable y muestra tablas que no son las reales | ahora |
| baja | Downgrades: las 45 existen, pero varias pierden datos sin decirlo, una falla con datos y ninguna se prueba | documentar |
| baja | El diccionario de datos del anexo del informe no se puede volver a generar desde el repo | documentar |
| baja | La bitácora nombra a las personas por un nombre de usuario que se puede volver a usar | documentar |
| baja | Eliminar un libro P recorta el linaje de mediciones que son de otros libros | documentar |
| baja | Una receta que reste una fila ya sumada haría rechazar el libro con un error de base | trabajo futuro |

### Seguridad

| Severidad | Hallazgo | Cuándo |
|---|---|---|
| media | El bloqueo tras cinco intentos se salta mandando los intentos a la vez | ahora |
| media | SameSite=Strict no frena pedidos desde otras páginas de ubiobio.cl: se pueden subir, archivar y reintentar libros | ahora |
| media | «¿Olvidaste tu contraseña?» no tiene tope diario: 720 correos al día por cuenta y 3.600 códigos contra la app | ahora |
| media | La subida de libros bloquea el hilo de eventos, y un libro armado la congela con un archivo de poco peso | ahora |
| media | Las imágenes base en parra no se actualizan nunca | documentar |
| baja | Subir un Excel que no es un REM responde «Algo falló en el servidor» | ahora |
| baja | Un referente ve las observaciones de validación de todo el libro, también las de otras unidades | documentar |
| baja | Las cajas del servicio y de la pantalla corren como root | trabajo futuro |

### Backend

| Severidad | Hallazgo | Cuándo |
|---|---|---|
| media | Catorce comentarios y docstrings que ya no dicen la verdad, varios en lo delicado de la carga | ahora |
| media | Referencias a historias de usuario y a actividades de la carta Gantt que el informe no tiene | ahora |
| media | (Conocido, sigue) La carga por terminal procesa sin el candado: hoy deja la carga 'rechazada' con sus cifras publicadas | documentar |
| baja | Código muerto: como_version y CeldaNoEncontrada | ahora |
| baja | Hay código de producción que solo usan las pruebas, y uno de esos módulos lo nombra el informe | documentar |
| baja | ErrorDeDominio no es la raíz que dicen el docstring y el informe | ahora |
| baja | La exportación de un indicador filtra las mediciones por el nombre del establecimiento, que no es único | ahora |
| baja | Duplicaciones pequeñas y seguras de quitar: SQL, meses, pluralizadores y números fijos en mensajes | ahora |
| baja | Higiene de archivos que ni ruff ni el CI miran: BOM, 107 noqa sobrantes y espacios | ahora |
| baja | La versión del paquete (0.1.2) no es la del CHANGELOG (v0.1.59) | ahora |
| baja | Errores traducidos a mano a HTTP: cinco NoExiste homónimos, el protocolo de reemplazo copiado cinco veces y códigos de estado dispares | trabajo futuro |
| baja | La regla que arma el denominador está dos veces en servicio/cargas.py, fuera de dominio | trabajo futuro |
| baja | La forma de cada indicador del índice y de la síntesis se arma a mano en dos lugares, sin prueba que los amarre | trabajo futuro |
| baja | principal.py y cargas.py concentran demasiadas responsabilidades | trabajo futuro |
| baja | El tipado del API público es desigual y nada lo verifica | documentar |
| baja | El lector del catálogo deja escapar errores de Python en vez de CatalogoInvalido | trabajo futuro |

### Pantalla

| Severidad | Hallazgo | Cuándo |
|---|---|---|
| media | El aviso «No se pudo cargar» de la ficha no se borra nunca y queda arriba de todas las pantallas | ahora |
| baja | Dos direcciones del servicio se arman en las pantallas, fuera de datos/api.ts | ahora |
| baja | Código, CSS y archivos sin uso, casi todos restos del panel lateral y de la plantilla de Vite | ahora |
| baja | Comentarios que describen código que ya no existe, y 7 menciones a historias de usuario | ahora |
| baja | «A medio cargar» se dibuja con otro glifo en el Índice, el mismo de «Sin dato» | ahora |
| baja | «Contra el anterior» no le dice al lector de pantalla si la cifra subió o bajó | ahora |
| baja | Detalles de accesibilidad y texto: avisos sin role, una etiqueta sin tilde y puntos suspensivos mezclados | ahora |
| baja | datos/api.ts repite siete veces el mismo POST y mezcla dos clases de error | ahora |
| baja | Funciones auxiliares repetidas entre pantallas | ahora |
| baja | oxlint da 13 avisos; 4 se quitan solo sacando un export | ahora |
| baja | nginx sirve el JS y el CSS de la pantalla sin comprimir | ahora |
| baja | Si fallan los meses de un indicador o el estado del corte, la pantalla queda en «Cargando…» para siempre | documentar |
| baja | Menús, pestañas y buscador declaran roles ARIA sin el teclado que esos roles prometen | documentar |
| baja | El brief de diseño y TEMAS.md dicen cosas que el código ya no hace | documentar |
| baja | Al cambiar de pantalla el foco se queda en la barra y nada anuncia la pantalla nueva | trabajo futuro |
| baja | El patrón de pedido se repite en nueve hooks y el establecimiento se pide y se elige en siete lugares | trabajo futuro |
| baja | Qué pesa en el armado: un solo JS con todas las pantallas, React es el 43 % y los logos están sobredimensionados | trabajo futuro |

### Operación y repo

| Severidad | Hallazgo | Cuándo |
|---|---|---|
| media | El CD puede dejar parra en un commit más viejo que develop, y terminar en verde | documentar |
| media | Un aviso en una dependencia que solo se usa para armar la pantalla detuvo el despliegue nueve días sin ningún cambio de código | documentar |
| media | SonarCloud reprueba develop desde el 30 de octubre, y su cobertura dice 0 % | ahora |
| media | La cobertura que cita el informe no se puede repetir con lo que hay en el repositorio | ahora |
| media | El simulacro corre la consulta de la imagen nueva sobre el respaldo de antes de migrar (sigue abierto) | documentar |
| baja | La guía de despliegue no cuenta dos efectos del CD que se ven en sus registros | documentar |
| baja | Cada fusión que solo toca el informe vuelve a desplegar y reinicia KRISHNA en parra | ahora |
| baja | No hay un número de versión que diga qué se presenta | ahora |
| baja | El CHANGELOG tiene un encabezado falso y la misma viñeta en tres versiones | ahora |
| baja | El README no dice lo que hay hoy en varios puntos | ahora |
| baja | VISION-PLATAFORMA.md, el documento que el README manda a leer primero, contradice el alcance y lo construido | ahora |
| baja | NOMBRE-DEL-SISTEMA.md apunta al informe viejo, guarda una ruta del Mac y su 'Pendiente' ya no es cierto | ahora |
| baja | Las acciones del CI usan Node 20, y GitHub avisa en cada corrida | ahora |
| baja | datos_sinteticos.py ofrece libros de 2024, pero su formato no está en el repositorio | ahora |
| baja | Quedan restos de la plantilla de Vite en frontend/ | ahora |
| baja | Los comandos de DEMOSTRACION-I2.md ya no sirven para preparar la demostración de la defensa | ahora |
| baja | docs/evidencia-esfuerzo/ está a medias en develop | documentar |
| baja | .containerignore no excluye informe/ | ahora |
| baja | No hay una guía para montar KRISHNA desde cero en un servidor nuevo | documentar |
| baja | El servicio corre como root dentro de su caja | documentar |
| baja | Lo que el CI no revisa | trabajo futuro |
| baja | Desorden local y una rama remota que ya se fusionó | ahora |

### Pruebas

| Severidad | Hallazgo | Cuándo |
|---|---|---|
| media | Una prueba copiada dos veces que el linter no ve, porque F811 está apagado en todas las pruebas | ahora |
| media | Desde el 1 de enero de 2027 la prueba de alcance de la proyección queda vacía y sigue en verde | ahora |
| media | Si el CI pierde la base de pruebas, 417 pruebas se saltan y el trabajo queda en verde | ahora |
| media | El historial de versiones de una cifra (RF06) no tiene prueba de lo que responde | ahora |
| media | Dos corridas de pytest a la vez contra krishna_prueba se estorban | documentar |
| media | La auditoría de dependencias puede frenar un despliegue sin cambios de código, y avisa después de 21 minutos | documentar |
| media | El detalle de un libro mezcla versiones reemplazadas y meses distintos sin decirlo | documentar |
| media | Doce rutas solo las llaman los barridos de permisos e inyección, y tres consultas no las prueba nadie | trabajo futuro |
| media | El informe compara su 91 % de cobertura con un «98 % que se espera en la industria» que no tiene fuente | documentar |
| media | La pantalla no tiene pruebas de comportamiento | trabajo futuro |
| baja | Una fecha de 2030 escrita a mano hará fallar dos pruebas de inyección | ahora |
| baja | Afirmaciones que prueban menos de lo que dicen | ahora |
| baja | Dos pruebas dicen «con libros de verdad» y usan libros sintéticos | ahora |
| baja | datos_sinteticos.py ofrece libros de 2024 con un formato que no está en el repositorio | ahora |
| baja | La suite tarda 21 minutos en el CI, sobre todo armando y procesando libros sintéticos | trabajo futuro |
| baja | Fixtures y ayudantes copiados entre archivos, e importados de otros archivos de prueba | trabajo futuro |
| baja | Trece de las 31 acciones de la bitácora no tienen prueba de que se anotan | trabajo futuro |
