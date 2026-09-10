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

La metáfora no es adorno: se apoya en dos decisiones de diseño que ya están tomadas y
justificadas en el informe final, y que el nombre solo vuelve memorables.

| Ancla en el informe | Dónde |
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

| Archivo | Qué contiene |
|---|---|
| `carta_gantt/carta_gantt.tex` | Macro `\Sistema` en la sección *3. DATOS DEL PROYECTO*; el título de la lámina la usa |
| `carta_gantt/carta_gantt.pdf` | Lámina compilada, dos páginas |
| `carta_gantt/ANEXO A/anexo-a.pdf` | Incrusta las dos páginas anteriores; hay que recompilarlo tras cualquier cambio |

Cambiar el nombre cuesta **una línea**:

```latex
\newcommand{\Sistema}     {KRISHNA}
```

Después hay que recompilar la carta y el anexo:

```bash
cd /Users/Orvar/Documents/ProyectoCesfam/carta_gantt && tectonic -X compile carta_gantt.tex --outdir build && cp build/carta_gantt.pdf carta_gantt.pdf
```

## Pendiente

El informe final todavía llama al sistema *"la plataforma"* en sus trece capítulos. Para
propagar el nombre haría falta declarar una macro equivalente en
`Anteproyecto/tesis-cesfam-violeta-parra/Informe final/Metadata/Metadata.tex` e incorporar la
justificación de este documento como nota en la introducción.
