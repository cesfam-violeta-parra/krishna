# Revisión completa del sistema

Revisión de KRISHNA — Plataforma de Gobernanza de Indicadores para la APS — de punta a
punta, hecha el 29 de octubre de 2026, con el alcance ya reducido a IAAPS. Tuvo tres
partes: medir si es rápido, probar que las piezas se conectan, y recorrer cada pantalla
con cada rol. Después, el mismo día, una segunda vuelta más a fondo (sección 4).

> **Todo opera sobre datos sintéticos.** Esto prueba que el flujo funciona y que no es
> lento, no que las cifras sean las del CESFAM. Eso lo prueba el contraste contra el
> cálculo manual, en el incremento 4.

---

## 1 · Los tiempos

RNF01 pide dos cosas: un libro de la serie A completo, procesado y validado, en menos de
3 minutos; y el cuadro síntesis en menos de 3 segundos en el percentil 95.

Medido en el Mac, con el servicio local y la base de demostración (dos años de libros):

| Qué | Mediana | Percentil 95 | Límite |
|---|---|---|---|
| Un libro de la serie A completo (11.422 casillas), guardado, validado y calculado | 3,3 s | — | 180 s |
| Cuadro síntesis | 0,034 s | 0,037 s | 3 s |
| Índice IAAPS | 0,112 s | 0,120 s | — |
| Estado del corte | 0,035 s | 0,040 s | — |
| Proyección | 0,034 s | 0,037 s | — |
| Lista de indicadores | 0,036 s | 0,038 s | — |
| Compromisos | 0,006 s | 0,009 s | — |
| Comparar con el año anterior | 0,164 s | 0,179 s | — |

Cada consulta se pidió 30 veces. La más lenta es la comparación, porque arma el índice de
dos años; aun así queda muy lejos del límite.

**Falta medirlo en parra**, que es donde va a funcionar. La herramienta es la misma:

```bash
cd backend
.venv/bin/python herramientas/medir_tiempos.py http://parra.chillan.ubiobio.cl:8006/api aortiz
```

Pide la contraseña sin mostrarla, y al final dice si el cuadro síntesis cumple.

---

## 2 · La prueba de punta a punta

`backend/tests/test_punta_a_punta.py` recorre el sistema como se trabaja en el CESFAM.
Cada rol entra con su usuario y hace lo suyo por la API, en orden:

| Rol | Qué hace | Qué se revisa |
|---|---|---|
| Información para la Gestión | Pone las poblaciones y sube cuatro libros: marzo de 2025, marzo y junio de 2026, y la foto de junio de la serie P | Los cuatro quedan validados y a su nombre |
| Dirección | Abre las cifras | Las casillas de origen de marzo suman el numerador; el indicador del desarrollo psicomotor sale de dos libros; la población por sexo y edad es la que divide |
| Gestión Estratégica | Pone la meta de IAAPS-3 y cierra el segundo corte | La meta aparece en el índice; la síntesis dice «a medio cargar» porque faltan meses; el corte se ve cerrado |
| Referente de Curso de Vida | Anota un compromiso sobre IAAPS-12 | Ve solo lo de su unidad; no puede anotar sobre IAAPS-3 ni abrir el índice |
| Gestión Estratégica | Anota una observación y marca el compromiso como cumplido | Dirección ve los dos; el referente, solo el suyo |
| Dirección | Compara 2026 con 2025 y exporta la síntesis | Cada año con su receta; el compromiso cumplido aparece al lado; la planilla se abre |
| Administrador | Revisa la bitácora | Nada alterado, y cada acción a nombre de quien la hizo |

> **Desde la v0.1.58 el referente no anota.** El compromiso sobre IAAPS-12 lo anota Gestión
> Estratégica; el referente intenta anotarlo, el servicio se lo rechaza, y después lo ve ya
> cumplido. La prueba cambió con eso; la tabla queda como se revisó el 29 de octubre.

Una segunda prueba mide los tiempos de RNF01 en el mismo computador que corre las pruebas:
un libro de prueba y veinte pedidos del cuadro síntesis. Es una alarma, no la medición
oficial: si un cambio vuelve lento el sistema, falla en el CI antes de llegar a parra.

Las dos corren solas en cada push, con las demás. Juntas tardan unos 30 segundos.

---

## 3 · El recorrido de las pantallas

Se entró con cada uno de los cinco roles y se abrió cada pantalla, también las que no son
de su rol. En cada una se buscó texto roto («undefined», «NaN», «null») y errores en la
consola del navegador. Después se repitió en el ancho de un teléfono.

No apareció texto roto ni errores en la consola. Sí aparecieron cinco cosas, ya
arregladas:

| Dónde | Qué pasaba | Cómo queda |
|---|---|---|
| Cualquier sección que no es del rol, escrita a mano en la barra de direcciones | La barra cambiaba y la pantalla se quedaba en la anterior, sin decir nada | Aparece el aviso «Esta sección no es de tu rol», con un botón para volver al inicio |
| La ficha de un indicador de otra unidad, abierta por un referente con un enlace | Decía «Todavía no tiene cifras», y no era cierto: tiene, pero no son de su unidad | Dice que ese indicador no está entre los suyos, y ofrece volver a la lista |
| Plantillas, para un referente cuya unidad no tiene ninguna | La pantalla quedaba vacía, sin explicación | Dice que ningún indicador de su unidad se anota por plantilla |
| Índice IAAPS, al comparar con un año sin metas puestas | Decía «0,00 a 100,00 puntos», cierto pero inútil | Dice que no se puede calcular la nota porque a ese año le faltan cifras o metas |
| Índice IAAPS, en un teléfono | El aviso «Bajo lo esperado · 84,2 %» se salía de la tarjeta | Se parte en dos líneas y queda adentro |

También se corrigió la ayuda de la pantalla «Indicadores», que todavía hablaba de cuatro
familias.

---

## 4 · La segunda vuelta

La primera vuelta abrió cada pantalla y miró lo que mostraba. La segunda hizo lo que hace
cada rol en el CESFAM, con datos de prueba, incluidos los errores a propósito:

| Rol | Qué se hizo | Qué pasó |
|---|---|---|
| Información para la Gestión | Subió un libro bueno, un archivo que no es Excel y el mismo libro dos veces | El bueno quedó calculado; los otros dos se rechazan con un aviso claro y no dejan nada guardado |
| Información para la Gestión | Escribió la población por sexo y edad de 2024, con una cantidad mal escrita | La pantalla dice cuál está mal y no deja guardar; al corregirla, se guarda y avisa que hay que recalcular |
| Gestión Estratégica | Puso metas con valores malos, y cambió una meta mientras otra persona la cambiaba | Los valores malos no se aceptan; el cambio a la vez se rechaza y muestra la meta que rige |
| Gestión Estratégica | Cerró de nuevo un corte e intentó cerrar uno que no termina | El primero queda con su motivo; el segundo no se ofrece |
| Gestión Estratégica | Anotó un compromiso y lo marcó cumplido | Aparece en la ficha y en «Compromisos», con su seguimiento |
| Referente | Abrió los compromisos, exportó y escribió el enlace a un mes de otra unidad | Ve y exporta solo lo de su unidad; lo de otra unidad se rechaza |
| Dirección | Pidió la síntesis y un indicador como planilla | Las dos salen; el CSV, que es para otros sistemas, va con comas y punto decimal |
| Administrador | Revisó la bitácora y la filtró | Íntegra, y cada acción de esta vuelta está a nombre de quien la hizo |
| Cualquiera | Entró con una contraseña equivocada, y se le cerró la sesión mientras trabajaba | Un aviso que no dice cuál de los dos datos falló; y vuelve al inicio de sesión |

Además se revisó que cada ruta del servicio pida su permiso y respete la unidad del
referente, y cada pantalla se midió en el ancho de un teléfono y de un tablet: no a ojo,
sino comparando el ancho de la página con el de la pantalla.

Aparecieron cinco cosas más, ya arregladas:

| Dónde | Qué pasaba | Cómo queda |
|---|---|---|
| La ficha de un indicador, después de cerrar un corte | Seguía mostrando el cierre anterior hasta recargar la página | Se entera apenas se cierra |
| La cifra del corte en la ficha de un mes, cuando falta la población | Decía «3.020 / 0», como si se dividiera por cero | Dice que falta el denominador |
| La ficha de un mes, en un teléfono | Se salía de la pantalla: el estado del libro no se partía en dos líneas y la tabla del historial era más ancha que la tarjeta; el numerador se leía una palabra por línea | Cabe; la tabla se desliza dentro de su tarjeta |
| Plantillas, en un tablet o con la ventana a media pantalla | Las cuatro pestañas sacaban la página de la pantalla | La fila de pestañas se desliza de lado |
| La ficha de un mes y el gráfico de variación | «¿Por que se recalcula?» y «subio» o «bajo», sin tilde | Con tilde |

La primera vuelta había dicho que en un teléfono nada se salía de la pantalla, y en la
ficha de un mes no era cierto.

También faltaba en el README cómo levantar el servicio en el computador: llegaba hasta la
pantalla, que sin el servicio no muestra nada. Ahora está, probado desde una base vacía.

---

## 5 · Lo que esta revisión no cubre

- **Que las cifras sean correctas.** Eso es el contraste contra el cálculo manual.
- **Los tiempos en parra.** Hay que correr la herramienta allá (sección 1).
- **Lo que todavía no existe:** crear indicadores sin programar, la pantalla de usuarios,
  los filtros y los cuatro indicadores IAAPS que no salen del REM.
