# KRISHNA — Plataforma de Gobernanza de Indicadores para la APS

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
| [`docs/REVISION-COMPLETA.md`](docs/REVISION-COMPLETA.md) | La revisión de punta a punta de octubre de 2026: tiempos, la prueba que recorre todos los roles y lo que se arregló en pantalla |
| [`docs/REVISION-PARA-PRESENTAR.md`](docs/REVISION-PARA-PRESENTAR.md) | La revisión del código antes de presentarlo, de diciembre de 2026: cómo se revisó, qué se encontró, qué se cambió y qué queda |
| [`docs/INFRAESTRUCTURA.md`](docs/INFRAESTRUCTURA.md) | Entorno de demostración anterior, con túnel |
| [`docs/NOMBRE-DEL-SISTEMA.md`](docs/NOMBRE-DEL-SISTEMA.md) | Justificación del nombre |

## Dónde corre

El sistema vive en el servidor **parra** de la universidad y se entra por
**https://parra.chillan.ubiobio.cl/cvp/**. Ahí se consultan los indicadores y se cargan
los libros REM, sin instalar nada. También se llega por
`http://parra.chillan.ubiobio.cl:8006`, directo y sin cifrar. El detalle está en
[`docs/DESPLIEGUE-PARRA.md`](docs/DESPLIEGUE-PARRA.md).

**Cada push a `develop` se prueba y se despliega solo**, aunque cambie solo un documento o
el informe: `.github/workflows/ci.yml` corre las pruebas y, si pasan,
`.github/workflows/cd.yml` actualiza parra, migraciones incluidas, desde un runner instalado
allá. Nadie despliega a mano, salvo en los dos casos de la sección 6 de
[`docs/DESPLIEGUE-PARRA.md`](docs/DESPLIEGUE-PARRA.md): cuando el runner no puede, o cuando el
CI queda en rojo por un aviso de una dependencia que no llega a parra y urge desplegar. Para
eso está el atajo `desplegar-krishna` (`backend/herramientas/atajos.sh`), que corre en parra
los mismos pasos del CD con lo último de `develop`. No espera las pruebas: se usa solo cuando
las de ese commit ya pasaron.

## Requisitos para programar

- Python 3.14: el del CI y el de la imagen de parra. `backend/pyproject.toml` admite desde
  la 3.12, pero solo la 3.14 se prueba.
- Node 24: el del CI y el del armado de la pantalla.
- Podman.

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
datos, no va a buscarlos. Por eso corren en milésimas. Las que sí la usan se saltan solas
si la base de pruebas no está levantada, pero solo fuera del CI: allá la corrida termina
con error, para que no quede en verde sin haberlas corrido.

La suite corre **de a una por servidor de PostgreSQL**. Dos corridas a la vez se estorban:
en una misma base, el procesador de libros sale sin procesar nada si la otra tiene su
candado; y aunque cada una use su propia base, `tests/test_inyeccion_sql.py` le cambia la
clave al rol `krishna_servicio`, que es de todo el servidor.

`tests/test_punta_a_punta.py` recorre el sistema entero, rol por rol: desde que se sube
un libro hasta que la bitácora dice quién hizo cada cosa. Si algo deja de conectarse con
lo demás, falla ahí.

La cobertura que cita el informe, en el capítulo de pruebas y en el anexo E, se midió con
coverage.py 7.17, con ramas, sobre las 827 pruebas del commit `b445c19` y con la base de
pruebas levantada. Sin la base, las pruebas que la usan se saltan y la cifra baja. coverage
no está entre las dependencias del proyecto, y el CI no la mide; se instala aparte:

```bash
cd backend
.venv/bin/pip install 'coverage==7.17.*'
.venv/bin/python -m coverage run --branch --source=src/krishna -m pytest -q
.venv/bin/python -m coverage report
```

### El CI

`.github/workflows/ci.yml` corre todo en un solo trabajo, en este orden:

1. `ruff check src tests`, sobre el backend;
2. las pruebas del backend, contra un PostgreSQL desechable;
3. `pip-audit`, sobre las versiones fijadas en `backend/requisitos.lock`;
4. en `frontend/`: `npm ci`, `npm audit --audit-level=high`, `npx oxlint src` y
   `npm run build`.

Si un paso falla, los siguientes no corren, el CI queda en rojo y parra no se actualiza.
Lo mismo, a mano, sin las auditorías:

```bash
cd backend
.venv/bin/ruff check src tests
cd ../frontend
npx oxlint src
npm run build
```

Las dos auditorías miran los avisos de seguridad publicados, no el código. Un aviso nuevo
sobre una versión fijada —en la pantalla, uno de gravedad alta o crítica— hace fallar el CI
aunque el commit cambie solo un documento, y entonces el CD no corre. `npm audit` revisa
también lo que solo se usa para armar la pantalla, como Vite. Como van después de las pruebas
del backend, el aviso aparece al final de la corrida. Qué hacer está en la sección 6 de
[`docs/DESPLIEGUE-PARRA.md`](docs/DESPLIEGUE-PARRA.md). Si hay una versión corregida, se sube
en un PR: en `backend/requisitos.lock`, que dice cómo regenerarlo, o en
`frontend/package-lock.json`. Si no la hay, se espera: cuando salga, se sube igual; si antes
se retira el aviso, basta relanzar el CI del último commit de `develop`.

**SonarCloud** revisa el repositorio por su cuenta, con su análisis automático: no es un
paso del CI, no decide el despliegue y no recibe la cobertura, que el CI no mide. Si marca
el HMAC-SHA1 de `backend/src/krishna/dominio/dos_pasos.py`, es un falso positivo: es el
TOTP del RFC 6238, el que esperan las apps de autenticación, y las colisiones de SHA-1 no
afectan a un HMAC.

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

Por terminal, el libro se guarda y se procesa en el momento. Es para programar, contra la
base local:

```bash
cd backend
.venv/bin/python -m krishna.comandos.cargar datos/SA_2026_06_sintetico.xlsm
```

No hace lo mismo que la pantalla:

- **No copia el libro** a la carpeta de los libros: la carga anota dónde está el archivo en
  el computador de quien lo cargó. Por eso los respaldos de parra no lo tienen.
- **No espera la cola ni toma su candado.** No se usa con el servicio corriendo contra la
  misma base: si la cola toma esa carga a la vez, queda rechazada.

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
    comun/      los errores del negocio, y la fecha y la hora de Chile
    dominio/    las reglas: catálogo, motor de cálculo, índice, síntesis, acceso y los puertos
    ingesta/    el lector del REM, la validación y el lector del catálogo
    almacen/    acceso a datos: todo el SQL
    servicio/   la API (principal.py) y los casos de uso, que usan también los comandos
    salida/     las planillas que se exportan, en Excel y en CSV, los correos y el código QR
    comandos/   los comandos de terminal: cargar, recalcular, catálogo y usuarios, sobre los
                casos de uso; y respaldos, una herramienta completa aparte, que no abre la base
  migraciones/  Alembic
  herramientas/ datos sintéticos, diccionario, medir los tiempos, los atajos de parra y el runner
  tests/
catalogo/
  series/       dónde está cada tabla dentro de un formato del REM, uno por serie y año: la A
                de 2025, y la A y la P de 2026
  indicadores/  la receta de cada indicador, por familia y año
  metas/        lo que un oficio le exige a un establecimiento en cada indicador
formatos-rem/   los formatos REM en blanco que publica el DEIS: de 2025, la serie A; de 2026,
                las series A, P, BS y D. KRISHNA lee la A y la P
frontend/
  src/
    datos/      tipos del servicio y las llamadas
    navegacion/ las rutas y la dirección del navegador
    pantallas/  la entrada, el inicio y una por piso del recorrido —portada, familia, indicador, mes—, más el cuadro síntesis, el índice, libros, compromisos, metas, población, plantillas y auditoría
    partes/     lo compartido: la barra de arriba, el encabezado, los filtros y los gráficos
    estilos/    una hoja por pantalla, más la de los gráficos, la del diseño oscuro y las de los temas
    temas/      la lista de temas; sus videos de fondo están en imagenes/
informe/        el informe de la tesis, en LaTeX: ./build.sh lo compila con Tectonic y deja
                main.pdf, que git no sube
docs/           documentación del proyecto
```

**La regla que sostiene todo:** `dominio` solo importa a `comun`, y los demás importan a
`dominio`, nunca al revés. Si el motor de cálculo alguna vez menciona Excel o PostgreSQL, se
rompió. El dibujo de quién importa a quién está en la sección 5.3 de
[`docs/STACK-Y-ARQUITECTURA.md`](docs/STACK-Y-ARQUITECTURA.md).

## Cómo se trabaja con git

```
   develop    la rama por defecto: lo que se fusiona aquí se prueba y se despliega en parra
   main       quedó en la v0.1.1, del 19 de septiembre de 2026: no se prueba ni se despliega

   feature/   funcionalidad nueva
   fix/       corrección
   chore/     mantenimiento
   docs/      documentación
```

Las ramas de trabajo salen de `develop` y vuelven por pull request. El CI prueba cada pull
request; al fusionarlo, prueba `develop` de nuevo y, si pasa, el CD la despliega en parra.
Ningún flujo mira `main`: un pull request hacia ella ni siquiera corre las pruebas. Desde
la v0.1.1 no ha recibido nada, y todo lo que tiene está también en `develop`.

```bash
git checkout develop && git pull
git checkout -b feature/lector-serie-a
# ... trabajas ...
git push -u origin feature/lector-serie-a
gh pr create --base develop
```

## Advertencia sobre los datos

Este repositorio **no contiene ni debe contener datos de pacientes ni libros REM reales**.
Del CESFAM, el catálogo carga a la base dos cosas: sus metas IAAPS 2026, en
`catalogo/metas/`, copiadas del Ordinario N°255 del Servicio de Salud Ñuble, y la unidad de su
estructura interna que responde por cada indicador (`unidad_responsable`, en
`catalogo/indicadores/`). El informe (`informe/`) describe además el establecimiento con datos
que cita de sus fuentes: su código DEIS, su dirección, su población inscrita y su estructura
interna.

`.gitignore` deja fuera todo libro Excel (`*.xlsx` y `*.xlsm`), salvo los formatos en blanco
de `formatos-rem/`; también el `.env`, con las claves, y los correos `.eml` que KRISHNA deja
en una carpeta mientras se programa. Otros archivos con datos no los filtra: una planilla
exportada en CSV, por ejemplo, entraría al repositorio si se agrega.

Todo el desarrollo opera sobre **datos sintéticos** construidos con el esquema real.
Eso prueba que el flujo funciona, no que el resultado sea correcto respecto de la
realidad del establecimiento — lo segundo solo lo prueba el contraste contra el
cálculo manual del referente.

> Lo que entra al historial de git se queda ahí aunque después se borre. Si alguna
> vez se cuela un archivo con datos de personas, hay que reescribir el historial
> antes de que alguien más lo clone.
