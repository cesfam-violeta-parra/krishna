# Trabajo futuro

Lo que KRISHNA — Plataforma de Gobernanza de Indicadores para la APS — deja fuera de esta
tesis, y lo que ya se sabe para retomarlo.

## El alcance quedó en IAAPS

El 29 de octubre de 2026 el alcance del proyecto se redujo a la familia **IAAPS**.
**COMGES**, **Metas Sanitarias** y **PRAPS**, que eran parte del producto mínimo viable,
quedan como trabajo futuro: esta tesis no las calcula.

Las pantallas lo dicen así. Las tres aparecen en la portada, en el cuadro síntesis y en
el panel, sin indicadores y marcadas como trabajo futuro, para que se vea lo que falta.

## Por qué se pueden sumar después sin rehacer nada

El núcleo no sabe de familias. Un indicador es una receta escrita en `catalogo/`: de qué
hoja, sección, filas y columnas del REM sale su numerador, de dónde su denominador, sus
cortes y su meta. Sumar una familia es escribir sus recetas, no cambiar el cálculo
(RNF04 y RNF05). Lo que el núcleo ya resuelve y las tres van a necesitar:

- Leer las series A y P del REM, con su validación, su cuarentena y su linaje.
- Juntar en un indicador lo que se hizo en el mes con la población en control de la
  serie P, y llevar esa población mes a mes con ingresos y egresos.
- Restar partes, dividir por la población de un tramo o por los casos que se esperan
  según una prevalencia.
- Metas por establecimiento con su documento e historial, proyección al cierre del año,
  cierre de corte, bitácora de auditoría y exportaciones.

## Lo que se sabe de cada una

### Metas Sanitarias

Fuentes: las orientaciones técnicas de la Ley 18.834 (2026, v1.0) y de la Ley 19.664
(2025, v1.0), en «Indicadores CESFAM Violeta Parra/Metas sanitarias…». En una primera
lectura salen de las series A y P, sin un lector nuevo, y las secciones que nombran están
en los formatos de 2026:

- Lactancia materna exclusiva: REM A03, sección A.5, tipo de alimentación.
- Cobertura de PAP: REM P12, sección A1, población con tamizaje vigente.
- Personas con diabetes e hipertensión compensadas: REM P4, sección B, metas de
  compensación.

Las casillas exactas faltan verificarlas contra la orientación técnica, como se hizo con
el anexo de IAAPS. Su forma de evaluar —tramos de cumplimiento que deciden una asignación
para el personal— es distinta de la del índice IAAPS, y necesitaría su propia regla.

### COMGES

Fuente: Orientaciones Técnicas COMGES 2026, v1.1 (marzo de 2026), en
«Indicadores CESFAM Violeta Parra/COMGES». Son compromisos con el Servicio de Salud que se
informan por corte. Falta leer la orientación técnica entera: puede que varios no salgan
del REM —IAAPS-16 ya cita la base del registro COMGES—, y esos se anotarían con
plantillas, como IAAPS-1 y 2.

### PRAPS

Fuentes: el informe final PRAPS 2025 y el resumen de programas de julio de 2025, en
«Indicadores CESFAM Violeta Parra/PRAPS». Cada programa tiene su convenio, sus metas y su
calendario de evaluación, y habría que revisarlos uno por uno.

## Otras cosas que quedan fuera

- **Las series BS y D del REM.** RF01 pide leerlas, pero ningún indicador de IAAPS las
  usa. Sus formatos de 2026 ya están en `formatos-rem/2026/`; leerlas es declarar sus
  secciones en `catalogo/series/`, igual que la P.
- **El formato de la serie P de 2025.** Sin él, de enero a mayo de 2026 los indicadores
  que se dividen por una foto de la serie P no tienen la de diciembre de 2025, y lo dicen.
