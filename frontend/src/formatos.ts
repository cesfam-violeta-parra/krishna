// Nombres y formatos que comparten las pantallas.

import type { Compromiso, EstadoDelCompromiso } from './datos/tipos'

export const MESES = [
  'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
  'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
]

// Las cuatro familias del producto. Este proyecto calcula IAAPS; las otras tres quedan
// como trabajo futuro (docs/TRABAJO-FUTURO.md), y aparecen igual, sin indicadores, para
// que se vea lo que falta. El color tiñe el resplandor de la familia: el de su cuadro en
// la portada y el de la cifra principal de cada indicador. Evita el verde, el ambar y el
// rojo, que ya significan estados del indicador.
export const FAMILIAS = [
  {
    nombre: 'IAAPS',
    color: '#7fc8f8',
    descripcion: 'Índice de Actividad de la Atención Primaria de Salud. Se evalúa cada año y condiciona el aporte estatal.',
    trabajoFuturo: false,
  },
  {
    nombre: 'COMGES',
    color: '#c3a6ff',
    descripcion: 'Compromisos de gestión con el Servicio de Salud. Se informan por corte durante el año.',
    trabajoFuturo: true,
  },
  {
    nombre: 'Metas Sanitarias',
    color: '#f0a6e0',
    descripcion: 'Metas de la Ley 19.813. De su cumplimiento depende una asignación para el personal del establecimiento.',
    trabajoFuturo: true,
  },
  {
    nombre: 'PRAPS',
    color: '#b9c8d8',
    descripcion: 'Programas de Reforzamiento de la Atención Primaria de Salud, cada uno con su convenio.',
    trabajoFuturo: true,
  },
]

// Si una familia queda fuera de este proyecto.
export function esTrabajoFuturo(nombre: string) {
  return FAMILIAS.some((f) => f.nombre === nombre && f.trabajoFuturo)
}

// Lo que se dice de las tres familias que quedan fuera.
export const POR_QUE_TRABAJO_FUTURO =
  'Este proyecto calcula IAAPS. COMGES, Metas Sanitarias y PRAPS quedan como trabajo futuro: se pueden sumar ' +
  'escribiendo sus recetas en el catálogo, sin cambiar el cálculo.'
export const COLOR_OTRA_FAMILIA = '#cfe2f2'

// Las familias del catalogo mas las que traigan las mediciones, sin repetir.
export function familiasDe(familiasEnUso: string[]) {
  return [
    ...FAMILIAS,
    ...Array.from(new Set(familiasEnUso))
      .filter((nombre) => !FAMILIAS.some((f) => f.nombre === nombre))
      .map((nombre) => ({ nombre, color: COLOR_OTRA_FAMILIA, descripcion: '', trabajoFuturo: false })),
  ]
}

// Los cuatro cortes del IAAPS y el ultimo mes que entra en cada uno.
export const CORTES = [1, 2, 3, 4]
export const HASTA_QUE_MES: Record<number, string> = { 1: 'mayo', 2: 'julio', 3: 'septiembre', 4: 'diciembre' }

// El corte del mes en curso: hasta mayo el 1, hasta julio el 2, hasta septiembre el 3.
export function corteDeHoy() {
  const mes = new Date().getMonth() + 1
  return mes <= 5 ? 1 : mes <= 7 ? 2 : mes <= 9 ? 3 : 4
}

// El ultimo corte que ya termino este año: a fines de octubre, el de septiembre. De enero
// a mayo todavia no termina ninguno, y es el primero. Es el que se mira por omision, igual
// que en el cuadro sintesis: el que corre esta a medio cargar y no dice nada todavia.
export function ultimoCorteTerminado() {
  const mes = new Date().getMonth() + 1
  return mes > 9 ? 3 : mes > 7 ? 2 : 1
}

// La orientacion tecnica IAAPS pide los resultados con dos decimales.
export const dosDecimales = new Intl.NumberFormat('es-CL', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

// La unidad de una cifra sale del factor de su receta: por 100 es un porcentaje, por
// 10.000 es una tasa por diez mil. Una razon como consultas por habitante no lleva nada:
// su nombre ya dice que es.
export function unidadDe(factor: number | null | undefined) {
  if (factor === 100) return ' %'
  if (factor === 1000) return ' por mil'
  if (factor === 10000) return ' por 10.000'
  return ''
}

// Una cifra con dos decimales y su unidad, o una raya si no hay cifra.
export function cifraCon(valor: number | null | undefined, factor?: number | null) {
  if (valor === null || valor === undefined) return '—'
  return `${dosDecimales.format(valor)}${unidadDe(factor)}`
}

// Los conteos van enteros y con separador de miles.
export const entero = new Intl.NumberFormat('es-CL')

// Las fechas van en la hora del establecimiento, no en la del computador de quien mira.
export const fechaCorta = new Intl.DateTimeFormat('es-CL', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: 'America/Santiago',
})

// Una fecha del servicio sin hora —«2026-11-30»— se lee a mediodia, para que la zona
// horaria no la corra al dia anterior.
export function fechaDelDia(dia: string) {
  return fechaCorta.format(new Date(`${dia}T12:00:00`))
}

export const fechaLarga = new Intl.DateTimeFormat('es-CL', {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
  timeZone: 'America/Santiago',
})

// Sin año: para lo que paso hace poco, como un libro subido.
export const diaYHora = new Intl.DateTimeFormat('es-CL', {
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'America/Santiago',
})

// La hora local del establecimiento, no la del computador de quien mira.
export const fechaYHora = new Intl.DateTimeFormat('es-CL', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'America/Santiago',
})

// Los codigos se ordenan por lo que son y no por como se escriben: IAAPS-2.1 va antes
// que IAAPS-10, aunque alfabeticamente sea al reves.
function porNumero(codigo: string): number[] {
  return (codigo.match(/\d+/g) ?? []).map(Number)
}

export function porCodigo(a: { codigo: string }, b: { codigo: string }): number {
  const [na, nb] = [porNumero(a.codigo), porNumero(b.codigo)]
  for (let i = 0; i < Math.max(na.length, nb.length); i += 1) {
    const diferencia = (na[i] ?? -1) - (nb[i] ?? -1)
    if (diferencia !== 0) return diferencia
  }
  return a.codigo.localeCompare(b.codigo)
}

// Lo que dice el estado de un compromiso, con un glifo que no depende del color. El verde
// queda para si un indicador alcanza su meta: cumplir un compromiso no lo asegura.
export const ASPECTO_DEL_COMPROMISO: Record<EstadoDelCompromiso | 'vencido', { clase: string; glifo: string; texto: string }> = {
  pendiente: { clase: 'neutro', glifo: '○', texto: 'Pendiente' },
  vencido: { clase: 'vencido', glifo: '!', texto: 'Vencido' },
  cumplido: { clase: 'neutro', glifo: '✓', texto: 'Cumplido' },
  no_cumplido: { clase: 'bajo', glifo: '✕', texto: 'No se cumplió' },
}

// Lo que dicen los botones para anotar lo que paso con un compromiso.
export const QUE_SE_ANOTA: Record<EstadoDelCompromiso, string> = {
  cumplido: 'Se cumplió',
  no_cumplido: 'No se cumplió',
  pendiente: 'Volver a pendiente',
}

// Lo que se cerro ultimo, primero: en la columna y en su lista.
export function porUltimoSeguimiento(a: Compromiso, b: Compromiso): number {
  return (b.seguimiento.at(-1)?.id ?? 0) - (a.seguimiento.at(-1)?.id ?? 0)
}
