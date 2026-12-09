# KRISHNA — justificación del nombre

Nombre del sistema desarrollado en el proyecto de título **Plataforma de Gobernanza de
Indicadores para la Atención Primaria de Salud**, CESFAM Violeta Parra de Chillán.

Uso canónico, siempre completo en la primera mención de cada documento:

> **KRISHNA — Plataforma de Gobernanza de Indicadores para la APS**

---

## Justificación para el informe

> El sistema se denomina KRISHNA.
>
> En el *Bhagavad-gītā*, Krishna no combate: hizo voto de no empuñar armas en la batalla. Su
> papel es el de *Pārthasārathi*, el auriga que conduce el carro de Arjuna. Antes del combate,
> Arjuna le pide que detenga el carro entre los dos ejércitos para poder ver el campo completo.
> Arjuna no carece de valor ni de información fragmentaria: está paralizado porque no logra
> componer una visión del conjunto que le permita decidir. Krishna le ordena el campo y le
> devuelve la claridad; la acción sigue siendo de Arjuna.
>
> Esa es la posición exacta que esta plataforma ocupa respecto del equipo directivo del
> establecimiento. El sistema no evalúa, no pondera y no decide. Presenta el estado de
> cumplimiento de todas las familias de indicadores sin componer un índice global, porque
> familias con distinto evaluador, distinta periodicidad y distinta consecuencia no son
> conmensurables entre sí, y la ponderación entre ellas es una decisión directiva y no una
> operación del software. Lo que aporta es precisamente lo que hoy falta: el campo completo,
> disponible antes del corte de evaluación y con cada cifra reconstruible hasta su celda de
> origen.
>
> El nombre designa esa renuncia deliberada. Un sistema de información para la conducción
> institucional que se atribuyera la decisión sería, además de incorrecto, inútil: la
> responsabilidad de priorizar entre brechas pertenece a quien dirige. La plataforma conduce el
> carro; no empuña el arco.

## Versión breve, para la defensa oral

> Krishna es el auriga que detiene el carro para que Arjuna vea el campo completo, y después no
> combate por él. El sistema hace eso: ordena la información para que la Dirección decida, y no
> decide en su lugar.

---

## Por qué se sostiene

La metáfora no es adorno: se apoya en dos decisiones de diseño que ya estaban tomadas y
justificadas en el informe final anterior, y que el nombre solo vuelve memorables.

Las citas son de ese informe, que no está en este repositorio: está en la carpeta del
repositorio de la tesis, `Anteproyecto/tesis-cesfam-violeta-parra/Informe final/`, donde todavía
no se versiona. El informe de hoy (`informe/`) dice lo mismo en
`capitulos/definicion-proyecto.tex` y en `capitulos/requerimientos.tex`: el sistema no evalúa,
no pondera entre familias y no decide.

| Ancla en el informe anterior | Dónde |
|---|---|
| *"El cuadro síntesis presenta el estado de cumplimiento sin agregarlo en un índice único […] la ponderación entre familias es una decisión directiva, no una operación del sistema."* | `Chapters/Proyecto/06_diseno_solucion.tex` — cuadro de decisiones de diseño |
| *"La evaluación debe distinguir con cuidado entre lo que el sistema produce y lo que la organización hace con ello."* | `Chapters/Proyecto/11_validacion_riesgos.tex` — diseño de la marcha blanca |
| *"La promesa defendible de este proyecto no es producir indicadores más exactos […] Es producir los mismos indicadores de forma reproducible, trazable y oportuna."* | `Chapters/Proyecto/01_introduccion.tex` — contribución y alcance |

El nombre no introduce una idea nueva. Le pone rostro a la renuncia que el proyecto ya
defendía: el sistema se abstiene de decidir, y esa abstención es una elección de diseño, no una
limitación.

## Dos apuntes para sostenerlo

**La justificación es posterior al nombre, y conviene no disimularlo.** Si preguntan cómo se
llegó al nombre, la respuesta honesta es que la metáfora del auriga describió bien una decisión
de diseño que ya estaba tomada. Eso suena mejor que una historia inventada y, a diferencia de
ella, es verificable contra los capítulos del informe.

**Si alguien cuestiona el uso de una figura religiosa,** la respuesta defendible es que la
referencia apunta al *rol literario* dentro de un texto que trata sobre la decisión bajo
incertidumbre —el *Gītā* es, entre otras cosas, un tratado sobre cómo actuar cuando no se ve con
claridad—, y no constituye una afirmación devocional. El argumento se sostiene, pero conviene
tenerlo preparado antes de que la pregunta aparezca. Krishna es objeto de culto activo para
cientos de millones de personas, y en un documento institucional del Servicio de Salud Ñuble el
nombre puede leerse como frivolidad si no se acompaña de su justificación.

---

## Dónde está implementado

La carta Gantt no está en este repositorio ni en el de la tesis: está en `carta_gantt/`, en la
raíz del proyecto —la carpeta que también tiene `Anteproyecto/` y `ProyectoKrishna/`—, y no se
versiona.

| Archivo | Qué contiene |
|---|---|
| `carta_gantt/carta_gantt.tex` | Macro `\Sistema` en la sección *3. DATOS DEL PROYECTO*; el título de la lámina la usa |
| `carta_gantt/carta_gantt.pdf` | Lámina compilada, dos páginas |
| `carta_gantt/ANEXO A/anexo-a.pdf` | Incrusta las dos páginas anteriores; hay que recompilarlo tras cualquier cambio |

Cambiar el nombre cuesta **una línea**:

```latex
\newcommand{\Sistema}     {KRISHNA}
```

Después hay que recompilar la carta y el anexo, desde la raíz del proyecto:

```bash
cd carta_gantt && tectonic -X compile carta_gantt.tex --outdir build && cp build/carta_gantt.pdf carta_gantt.pdf
cd "ANEXO A" && tectonic -X compile anexo-a.tex
```

## En el informe de hoy

El informe de este repositorio (`informe/`) escribe el nombre tal cual, sin macro:

- **La primera mención** está en `capitulos/definicion-proyecto.tex`: «KRISHNA, Plataforma de
  Gobernanza de Indicadores para la APS», con coma en vez de raya.
- **Capítulos**: definición del proyecto, requerimientos, análisis, diseño —sus siete
  secciones—, pruebas y conclusiones. Contexto y problema no lo usa.
- **Anexos**: B (casos de uso complementarios), C (diccionario de datos) y D (detalle del
  diseño). El A y el E no lo usan.
- **Figuras**: el BPMN propuesto, los diagramas de casos de uso y los de arquitectura,
  despliegue e interfaz.
- **No lo llevan** la portada, que tiene el título del proyecto, ni el resumen y el abstract,
  que siguen con el texto de la plantilla.

La justificación de este documento no está en el informe. Solo el anexo D dice que la cita de
la pantalla de entrada es del Bhagavad Gita, «de donde proviene el nombre del sistema». Como no
hay macro, cambiar el nombre en el informe es reemplazarlo archivo por archivo.
