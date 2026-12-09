# KRISHNA — la idea completa

Adónde va KRISHNA — Plataforma de Gobernanza de Indicadores para la APS — de principio a fin.
La tesis construye el primer tramo.

---

## 1 · El problema de hoy

```
   atención  ──►  papel  ──►  planilla  ──►  REM  ──►  ✗
                                                    llega un mes tarde
```

El dato existe desde el primer momento. Lo que falla es el camino: cada paso lo transforma
a mano, y cuando el indicador llega, el período ya cerró.

### Quién hace qué hoy

```
   ATIENDEN          generan el dato en cada atención
      │
      ▼
   U. INFORMACIÓN    tabula los REM                      ← saturada
      │
      ▼
   U. G. ESTRATÉGICA arma tableros y analiza             ← una sola persona
      │
      ▼
   DIRECCIÓN         decide
      │
      ▼
   MODELO ATENCIÓN   implementa los cambios
      │
      └───────────────────────────────────────────► vuelve a los que atienden
```

Dos cuellos de botella, ambos de personas y no de tecnología: la unidad que tabula está
saturada produciendo los propios REM, y la que analiza es unipersonal.

### Por qué importa

```
   sin indicador a tiempo  ──►  no se ve la brecha
                           ──►  se decide por urgencia, no por magnitud
                           ──►  el período cierra con el incumplimiento consumado
```

Y las consecuencias no son simbólicas: hay familias de indicadores que comprometen
**presupuesto** y otras que condicionan **certificaciones**.

---

## 2 · Qué mide el sistema

El establecimiento responde a **diez familias** de indicadores, cada una con su evaluador,
su periodicidad y su consecuencia.

```
   EN EL PRODUCTO MÍNIMO      IAAPS
                              COMGES
                              Metas Sanitarias (leyes 18.834 y 19.664)
                              PRAPS

   ESPECIFICADAS, DIFERIDAS   Calidad para acreditación
                              Certificación MAIS
                              Producción valorada por FONASA
                              Acuerdo de Programación
                              Indicadores locales
```

Las cuatro del MVP no salieron al azar: PRAPS entra por exposición presupuestaria
inminente, e IAAPS abre el desarrollo porque sus definiciones están documentadas y sus
cuatro cortes ejercitan la proyección.

> **El 29 de octubre de 2026 el alcance de la tesis se redujo a IAAPS.** COMGES, Metas
> Sanitarias y PRAPS quedan como trabajo futuro: ver
> [`TRABAJO-FUTURO.md`](TRABAJO-FUTURO.md).

---

## 3 · Lo que hace la tesis

```
   REM  ──►  KRISHNA  ──►  indicadores
                           con su origen a la vista
```

Un módulo y una familia, IAAPS. Y además el **núcleo** sobre el que se paran todos los que
vengan después.

```
        ┌─────────────┐
        │ INDICADORES │
        └──────┬──────┘
               │
        ┌──────▼──────┐
        │   NÚCLEO    │
        └─────────────┘
```

---

## 4 · Quién usa qué

```
   DIRECCIÓN            cuadro síntesis · compromisos
   SUBDIRECCIONES       sus indicadores · compromisos de su ámbito
   REFERENTES           sus indicadores · verificar la definición aplicada
   U. INFORMACIÓN       cargar libros · resolver observaciones · biblioteca
   U. G. ESTRATÉGICA    administrar el catálogo · reportería
   ADMINISTRADOR        usuarios · roles · auditoría
```

Cada uno entra directo a lo suyo. Nadie navega para llegar a su trabajo.

---

## 5 · Cómo crece

Cada módulo nuevo se enchufa al mismo núcleo. Ninguno obliga a rehacer los anteriores.

```
   ┌─────────┐                ┌─────────┐ ┌─────────┐
   │indicador│                │indicador│ │  agenda │
   └────┬────┘                └────┬────┘ └────┬────┘
        │            ──►           └─────┬─────┘
   ┌────▼────┐                      ┌────▼────┐
   │ núcleo  │                      │ núcleo  │
   └─────────┘                      └─────────┘
```

### En el tiempo

```
   AHORA        indicadores  +  núcleo de plataforma
                     ↓
   LUEGO        gestión      compromisos · reportería · calidad
                     ↓
   DESPUÉS      apoyo        SOME · farmacia · bodega
                     ↓
   MÁS ALLÁ     atención     agenda · box · dental
                             ← aquí aparece el dato de paciente
                               y cambia el régimen legal
```

El orden no es arbitrario: se crece **desde la gestión hacia la atención**, porque cada
paso hacia abajo aumenta la sensibilidad del dato y la exigencia regulatoria.

---

## 6 · El sistema completo

Tres pisos y una base.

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
        └──────┬──────┘
               │
        ┌──────▼──────┐
        │   NÚCLEO    │   quién eres y qué puedes ver
        └─────────────┘
```

### Piso 1 · Atención

```
   agenda          cupos, sobrecupo, rescate, lista de espera
   box             ficha, diagnóstico, indicaciones, derivación
   dental          odontograma, altas GES, urgencia
   vacunatorio     esquema, rezagados, campañas
   procedimientos  curaciones, toma de muestras
   programas       cardiovascular, respiratorio, salud mental,
                   infantil, adolescente, mujer, adulto mayor
   territorio      visita domiciliaria, trabajo comunitario
```

### Piso 2 · Apoyo

```
   SOME            inscripción, población bajo control, admisión
   farmacia        dispensación, stock, vencimientos, arsenal
   laboratorio     órdenes, resultados, derivación a la red
   bodega          pedidos, activo fijo
   personas        dotación, turnos, capacitación, ausentismo
```

### Piso 3 · Gestión

```
   indicadores     catálogo, cálculo, linaje, proyección, síntesis
   compromisos     brecha → responsable → plazo → seguimiento
   reportería      REM al nivel central, exportaciones con registro
   calidad         acreditación, eventos adversos, satisfacción
```

### La base · Núcleo

```
   identidad       usuarios, roles, permisos, alcance
   estructura      dirección, subdirecciones, unidades, sectores
   auditoría       quién hizo qué, cuándo, sobre qué dato
   maestros        padrón, prestaciones, FONASA, GES, períodos
```

---

## 7 · Hacia afuera

```
   KRISHNA  ◄──►  DEIS / MINSAL        el REM sigue reportándose
            ◄──►  FONASA               padrón y facturación
            ◄──►  SIGGES               garantías explícitas
            ◄──►  Servicio de Salud    red de derivación
```

El REM no desaparece: deja de ser la **fuente** y pasa a ser una **salida** del módulo de
reportería.

---

## 8 · Lo que el sistema NO hace

Tan importante como lo anterior, y son decisiones tomadas, no omisiones.

```
   ✗  no evalúa personas          no hay vistas por profesional individual
   ✗  no pondera entre familias   no existe un puntaje único del establecimiento
   ✗  no decide                   ordena la información; la decisión es directiva
   ✗  no corrige el REM           lo audita y reporta lo que encuentra
   ✗  no imputa datos             lo que falta se muestra como no calculable
   ✗  no reemplaza la ficha       se sitúa encima, como capa de gobernanza
```

Las tres primeras son la mitigación del riesgo de uso punitivo. Un sistema del que la
gente desconfía no se usa, por correcto que sea su cálculo.

---

## 9 · Qué cambia cuando está completo

```
   HOY                          COMPLETO
   ───                          ────────
   atención                     atención
      ↓                            ↓
   papel                        el módulo registra
      ↓                            ↓
   planilla                     indicador al instante
      ↓
   REM
      ↓
   indicador (1 mes)
```

---

## 10 · El final: el circuito cerrado

```
   atender ──► registrar ──► calcular ──► decidir
      ▲                                      │
      └──────────────────────────────────────┘
```

Hoy ese circuito está cortado en **calcular**. Por eso la conducción es reactiva: la
atención directiva va donde apareció el reclamo, no donde está la brecha mayor.

Cerrarlo es el propósito del sistema. La tesis cierra el tramo `registrar → calcular` para
la familia IAAPS, y deja construido el núcleo del que cuelga todo lo demás.

---

## Lo que la tesis entrega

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

No es un tablero de indicadores: es **la primera pieza de una plataforma**. Hoy es una sola
aplicación, y su crecimiento se prueba con los puertos. El cálculo pide las casillas al puerto
`FuenteDeCasillas`, y una prueba carga, valida y calcula un período con una fuente en memoria,
sin abrir ningún Excel; lo que el puerto promete se revisa con los dos adaptadores, el del
Excel y el de memoria (`backend/tests/test_fuente_alternativa.py`). Ningún módulo se separó en
un servicio propio.

---

*Detalle técnico: `STACK-Y-ARQUITECTURA.md`. Diseño de la interfaz: `DISENO-INTERFAZ-brief.md`.*
