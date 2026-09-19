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
    descripcion: 'Indice de Actividad de la Atencion Primaria de Salud. Se evalua cada ano y condiciona el aporte estatal.',
  },
  {
    nombre: 'COMGES',
    color: '#c3a6ff',
    descripcion: 'Compromisos de gestion con el Servicio de Salud. Se informan por corte durante el ano.',
  },
  {
    nombre: 'Metas Sanitarias',
    color: '#f0a6e0',
    descripcion: 'Metas de la Ley 19.813. De su cumplimiento depende una asignacion para el personal del establecimiento.',
  },
  {
    nombre: 'PRAPS',
    color: '#b9c8d8',
    descripcion: 'Programas de Reforzamiento de la Atencion Primaria de Salud, cada uno con su convenio.',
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

// La orientacion tecnica IAAPS pide los resultados con dos decimales.
export const dosDecimales = new Intl.NumberFormat('es-CL', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

// Los conteos van enteros y con separador de miles.
export const entero = new Intl.NumberFormat('es-CL')

// La hora local del establecimiento, no la del computador de quien mira.
export const fechaYHora = new Intl.DateTimeFormat('es-CL', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'America/Santiago',
})
