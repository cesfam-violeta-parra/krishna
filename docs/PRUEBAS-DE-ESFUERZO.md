# Pruebas de esfuerzo de KRISHNA

El ensayo mide la capacidad del servicio para recibir libros REM y atender consultas al mismo tiempo. RNF01 fija dos límites: el p95 del cuadro síntesis debe ser inferior a 3 s y un libro completo de la serie A debe guardarse, validarse y calcularse en menos de 180 s. La revisión de octubre obtuvo 0,037 s en el p95 de síntesis y 3,3 s al procesar un libro de forma aislada. Véase [la revisión anterior](REVISION-COMPLETA.md).

## Qué se mide

| Escenario | Carga | Indicadores |
|---|---|---|
| Usuarios | Clientes concurrentes consultan síntesis y, si se indica el año, índice IAAPS y comparación anual | p95 de respuestas exitosas de síntesis, volumen de consultas y errores |
| Libros | Ráfagas simultáneas de Excel sintéticos. Cada escalón espera el drenaje anterior | Tiempo hasta HTTP 201, tiempo hasta observar el estado final, estado final y pendientes |
| Mixta | Ráfagas REM mientras los clientes consultan indicadores | Latencia y errores de consultas durante la ráfaga y tiempos observados en los libros |
| Recuperación | Un cliente después de la última etapa | Latencia posterior, errores y cargas que quedaron sin confirmar |

Un HTTP 201 representa recepción. El servicio procesa los libros en segundo plano, uno a la vez. El ejecutor mide desde el inicio de cada subida hasta observar el estado terminal mediante la API. Ese tiempo incluye la espera en cola y el retraso de observación. Los estados `en_cuarentena`, `sin_validar` y `sin_confirmar` requieren revisión aunque el tiempo sea inferior a 180 s.

El objetivo principal es ubicar **cuándo empieza a sentirse lenta la aplicación**. En cada escalón se compara el tiempo típico de cada acción con la experiencia de un solo cliente. La mediana muestra la espera habitual y el p95 muestra las esperas largas. En la prueba de interfaz, mantener un navegador con una cuenta de prueba y repetir las mismas acciones en cada escalón: abrir el cuadro síntesis, cambiar al índice, comparar años y subir un libro. Registrar desde el clic hasta que aparezcan los datos o la confirmación. Para la subida, anotar también cuándo aparece el estado final. Alternar cada escalón con la línea base y registrar en cuál se repite la espera perceptible y qué acción la muestra primero.

RNF01 se informa por separado. Después de observar la primera lentitud, se puede continuar para medir saturación: rendimiento exitoso estancado o decreciente, fallos en aumento o una cola de libros que crece con una tasa sostenida de entrada. Por último, se retira la carga y se registra la recuperación.

## Preparación

1. Levantar una nueva base y un servicio local según el [README](../README.md), con volúmenes propios para PostgreSQL y libros. Aplicar migraciones y cargar el catálogo.
2. Crear el establecimiento sintético con DEIS `123456` y una cuenta administradora de ensayo. La cuenta necesita permisos para consultar síntesis, subir libros y leer su estado.
3. Usar libros generados por [datos_sinteticos.py](../backend/herramientas/datos_sinteticos.py). Desde `backend`, por ejemplo, ejecutar `.venv/bin/python herramientas/datos_sinteticos.py ENERO 2026 A`. Preparar un archivo distinto por cada subida. Los archivos ya aceptados en esa base pueden devolver HTTP 409.
4. Registrar equipo, versiones, número de procesos de Uvicorn, versión del repositorio y estado inicial de la base. Para comparar repeticiones, restaurar el mismo estado inicial.

## Ejecución

Desde `backend`, con los 24 libros sintéticos de 2025 y 2026 preparados, ejecutar en este orden sobre una base nueva. Cambiar `ensayo` por la cuenta local. El ejecutor solicita la contraseña y pide el segundo factor si está configurado.

```zsh
.venv/bin/python herramientas/prueba_esfuerzo.py libros --usuario ensayo \
  --niveles 1 4 8 --segundos 3 \
  --libros datos/SA_2025_*_sintetico.xlsm datos/SA_2026_01_sintetico.xlsm \
  --salida /tmp/krishna-libros.csv

.venv/bin/python herramientas/prueba_esfuerzo.py usuarios --usuario ensayo \
  --niveles 1 5 20 50 100 200 --segundos 12 --pausa 0.1 --anio 2026 \
  --salida /tmp/krishna-usuarios.csv

.venv/bin/python herramientas/prueba_esfuerzo.py mixta --usuario ensayo \
  --niveles 1 3 7 --usuarios-mixtos 20 --segundos 25 --pausa 0.1 --anio 2026 \
  --libros datos/SA_2026_{02,03,04,05,06,07,08,09,10,11,12}_sintetico.xlsm \
  --salida /tmp/krishna-mixta.csv
```

El destino predeterminado es `http://127.0.0.1:8000`. Usar `--url` para otro puerto local. El sondeo inicia nuevas rondas durante un máximo de 240 s por etapa con la configuración inicial. La última ronda puede extender la espera. El cliente HTTP configura 10 s como tiempo de espera de la conexión y las operaciones de lectura. Si quedan cargas sin confirmar, el ejecutor registra sus identificadores y evita iniciar otra ráfaga.

Todos los clientes virtuales reutilizan la misma sesión de ensayo. Cada uno hace una consulta a la vez, con una pausa antes de la siguiente. Las solicitudes en curso pueden terminar después del cierre de la ventana del escalón. La carga representa concurrencia de consultas autenticadas. La autenticación y el renderizado del navegador quedan fuera de los tiempos. En la prueba mixta la ventana de consulta es fija y puede terminar antes que el procesamiento REM. Los CSV incluyen fase, operación, recurso, resultado, duración y momento de escritura de la fila. Las consultas se escriben agrupadas al terminar el escalón. La fila de pendientes registra el total observado al terminar cada ronda de sondeo.

## Aplicación al capítulo del informe

- **Elementos de prueba.** API de consultas, recepción y procesamiento de libros REM, PostgreSQL y almacenamiento de archivos.
- **Nivel y enfoque.** Prueba de sistema por HTTP utilizando datos sintéticos. Incremento de la carga por escalones.
- **Criterios.** Primer escalón con lentitud perceptible por acción, estado final de cada libro y recuperación posterior. RNF01 se informa como referencia de cumplimiento. Informar también tasas de error, duración del escalón y entorno medido.
- **Evidencia.** Tablas de resultados por etapa y datos brutos de cada corrida. Para visualizar los resultados, graficar el p95 de síntesis frente al número de clientes y la duración por libro frente al tamaño de la ráfaga.

## Bitácora del 17 de noviembre de 2026

- **Código del servicio.** Revisión local basada en `e53bf3e`. Se agregó el ejecutor [prueba_esfuerzo.py](../backend/herramientas/prueba_esfuerzo.py).
- **Equipo.** Mac Apple M1 Pro, 8 núcleos y 16 GB de RAM, macOS 26.4.1. Servicio, base y generador de carga compartieron el equipo.
- **Servicio.** Python 3.14.8, un proceso Uvicorn y conexión HTTP directa al puerto local 58037. PostgreSQL nativo 18.6 en el puerto local 55437. El despliegue de referencia en Parra usa PostgreSQL 16 y un proxy.
- **Datos.** Base inicial vacía con migraciones al día, catálogo cargado, establecimiento 123456 y cuenta administradora de ensayo. Se usaron 24 libros completos sintéticos de la serie A. Después de la prueba de subida inicial quedaron 13 libros en la base para la etapa de usuarios. La prueba mixta incorporó los meses restantes. Los [SHA-256](evidencia-esfuerzo/2026-11-17/libros.sha256) identifican los archivos de entrada exactos.
- **Preparación del entorno.** El proceso de PostgreSQL requirió permisos locales para crear memoria compartida. Se inició una instancia de ensayo con su propio directorio temporal. Los servicios escucharon únicamente en loopback y se apagaron al finalizar cada tanda.

### Repetición con más carga

Después de completar las tres corridas iniciales, repetir consultas con la base que contiene los 24 libros. Para la ráfaga ampliada, se generaron 64 variantes sintéticas a partir de los 12 libros de 2025. Cada variante conserva las cifras y el período del original, y lleva un comentario ZIP distinto. KRISHNA identifica archivos repetidos por el SHA-256 del archivo completo. Esto ensaya la recepción simultánea de revisiones de períodos ya cargados, un perfil distinto de la carga inicial de meses nuevos.

```zsh
.venv/bin/python herramientas/prueba_esfuerzo.py usuarios --usuario ensayo \
  --niveles 1 200 350 500 --segundos 20 --pausa 0.1 --anio 2026 \
  --salida /tmp/krishna-saturacion.csv

.venv/bin/python - /tmp/krishna-variantes <<'PY'
from pathlib import Path
from shutil import copyfile
from sys import argv
from zipfile import ZipFile

salida = Path(argv[1])
salida.mkdir()
originales = sorted(Path("datos").glob("SA_2025_*_sintetico.xlsm"))
for indice in range(64):
    origen = originales[indice % len(originales)]
    destino = salida / f"{indice + 1:03d}_{origen.name}"
    copyfile(origen, destino)
    with ZipFile(destino, "a") as libro:
        libro.comment = f"Prueba de esfuerzo KRISHNA, variante {indice + 1:03d}".encode()
PY

.venv/bin/python herramientas/prueba_esfuerzo.py libros --usuario ensayo \
  --niveles 64 --segundos 12 --drenaje 180 \
  --libros /tmp/krishna-variantes/*.xlsm \
  --salida /tmp/krishna-rafaga.csv
```

Para conciliar subidas que agotaron el tiempo de espera, se consultan los estados finales en PostgreSQL. La diferencia de estas marcas mide desde el registro interno del libro y usa un punto de partida distinto del cronómetro HTTP.

```sql
SELECT id, nombre_archivo, estado, cargado_en, procesada_en,
       extract(epoch FROM procesada_en - cargado_en) AS segundos_desde_registro
FROM cruda.carga
ORDER BY id;
```

### Resultados e interpretación

#### Primeras señales de lentitud

| Clientes concurrentes | Mediana síntesis (s) | Mediana índice IAAPS (s) | Mediana comparación anual (s) |
|---:|---:|---:|---:|
| 1 | 0,016 | 0,052 | 0,093 |
| 5 | 0,024 | 0,072 | 0,122 |
| 20 | 0,187 | 0,512 | 0,935 |
| 50 | 0,818 | 1,088 | 2,083 |
| 100 | 0,892 | 2,028 | 3,813 |
| 200 | 1,269 | 3,903 | 8,242 |

La **comparación anual** fue la primera candidata a sentirse lenta. Con **20 clientes** pasó de 0,093 a **0,935 s de mediana**, y con **50** llegó a **2,083 s**. A 50 clientes, la espera típica del índice también pasó de 0,052 a 1,088 s. Estos tiempos de API sirvieron para elegir la comparación anual como primera acción que observar en el navegador.

#### Cumplimiento, saturación y recuperación

- **Primera infracción de RNF01.** En la corrida inicial, el p95 de síntesis fue 1,704 s con 50 clientes y 4,339 s con 100. Ambos escalones completaron todas sus solicitudes. El umbral queda entre esos dos puntos en este entorno y con esta mezcla de consultas.
- **Primeros fallos y recuperación a 200 clientes.** Hubo 12 tiempos de espera agotados entre 665 consultas (1,80 %), todos en la comparación anual. El p95 de síntesis llegó a 8,840 s. Al volver a un cliente, las 81 consultas respondieron y el p95 de síntesis bajó a 0,016 s sin reiniciar.
- **Saturación a partir de 350 clientes.** En la tanda ampliada, las consultas exitosas por segundo transcurrido, incluyendo el cierre de las solicitudes activas, bajaron de aproximadamente 36 con 200 clientes a 22 con 350 y 25 con 500. Las 350 comparaciones anuales del escalón de 350 y las 500 del escalón de 500 agotaron su espera. El escalón de 500 tuvo 759 errores entre 1.500 consultas (50,60 %). En los primeros 20 s de recuperación con un cliente, síntesis e índice también agotaron la espera. Esto establece una pérdida funcional durante el ensayo. El proceso de la API seguía activo.
- **Carga mixta.** Con 20 clientes y siete libros, síntesis registró p95 de 0,649 s. Los siete libros terminaron validados y el más lento se confirmó a los 35,770 s. El índice llegó a p95 de 3,997 s en esa etapa. RNF01 aplica el límite de 3 s al cuadro síntesis.
- **Comparabilidad.** La primera tanda usó escalones de consultas de 12 s y la ampliación usó 20 s con una base que ya tenía 24 libros. El p95 de cada ruta usa respuestas exitosas. A alta concurrencia se debe leer junto con los errores, ya que pueden quedar fuera todas las solicitudes más lentas. La ráfaga grande se inició después de la ventana de recuperación de la tanda ampliada, que todavía tenía errores. Su resultado describe una carga fuerte posterior a la saturación.

## Tablas de resultados

Los tiempos se redondean a milésimas. En las filas de recuperación, el ejecutor vuelve a un cliente. Durante una ráfaga los pendientes se cuentan al terminar cada ronda de comprobaciones y solo incluyen las cargas cuyo identificador se recibió por HTTP 201.
### Consultas autenticadas

| Escenario y etapa | Consultas | Errores | Síntesis HTTP 200 | p95 síntesis (s) | p95 IAAPS (s) | p95 comparación (s) |
|---|---:|---:|---:|---:|---:|---:|
| libros / recuperacion | 6 | 0 | 6 | 0.021 | — | — |
| usuarios / 1 | 77 | 0 | 26 | 0.019 | 0.060 | 0.103 |
| usuarios / 5 | 335 | 0 | 113 | 0.038 | 0.122 | 0.193 |
| usuarios / 20 | 381 | 0 | 133 | 0.313 | 0.764 | 1.224 |
| usuarios / 50 | 453 | 0 | 163 | 1.704 | 1.897 | 2.724 |
| usuarios / 100 | 556 | 0 | 200 | 4.339 | 3.059 | 5.243 |
| usuarios / 200 | 665 | TimeoutError × 12 | 265 | 8.840 | 6.172 | 9.832 |
| usuarios / recuperacion | 81 | 0 | 27 | 0.016 | 0.052 | 0.080 |
| mixta / 1 | 751 | 0 | 255 | 0.535 | 1.151 | 1.075 |
| mixta / 3 | 699 | 0 | 238 | 0.578 | 2.113 | 1.165 |
| mixta / 7 | 612 | 0 | 211 | 0.649 | 3.997 | 1.290 |
| mixta / recuperacion | 165 | 0 | 55 | 0.017 | 0.054 | 0.085 |
| saturacion / usuarios-1 | 132 | 0 | 44 | 0.019 | 0.056 | 0.086 |
| saturacion / usuarios-200 | 926 | TimeoutError × 31 | 400 | 8.933 | 6.110 | 9.896 |
| saturacion / usuarios-350 | 1251 | TimeoutError × 599 | 350 | 3.142 | 9.542 | — |
| saturacion / usuarios-500 | 1500 | TimeoutError × 759 | 500 | 9.018 | 9.709 | — |
| saturacion / recuperacion | 2 | TimeoutError × 2 | 0 | — | — | — |
| rafaga / recuperacion | 20 | 0 | 20 | 0.295 | — | — |

### Libros REM

| Etapa | Aceptados | Estados finales | Recepción mediana / máx. (s) | Procesamiento mediana / máx. (s) | Máx. pendientes observados |
|---|---:|---|---:|---:|---:|
| libros-1 | 1 | validada × 1 | 0.361 / 0.361 | 2.713 / 2.713 | 1 |
| libros-4 | 4 | validada × 4 | 2.074 / 3.479 | 6.943 / 8.673 | 4 |
| libros-8 | 8 | validada × 8 | 2.440 / 3.849 | 9.215 / 13.546 | 8 |
| mixta-1 | 1 | validada × 1 | 0.615 / 0.615 | 25.085 / 25.085 | 1 |
| mixta-3 | 3 | validada × 3 | 1.085 / 1.964 | 27.458 / 28.486 | 3 |
| mixta-7 | 7 | validada × 7 | 2.929 / 3.811 | 31.275 / 35.770 | 7 |
| libros-64 | 21 | validada × 21 | 5.483 / 9.729 | 42.141 / 57.532 | 20 |

### Conciliación de la ráfaga de 64 libros

- El cliente recibió **21 respuestas HTTP 201**, registró **40 tiempos de espera agotados** y **3 errores de conexión `URLError`**. En total, **43 de las 64 subidas (67,19 %) quedaron sin confirmación en el cliente**.
- La primera consulta a PostgreSQL confirmó **61 libros registrados**. Los 21 con HTTP 201 estaban validados. De los 40 que agotaron la espera, 8 ya estaban validados, 1 se procesaba y 31 estaban en cola. Las tres subidas con `URLError` carecían de fila.
- Durante la ventana de recuperación inmediatamente posterior al drenaje de los 21 libros con HTTP 201, las **20 consultas de síntesis respondieron** y el p95 fue **0,295 s**. En ese momento aún quedaban libros pendientes de validar. La recuperación de la consulta y el drenaje completo de la cola son dos observaciones distintas.
- **Estado final.** Durante el apagado ordenado, la API continuó procesando la cola. La base confirmó los **61 libros registrados como validados**, incluidos los 40 que agotaron la espera en el cliente. El tiempo interno desde el registro hasta la validación fue de **57,093 s de mediana** y **89,269 s como máximo**. Para estos 40 casos, la marca interna permite medir el procesamiento, con un origen de tiempo distinto al de la subida HTTP. Los tres intentos con error de conexión siguieron sin fila.

### Evidencia y reproducción de tablas

- Registros de cada corrida en [libros.csv](evidencia-esfuerzo/2026-11-17/libros.csv), [usuarios.csv](evidencia-esfuerzo/2026-11-17/usuarios.csv), [mixta.csv](evidencia-esfuerzo/2026-11-17/mixta.csv), [saturacion.csv](evidencia-esfuerzo/2026-11-17/saturacion.csv) y [rafaga.csv](evidencia-esfuerzo/2026-11-17/rafaga.csv).
- [Primer corte de estados en PostgreSQL](evidencia-esfuerzo/2026-11-17/estados-postgresql.csv), [estados finales](evidencia-esfuerzo/2026-11-17/estados-finales.csv) y [huellas de las variantes](evidencia-esfuerzo/2026-11-17/variantes.sha256).
- [Script que construye las tablas](evidencia-esfuerzo/2026-11-17/resumir.py). Desde la raíz del repositorio, ejecutar `python3 docs/evidencia-esfuerzo/2026-11-17/resumir.py docs/evidencia-esfuerzo/2026-11-17`.

El ensayo caracteriza la degradación y la pérdida funcional bajo este patrón de carga local. Los límites dependen de la mezcla de consultas, la duración de las etapas, los recursos y el despliegue. Quedan por medir la capacidad en Parra y el comportamiento con una tasa sostenida de nuevos libros.

## Prueba de respuesta en el navegador

Se usó Chromium 150.0.7871.24 automatizado con Playwright 1.60.0 a 1280 × 900 con la interfaz real de KRISHNA, servida por Vite en el Mac. La instancia local partió de la base sintética del ensayo anterior. Cada etapa agrega clientes HTTP que rotan por síntesis, índice IAAPS y comparación anual, con 0,1 s de pausa entre solicitudes. La columna de clientes adicionales excluye al navegador. Se abrió la aplicación y se descartó un recorrido de calentamiento. Después de cada etapa se volvió al navegador como único cliente para comprobar el retorno a la línea base.

El instrumento mide desde el evento del clic o cambio de selector hasta el fotograma siguiente a la aparición visible de los datos. Para síntesis se observa el cuerpo del cuadro, para el índice su resumen y para la comparación la primera fila con la cifra del otro año. En la subida se mide desde la selección del archivo hasta la respuesta HTTP 201, hasta que aparece su fila y hasta que la interfaz indica «Listo». Si el mes ya tiene un libro vigente, la nueva fila puede quedar en el historial del mes hasta que termina de procesarse. La prueba automatizada registra espera visible. La percepción de usuarios reales requeriría una sesión observada con ellos.

### Reproducción

Levantar la API local en el puerto 8000 y la pantalla con Vite, según el [README](../README.md). El [instrumento de navegador](../backend/herramientas/medir_pantalla_esfuerzo.mjs) usa Playwright. Si se instala aparte, indicar la ruta absoluta de su módulo `index.mjs` con `KRISHNA_PLAYWRIGHT`. Para usar una instalación local de Chromium, indicar su ejecutable con `KRISHNA_CHROMIUM`.

Desde `backend`, con la contraseña de la cuenta sintética en `KRISHNA_CLAVE_ENSAYO`:

```zsh
KRISHNA_NIVELES=5,10,15,20,30,40,50 \
  node herramientas/medir_pantalla_esfuerzo.mjs \
    http://127.0.0.1:55173 http://127.0.0.1:8000 ensayo /tmp/krishna-pantalla.jsonl
```

El script prueba tres veces cada acción por etapa. Para repetir solo las subidas, usar `KRISHNA_NIVELES=20` y definir `KRISHNA_LIBROS_PANTALLA` como un arreglo JSON con dos rutas de archivos sintéticos distintos: el primero para la base, el segundo con 20 clientes adicionales. Las variantes de esta corrida fueron copias del REM A de enero de 2026 con comentarios ZIP «Prueba navegador 17-11-2026, repetición base» y «Prueba navegador 17-11-2026, repetición 20», respectivamente.

### Verificación del instrumento

Las primeras corridas de navegación esperaban la visibilidad desde el controlador externo. Esa comprobación añadía demora variable y concentraba las lecturas cerca de 0,8 s y 1,3 s. Se cambió a un observador ejecutado dentro de Chromium y se repitió la serie. La primera corrida alta quedó incompleta en 40 clientes al llegar al fin de la ventana. El primer intento de subida con carga se detuvo por la coincidencia del nombre «Libros REM» en dos controles. El instrumento definitivo restringe la navegación al menú de secciones. Una corrida posterior usó un nombre de archivo que ya aparecía en pantalla y produjo una lectura prematura. Se repitió con nombres nuevos y se agregó una comprobación de coincidencias antes de subir.

Se conservan los registros descartados para poder revisar la corrección. [Piloto de escalones altos](evidencia-esfuerzo/2026-11-17/pantalla-piloto-alto.jsonl) · [Piloto de escalones bajos](evidencia-esfuerzo/2026-11-17/pantalla-piloto-bajo.jsonl) · [Piloto de subida](evidencia-esfuerzo/2026-11-17/pantalla-piloto-libros.jsonl) · [Verificación con un nombre repetido](evidencia-esfuerzo/2026-11-17/pantalla-libros-verificacion.jsonl)

### Resultado de navegación

**La primera lentitud repetible apareció con 10 clientes adicionales.** Con cinco, el rango de la comparación anual todavía se solapó con el de la línea base. Con diez, las tres comparaciones tardaron entre 0,544 y 0,605 s, por encima de la más lenta de las tres mediciones base (0,435 s). La mediana de la comparación subió de 0,247 a 0,601 s y la del índice de 0,100 a 0,408 s. A 20 clientes, ambas acciones ya rondaban un segundo. A 40, la mediana del cuadro síntesis pasó de 0,068 a 2,059 s. Al retirar la carga, los tiempos volvieron cerca de la línea base.

Cada celda muestra la mediana, el mínimo y el máximo entre corchetes, y el número de repeticiones entre paréntesis. Los tiempos están en segundos. «Base» y «después» corresponden al navegador como único cliente.

| Etapa | sintesis | indice | comparacion |
|---|---:|---:|---:|
| base | 0.068 [0.054–0.071] (3) | 0.100 [0.097–0.106] (3) | 0.247 [0.246–0.435] (3) |
| 5 | 0.089 [0.067–0.096] (3) | 0.122 [0.118–0.189] (3) | 0.364 [0.348–0.456] (3) |
| despues-5 | 0.069 [0.057–0.073] (3) | 0.099 [0.098–0.418] (3) | 0.245 [0.200–0.275] (3) |
| 10 | 0.195 [0.131–0.405] (3) | 0.408 [0.340–0.550] (3) | 0.601 [0.544–0.605] (3) |
| despues-10 | 0.065 [0.048–0.072] (3) | 0.091 [0.086–0.100] (3) | 0.165 [0.126–0.490] (3) |
| 15 | 0.262 [0.247–0.329] (3) | 0.726 [0.673–0.735] (3) | 0.666 [0.632–0.675] (3) |
| despues-15 | 0.059 [0.048–0.070] (3) | 0.089 [0.089–0.097] (3) | 0.161 [0.160–0.170] (3) |
| 20 | 0.456 [0.303–0.495] (3) | 0.991 [0.735–1.143] (3) | 0.908 [0.898–1.018] (3) |
| despues-20 | 0.049 [0.048–0.066] (3) | 0.090 [0.084–0.091] (3) | 0.180 [0.166–0.308] (3) |
| 30 | 0.918 [0.896–1.106] (3) | 1.384 [0.915–1.764] (3) | 1.316 [1.164–1.640] (3) |
| despues-30 | 0.063 [0.063–0.082] (3) | 0.212 [0.133–0.213] (3) | 0.302 [0.208–0.354] (3) |
| 40 | 2.059 [1.076–2.631] (3) | 1.897 [1.717–2.634] (3) | 1.380 [1.046–1.900] (3) |
| despues-40 | 0.048 [0.048–0.064] (3) | 0.080 [0.074–0.080] (3) | 0.152 [0.130–0.190] (3) |
| 50 | 2.665 [1.384–2.681] (3) | 2.029 [1.650–3.431] (3) | 1.837 [1.588–2.815] (3) |
| despues-50 | 0.060 [0.047–0.066] (3) | 0.089 [0.087–0.090] (3) | 0.188 [0.155–0.199] (3) |

[Mediciones individuales de navegación](evidencia-esfuerzo/2026-11-17/pantalla-final.jsonl) · [Script que construye las tablas de pantalla](evidencia-esfuerzo/2026-11-17/resumir_pantalla.py)

### Resultado de las subidas en pantalla

| Clientes adicionales | Selección → HTTP 201 | Selección → fila visible | Selección → «Listo» |
|---:|---:|---:|---:|
| 0 | 0,525 s | 3,711 s | 3,757 s |
| 20 | 0,843 s | 25,093 s | 25,136 s |

En ambos casos el servicio confirmó el archivo en menos de un segundo. Con 20 clientes el operador esperó aproximadamente **25 s** para ver el libro como «Listo». La carga de consultas ya había terminado cuando apareció la fila. Se observó **un libro por condición**, ambos variantes del mismo mes. Los tiempos combinan el procesamiento y el intervalo de actualización de la interfaz. [Mediciones individuales de subida](evidencia-esfuerzo/2026-11-17/pantalla-libros-final.jsonl)

## Ampliación de cantidades en navegador y libros

Se mantuvo el entorno local aislado y se repitió la navegación con **60, 100, 150 y 200 clientes HTTP adicionales**. Se dieron 38 s por escalón para observar hasta tres recorridos completos. Se distinguen acciones con datos visibles durante la ventana, acciones completadas después del cierre, acciones sin datos durante 15 s y acciones sin iniciar por término de la ventana. Los 15 s son el límite de observación de una acción, independiente de RNF01. Se retiró la carga entre escalones y se repitió el recorrido con solo el navegador.

Después se reinició el servicio local para separar la prueba de navegación de la **ráfaga de 96 libros** y se comprobó que la cola de libros estaba vacía. Los 96 archivos se enviaron simultáneamente desde el ejecutor Python. Las variantes son copias sintéticas de los libros de 2025. Cada una tiene un comentario ZIP distinto para que KRISHNA reconozca los archivos como revisiones distintas. Se cruzaron los resultados HTTP con los estados guardados para contar también los libros procesados pese a un fallo de confirmación.

### Comandos de la ampliación

Desde `backend`, con una cuenta de ensayo, una API y un frontend locales:

```zsh
KRISHNA_NIVELES=60,100,150,200 KRISHNA_SEGUNDOS=38 \
  node herramientas/medir_pantalla_esfuerzo.mjs \
  http://127.0.0.1:55173 http://127.0.0.1:8000 ensayo /tmp/krishna-pantalla-ampliada.jsonl
```

Generar los archivos de la ráfaga. Cambiar el directorio de salida al repetir la generación.

```zsh
.venv/bin/python - /tmp/krishna-libros-ampliada <<'PY'
from pathlib import Path
from shutil import copyfile
from sys import argv
from zipfile import ZipFile

salida = Path(argv[1])
salida.mkdir()
originales = sorted(Path("datos").glob("SA_2025_*_sintetico.xlsm"))
for numero in range(1, 97):
    origen = originales[(numero - 1) % len(originales)]
    destino = salida / f"ampliada-{numero:03d}-{origen.name}"
    copyfile(origen, destino)
    with ZipFile(destino, "a") as libro:
        libro.comment = f"KRISHNA ampliación independiente, variante {numero:03d}".encode()
PY

.venv/bin/python herramientas/prueba_esfuerzo.py libros --niveles 96 \
  --segundos 10 --drenaje 180 --usuario ensayo \
  --libros /tmp/krishna-libros-ampliada/*.xlsm --salida /tmp/krishna-rafaga-ampliada.csv
```

Usar la consulta de conciliación anterior, agregando `WHERE nombre_archivo LIKE 'ampliada-%'`. Verificar además que la cola queda vacía después de terminar.

### Navegación con más clientes

Con **60 clientes adicionales**, el cuadro síntesis tardó **3,503 s de mediana**, frente a **0,066 s** con el navegador solo. A **100**, su mediana entre las acciones completadas en la ventana subió a **5,960 s**. A **150**, llegó a **9,339 s**, con un máximo de **12,180 s** en esa ventana.

Con **200**, el primer intento de síntesis quedó 15 s sin datos. El siguiente tardó 6,052 s y terminó después del cierre de la ventana. El índice y la comparación tardaron **9,041 s** y **9,466 s**, respectivamente, en las dos acciones que completaron dentro de la ventana. El generador registró **169 fallos en 1.369 consultas HTTP** en ese escalón. Al retirar la carga, completaron las nueve acciones del navegador y síntesis volvió a **0,069 s de mediana**.

Los tiempos muestran mediana y máximo en segundos para las acciones exitosas dentro de la ventana. Las demás columnas contabilizan resultados o acciones sin iniciar. Una etapa completa tiene nueve acciones previstas. A alta carga hay pocas mediciones exitosas por pantalla.

| Etapa | Síntesis | Índice | Comparación | Visibles | Sin datos en 15 s | Error de acción | Fuera de ventana | Sin iniciar |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| base | 0.066 / 0.073 | 0.092 / 0.100 | 0.172 / 0.184 | 9 | 0 | 0 | 0 | 0 |
| 60 | 3.503 / 4.040 | 3.465 / 3.471 | 2.531 / 3.563 | 9 | 0 | 0 | 0 | 0 |
| despues-60 | 0.056 / 0.068 | 0.119 / 0.246 | 0.247 / 0.254 | 9 | 0 | 0 | 0 | 0 |
| 100 | 5.960 / 8.028 | 5.503 / 7.807 | 3.229 / 4.225 | 6 | 0 | 0 | 1 | 2 |
| despues-100 | 0.052 / 0.052 | 0.091 / 0.091 | 0.146 / 0.160 | 9 | 0 | 0 | 0 | 0 |
| 150 | 9.339 / 12.180 | 5.684 / 5.684 | 8.580 / 8.580 | 4 | 0 | 0 | 1 | 4 |
| despues-150 | 0.062 / 0.069 | 0.086 / 0.090 | 0.161 / 0.194 | 9 | 0 | 0 | 0 | 0 |
| 200 | — | 9.041 / 9.041 | 9.466 / 9.466 | 2 | 1 | 0 | 1 | 5 |
| despues-200 | 0.069 / 0.070 | 0.084 / 0.098 | 0.175 / 0.207 | 9 | 0 | 0 | 0 | 0 |

[Mediciones del navegador](evidencia-esfuerzo/2026-11-17/pantalla-ampliada-2.jsonl) · [Carga HTTP con 60 clientes](evidencia-esfuerzo/2026-11-17/carga-navegador-ampliada/60.csv) · [100 clientes](evidencia-esfuerzo/2026-11-17/carga-navegador-ampliada/100.csv) · [150 clientes](evidencia-esfuerzo/2026-11-17/carga-navegador-ampliada/150.csv) · [200 clientes](evidencia-esfuerzo/2026-11-17/carga-navegador-ampliada/200.csv)

### Ráfaga de 96 libros

El cliente recibió **19 confirmaciones HTTP 201**, agotó la espera en **36 subidas** y registró **41 errores `URLError`**. PostgreSQL confirmó que los 19 libros con HTTP 201 y los 36 con espera agotada **se guardaron y terminaron validados**. Los 41 con error de conexión quedaron sin registro. La cola terminó vacía. El máximo de **78,245 s** se midió desde el registro interno hasta la validación. Para los 36 libros sin confirmación, el tiempo completo desde el inicio de la subida hasta la validación queda sin medir.

| Resultado HTTP del cliente | Estado final en PostgreSQL | Libros |
|---|---|---:|
| 201 | validada | 19 |
| TimeoutError | validada | 36 |
| URLError | sin registro | 41 |

| Tiempo en segundos | Mediana / máximo | Muestras |
|---|---:|---:|
| Inicio de subida → HTTP 201 | 6.964 / 9.249 | 19 |
| Inicio de subida → validación observada por el ejecutor | 39.556 / 53.057 | 19 |
| Registro → validación, marcas de PostgreSQL | 51.761 / 78.245 | 55 |

Durante la ventana de recuperación del ejecutor respondieron las 16 consultas de síntesis, con p95 de 0,396 s. Esa ventana se abrió al terminar el seguimiento de los 19 libros con confirmación. La verificación final de PostgreSQL se hizo después de que se drenó toda la cola.

[Registro HTTP de la ráfaga](evidencia-esfuerzo/2026-11-17/rafaga-ampliada-2.csv) · [Estados finales](evidencia-esfuerzo/2026-11-17/estados-ampliada-2.csv) · [Cola antes de la ráfaga](evidencia-esfuerzo/2026-11-17/pendientes-antes-ampliada-2.txt) · [Huellas de los 96 archivos](evidencia-esfuerzo/2026-11-17/libros-ampliada-2.sha256) · [Script de las tablas](evidencia-esfuerzo/2026-11-17/resumir_ampliacion.py)

## Gráficos

![Medianas de navegación por cantidad de clientes adicionales](evidencia-esfuerzo/2026-11-17/graficos/navegacion-bajo-carga.png)

![Confirmaciones y errores observados en las ráfagas de 64 y 96 libros](evidencia-esfuerzo/2026-11-17/graficos/resultados-rafagas-rem.png)

![Espera hasta la confirmación y el estado Listo de un libro con y sin carga](evidencia-esfuerzo/2026-11-17/graficos/subida-rem-en-pantalla.png)

Los gráficos se regeneran desde los registros con [graficar.py](evidencia-esfuerzo/2026-11-17/graficar.py), usando Python e ImageMagick.
