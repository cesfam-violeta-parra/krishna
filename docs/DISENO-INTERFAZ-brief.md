# KRISHNA — brief de diseño de interfaz

Documento de entrada para **Claude Design**. Todas las decisiones de diseño están tomadas; no
hay preguntas abiertas. Lo que sigue es contexto, restricciones y dirección.

---

## 1. Qué es el producto

**KRISHNA — Plataforma de Gobernanza de Indicadores para la Atención Primaria de Salud**, para
el CESFAM Violeta Parra de Chillán, establecimiento público dependiente del Servicio de Salud
Ñuble, en Chile.

### El problema

El establecimiento debe responder a diez familias de indicadores con distintos evaluadores,
períodos de corte y consecuencias — algunas comprometen presupuesto, otras condicionan
certificaciones. Hoy esa información se produce a mano, dispersa entre jefaturas y referentes de
programa que llevan planillas personales. Llega tarde, no se puede reconstruir y nadie tiene la
vista completa. La consecuencia es una gestión reactiva: la atención directiva va donde apareció
el reclamo, no donde está la brecha mayor.

### Qué hace el sistema

```
Libros Excel (REM)  →  almacenamiento  →  validación  →  cálculo  →  dashboard
   series A, P,        capa cruda        contratos de   motor con    indicadores,
   BS y D              inmutable         esquema        linaje       métricas y
                                                                     trazabilidad
```

El **REM** (Resumen Estadístico Mensual) es el instrumento oficial obligatorio de la red pública
chilena: libros Excel de varias hojas, con encabezados jerárquicos y celdas combinadas, donde se
consolida toda la producción asistencial del mes. Hoy se cargan a mano; el sistema los ingiere,
los valida contra un contrato de esquema, los conserva inmutables y calcula los indicadores.

Lo distintivo: **cualquier cifra publicada se puede reconstruir hasta la celda exacta del
formulario de origen** — serie, hoja, sección, fila, columna y período.

### La promesa

No es exactitud. Es **reproducibilidad, trazabilidad y oportunidad**. El sistema no produce
mejores números que los actuales: produce los mismos, verificables, y antes del corte de
evaluación, cuando todavía se puede hacer algo.

### Trayectoria

La arquitectura separa la fuente de ingesta del motor de cálculo, de modo que la carga manual de
Excel pueda sustituirse por integración directa contra la ficha clínica electrónica sin
rediseñar nada aguas abajo. El horizonte declarado es escalar de un establecimiento a la red del
Servicio de Salud, y ocupar la capa de gobernanza sobre los sistemas clínicos existentes. **El
diseño debe estar preparado para eso sin exhibirlo todavía.**

### Alcance del producto mínimo viable

Cuatro familias de indicadores: **IAAPS, COMGES, Metas Sanitarias y PRAPS**.

### Usuarios

| Rol | Qué hace |
|---|---|
| **Dirección y Comité Directivo** | Ven el cuadro síntesis: estado de las familias, brechas mayores, proximidad del corte. Deciden dónde intervenir |
| **Subdirecciones** | Ven los indicadores de su ámbito, registran compromisos de gestión |
| **Referentes de programa** | Revisan sus indicadores, verifican la definición aplicada, explican discrepancias |
| **U. Información para la Gestión** | Carga los libros REM y resuelve observaciones de validación. Hoy está saturada |
| **U. Gestión Estratégica** | Administra el catálogo de definiciones. **Perfil no técnico, una sola persona.** Si no puede operarlo sola, el sistema se abandona |
| **Administrador** | Usuarios, roles, unidades y alcances |

---

## 2. Reglas innegociables

No son preferencias. Salen de la especificación del proyecto y varias son requisitos formales.

1. **Ninguna cifra aparece sola.** Siempre con su denominador y su período.
2. **Procedencia visible sin interacción.** Fuente y fecha de cálculo se ven sin hacer clic.
3. **El color nunca es el único canal de estado.** Siempre con etiqueta textual y forma.
4. **Una proyección jamás se ve como un valor observado.**
5. **Un indicador sin fuente disponible se muestra como «no calculable», con la causa.** Nunca
   como cero, nunca imputado.
6. **No existe un índice global agregado.** Las familias no son conmensurables entre sí. No hay
   puntaje único del establecimiento y no debe inventarse uno.
7. **No hay vistas por profesional individual.** El sistema audita procesos, no personas.
8. **Lenguaje de proceso, no de desempeño.** Nada de «ranking», «score» ni «cumplimiento del
   funcionario». El riesgo de uso punitivo está identificado y esta es su mitigación.
9. **Barras ordenadas y series temporales**, nunca gráficos circulares.
10. **Todo valor publicado se reconstruye** hasta la celda de origen.

---

## 3. Dirección visual: selva con niebla

La atmósfera del producto es **un bosque con niebla**: oscuro pero no negro, con sensación de
descanso y tranquilidad.

Esto no es decoración. Tiene tres razones:

- **Le da sentido al vidrio esmerilado.** La niebla es la atmósfera del producto, no un efecto
  aplicado encima. Justifica dónde hay blur y dónde no.
- **Ancla el producto en su lugar.** Ñuble es territorio de bosque, cordillera y valle.
- **Es coherente con lo que el sistema debe evitar.** Una herramienta que la gente teme que se
  use para evaluarla no puede sentirse como un panel de control. La calma es una decisión
  política, no solo estética.

### Territorios del color

| Territorio | Rol |
|---|---|
| **Verdes desaturados profundos** | Atmósfera: fondos, superficies, capas, niebla. **Nunca significan «cumplido»** |
| **Escala cálida** — ámbar, terracota, arena | Estados de indicador. Cálidos sobre base fría: no compiten con el fondo |
| **Celeste pálido** | El estado bueno. Luz fría sobre verde, se distingue a la primera |
| **Azul UBB `#005C8A`** | Acento de identidad institucional, uso escaso |

Nunca negro puro ni azul-negro. La base es verde.

### La regla del contraste

Es la regla más importante del sistema visual, porque resuelve una tensión real: la bruma pide
contraste bajo y la accesibilidad exige lo contrario.

> **Bruma en el ambiente, nítido en el dato.**
>
> Los fondos, el panel lateral, las capas, los espacios entre bloques y las transiciones viven
> en contraste bajo y límites difusos. El texto, las cifras, los chips de estado y los controles
> cumplen **4.5:1 sin excepción**.
>
> La sensación de calma la da el entorno. El dato siempre se lee.

### Territorios del blur

| Con vidrio esmerilado | Sin blur, superficie opaca |
|---|---|
| Barra superior | Tablas de indicadores |
| Panel lateral de navegación | Fichas de indicador |
| Modales y menús flotantes | Vista de trazabilidad |
| Encabezados adheridos al hacer scroll | Informes de observaciones |
| Tarjetas de contexto sobre gráficos | Cualquier superficie con cifras |

Especificación: `backdrop-filter: blur(16–24px)` con `saturate(1.5)`, capa de color al 70–80 % de
opacidad debajo, y borde de 1 px muy sutil para definir el canto — el vidrio sin borde se lee
como suciedad. Siempre con fallback opaco.

### Resto del sistema

| | |
|---|---|
| **Tema** | Claro y oscuro. **Oscuro por defecto** |
| **Tipografía** | Sans neutra moderna (Inter, Geist o similar). **Cifras tabulares obligatorias.** Una familia, dos pesos |
| **Movimiento** | Lento y a la deriva: 300–400 ms, desvanecidos antes que desplazamientos, gradiente de niebla que respira muy lentamente de fondo. Respetar `prefers-reduced-motion` |
| **Elevación** | Sombras suaves, largas, de baja opacidad. Tres niveles: base, tarjeta, flotante |
| **Radios** | 12 px tarjetas, 8 px controles, 6 px celdas y chips |
| **Densidad** | Dos densidades conmutables: cómoda (Dirección) y compacta (referentes y U. Información) |
| **Dispositivos** | Escritorio y tablet. Sin móvil en el MVP |
| **Accesibilidad** | WCAG 2.1 AA declarado: 4.5:1 en texto, teclado completo con foco visible, textos alternativos, nada codificado solo por color |
| **Cifras** | Español de Chile: decimales con coma, miles con punto, fechas `31 ago 2026`, porcentajes con un decimal |

---

## 4. Estados del indicador

Cinco estados. El vocabulario evita «incumplido» y «fallido»: lenguaje de proceso.

**Cumplido · En rango · En riesgo · Bajo lo esperado · No calculable**

Codificación **triple y simultánea**, siempre: color de fondo del chip, **etiqueta textual**, y
una forma o glifo distinto por estado. Orden consistente en toda leyenda.

El rojo se permite reservado y desaturado — un rojo apagado, nunca alarma. Indica distancia
respecto de una meta, jamás falla de una persona. «No calculable» usa gris neutro, nunca rojo:
la falta de dato no es un error del establecimiento.

### Proyección frente a valor observado

La distinción más importante del producto. Confundirlas es un riesgo identificado.

> **Niebla sobre lo proyectado.** Lo observado es nítido; lo proyectado se difumina
> progresivamente, como si entrara en la bruma. La metáfora del sistema comunica la
> incertidumbre.

Y encima de eso, dos señales convencionales: trazo punteado en los gráficos y la palabra
**«proyectado»** junto a la cifra, nunca escondida en un tooltip. La proyección jamás usa el
mismo peso tipográfico que el valor observado.

---

## 5. Estructura y navegación

**Entrada según rol.** Dirección aterriza en el cuadro síntesis; la U. Información para la
Gestión en las cargas pendientes; un referente en sus indicadores. Cada uno llega donde trabaja.

**Panel lateral con niebla**, colapsable, con las secciones que corresponden al rol: Síntesis ·
Familias · Cargas · Biblioteca · Definiciones · Auditoría · Administración.

**Jerarquía:** `síntesis → familia → indicador → trazabilidad`, con migas de pan. El **período y
el corte son estado global**: viven en un selector persistente de la barra superior y no se
reinician al cambiar de vista.

**Cuenta regresiva serena** del próximo corte, siempre visible en la barra superior. Es la
promesa del producto hecha interfaz: llegar antes. Tratada con calma, sin alarma, sin
interrumpir.

**Escala preparada pero oculta:** la estructura contempla múltiples establecimientos y el
selector existe en el diseño, pero permanece oculto mientras haya uno solo. Crece sin rediseño.

---

## 6. Las pantallas

### 6.1 Acceso
Atmosférica, a pantalla completa: bosque con niebla, el nombre KRISHNA con su descriptor, y el
formulario sobre vidrio esmerilado. Es la única oportunidad de mostrar el concepto sin competir
con datos.

### 6.2 Cuadro síntesis institucional
La vista de Dirección y del Comité Directivo.

Fila superior de contexto: período, próximo corte con su cuenta regresiva, fecha del último
cálculo. Debajo, **una barra apilada por familia** que muestra cuántos indicadores hay en cada
estado. De un vistazo se ve dónde está el problema, sin inventar una cifra agregada. Al costado,
lista corta de brechas mayores ordenada por magnitud.

**Sin número global. Sin puntaje del establecimiento.**

### 6.3 Familia
**Tabla densa y ordenable**, no tarjetas: aquí se comparan filas. Una fila por indicador con
meta, avance acumulado, brecha, proyección y subdirección responsable, y la barra de avance
contra meta dentro de la propia celda. La meta se marca como una línea vertical; la brecha es el
espacio entre avance y meta, etiquetado en puntos porcentuales. Nunca un número negativo en rojo.

### 6.4 Ficha de indicador
Lo primero: el valor **con numerador y denominador explícitos como fracción legible**, no solo el
porcentaje. Debajo, definición vigente con su año normativo, evolución por período, metas por
corte y compromisos de gestión asociados.

### 6.5 Trazabilidad
**La pantalla que distingue al producto. Es donde hay que invertir el mejor diseño.**

Recorrido visual descendente:

```
        cifra publicada
              ↓
        fórmula aplicada
              ↓
        celdas de origen
   serie · hoja · sección · fila · columna · período
```

Debe poder mirarla un referente de programa sin formación técnica y entender por qué el número
es ese.

### 6.6 Carga de libros REM
La pantalla de la Unidad de Información para la Gestión.

Zona de arrastre, y **procesamiento por etapas visibles**: leyendo hojas → validando secciones →
calculando indicadores → publicando. Cada etapa se marca al completarse. Convierte una espera
opaca en algo comprensible, y da confianza en un proceso que hoy se hace a mano.

### 6.7 Informe de observaciones
**Dos bloques con la acción al lado.** Arriba, errores bloqueantes agrupados por sección del
formulario, con la celda exacta y qué hay que corregir. Abajo, advertencias plegadas. Debe
entenderse qué impide publicar y qué solo hay que revisar, sin leer un log.

### 6.8 Biblioteca de períodos
Todos los libros cargados por serie y período, con estado de validación, quién los cargó, cuándo
y descarga del original. Refuerza la trazabilidad a nivel de archivo, no solo de celda, y
sostiene una eventual auditoría.

### 6.9 Catálogo de definiciones
**La pantalla que decide si el sistema sobrevive.** La opera un profesional sin perfil de
desarrollo; si exige un desarrollador cada vez que cambia una orientación técnica anual, el
sistema se abandona por correcto que sea su cálculo.

**Constructor guiado por pasos**, no un editor de configuración. Una pregunta por pantalla: qué
mide, de dónde sale el numerador, de dónde el denominador, qué meta, qué cortes. Selección de
celdas desde una **representación visual del formulario REM**. Previsualización del cálculo sobre
un período conocido antes de guardar.

Diseñar esta pantalla como si fuera el producto entero.

### 6.10 Estados vacíos y de error
Explicativos y sin culpa, con la causa y la salida: «Sin padrón de población inscrita validada
para este período», con la acción al lado si existe. Esqueletos de carga, no spinners. Nunca un
mensaje técnico crudo frente a un usuario clínico.

---

## 7. Qué entregar

1. **Sistema de diseño**: paleta en claro y oscuro con tokens, escala tipográfica, elevaciones,
   radios, especificación del vidrio con sus fallbacks, y los cinco estados de indicador.
2. **Las diez pantallas** de la sección 6.
3. **Componentes**: barra apilada de familia, fila de indicador con barra de meta y brecha, chip
   de estado, bloque de trazabilidad, selector de período y corte, cuenta regresiva de corte,
   informe de observaciones, paso del constructor de definiciones.
4. **Estados**: vacío, cargando, error, sin permiso, y no calculable.

## 8. Qué evitar

- Un número grande de «cumplimiento general del establecimiento». No existe y no debe inventarse.
- Verde con significado de estado. El verde es la atmósfera.
- Semáforos como único canal.
- Vidrio esmerilado sobre tablas de datos.
- Vocabulario de evaluación de personas.
- Gráficos circulares, donas, medidores tipo velocímetro, cualquier cosa en 3D.
- Cifras sin denominador ni período.
- Proyecciones con el mismo tratamiento visual que valores observados.

## 9. Imágenes adjuntas

1. Fotografías de bosque con niebla del sur de Chile — fijan la paleta mejor que cualquier
   descripción.
2. Hoja del REM serie A **en blanco** — muestra los encabezados jerárquicos y las celdas
   combinadas reales que la pantalla de trazabilidad debe representar.
3. Dashboards actuales en Power BI de la U. Gestión Estratégica — lo que existe hoy.
4. Organigrama de la Estructura Interna — roles y alcances.

> No se adjunta ninguna captura de sistemas clínicos ni archivo con datos de personas. Todo el
> material es de formatos oficiales en blanco y documentos normativos públicos.
