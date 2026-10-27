// Nombres y formatos que comparten las pantallas.

export const MESES = [
  'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
  'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
]

// Las cuatro familias del producto minimo viable. Aparecen aunque todavia no tengan
// indicadores, para que se vea lo que falta. El color es el del panel lateral, elegido
// para verse sobre su azul; evita el verde, el ambar y el rojo, que ya significan
// estados del indicador.
export const FAMILIAS = [
  {
    nombre: 'IAAPS',
    color: '#7fc8f8',
    descripcion: 'Índice de Actividad de la Atención Primaria de Salud. Se evalúa cada año y condiciona el aporte estatal.',
  },
  {
    nombre: 'COMGES',
    color: '#c3a6ff',
    descripcion: 'Compromisos de gestión con el Servicio de Salud. Se informan por corte durante el año.',
  },
  {
    nombre: 'Metas Sanitarias',
    color: '#f0a6e0',
    descripcion: 'Metas de la Ley 19.813. De su cumplimiento depende una asignación para el personal del establecimiento.',
  },
  {
    nombre: 'PRAPS',
    color: '#b9c8d8',
    descripcion: 'Programas de Reforzamiento de la Atención Primaria de Salud, cada uno con su convenio.',
  },
]
export const COLOR_OTRA_FAMILIA = '#cfe2f2'

// Las familias del catalogo mas las que traigan las mediciones, sin repetir.
export function familiasDe(familiasEnUso: string[]) {
  return [
    ...FAMILIAS,
    ...Array.from(new Set(familiasEnUso))
      .filter((nombre) => !FAMILIAS.some((f) => f.nombre === nombre))
      .map((nombre) => ({ nombre, color: COLOR_OTRA_FAMILIA, descripcion: '' })),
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
