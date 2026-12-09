# Demostración del incremento 2 ante Dirección

Guion y acta de la actividad A15: mostrar a Dirección que KRISHNA — Plataforma de
Gobernanza de Indicadores para la APS — calcula y proyecta la familia IAAPS por corte, y
que cada rol entra solo a lo suyo.

> **Es el acta del incremento 2, tal como se usó.** Para preparar una demostración hoy,
> los usuarios se crean con los atajos de la terminal —`crear-usuario`, `asignar-unidad` y los
> demás; `ayuda` los muestra— o con los comandos de
> [`DESPLIEGUE-PARRA.md`](DESPLIEGUE-PARRA.md), sección 5 («Usuarios»). Los de «Un usuario por
> rol», más abajo, son los de entonces: hoy `crear` pide `--correo`, los comandos llevan
> `--no-deps` para no bajar las cajas, y desde la v0.1.57 nadie entra sin la app de
> autenticación.

> **Todo opera sobre datos sintéticos.** La demostración prueba que el flujo funciona, no
> que las cifras sean las del CESFAM. Eso lo prueba el contraste contra el cálculo manual,
> en el incremento 4. Hay que decirlo al empezar.

---

## 1 · Qué hay que demostrar

El hito H2 de la carta Gantt: *IAAPS se calcula y proyecta por corte y se navega con
acceso por rol; demostrado ante Dirección*. En la reunión eso son seis cosas que se ven:

| | Qué se ve | Paso del guion |
|---|---|---|
| 1 | Los indicadores IAAPS calculados desde los libros REM, y los que no, diciendo por qué | 2 |
| 2 | Cada cifra lleva hasta las casillas del libro de las que salió | 3 |
| 3 | El índice por corte y el cuadro síntesis | 2 |
| 4 | La proyección al cierre del año, dicha como estimación | 4 |
| 5 | Un corte cerrado no cambia solo | 5 |
| 6 | Cada rol entra a lo suyo, y un referente ve solo su unidad | 6 |

Son las mismas seis filas del acta.

---

## 2 · Antes de la reunión

**Dos días antes**

1. **Que la pantalla se abra desde el CESFAM.** Abrir
   `http://parra.chillan.ubiobio.cl:8006` desde la red del establecimiento. Si la red
   bloquea la puerta 8006, la demostración va por el teléfono compartiendo internet.
2. **Un usuario por rol.** En parra (los comandos los corre quien administra):

   ```bash
   cd ~/krishna && podman compose run --rm servicio python -m krishna.comandos.usuarios crear demo.direccion --rol direccion --nombre "Dirección (demostración)"
   ```

   ```bash
   podman compose run --rm servicio python -m krishna.comandos.usuarios crear demo.gestion --rol gestion_estrategica --nombre "Gestión Estratégica (demostración)"
   ```

   ```bash
   podman compose run --rm servicio python -m krishna.comandos.usuarios crear demo.informacion --rol informacion_para_la_gestion --nombre "Información para la Gestión (demostración)"
   ```

   ```bash
   podman compose run --rm servicio python -m krishna.comandos.usuarios crear demo.referente --rol referente --nombre "Referente Curso de Vida (demostración)"
   ```

   ```bash
   podman compose run --rm servicio python -m krishna.comandos.usuarios unidad demo.referente "Curso de Vida"
   ```

   Contraseñas de demostración, que no se usen en ninguna otra parte: la pantalla viaja
   sin cifrar.

   > Así se hizo para el I2. Desde la v0.1.38, `crear` pide además `--correo` y no pide
   > contraseña: manda un enlace para ponerla (`docs/DESPLIEGUE-PARRA.md`, «Usuarios»).
3. **Los libros sintéticos.** En el Mac:

   ```bash
   cd backend
   for mes in enero febrero marzo abril mayo junio julio agosto septiembre; do .venv/bin/python herramientas/datos_sinteticos.py $mes; done
   .venv/bin/python herramientas/datos_sinteticos.py junio 2026 P
   for mes in enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre; do .venv/bin/python herramientas/datos_sinteticos.py $mes 2025; done
   .venv/bin/python herramientas/datos_sinteticos.py diciembre 2025
   ```

   Quedan en `backend/datos/`. Entrar como `demo.informacion` y arrastrarlos a «Libros
   REM», **todos menos diciembre de 2025**, que se sube en vivo en el paso 6. Los de 2025
   son para que la ficha compare años.
4. **La población.** En «Población», la total y la de sexo y edad de 2024 y de 2025, con
   el documento «Dato sintético para la demostración». Cada año se calcula con la
   población del año anterior: sin la de 2024, los de 2025 que dividen por la población
   no tienen cifra.
5. **Las plantillas.** Entrar como `demo.gestion` y anotar IAAPS-1, 2.1 y 2.2 de los
   cortes 1 a 3, en «Plantillas».
6. **No cerrar el corte 3.** Se cierra en vivo en el paso 5.

**El día antes:** recorrer el guion completo una vez, con reloj. Anotar qué indicador sale
«en riesgo» y cuál «en trayectoria» en la proyección: los números son inventados y cambian
con cada libro sintético.

---

## 3 · El guion (25 minutos)

Dos personas: una maneja la pantalla y la otra habla. Cada paso dice qué se hace, qué se
ve y la frase que importa.

### Paso 1 · Qué es KRISHNA (2 min)

Sin pantalla. El problema: hoy las cifras de los indicadores se arman a mano desde los
REM, y nadie puede decir después de qué casilla salió cada una. KRISHNA las calcula desde
los mismos libros y deja el camino de vuelta.

> «El sistema no evalúa, no pondera y no decide: muestra el estado y de dónde sale.»

Y decir que los datos son sintéticos.

### Paso 2 · Dirección mira el establecimiento (5 min)

- Entrar como `demo.direccion`. Llega al **Cuadro síntesis**: cada familia en el último
  corte terminado y, aparte, las brechas mayores.
- Abrir **Índice IAAPS**: los cuatro cortes del año, con la nota de cada uno.

> «La nota no la inventa KRISHNA: sigue la regla de la orientación técnica, y cada
> indicador muestra cuánto pesa.»

Decirlo antes de que lo pregunten: de los 24 indicadores, 20 tienen cifra. Los otros 4
dicen en su ficha por qué todavía no: vienen de registros que no son el REM (garantías
GES, inmunizaciones, la base COMGES y los egresos hospitalarios). Y de enero a mayo, los
que dividen por una foto de la serie P esperan la de diciembre de 2025, que KRISHNA no
puede leer porque ese formato no está en el catálogo.

### Paso 3 · De la cifra al libro (5 min)

- Desde las brechas mayores, abrir un indicador. La ficha muestra su cifra, todos los
  meses y la comparación con 2025.
- Abrir un mes: aparecen las casillas del libro REM de las que salió el número, con su
  hoja, su fila y su columna.

> «Cualquier cifra se puede rastrear hasta la casilla del REM. Si alguien pregunta de
> dónde salió un número, la respuesta está aquí.»

### Paso 4 · La proyección (3 min)

- En la misma ficha, la proyección al cierre del año: va con «~», en gris, y dice «en
  trayectoria» o «en riesgo». Mostrar uno de cada uno.

> «Es una estimación con lo que va del año. Por eso no tiene verde ni rojo: avisa a tiempo,
> no juzga.»

### Paso 5 · Un corte cerrado no cambia solo (4 min)

- Salir y entrar como `demo.gestion`. En **Índice IAAPS**, corte 3, pulsar **Cerrar el
  corte**.
- En **Metas**, cambiar la meta de un indicador, con su documento.
- Volver al índice: el corte 3 sigue mostrando lo cerrado y avisa «Desde el cierre cambió
  un dato».

> «Lo que se informó no cambia por debajo. Si algo cambia, se ve, y para cerrar de nuevo
> hay que decir por qué.»

Después de la reunión, devolver la meta a su valor.

### Paso 6 · Cada rol entra a lo suyo (3 min)

- Entrar como `demo.referente`. La portada dice «Ves los indicadores de la unidad Curso de
  Vida»: solo esos, y sin índice ni síntesis.
- Entrar como `demo.informacion`. Llega a **Libros REM**. Subir el libro de diciembre de
  2025 y ver cómo se procesa.

> «Cada persona ve lo que le toca. El referente de un programa no ve los indicadores de
> otro.»

### Paso 7 · Preguntas y acuerdos (3 min)

Llenar el acta con Dirección. Dos cosas que conviene dejar acordadas:

- **Qué unidad responde por cada indicador.** La propuso el equipo y está en el diccionario
  IAAPS, que arma `backend/herramientas/diccionario.py`. Falta que el CESFAM la confirme.
- **Con quién se valida el diccionario IAAPS** (actividad A9) y cuándo.

### Si algo falla

- **Parra no responde:** la misma demostración corre en el Mac, con la base local y los
  mismos libros sintéticos. Llevarla preparada.
- **Un libro no se procesa:** decirlo como lo que es. El sistema rechaza un libro que no
  calza con su formato y dice por qué; eso también es parte de lo que se demuestra.

---

## 4 · Acta de la demostración

**Actividad A15 · Incremento 2 · KRISHNA — Plataforma de Gobernanza de Indicadores para la APS**

| | |
|---|---|
| Fecha | |
| Hora | |
| Lugar | CESFAM Violeta Parra, Chillán |
| Datos usados | Sintéticos. Las cifras no son las del establecimiento |

**Asistentes**

| Nombre | Cargo | Firma |
|---|---|---|
| | | |
| | | |
| | | |
| Alejandro Ortiz Ortega | Estudiante, Universidad del Bío-Bío | |
| Antonia Merino Troncoso | Estudiante, Universidad del Bío-Bío | |

**Qué se demostró**

| | Qué se vio | ¿Se vio? (sí / no) | Observación |
|---|---|---|---|
| 1 | Los indicadores IAAPS calculados desde los libros REM, y los que no, diciendo por qué | | |
| 2 | Cada cifra lleva hasta las casillas del libro de las que salió | | |
| 3 | El índice por corte y el cuadro síntesis | | |
| 4 | La proyección al cierre del año, dicha como estimación | | |
| 5 | Un corte cerrado no cambia solo | | |
| 6 | Cada rol entra a lo suyo, y un referente ve solo su unidad | | |

**Observaciones de Dirección**

&nbsp;

&nbsp;

&nbsp;

**Acuerdos**

| Qué | Responsable | Para cuándo |
|---|---|---|
| Confirmar qué unidad responde por cada indicador | | |
| Validar el diccionario IAAPS con su referente | | |
| | | |

**Conformidad.** Dirección da por demostrado el incremento 2:

☐ Sí  ☐ Sí, con las observaciones anotadas  ☐ No

&nbsp;

______________________________
Dirección CESFAM Violeta Parra
