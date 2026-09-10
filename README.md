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
| [`docs/STACK-Y-ARQUITECTURA.md`](docs/STACK-Y-ARQUITECTURA.md) | Stack, base de datos, warehouse y arquitectura |
| [`docs/DISENO-INTERFAZ-brief.md`](docs/DISENO-INTERFAZ-brief.md) | Brief de diseño de la interfaz |
| [`docs/INFRAESTRUCTURA.md`](docs/INFRAESTRUCTURA.md) | Servidor, dominio, túnel y servicios |
| [`docs/NOMBRE-DEL-SISTEMA.md`](docs/NOMBRE-DEL-SISTEMA.md) | Justificación del nombre |

## Requisitos

- Python 3.12 o superior
- Podman

## Levantar el entorno

**1 · La base de datos**

```bash
podman run -d --name krishna-db \
  -e POSTGRES_DB=krishna \
  -e POSTGRES_USER=krishna \
  -e POSTGRES_PASSWORD=krishna_dev \
  -p 5432:5432 \
  postgres:16
```

**2 · El entorno de Python**

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

> El entorno virtual **no se copia entre carpetas ni entre máquinas**: guarda
> rutas absolutas adentro. Cada quien crea el suyo donde va a trabajar.

**3 · La conexión**

Crear `backend/.env` — este archivo nunca entra al repositorio:

```
KRISHNA_BD_URL=postgresql+psycopg://krishna:krishna_dev@localhost:5432/krishna
```

En el servidor esa misma variable la entrega systemd o el contenedor. El código
no sabe a qué base se conecta: se lo pregunta al entorno donde corre.

**4 · Aplicar el esquema**

```bash
cd backend
export $(grep -v '^#' .env | xargs)
.venv/bin/alembic upgrade head
```

## Correr las pruebas

```bash
cd backend
.venv/bin/python -m pytest tests/ -q
```

Las pruebas del núcleo **no necesitan base de datos**: el motor de cálculo recibe
los datos, no va a buscarlos. Por eso corren en milésimas.

## Estructura

```
backend/
  src/krishna/
    comun/      tipos y errores compartidos
    dominio/    catálogo, motor de cálculo, linaje
    ingesta/    lector REM y validación
    almacen/    acceso a datos
    servicio/   API
  migraciones/  Alembic
  tests/
docs/           documentación del proyecto
```

**La regla que sostiene todo:** `dominio` no importa a nadie; todos importan a
`dominio`. Si el motor de cálculo alguna vez menciona Excel o PostgreSQL, se rompió.

## Cómo se trabaja con git

```
   main       producción
   develop    desarrollo — la rama por defecto

   feature/   funcionalidad nueva
   fix/       corrección
   chore/     mantenimiento
   docs/      documentación
```

Las ramas de trabajo salen de `develop` y vuelven por pull request. A `main` solo
llega lo que ya está probado en `develop`.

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
