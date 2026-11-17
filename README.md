# KRISHNA

**Plataforma de gestión para la atención primaria de salud**
CESFAM Violeta Parra de Chillán

Transforma los Resúmenes Estadísticos Mensuales (REM) en indicadores de gestión
verificables y **trazables hasta la celda de origen** del formulario.

```
Libros Excel (REM)  →  almacenamiento  →  validación  →  cálculo  →  dashboard
```

## Documentación

| Documento | Qué contiene |
|---|---|
| [`docs/VISION-PLATAFORMA.md`](docs/VISION-PLATAFORMA.md) | La idea completa en diagramas. **Empezar por aquí** |
| [`docs/ESQUEMA-FUNCIONAL-CESFAM.md`](docs/ESQUEMA-FUNCIONAL-CESFAM.md) | Las 101 funciones de un CESFAM y quién las cubre hoy |
| [`docs/STACK-Y-ARQUITECTURA.md`](docs/STACK-Y-ARQUITECTURA.md) | El diseño técnico de agosto de 2026 —stack, base de datos, warehouse y arquitectura— y lo que quedó distinto al construirlo |
| [`docs/DISENO-INTERFAZ-brief.md`](docs/DISENO-INTERFAZ-brief.md) | Brief de diseño de la interfaz |
| [`docs/TEMAS.md`](docs/TEMAS.md) | Los cinco temas de la pantalla: sus colores, su fondo y lo que no cambia de uno a otro |
| [`docs/DESPLIEGUE-PARRA.md`](docs/DESPLIEGUE-PARRA.md) | Dónde vive el sistema y cómo se despliega solo |
| [`docs/SEGURIDAD-DE-LA-AUTENTICACION.md`](docs/SEGURIDAD-DE-LA-AUTENTICACION.md) | Cómo se entra: la contraseña por un enlace al correo, los dos pasos con una app, por qué se eligió así y qué falta |
| [`docs/SEGURIDAD-CONTRA-INYECCION-SQL.md`](docs/SEGURIDAD-CONTRA-INYECCION-SQL.md) | La defensa contra la inyección de SQL en banda, a ciegas y fuera de banda: qué se encontró, qué se cambió y cómo se comprobó |
| [`docs/DEMOSTRACION-I2.md`](docs/DEMOSTRACION-I2.md) | Guion y acta de la demostración del incremento 2 ante Dirección |
| [`docs/TRABAJO-FUTURO.md`](docs/TRABAJO-FUTURO.md) | Lo que queda fuera de la tesis —COMGES, Metas Sanitarias, PRAPS y los cuatro indicadores de IAAPS que no se calculan— y lo que ya se sabe para retomarlo |
| [`docs/REVISION-COMPLETA.md`](docs/REVISION-COMPLETA.md) | La revisión de punta a punta: tiempos, la prueba que recorre todos los roles y lo que se arregló en pantalla |
| [`docs/INFRAESTRUCTURA.md`](docs/INFRAESTRUCTURA.md) | Entorno de demostración anterior, con túnel |
| [`docs/NOMBRE-DEL-SISTEMA.md`](docs/NOMBRE-DEL-SISTEMA.md) | Justificación del nombre |

## Dónde corre

El sistema vive en el servidor **parra** de la universidad y se entra por
**https://parra.chillan.ubiobio.cl/cvp/**. Ahí se consultan los indicadores y se cargan
los libros REM, sin instalar nada. También se llega por
`http://parra.chillan.ubiobio.cl:8006`, directo y sin cifrar. El detalle está en
[`docs/DESPLIEGUE-PARRA.md`](docs/DESPLIEGUE-PARRA.md).

**Cada push a `develop` se prueba y se despliega solo**: `.github/workflows/ci.yml` corre
las pruebas y `.github/workflows/cd.yml` actualiza parra, migraciones incluidas, desde un
runner instalado allá. Nadie despliega a mano.

## Requisitos para programar

- Python 3.14 o superior
- Node 24 o superior
- Podman

## Levantar el entorno de desarrollo

**1 · El entorno de Python**

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

> El entorno virtual **no se copia entre carpetas ni entre máquinas**: guarda
> rutas absolutas adentro. Cada quien crea el suyo donde va a trabajar.

**2 · La base de pruebas**

Las pruebas necesitan un PostgreSQL propio, que se puede tirar y volver a crear. Nunca
se prueba contra la base de parra:

```bash
podman run -d --name krishna-pruebas \
  -e POSTGRES_DB=krishna_prueba \
  -e POSTGRES_USER=krishna \
  -e POSTGRES_PASSWORD=krishna_prueba \
  -p 127.0.0.1:5433:5432 \
  postgres:16
```

**3 · La conexión**

Crear `backend/.env` — este archivo nunca entra al repositorio:

```
KRISHNA_BD_PRUEBA_URL=postgresql+psycopg://krishna:krishna_prueba@localhost:5433/krishna_prueba
```

El nombre de la base **tiene que terminar en `_prueba`** o las pruebas se niegan a
correr. El esquema lo aplican ellas mismas con las migraciones.

**4 · El servicio**

La pantalla le pide los datos al servicio, en `127.0.0.1:8000`. El servicio usa una base
propia, aparte de la de pruebas, en el mismo Podman:

```bash
podman exec krishna-pruebas psql -U krishna -d krishna_prueba -c "CREATE DATABASE krishna_local"
```

Su dirección va en `backend/.env`, al lado de la de pruebas:

```
KRISHNA_BD_URL=postgresql+psycopg://krishna:krishna_prueba@localhost:5433/krishna_local
```

La primera vez se arma el esquema, se crea el establecimiento de los libros de prueba —su
código DEIS es ficticio, 123456—, se carga el catálogo y se crea un usuario:

```bash
cd backend
.venv/bin/alembic upgrade head
podman exec krishna-pruebas psql -U krishna -d krishna_local -c "INSERT INTO nucleo.establecimiento (codigo_deis, nombre, servicio_salud) VALUES ('123456', 'CESFAM de prueba', 'Servicio de Salud de prueba')"
.venv/bin/python -m krishna.comandos.catalogo
.venv/bin/python -m krishna.comandos.usuarios crear USUARIO --rol administrador --nombre "NOMBRE" --correo CORREO
```

El catálogo avisa que no guardó las metas del CESFAM: son del establecimiento real, que en
esta base no existe. Para probar, se ponen en la pantalla «Metas».

El usuario no tiene contraseña todavía. Como en el Mac KRISHNA no manda correos, el
comando muestra el enlace para ponerla: se abre en el navegador con la pantalla andando.
Ahí también se configura la app de autenticación, escaneando el código QR con el teléfono,
y desde ahí se entra con la contraseña y el código de la app.
Para probar «¿Olvidaste tu contraseña?», agrega `KRISHNA_CORREO_CARPETA=datos/correos` a
`backend/.env`: cada correo queda ahí como un archivo `.eml`, que se abre con cualquier
lector de correo y que git no sube.

Y después, cada vez que se programa. Los libros que llegan por la pantalla se guardan en
`KRISHNA_LIBROS`; sin esa variable van a `/libros`, la carpeta de parra, que en un Mac no
se puede escribir:

```bash
cd backend
KRISHNA_LIBROS=datos/libros .venv/bin/uvicorn krishna.servicio.principal:app --port 8000
```

**5 · La pantalla**

```bash
cd frontend
npm install
npm run dev
```

## Correr las pruebas

```bash
cd backend
.venv/bin/python -m pytest -q
```

Las pruebas del núcleo **no necesitan base de datos**: el motor de cálculo recibe los
datos, no va a buscarlos. Por eso corren en milésimas. Las demás se saltan solas si la
base de pruebas no está levantada.

Antes de las pruebas, el CI revisa el backend con `ruff` y las versiones fijadas con
`pip-audit`. Lo mismo, a mano:

```bash
cd backend
.venv/bin/ruff check src tests
```

`tests/test_punta_a_punta.py` recorre el sistema entero, rol por rol: desde que se sube
un libro hasta que la bitácora dice quién hizo cada cosa. Si algo deja de conectarse con
lo demás, falla ahí.

## Medir los tiempos

RNF01 pide el cuadro síntesis en menos de 3 segundos en el percentil 95. La herramienta
entra como un usuario, pide cada pantalla principal 30 veces y dice la mediana, el
percentil 95 y la más lenta. La contraseña la pide sin mostrarla:

```bash
cd backend
.venv/bin/python herramientas/medir_tiempos.py
.venv/bin/python herramientas/medir_tiempos.py http://parra.chillan.ubiobio.cl:8006/api aortiz
```

Sin nada mide el servicio local, como `aortiz`. Lo que vale es lo que se mide en parra.

Las versiones exactas de lo que instala el backend están en `backend/requisitos.lock`. El
archivo mismo dice cómo regenerarlo.

## Datos para probar

El generador arma un libro REM de un mes con cifras inventadas, sobre el formato en
blanco de su año. Sin año, 2026; también hay formato de 2025. Sin serie, arma uno de la
serie A; con `P`, uno de la serie P, que se informa solo a junio y a diciembre y hoy
tiene formato de 2026:

```bash
cd backend
.venv/bin/python herramientas/datos_sinteticos.py junio
.venv/bin/python herramientas/datos_sinteticos.py junio 2025
.venv/bin/python herramientas/datos_sinteticos.py junio 2026 P
```

El archivo queda en `backend/datos/` y se sube arrastrándolo en la pantalla
«Libros REM», que acepta varios de una vez. Subirlo lo guarda; el servicio lo procesa
después, de a uno, y la misma pantalla muestra en qué va cada uno.

Por terminal, el libro se guarda y se procesa en el momento:

```bash
cd backend
.venv/bin/python -m krishna.comandos.cargar datos/SA_2026_06_sintetico.xlsm
```

## El catálogo

Qué mide cada indicador y de qué celdas del REM sale está escrito en `catalogo/`, no
en la base. Para agregar un indicador se edita un archivo, no se escribe una
migración.

Mientras se escribe una receta, para revisarla sin levantar nada:

```bash
cd backend
.venv/bin/python -m krishna.comandos.catalogo --revisar
```

Para cargarla a la base:

```bash
cd backend
.venv/bin/python -m krishna.comandos.catalogo
```

Cargar dos veces lo mismo no cambia nada la segunda vez, así que el despliegue lo
corre siempre. Cambiar lo que altera el número —el factor, de dónde sale el
denominador, las partes del numerador— guarda una **versión nueva** y deja intacta la
anterior, porque las mediciones ya calculadas apuntan a ella (RN2). Arreglar cómo está
escrito un enunciado se corrige donde está: el número es el mismo.

Una receta puede pedir varias columnas en una lista —las diecisiete edades de los
ingresos de salud mental—, restar una parte con `operador: resta` y dividir por los casos
que se esperan según una prevalencia (`prevalencia`, o `prevalencia_por_tramo`). Si junta
partes de la serie A y de la P, KRISHNA la calcula mes por mes con la foto de la serie P
que rige en cada mes, y la vuelve a armar cuando llega, se archiva o se elimina
cualquiera de sus libros.

Un libro guarda solo las secciones que el catálogo pedía cuando se procesó. Si después
se agrega una sección, los libros que ya estaban no la tienen: hay que subirlos de nuevo.

Para validar una familia con su referente, el diccionario sale del mismo catálogo: una
planilla con cada indicador, de qué casillas lo calcula KRISHNA, su unidad propuesta y
las dudas abiertas, con columnas para marcar si está conforme. Sin nada, arma el de IAAPS
2026, y queda en `backend/datos/`:

```bash
cd backend
.venv/bin/python herramientas/diccionario.py
```

Las metas de cada establecimiento están en `catalogo/metas/`, copiadas del oficio que
las fija, pero también se pueden poner desde la pantalla «Metas» cuando llega un oficio
nuevo. Una meta puesta a mano no la pisa el catálogo: desde ese momento se cambia en la
pantalla, y cada cambio deja la anterior en el historial.

## Estructura

```
backend/
  src/krishna/
    comun/      tipos y errores compartidos
    dominio/    las reglas: catálogo, motor de cálculo, índice, síntesis, acceso y los puertos
    ingesta/    lector REM y validación
    almacen/    acceso a datos: todo el SQL
    servicio/   API y el paso a paso de una carga
    salida/     las planillas que se exportan, en Excel y en CSV, los correos y el código QR
    comandos/   los comandos de terminal: cargar, recalcular, catálogo, usuarios y respaldos
  migraciones/  Alembic
  herramientas/ datos sintéticos, diccionario, medir los tiempos, los atajos de parra y el runner
  tests/
catalogo/
  series/       dónde está cada tabla dentro de un formato del REM, uno por año
  indicadores/  la receta de cada indicador, por familia y año
  metas/        lo que un oficio le exige a un establecimiento en cada indicador
formatos-rem/   los formatos REM en blanco que publica el DEIS, uno por año
frontend/
  src/
    datos/      tipos del servicio y las llamadas
    navegacion/ las rutas y la dirección del navegador
    pantallas/  la entrada, el inicio y una por piso del recorrido —portada, familia, indicador, mes—, más el cuadro síntesis, el índice, libros, compromisos, metas, población, plantillas y auditoría
    partes/     lo compartido: la barra de arriba, el encabezado, los filtros y los gráficos
    estilos/    una hoja por pantalla, más la de los gráficos, la del diseño oscuro y las de los temas
    temas/      la lista de temas; sus videos de fondo están en imagenes/
docs/           documentación del proyecto
```

**La regla que sostiene todo:** `dominio` solo importa a `comun`, y los demás importan a
`dominio`, nunca al revés. Si el motor de cálculo alguna vez menciona Excel o PostgreSQL, se
rompió.

## Cómo se trabaja con git

```
   develop    la rama por defecto: lo que se fusiona aquí se prueba y se despliega en parra
   main       quedó en la v0.1.1, del 19 de septiembre de 2026, y no se despliega

   feature/   funcionalidad nueva
   fix/       corrección
   chore/     mantenimiento
   docs/      documentación
```

Las ramas de trabajo salen de `develop` y vuelven por pull request. El CI prueba cada pull
request; al fusionarlo, prueba `develop` de nuevo y, si pasa, el CD la despliega en parra.
Ningún flujo mira `main`: un pull request hacia ella ni siquiera corre las pruebas. Qué
hacer con `main` —ponerla al día con `develop`, o borrarla— está por decidir.

```bash
git checkout develop && git pull
git checkout -b feature/lector-serie-a
# ... trabajas ...
git push -u origin feature/lector-serie-a
gh pr create --base develop
```

## Advertencia sobre los datos

Este repositorio **no contiene ni debe contener datos institucionales**. Los libros
REM reales, las cargas y cualquier archivo con información del establecimiento
están excluidos en `.gitignore`.

Todo el desarrollo opera sobre **datos sintéticos** construidos con el esquema real.
Eso prueba que el flujo funciona, no que el resultado sea correcto respecto de la
realidad del establecimiento — lo segundo solo lo prueba el contraste contra el
cálculo manual del referente.

> Lo que entra al historial de git se queda ahí aunque después se borre. Si alguna
> vez se cuela un archivo con datos de personas, hay que reescribir el historial
> antes de que alguien más lo clone.
