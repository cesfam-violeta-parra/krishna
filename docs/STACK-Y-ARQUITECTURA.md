# Stack tecnológico y arquitectura

Definición técnica completa de KRISHNA — Plataforma de Gobernanza de Indicadores para la APS.
Lo que viene del informe está marcado como tal, y en las secciones 1 a 7 es el informe
anterior, el de `Anteproyecto/tesis-cesfam-violeta-parra/Informe final/`, que no está en este
repositorio: de él son el «Cuadro 6.1», los capítulos 6 y 10 y las citas. Lo demás se decidió
el 31 de agosto de 2026. La sección 8 habla del informe de hoy, en `informe/`, que recoge el
stack en la tabla de herramientas de la definición del proyecto y en la de bibliotecas del
anexo D.

> **Es el diseño de antes de la primera línea de código.** Lo construido lo sigue en lo grueso,
> no en todo. Las secciones 5.3, 5.4 y 8 están al día con el código de diciembre de 2026, y la 8
> dice qué quedó distinto en las demás. Donde este documento y el código no coinciden, manda el
> código.

---

## 1. Stack

| Capa | Tecnología | Origen |
|---|---|---|
| Lector de instrumento | Python + `openpyxl` | Informe, Cuadro 6.1 |
| Validación | Python + `pandera` | Informe, Cuadro 6.1 |
| Base de datos | **PostgreSQL** | Informe, Cuadro 6.1 |
| Migraciones | **Alembic** | Nuevo |
| Acceso a datos | **SQL a mano en el motor · SQLAlchemy para CRUD** | Nuevo |
| Catálogo de definiciones | YAML versionado en Git + PostgreSQL (`JSONB`) | Informe + refinamiento |
| Motor de cálculo | Python + SQL | Informe, Cuadro 6.1 |
| Proyector | Python | Informe, Cuadro 6.1 |
| API | **FastAPI** | Informe, Cuadro 6.1 |
| Interfaz | **React + TypeScript + Vite** | Informe (React) + nuevo (TS) |
| Operación | Docker + Docker Compose + Git + CI | Informe, Cuadro 6.1 |
| Pruebas | `pytest` + `pandera` para contratos de datos | Nuevo |

**Versiones:** fijar Python en una versión estable y probada, no en la más reciente de la
máquina. Fijar también PostgreSQL y Node en `docker-compose.yml` para que los dos computadores y
el servidor corran exactamente lo mismo.

---

## 2. Base de datos: relacional

**PostgreSQL, sin dudas.** Las razones son del propio dominio:

- **El linaje es una tabla asociativa.** *Medición → Linaje → Celdas de origen* es una relación
  muchos a muchos. El capítulo 6 destaca esa entidad como «lo que convierte la trazabilidad en
  una propiedad consultable y no en una promesa documental». Eso es exactamente lo que un motor
  relacional hace bien y un almacén documental obliga a reconstruir en código.
- **Las reglas de negocio son restricciones de integridad.** RN1 exige que toda medición lleve
  establecimiento, período, corte, familia, versión de definición y fecha de cálculo. Eso son
  claves foráneas y `NOT NULL`, no validaciones dispersas en la aplicación.
- **Recalcular un período pasado con la norma que regía entonces** (RN2) es una unión temporal
  entre medición y versión de definición. Trivial en SQL.
- **La historia de cada medición la protege la base** (RN3). Una medición nueva no pisa a la
  anterior: la reemplaza apuntándola con `reemplaza_a`, que es `UNIQUE`, así que una versión
  no puede tener dos sucesoras y la reemplazada queda. Lo que la base no prohíbe es un
  `UPDATE` directo: que una medición publicada no se modifique lo cumple el sistema, que
  nunca la modifica, con una excepción deliberada. Eliminar definitivamente un libro
  archivado borra sus mediciones, reengancha la cadena de versiones y deja anotado en
  `cruda.carga_eliminada` qué libro era. Un disparador que prohibiera toda modificación
  impediría justo ese caso.
- **No hay argumento de escala para lo contrario.** Un establecimiento, carga mensual. Aunque se
  acumulen diez años de celdas, son pocos millones de filas.

### El refinamiento: `JSONB` para las especificaciones

La especificación de numerador y denominador es anidada y de forma variable: listas de
referencias a celdas con selectores de fila y columna, operadores de agregación, ajustes por
corte. Forzar eso a tablas normalizadas produce un esquema rígido que hay que migrar cada vez que
la normativa cambia de forma.

Se guarda como **`JSONB`** dentro de la tabla de definiciones. Da flexibilidad de documento sin
salir del modelo relacional, es indexable, y `pandera` valida la forma al cargar el YAML. Todo lo
demás es relacional puro.

### Las cuatro capas como esquemas

Las capas del informe se materializan como esquemas dentro de **una misma base**, tal como la
factibilidad ya resolvió («dos esquemas dentro de la misma base, sin duplicar infraestructura»):

| Esquema | Contiene |
|---|---|
| `cruda` | Metadatos de cada carga: archivo, huella criptográfica, fecha, responsable, versión de esquema aplicada. Inmutable |
| `curada` | Cada celda de origen como tupla identificada: serie, hoja, sección, fila, columna, período, valor |
| `indicadores` | Mediciones, linaje, proyecciones, con su versión de definición |
| `servicio` | Vistas materializadas para el cuadro síntesis y la navegación |

**Sobre la capa `servicio`:** se diseña con disciplina dimensional aunque se implemente como
vistas. Grano explícito —una fila por medición, período y corte— y período, familia, indicador y
unidad tratados como dimensiones conformadas. Al volumen actual unas vistas bien indexadas
cumplen RNF01 sin esfuerzo; pensarlo así deja el modelo listo si se escala a la red del Servicio
de Salud, sin rehacer nada.

**No se construye un almacén analítico separado.** El capítulo 10 del informe ya lo evaluó en su
subsección «Arquitectura de almacenamiento» y lo descartó: «separar almacenes se justifica por
escala, y este proyecto no la tiene». Un segundo motor más su proceso de sincronización sería una
segunda pieza que puede quedar sin atender, en un servidor que no tiene mantención ni respaldos.

---

## 3. Cómo funciona el warehouse

### La idea, en castellano

Un warehouse es **guardar la misma información varias veces, en formas distintas, porque cada
forma responde una pregunta distinta.**

Se entiende mejor mirando lo que hoy se hace a mano. Cuando un referente calcula un indicador,
hace cuatro cosas: recibe el libro REM, busca dentro las celdas que le sirven, calcula, y reporta
el resultado. El problema no es que esté mal hecho: es que **de los pasos intermedios no queda
registro**. Si en seis meses alguien pregunta de dónde salió una cifra, la respuesta vive en la
cabeza del referente o en una planilla personal.

El warehouse hace esos mismos cuatro pasos, escribiendo cada uno.

### El mismo dato, cuatro veces

Siguiendo un solo número —la cobertura de control de salud infantil de marzo:

| Capa | Qué guarda | Qué pregunta responde |
|---|---|---|
| `cruda` | El archivo `SA_26_marzo.xlsx` completo, tal como llegó, con la huella que prueba que nadie lo tocó | ¿Qué nos entregaron exactamente? |
| `curada` | «Hoja A04, sección B, fila 12, columna 5 → **1.847**». Una anotación por celda | ¿Qué decía cada casilla del formulario? |
| `indicadores` | «Cobertura control salud infantil, marzo 2026 → **1.847 / 4.203 = 43,9 %**», con la lista de celdas usadas | ¿Cuánto dio, y con qué números? |
| `servicio` | «IAAPS marzo: 12 cumplidos, 5 en riesgo, 3 bajo lo esperado» | ¿Cómo estamos en general? |

### Por qué guardar cuatro veces

- **Cada capa responde algo que la siguiente ya no puede.** Al llegar al 43,9 % se perdió de qué
  casillas salió, salvo que se haya anotado antes. Esa anotación es la capa curada, y es lo que
  hace posible RF07.
- **Las definiciones cambian y los datos no.** Si la orientación técnica redefine un indicador, se
  recalcula desde la capa curada sin volver a pedir el Excel. Es lo que sostiene RNF05 y el
  ejercicio de autonomía de RNF04.
- **Si algo sale mal, se sabe en qué paso.** ¿Vino malo el archivo, se leyó mal una celda, o la
  fórmula está equivocada? Con las capas separadas se revisa cada una. Con una sola tabla de
  resultados solo se sabe que el número no cuadra.

### Las tablas mínimas

```sql
-- cruda: el archivo llegó. Nada se interpreta todavía.
CREATE TABLE cruda.carga (
  id              bigserial PRIMARY KEY,
  serie           text NOT NULL,          -- 'A', 'P', 'BS', 'D'
  periodo         date NOT NULL,
  archivo_ruta    text NOT NULL,
  huella_sha256   char(64) NOT NULL,
  cargado_por     bigint NOT NULL,
  cargado_en      timestamptz NOT NULL DEFAULT now(),
  version_esquema text NOT NULL,
  estado          text NOT NULL           -- recibida | validada | en_cuarentena
);

-- curada: una fila por celda. La granularidad fina que defiende el capítulo 6.
CREATE TABLE curada.celda_origen (
  id        bigserial PRIMARY KEY,
  carga_id  bigint NOT NULL REFERENCES cruda.carga(id),
  hoja      text NOT NULL,
  seccion   text NOT NULL,
  fila      int  NOT NULL,
  columna   int  NOT NULL,
  valor     numeric
);

-- indicadores: el resultado y su linaje.
CREATE TABLE indicadores.medicion (
  id            bigserial PRIMARY KEY,
  definicion_id bigint NOT NULL,
  version_def   int    NOT NULL,          -- RN2: qué norma regía
  periodo       date   NOT NULL,
  corte         int    NOT NULL,
  numerador     numeric,
  denominador   numeric,
  valor         numeric,
  calculado_en  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE indicadores.linaje_medicion (
  medicion_id     bigint NOT NULL REFERENCES indicadores.medicion(id),
  celda_origen_id bigint NOT NULL REFERENCES curada.celda_origen(id),
  rol             text   NOT NULL,        -- 'numerador' | 'denominador'
  PRIMARY KEY (medicion_id, celda_origen_id, rol)
);
```

`linaje_medicion` es la tabla asociativa que resuelve RF07 con una unión, no con código.

### El pipeline: cinco pasos

| | Paso | Qué hace |
|---|---|---|
| 1 | **Recepción** | Se calcula la huella, se guarda el archivo en disco y se inserta la fila en `cruda.carga`. El archivo nunca se modifica |
| 2 | **Extracción** | `openpyxl` recorre hojas y secciones declaradas en el contrato y emite una fila por celda hacia `curada.celda_origen` |
| 3 | **Validación** | `pandera` aplica el contrato sobre esas celdas y produce observaciones, separando bloqueante de advertencia |
| 4 | **Cálculo** | Para cada definición vigente en el período: se resuelven las celdas de numerador y denominador, se calcula, y se escriben `medicion` **y** `linaje_medicion` en la misma transacción |
| 5 | **Publicación** | `REFRESH MATERIALIZED VIEW` sobre las vistas de la capa `servicio` |

### Dos propiedades que esto garantiza

**Es ELT, no ETL:** se carga crudo primero y se transforma *dentro* de la base. Por eso la capa
cruda es inmutable — todo aguas abajo se puede recalcular sin volver a tocar el Excel.

- **Recálculo sin recarga.** Si cambia una definición, se recalcula sobre `curada`. Es lo que hace
  operativo el RNF05.
- **Idempotencia.** Correr el pipeline dos veces sobre la misma carga da el mismo resultado. Una
  carga nueva del período no pisa la anterior: convive con ella (RN4), y las mediciones publicadas
  no se editan sino que se reemplazan por una versión nueva (RN3).

### Qué lo orquesta

**Una función de Python invocada desde FastAPI**, como tarea en segundo plano. Nada más.

Airflow, Dagster o Prefect son para decenas de fuentes con dependencias entre trabajos. Aquí hay
una fuente, una carga al mes y un servidor sin mantención: sería exactamente la segunda pieza que
la factibilidad advierte que puede quedar sin atender.

---

## 4. Dónde se almacena

### En producción
Servidor propio del establecimiento, administrado por la Unidad TIC. **Acceso restringido a la
red interna, sin exposición a internet** — lo que simplifica la autenticación y elimina toda una
familia de amenazas.

### En desarrollo
`docker-compose.yml` levanta PostgreSQL y la API. Idéntico en los dos computadores y en el
servidor.

### Los libros Excel originales
**Sistema de archivos con huella en la base.** El libro se guarda en un volumen; la base registra
ruta, huella criptográfica, fecha, responsable y versión de esquema aplicada. La base se mantiene
liviana y rápida de respaldar, y cualquier archivo se puede verificar contra su huella.

En un servidor sin respaldos, meter binarios dentro de PostgreSQL habría empeorado el problema
más grave que ya tiene la infraestructura.

### ⚠️ Dos condiciones de puesta en marcha

Vienen de la factibilidad técnica y no son opinables:

1. **El servidor no tiene respaldos.** El informe lo llama «el punto más débil de toda la
   factibilidad técnica». Los libros originales siempre se pueden reprocesar; el histórico de
   mediciones, versiones y trazabilidad **no**. Política de respaldo con prueba de restitución
   verificada, antes de operar.
2. **El servidor no tiene mantención asignada.** Decisión con plazo: asignarla, o migrar a nube.
   Contenerizar todo para que la reconstrucción del entorno no dependa de esa máquina.

---

## 5. Arquitectura

### 5.1 Vista de conjunto: el sistema completo

#### En cinco dibujos

**1. El sistema tiene tres pisos**

```
        ┌─────────────┐
        │  ATENCIÓN   │   se atiende a la gente
        └──────┬──────┘
               │
        ┌──────▼──────┐
        │    APOYO    │   se sostiene la atención
        └──────┬──────┘
               │
        ┌──────▼──────┐
        │   GESTIÓN   │   se decide qué hacer
        └─────────────┘
```

**2. Qué hay en cada piso**

```
   ATENCIÓN    agenda · box · dental · vacunas · programas

   APOYO       SOME · farmacia · laboratorio · bodega

   GESTIÓN     indicadores · compromisos · reportes
```

**3. Todos se paran sobre lo mismo**

```
   ┌────────────────────────────────────┐
   │    atención · apoyo · gestión      │
   └─────────────────┬──────────────────┘
                     │
   ┌─────────────────▼──────────────────┐
   │              NÚCLEO                │
   │   quién eres · qué puedes ver      │
   └────────────────────────────────────┘
```

**4. El circuito que los une**

```
   atender ──► registrar ──► calcular ──► decidir
      ▲                                      │
      └──────────────────────────────────────┘
```

Hoy ese circuito **está cortado en «calcular»**: el dato existe, pero convertirlo en indicador es
manual y llega un mes tarde. Por eso la conducción es reactiva.

**5. Dónde entra la tesis**

```
   ┌────────────┐   ┌ ─ ─ ─ ─ ─ ┐
   │ INDICADORES│   │   resto    │
   │            │   │            │
   │  la tesis  │   │  después   │
   └─────┬──────┘   └ ─ ─ ┬ ─ ─ ─┘
         └────────┬───────┘
                  │
         ┌────────▼────────┐
         │     NÚCLEO      │
         │  también ahora  │
         └─────────────────┘
```

#### El detalle


**KRISHNA no es un calculador de indicadores.** Los indicadores son su primer módulo. El sistema
está pensado para crecer hasta cubrir la gestión del establecimiento, y la arquitectura no cambia
al crecer: **se repite**.

```
                          UNA SOLA APLICACIÓN
 ┌──────────────────────────────────────────────────────────────────┐
 │                                                                  │
 │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐   │
 │  │INDICADORES │ │   AGENDA   │ │   DENTAL   │ │  FARMACIA  │   │
 │  │            │ │            │ │            │ │            │   │
 │  │  ◇ núcleo  │ │  ◇ núcleo  │ │  ◇ núcleo  │ │  ◇ núcleo  │   │
 │  │   puertos  │ │   puertos  │ │   puertos  │ │   puertos  │   │
 │  │            │ │            │ │            │ │            │   │
 │  │ esquema    │ │  esquema   │ │  esquema   │ │  esquema   │   │
 │  │ indicadores│ │  agenda    │ │  dental    │ │  farmacia  │   │
 │  └─────┬──────┘ └─────┬──────┘ └─────┬──────┘ └─────┬──────┘   │
 │        │              │              │              │           │
 │  ┌─────┴──────────────┴──────────────┴──────────────┴───────┐  │
 │  │  NÚCLEO DE PLATAFORMA                                    │  │
 │  │  identidad · unidades · roles · permisos · auditoría     │  │
 │  └──────────────────────────────────────────────────────────┘  │
 └──────────────────────────────────────────────────────────────────┘
```

Cada módulo es un hexágono completo, con **su propio núcleo y sus propios puertos**. El patrón de
5.3 no se aplica una vez al sistema: se aplica una vez por módulo.

### El núcleo de cada módulo es distinto

| Módulo | Su núcleo sabe… | Sus puertos piden… |
|---|---|---|
| **Indicadores** | calcular con numerador, denominador y corte | celdas, definiciones, dónde guardar |
| **Agenda** | reglas de cupos, sobrecupo, anulación, rescate | disponibilidad, quién es el paciente, avisos |
| **Dental** | odontograma, criterios de alta odontológica GES | ficha, prestaciones, registro GES |
| **Farmacia** | stock, vencimientos, punto de reposición | inventario, órdenes de compra |

Ninguno «calcula indicadores». Cada uno tiene sus propias reglas de negocio, y **esas reglas son
su núcleo**. Lo que comparten es el núcleo de plataforma: los cuatro necesitan responder quién es
esta persona, de qué unidad es, qué puede hacer y qué quedó registrado.

Eso es lo que convierte varios módulos en **un sistema**, en vez de varios programas que comparten
servidor.

### Así está construido RAYEN

RAYEN tampoco es un programa gigante: es un conjunto de módulos —agenda, ficha, box de atención,
farmacia, estadística— sobre una base común de usuarios y establecimientos. La diferencia no es de
arquitectura: es que llevan casi veinte años construyéndolos.

### Qué entrega la tesis

```
  ┌────────────┐ ┌- - - - - -┐ ┌- - - - - -┐ ┌- - - - - -┐
  │INDICADORES │ │  AGENDA   │ │  DENTAL   │ │ FARMACIA  │
  │            │ │           │ │           │ │           │
  │ la tesis   │ │  después  │ │  después  │ │  después  │
  └─────┬──────┘ └- - - -┬- -┘ └- - - -┬- -┘ └- - - -┬- -┘
        └───────────────┬┴─────────────┴─────────────┘
             ┌──────────┴──────────┐
             │ NÚCLEO DE PLATAFORMA│  ← se construye ahora
             └─────────────────────┘
```

La tesis entrega el primer módulo **y el núcleo sobre el que se paran todos los demás**. Esa es la
parte que hace que lo siguiente sea agregar módulos y no empezar de nuevo — y es un argumento de
defensa más fuerte que el módulo en sí: no se entrega un tablero de indicadores, se entrega la
primera pieza de una plataforma con su mecanismo de crecimiento demostrado.

### 5.2 Un despliegue, módulos limpios

**Se descarta el despliegue en microservicios**, con el argumento del propio informe. La
factibilidad técnica comparó una pieza contra varias y concluyó: «el servidor no tiene mantención
asignada, y una sola pieza es una sola pieza que puede quedar sin atender» · «cada componente
adicional multiplica la superficie de administración». Sumado a RNF04 y al riesgo de abandono por
falta de capacidad de administración, un despliegue distribuido empuja los tres en la dirección
equivocada.

La escalabilidad se sostiene con **límites de módulo explícitos**, y se demuestra **extrayendo un
módulo a servicio propio en I3 o I4**. Una extracción hecha vale más ante una comisión que cuatro
servicios corriendo para un solo CESFAM.

### 5.3 Núcleo y puertos

RNF08 exige «sustituir la fuente de ingesta sin modificar el núcleo», con criterio de aceptación
«una fuente de prueba alternativa se incorpora sin modificar el núcleo». Eso es la definición de
un puerto: el requisito pide arquitectura hexagonal sin nombrarla.

```
              HTTP                                          terminal
                │                                               │
┌───────────────▼───────────────┐  casos de uso   ┌─────────────▼──────────────┐
│            servicio           │◄────────────────┤          comandos          │
│ la API: principal.py, con     │                 │ cargar · recalcular        │
│   FastAPI, la sesión, los     │                 │ catálogo · usuarios        │
│   permisos y el alcance       │                 │ respaldos: herramienta     │
│ los casos de uso: cargas,     │                 │   aparte (sección 8)       │
│   cierres, metas y los demás  │                 │                            │
└─┬─────────────┬───────────────┘                 └─────────────┬────────────┬─┘
  │             └───────────────────────┬───────────────────────┘            │
  │                                     │ usan                               │
  │                ┌────────────────────▼────────────────────┐               │
  │                │                 dominio                 │ ← EL NÚCLEO   │
  │                │ catálogo · motor · índice · síntesis    │   Python puro │
  │                │ cierre · proyección · población         │   sin E/S     │
  │                │ plantilla · compromisos · acceso        │               │
  │                │ dos pasos · auditoría                   │               │
  │                │                                         │               │
  │                │ declara los PUERTOS (puertos.py):       │               │
  │                │   FuenteDeCasillas y Correo             │               │
  │                └────────────────────△────────────────────┘               │
  │                                     │ importan a dominio                 │
  │          ┌──────────────────────────┼────────────────────────┐           │
  │ ┌────────┴─────────┐      ┌─────────┴─────────┐     ┌────────┴─────────┐ │
  │ │     ingesta      │      │      almacen      │     │      salida      │ │
  │ │ LibroREM cumple  │      │ todo el SQL,      │     │ CorreoSMTP y     │ │
  │ │ FuenteDeCasillas │      │ con SQLAlchemy;   │     │ CorreoEnCarpeta  │ │
  │ │ validar_casillas │      │ no cumple ningún  │     │ cumplen Correo   │ │
  │ │ catálogo YAML    │      │ puerto            │     │ planillas · QR   │ │
  │ └────────▲─────────┘      └─────────▲─────────┘     └────────▲─────────┘ │
  │          │                          │                        │           │
  └──────────┴──────────────────────────┴────────────────────────┴───────────┘
                servicio y comandos usan también los adaptadores
```

> **La regla:** las flechas apuntan hacia adentro. `dominio` solo importa a `comun`, que no
> importa a nadie; los demás importan a `dominio`, nunca al revés.

El dibujo sigue los imports del código. Además de lo que muestra:

- `servicio` es la API y los casos de uso. FastAPI vive solo en `servicio/principal.py`, y
  nadie importa ese archivo. Los comandos `cargar`, `recalcular`, `catalogo` y `usuarios` se
  apoyan en los casos de uso de `servicio`; `respaldos` no (sección 8).
- Los tres adaptadores —`ingesta`, `almacen` y `salida`— no se importan entre sí: los juntan
  `servicio` y `comandos`. Nadie importa a `comandos`.
- `comun` lo importan `dominio`, `ingesta`, `servicio` y `comandos`.

El núcleo declara dos puertos, en `backend/src/krishna/dominio/puertos.py`:

| Puerto | Qué pide | Quién lo cumple |
|---|---|---|
| `FuenteDeCasillas` | De dónde salen las casillas de un período: de qué establecimiento, mes y serie es, su huella, dónde quedó guardado y las casillas de cada sección | `LibroREM` (`ingesta/fuente_excel.py`), con el libro Excel; en las pruebas, `FuenteEnMemoria` (`backend/tests/test_fuente_alternativa.py`) |
| `Correo` | Por dónde salen los enlaces para poner la contraseña | `CorreoSMTP` y `CorreoEnCarpeta` (`salida/correo.py`): por un servidor de correo, o a una carpeta mientras se programa |

No hay puertos de repositorio: `RepositorioDefiniciones` y `RepositorioMediciones` quedaron en el
dibujo de agosto. `servicio` y `comandos` usan `almacen` directamente, y también partes de
`ingesta` y `salida`, como la validación de las casillas y las planillas. Ninguna de esas flechas
sale de `dominio`, que es lo que la regla protege, y todo el SQL queda en `almacen` (lo revisa
`backend/tests/test_inyeccion_sql.py`). El precio es que cambiar PostgreSQL por otra base
exigiría reescribir `almacen` y revisar `servicio`.

Cuatro consecuencias:

- **RNF08 se cumple por construcción.** Pasar del libro cargado a mano a una integración directa
  es otro adaptador de `FuenteDeCasillas`. Ni el motor ni el paso a paso de la carga cambian,
  porque la carga recibe la función que abre la fuente: `backend/tests/test_fuente_alternativa.py`
  carga, valida y calcula un período con una fuente que no abre ningún Excel. Al final, el mismo
  archivo revisa lo que el puerto promete contra los dos adaptadores: si a la fuente le falta
  una hoja, `LibroREM` y `FuenteEnMemoria` lanzan igual `SeccionNoEncontrada`.
- **El núcleo se prueba sin base de datos.** Las pruebas de `dominio`, como `test_motor.py`,
  `test_indice.py`, `test_sintesis.py` y `test_proyeccion.py`, corren sin base, porque el
  motor recibe las casillas y no va a buscarlas. Eso incluye tres reglas que `servicio` aplica
  al armar cada corte y que viven en el núcleo: cuál es la cifra de un corte
  (`cifra_del_corte`, en `dominio/motor.py`), cómo se proyecta un indicador (`clase_de`, en
  `dominio/proyeccion.py`) y por qué no entra a la nota de un corte (`por_que_no_se_evalua`,
  en `dominio/indice.py`). Si dependieran de SQL, cada prueba necesitaría base de datos.
- **Extraer un módulo no tocaría el núcleo.** Un puerto que hoy es una llamada a función mañana
  puede ser HTTP: solo cambia el adaptador. No se ha extraído ninguno (5.2).
- **El cálculo queda auditable.** El motor es una función determinista: recibe la receta y las
  casillas ya encontradas, y devuelve la medición. Las casillas que recibió son su linaje, y
  `servicio` lo guarda junto con ella, en la misma transacción. Es lo que hace posible el
  contraste contra el cálculo manual. Los indicadores que juntan dos series son la excepción:
  parte de su cálculo vive en `servicio` (sección 8).

### 5.4 Tres decisiones de implementación

**Transacciones.** Se abren en `servicio` —en las rutas de `principal.py` y en los casos de uso,
como la carga— y en `comandos/usuarios.py`; nunca en `dominio`, que no sabe que existen. Es lo
que permite escribir `medicion` y `linaje_medicion` en la misma transacción sin que el motor
conozca la base.

**Errores.** `ErrorDeDominio`, en `comun/errores.py`, es la raíz de los errores del negocio.
Heredan de ella:

- los rechazos de los casos de uso de `servicio`: doce clases, como `LibroRechazado`,
  `UsuarioRechazado` o `MetaRechazada`, y las que heredan de ellas;
- `FuenteNoDisponible` (`comun/errores.py`) y `SeccionNoEncontrada` (`dominio/puertos.py`), que
  lanza `ingesta` cuando el archivo no se puede abrir, no es un REM o le falta una sección;
- `ParteSinCasillas`, que lanza el motor (`dominio/motor.py`), y `CatalogoInvalido`, que lanza
  el lector del catálogo (`ingesta/catalogo_yaml.py`).

No heredan de ella los errores de la infraestructura —el correo que no salió, el secreto de la
app que no se puede descifrar— ni los de los comandos de terminal. Un error del negocio nunca
menciona un código de estado: `principal.py` traduce cada clase a HTTP, ruta por ruta, y nada
atrapa `ErrorDeDominio` entera.

El «no calculable» de RN5 no es un error: es una medición que guarda su causa. La arma el motor
(`motor.calcular`) cuando falta el denominador o es cero, y también `servicio/cargas.py`
(`_termino` y `calcular_cruzadas`) cuando a un indicador que junta dos series le falta un libro,
o en uno de sus libros no está la sección o sus casillas (sección 8). Una `FuenteNoDisponible`
no llega al motor: deja el libro rechazado.

**`comun`.** No importa a nadie. Tiene los errores (`errores.py`), la fecha y la hora de Chile
(`tiempo.py`), y en `tipos.py` el período, la referencia a una celda y la celda encontrada, que
hoy solo usan las pruebas (sección 8). `ingesta` y `dominio` no se hablan solo a través de
`comun`: `ingesta` importa de `dominio` el puerto de la fuente y las clases con que se declara
el catálogo, y la regla lo permite, porque esa flecha apunta hacia adentro.

### 5.5 Cómo crece en funcionalidad

Hay dos clases de funcionalidad nueva y tienen respuestas distintas.

**Más de lo mismo** —familias adicionales, otra serie REM, otra fuente— no toca código: son
definiciones YAML en `catalogo/` y, si acaso, un adaptador nuevo. **I3 es la prueba del diseño:**
si incorporar tres familias exige tocar el motor, el diseño falló y hay que corregirlo ahí.

**Un dominio nuevo** —agendamiento, camas, inventario— se agrega **al lado, no adentro**:

```
                        servicio  (FastAPI, auth, auditoría)
        ┌──────────────────┬──────────────────┬──────────────────┐
 ┌──────▼──────┐   ┌───────▼───────┐   ┌──────▼──────┐
 │   dominio   │   │  dominio_X    │   │ dominio_Y   │   ← contextos hermanos
 │ indicadores │   │   (lo nuevo)  │   │             │
 └──────┬──────┘   └───────┬───────┘   └──────┬──────┘
   esquema              esquema            esquema
  indicadores              x                  y
```

Cada contexto trae sus propios puertos, adaptadores y esquema. Comparte solo `comun` y la
autenticación.

> **La regla que preserva la extensibilidad:** cada contexto es dueño de su esquema. Nadie escribe
> en el esquema de otro. Las lecturas entre contextos van por un contrato explícito —una función
> publicada, una vista de solo lectura—, nunca por un `JOIN` directo a las tablas del vecino.

No es la estructura de carpetas lo que sostiene la separación: es esa regla. Y es lo que hace
posible la extracción — **si nadie toca tus tablas, te puedes ir**.

### 5.6 Núcleo de plataforma

Todo dominio futuro necesita responder tres preguntas: quién es esta persona, a qué unidad
pertenece, y qué quedó registrado de lo que hizo. RF14 y RF15 ya obligan a construirlas.

**Se construyen como núcleo de plataforma, no como parte del módulo de indicadores.**

```
        ┌─────────────────────────────────────────────────┐
        │  NÚCLEO DE PLATAFORMA                           │
        │  identidad · roles · unidades · auditoría       │
        └─────────────────────────────────────────────────┘
                 ▲              ▲              ▲
        ┌────────┴─────┐ ┌──────┴───────┐ ┌────┴──────────┐
        │ Indicadores  │ │ Agendamiento │ │ Ficha clínica │
        │ dato agregado│ │              │ │ dato sensible │
        └──────────────┘ └──────────────┘ └───────────────┘
                                            régimen aparte
```

Si más adelante se federa, ese núcleo es lo compartido. Si no se federa nunca, no se perdió nada:
igual hacía falta. Es la decisión de mayor alcance que se puede tomar hoy, y cuesta lo mismo que
la alternativa.

### 5.7 Cuándo separar en proyectos distintos

No lo determina el tamaño ni la ambición, sino cinco señales observables:

| Señal | Situación actual |
|---|---|
| Cadencias de despliegue distintas | No: todo cambia junto |
| Equipos distintos | No: dos personas |
| Perfiles de escalamiento distintos | No: un establecimiento, carga mensual |
| Disponibilidad distinta | No: sin alta disponibilidad |
| **Régimen regulatorio distinto** | **Sí, en cuanto haya dato clínico** |

La quinta es la que llegará primero. Un registro clínico maneja dato sensible bajo las leyes
20.584 y 21.719, con validez médico-legal y obligaciones propias de retención y auditoría; la
plataforma de indicadores trabaja con datos agregados sin identificación de personas. Unirlos en
un despliegue hace que el tablero herede toda la carga de cumplimiento del registro clínico. Esa
sí es razón legítima para separar.

**Por qué no antes:** no se pueden diseñar las costuras de un sistema que no se ha construido, y
el riesgo es asimétrico. Separar módulos limpios es fácil; fusionar dos bases de datos porque el
límite quedó en el lugar equivocado es brutal, y con datos clínicos de por medio puede ser
inviable.

**Repositorios:** uno ahora. Varios se justifican cuando hay varios equipos, no varios dominios.
Cuando existan servicios separados, un monorepo los aloja sin problema.

### 5.8 Cómo se integran varios proyectos

Cuando existan contextos desplegados por separado, se unen en tres planos distintos. Solo uno de
ellos es el que importa de verdad.

**Para el usuario: una sola puerta.** Un proxy inverso adelante reparte según la ruta. El usuario
entra a una URL y ve un sistema; no sabe cuántos servicios hay detrás. En `docker-compose.yml` es
un contenedor más.

```
                      Navegador
                          │
                          ▼
                ┌───────────────────┐
                │  proxy (nginx)    │   una URL · una sesión
                └─────────┬─────────┘
         ┌────────────────┼────────────────┐
         ▼                ▼                ▼
   ┌──────────┐   ┌──────────────┐  ┌────────────┐
   │ frontend │   │ /indicadores │  │  /agenda   │
   │  React   │   │     API      │  │    API     │
   └──────────┘   └──────┬───────┘  └─────┬──────┘
                         │                │
                         ▼                ▼
                ┌─────────────────────────────────┐
                │ identidad · unidades · auditoría│  ← el núcleo
                └─────────────────────────────────┘
```

**Para los datos: contratos, nunca `JOIN`s.** Cuando un contexto necesita datos de otro, los pide;
no entra a buscarlos. Mientras sea un monolito con esquemas en la misma base, ese contrato es una
vista de solo lectura que el contexto dueño publica. Cuando los contextos se separen en servicios
con bases distintas, el mismo contrato pasa a ser una llamada HTTP. **Si hoy se escribe como
contrato explícito, mañana el cambio es invisible.**

**Lo que de verdad los une es el núcleo.** El proxy hace que *parezcan* un sistema; el núcleo
compartido hace que *sean* un sistema. Si cada contexto tiene su propia tabla de usuarios y su
propia idea de qué es una unidad, hay varios sistemas pintados del mismo color: el primer día que
un funcionario cambie de unidad habrá que actualizarlo en tres lados y en dos se va a olvidar.

> **Antipatrón a evitar: el monolito distribuido.** Varios servicios que no se pueden desplegar
> por separado porque todos escriben en las mismas tablas — la complejidad operacional de los
> microservicios sin ninguna de sus ventajas. Se llega ahí por un solo camino: saltarse la regla
> de propiedad de esquemas. Sostenerla no cuesta nada mientras sea un monolito; cuesta cuando ya
> es tarde.

### 5.9 Ejemplo trabajado: agregar un módulo dental

Supongamos KRISHNA terminado y la necesidad de un software para el personal dental.

**Punto de partida:**

```
┌──────────────────────────────────────────────────────────┐
│                       KRISHNA                            │
│   ┌────────────────────────────────────────────────┐    │
│   │  NÚCLEO   identidad · unidades · auditoría     │    │
│   └────────────────────────▲───────────────────────┘    │
│              ┌─────────────┴──────────────┐             │
│              │   contexto: indicadores    │             │
│              │   esquema  indicadores     │             │
│              └─────────────▲──────────────┘             │
│                            │  puerto FuenteDeCasillas   │
│              ┌─────────────┴──────────────┐             │
│              │  adaptador: Excel REM      │             │
│              └────────────────────────────┘             │
└──────────────────────────────────────────────────────────┘
```

**Se agrega un contexto hermano:**

```
┌──────────────────────────────────────────────────────────────────┐
│                            KRISHNA                               │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  NÚCLEO   identidad · unidades · auditoría                 │ │
│  │  === NO SE TOCA: el dentista ya tiene usuario y unidad === │ │
│  └──────▲───────────────────────────────────────▲─────────────┘ │
│         │                                       │                │
│  ┌──────┴────────────┐              ┌───────────┴─────────────┐ │
│  │ ctx: indicadores  │              │  ctx: dental      NUEVO │ │
│  │ esquema           │              │  esquema  dental        │ │
│  │   indicadores     │              │    · agenda             │ │
│  │                   │              │    · prestaciones       │ │
│  │ === NO SE TOCA ===│              │    · altas GES          │ │
│  └───────────────────┘              └─────────────────────────┘ │
└──────────────────────────────────────────────────────────────────┘
```

Cambia: una carpeta `dominio_dental/`, un esquema `dental`, sus puertos y adaptadores, y rutas
nuevas en el servicio. **No cambia:** el núcleo, el motor de cálculo, el lector REM ni la
trazabilidad.

**El premio: el módulo dental se vuelve fuente directa de indicadores.**

```
HOY
  dental atiende ──► planilla ──► U.Información ──► REM Excel ──► KRISHNA
     (en el box)      (papel)      (tabula a mano)   (mensual)

CON EL MÓDULO
  dental registra ──► esquema dental ──► vista publicada ──► KRISHNA
     (en el acto)                          (contrato)         (al instante)
```

Es literalmente lo que promete el capítulo 6 del informe: «sustituir la fuente de ingesta, de
archivos cargados manualmente a una integración directa, sin rediseñar el motor de cálculo ni la
interfaz». En la arquitectura es **un adaptador más del mismo puerto**, y los dos conviven:

```
              ┌────────────────────────────┐
              │   contexto: indicadores    │
              └─────────────▲──────────────┘
                            │  FuenteDeCasillas
              ┌─────────────┴──────────────┐
    ┌─────────┴─────────┐      ┌───────────┴──────────┐
    │ adaptador: Excel  │      │ adaptador: dental    │
    │ series A, P, BS   │      │ lee la vista del ctx │
    └───────────────────┘      └──────────────────────┘
```

**Y dónde se parte en dos.** «Que puedan hacer todo lo que quieran» incluye el odontograma, y ahí
aparece la costura regulatoria de 5.6:

```
   ctx: dental_operacion              ctx: dental_clinico
   ─────────────────────              ───────────────────
   agenda                             odontograma
   prestaciones realizadas            diagnósticos
   altas GES                          indicaciones
                                      historia del paciente

   dato agregable                     DATO SENSIBLE
   se queda en la plataforma          Ley 20.584 · 21.719
                                      validez médico-legal
                                      → despliegue aparte
```

```
   ┌──────────────────┐        ┌──────────────────────┐
   │   KRISHNA        │◄───────┤  KRISHNA Dental      │
   │   indicadores    │contrato│  clínico             │
   │   + operación    │  HTTP  │  dato de paciente    │
   └────────┬─────────┘        └──────────┬───────────┘
            └──────────────┬──────────────┘
                           ▼
                ┌─────────────────────┐
                │  NÚCLEO compartido  │
                │ identidad·unidades  │
                └─────────────────────┘
```

Un solo inicio de sesión, dos despliegues, dos regímenes. El usuario no ve la diferencia; el
auditor sí.

> **Advertencia de alcance.** «Todo lo que quieran» es la frase que convierte un módulo en un
> pantano. Un módulo dental necesita su propio alcance acotado, igual que KRISHNA acotó a cuatro
> familias de diez. La arquitectura permite crecer; no salva de crecer sin rumbo.

## 6. Estructura del repositorio

Repositorio **nuevo y separado** del de la tesis: el repo documental contiene resoluciones
exentas y convenios, y el informe exige que ningún dato institucional entre al repo de código.

```
krishna/
├── docker-compose.yml
├── README.md
├── .gitignore
├── backend/
│   ├── pyproject.toml
│   ├── src/krishna/
│   │   ├── comun/          tipos, errores, configuración
│   │   ├── almacen/        acceso a datos, SQL, repositorios
│   │   ├── ingesta/        lector REM, validador, cuarentena
│   │   ├── dominio/        catálogo, motor de cálculo, linaje, proyección
│   │   └── servicio/       FastAPI, auth, auditoría
│   ├── migraciones/        Alembic
│   └── tests/
├── frontend/
│   ├── package.json
│   └── src/
├── catalogo/               definiciones de indicadores en YAML, versionadas
└── datos/
    └── sinteticos/         generadores y juegos de prueba
```

**Convención de nombres:** los conceptos del dominio se escriben en español —`celda_origen`,
`linaje`, `medicion`, `definicion`, `corte`— porque son términos normativos con significado
preciso y traducirlos introduce ambigüedad. Lo genérico y técnico queda en inglés. Es coherente
con que todo el proyecto se escribe en español y con que quien mantendrá el sistema es un
profesional hispanohablante sin perfil técnico.

---

## 7. Alcance del esquema para I1

No se construyen las 22 entidades. Solo las que la primera rebanada vertical necesita para
cargar un libro, guardar celdas, calcular un indicador y consultar su linaje:

`establecimiento` · `periodo` · `serie_rem` · `seccion_rem` · `carga` · `celda_origen` ·
`definicion_indicador` · `componente_definicion` · `medicion` · `linaje_medicion`

Diez de veintidós. Las demás entran cuando su incremento las pida: metas y cortes en I2, roles y
auditoría en I2 e I3, compromisos de gestión en I3.

---

## 8. Qué falta verificar, y lo que quedó distinto

Revisado el 9 de diciembre de 2026 contra el código de la v0.1.60.

**Lo que ya se sabe.** KRISHNA corre en contenedores en parra, el servidor de la universidad
(`docs/DESPLIEGUE-PARRA.md`): Rocky Linux 9.8, Podman 5.8 sin root y sin permisos de
administrador, y una cuota de 8 GB blandos. En el Mac se programa con Podman y no con Docker
Desktop. El backend se instala con `pip`; las versiones exactas, las que usan el CI y la imagen
de parra, están en `backend/requisitos.lock`. `uv` no se usa.

**Lo que falta verificar.** El servidor del establecimiento, el de la Unidad TIC, que es donde
el informe exige que vivan los datos reales: sus características efectivas, si puede ejecutar
contenedores, y las dos condiciones de puesta en marcha de la sección 4, respaldos y mantención.
Parra prueba que KRISHNA anda en contenedores sin root; de ese equipo no dice nada.

**Lo que se construyó distinto de lo que dicen las demás secciones:**

- **El acceso a datos** (sección 1). Todo el SQL del código de KRISHNA (`backend/src/krishna`)
  vive en `almacen` y está escrito a mano: el que corren el servicio y los comandos de terminal,
  como texto fijo con parámetros (`text()` de SQLAlchemy), y el que el simulacro de los respaldos
  le pasa a psql, en `almacen/respaldos.py`. Las migraciones tienen el suyo. El motor de cálculo
  no tiene SQL.
- **Podman en vez de Docker** (secciones 1, 4 y 6). `compose.yaml` —no `docker-compose.yml`—,
  en la raíz, levanta tres cajas en parra: la base, el servicio y la pantalla. En el Mac,
  Podman corre solo PostgreSQL; el servicio y la pantalla se levantan directo (`README.md`).
- **Dónde se almacena** (sección 4). El sistema vive en parra y no en el servidor del
  establecimiento, y se entra desde internet: por HTTPS y, sin cifrar, por la 8006. Cada
  despliegue respalda la base y los libros y prueba el respaldo, pero en el mismo servidor.
- **Los respaldos** (sección 4). Los hace `backend/src/krishna/comandos/respaldos.py`, una
  herramienta completa y aparte de los otros comandos. No abre la base ni usa la red: corre en
  una caja sin red, recibe el `pg_dump` por la entrada, copia los libros y, en el simulacro de
  cada despliegue, revisa que la base restaurada y cada libro vuelvan enteros. De los demás
  paquetes usa solo `almacen/respaldos.py`, el SQL que el simulacro le pasa a psql.
- **Los esquemas** (secciones 2 y 3). Son `nucleo` —establecimientos, períodos, usuarios,
  sesiones, la bitácora y la población—, `cruda`, `curada` e `indicadores`. No hay esquema
  `servicio` ni vistas materializadas: hay vistas comunes, como
  `indicadores.medicion_a_la_vista`, y el paso 5 del pipeline, la publicación, no existe.
- **La capa cruda no es inmutable** (secciones 2 y 3). El libro que llega por la pantalla sí:
  se guarda tal como llegó en el volumen de los libros, con su huella SHA-256, que es única, y
  no se modifica. Lo que cambia es la fila de su carga en `cruda.carga`: el estado —recibida,
  procesando, validada, en cuarentena, rechazada o sin validar—, cuándo se procesó, el motivo de
  un rechazo y la marca de archivo. Un libro archivado también se puede eliminar: su archivo sale
  del volumen, y queda un registro en `cruda.carga_eliminada` (sección 2).
- **Las tablas de la sección 3** son el boceto de agosto. Las reales salen de las 45
  migraciones de `backend/migraciones/versions/`. Por ejemplo, `cruda.carga` apunta al
  establecimiento, a la serie y al período con claves foráneas, y anota con su nombre a quien
  cargó el libro, no con un id; `curada.celda_origen` apunta a su sección en vez de guardar la
  hoja y la sección como texto, y guarda también la etiqueta de la fila y la ruta del
  encabezado.
- **Ningún módulo se extrajo a un servicio propio** (sección 5.2). Es una sola aplicación.
- **El alcance** (secciones 5.5 y 5.9). El 29 de octubre de 2026 se redujo a una familia,
  IAAPS: COMGES, Metas Sanitarias y PRAPS quedan como trabajo futuro
  (`docs/TRABAJO-FUTURO.md`). KRISHNA no acotó a cuatro familias, sino a una, y la prueba que
  proponía la sección 5.5, sumar tres familias sin tocar el motor, no se hizo.
- **Los puertos** (sección 5.3, ya corregida). Son `FuenteDeCasillas` y `Correo`; no hay
  puertos de repositorio. `LibroREM` cumple el de la fuente, y una prueba revisa lo que promete
  contra los dos adaptadores.
- **Las entradas** (sección 5.3). Tres reglas de negocio no las revisan los casos de uso de
  `servicio`, sino sus entradas:
  - que el motivo de un recálculo no venga vacío (RN3) lo revisan la ruta y
    `comandos/recalcular.py`; `recalcular_carga` lo recibe como venga, y la base solo exige
    que exista;
  - que el libro original quede guardado (RN4) lo hace la ruta de subida, que lo copia al
    volumen de los libros; la carga por terminal anota dónde está el archivo en el computador
    de quien lo cargó;
  - el alcance por unidad (RN7) lo revisan las rutas, con `servicio/alcance.py`; los comandos
    no tienen unidad.

  La carga por terminal (`cargar_libro`) y el recálculo (`recalcular_carga`) tampoco toman el
  candado del procesador. Por eso la terminal no se usa con el servicio corriendo contra la
  misma base, y si un recálculo choca con la cola, la ruta puede responder 500.
- **Los indicadores que juntan dos series** (sección 5.3, que pone todo el cálculo en el
  motor). En 2026 son cinco: IAAPS-6.1.A, 7, 9.1, 9.2 y 9.3. Juntan la serie A, que se suma
  mes a mes, con la P, que es una foto: cuenta personas a una fecha y no se suma
  (`se_suma: false` en `catalogo/series/p-2026.yaml`). Parte de su regla vive en
  `servicio/cargas.py`, en `_termino` y `calcular_cruzadas`: de qué libro sale cada parte, cómo
  se lleva la foto mes a mes y qué pasa si falta un libro. Son dos funciones largas, con una
  complejidad ciclomática de 14 y 16 según la regla C901 de ruff. Si falta un libro, o en uno
  de ellos la sección o sus casillas, la medición no calculable se arma ahí mismo, sin
  `motor.calcular`. Qué serie es una foto se pregunta en SQL en `almacen/catalogo.py` y
  `almacen/consultas.py`, y en Python en `servicio/cargas.py`. El armado solo se prueba con
  base, en `backend/tests/test_dos_series_en_la_base.py`, que el CI corre; las piezas del
  núcleo que usa, como `foto_del_mes`, se prueban sin base en `backend/tests/test_dos_series.py`.
- **Los errores y `comun`** (sección 5.4, ya corregida). No son los que dibujó el diseño de
  agosto: los errores del negocio tienen una sola raíz, `ErrorDeDominio`, y `comun` no tiene
  configuración ni los tipos `Corte` y `Serie`.
- **La estructura** (sección 6). Se sumaron `salida/` —correos, planillas y código QR— y
  `comandos/`. El informe de la tesis vive en `informe/`, y los formatos REM en blanco, en
  `formatos-rem/`. Los libros sintéticos los arma `backend/herramientas/datos_sinteticos.py` en
  `backend/datos/`; git no los sube. El repositorio guarda, eso sí, las metas IAAPS 2026 del
  CESFAM (`catalogo/metas/`), copiadas del oficio del Servicio de Salud que las fija.
- **La configuración** (sección 6, que la pone en `comun`). No hay un módulo de configuración:
  las variables `KRISHNA_*` las leen siete módulos de cuatro paquetes —`almacen/conexion.py`,
  `comandos/catalogo.py`, `comandos/firma.py`, `salida/correo.py`, `servicio/acceso.py`,
  `servicio/cifrado.py` y `servicio/principal.py`—. Lo vigila
  `backend/tests/test_variables_de_entorno.py`: cada variable que lee el código tiene que
  llegarle al servicio por `compose.yaml`, salvo tres que en parra no tienen que llegarle
  (`KRISHNA_CORREO_CARPETA`, `KRISHNA_DOCUMENTACION` y `KRISHNA_QUIEN`).

**Lo que se sabe del código y no se cambió:**

- **El libro que vale en un mes.** Los indicadores de una sola serie usan la medición del
  último libro procesado o recalculado; los que juntan dos series, el último libro subido de
  los ya procesados (`libros_a_la_vista`, en `almacen/repositorios.py`). Solo difieren si se
  reintenta o se recalcula un libro viejo cuando ya hay uno nuevo del mismo mes.
- **El detalle de un libro.** `GET /libros/{id}` lista las mediciones calculadas con casillas
  de ese libro (`mediciones_de_la_carga`, en `almacen/repositorios.py`): también las que ya se
  reemplazaron, y las de los indicadores que juntan dos series, una por cada mes en que entra
  el libro, sin decir de qué mes es cada una. Ninguna prueba revisa esa respuesta.
- **La vista `indicadores.medicion_a_la_vista`** tiene 15 columnas, y la tabla
  `indicadores.medicion`, 19. La vista se creó una sola vez, con `m.*` (migración
  `c5e2a9b7d813`), y PostgreSQL fija sus columnas al crearla: no tiene
  `registro_de_plantilla_id`, `codigo`, `anio_normativo` ni `es_primera`, que llegaron
  después. Las cinco consultas que la leen, en `almacen/consultas.py`, usan solo las 15; una
  que pidiera `m.codigo` fallaría. Recrearla exige una migración nueva.
- **Restricciones que la base no exige.** Dependen de que las cumpla el código que escribe en
  esas tablas:
  - que una medición salga de una carga o de un registro de plantilla, y de uno solo;
  - que `medicion.corte` vaya de 1 a 4;
  - que la versión de la definición de una medición sea la de su definición: la pone el código
    que la anota;
  - que el código y la definición de un registro de plantilla se correspondan, con una foránea
    compuesta como la que tiene la medición;
  - que la fuente de la población inscrita validada y la de una meta no sean solo espacios;
  - un rango para el año de un compromiso;
  - que `reemplaza_a` apunte a una medición del mismo indicador, establecimiento y mes.

  Y `nucleo.establecimiento` conserva los `DEFAULT` de dos columnas que agregó la migración
  `cb40bb35e0b6`: `tipo_dependencia` vale `'servicio_salud'`, y `administrador`,
  `'Servicio de Salud Nuble'`. Un establecimiento creado sin esos datos queda con ellos,
  aunque dependa de una municipalidad.
- **El diccionario de datos.** El anexo del informe que describe cada tabla
  (`informe/anexos/diccionario-de-datos.tex`) lo escribió un programa que leía el catálogo de
  PostgreSQL de una base migrada hasta la `b5d9e3a7c214`, con las descripciones en un archivo
  aparte. Ni el programa ni ese archivo están en el repositorio:
  `backend/herramientas/diccionario.py` es otra cosa, el diccionario de una familia para
  validarla con su referente. La `b5d9e3a7c214` sigue siendo la última migración; una nueva
  dejaría atrasado el anexo.
- **El tamaño de `principal.py` y `cargas.py`.** Son los dos archivos más grandes del backend.
  `servicio/principal.py` tiene 1376 líneas: las 50 rutas, sus 13 modelos de Pydantic, la
  sesión, los permisos y la traducción de cada error a HTTP. `servicio/cargas.py` tiene 1066:
  guardar, validar y calcular un libro, la cola, el recálculo, el archivo y los indicadores que
  juntan dos series.
- **El tipado.** Las anotaciones de tipos son desiguales, y nada las revisa: ni
  `backend/pyproject.toml` ni el CI corren mypy o pyright. Entre las funciones públicas de
  módulo —sin contar los métodos de las clases ni las que llevan decorador—, las que tienen
  todas sus anotaciones son 44 de 60 en `dominio`, 3 de 18 en `ingesta`, 1 de 4 en `salida`,
  1 de 96 en `servicio`, 0 de 2 en `comun`, 0 de 139 en `almacen` y 0 de 41 en `comandos`.
  Ninguna de las 50 rutas anota lo que devuelve.
- **Código que solo usan las pruebas.** `comun/tipos.py`, con `Periodo`, `ReferenciaCelda` y
  `CeldaResuelta`, solo lo usa `backend/tests/test_tipos.py`; se queda mientras el informe lo
  nombre como módulo M03. También `indice_del_anio`, en `servicio/indice.py`, y el parámetro
  `codigo` de `mediciones_vigentes`, en `almacen/consultas.py`. Cada uno lo dice en su
  comentario.

Lo que queda por hacer con varios de estos puntos está en `docs/TRABAJO-FUTURO.md`.
