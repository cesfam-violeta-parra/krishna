// Como se muestra una medición frente a su meta.
//
// Hasta ahora las cifras se mostraban sin referencia, porque el sistema no tenía metas
// y sin meta no se puede decir si un número está bien. Con el Ord. N°255 cargado sí se
// puede, y este es el único lugar de la interfaz que lo dice.
//
// El color no decide nada: el veredicto viene del servicio, que lo pidió al dominio.
// Aquí solo se elige cómo se ve, y se cuida que no se vea de más. Verde y rojo son los
// dos colores que el sistema tiene prohibido usar para cualquier otra cosa, justamente
// para que cuando aparezcan signifiquen esto y nada más.
//
// Las cuatro formas que puede tomar, y por qué son cuatro y no dos:
//
//   en rango          el número alcanza la meta
//   bajo lo esperado  no la alcanza
//   sin meta          hay número pero no hay con qué compararlo, porque el documento
//                     dijo «no aplica» o «línea base», o porque todavía no llegó
//   no calculable     no hay número, y la causa se muestra donde corresponda
//
// Las dos últimas no se pintan de ningún color de cumplimiento. Teñirlas de rojo diría
// que algo salió mal cuando lo que pasa es que no hay nada que juzgar.

import type { EstadoDeMedicion, Meta } from '../datos/tipos'

const dosDecimales = new Intl.NumberFormat('es-CL', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

const COMO_SE_VE: Record<EstadoDeMedicion, { clase: string; glifo: string; texto: string }> = {
  en_rango: { clase: 'en-rango', glifo: '●', texto: 'En rango' },
  bajo_lo_esperado: { clase: 'bajo', glifo: '▼', texto: 'Bajo lo esperado' },
  sin_meta: { clase: 'neutro', glifo: '—', texto: 'Sin meta' },
  no_calculable: { clase: 'sin-dato', glifo: '○', texto: 'No calculable' },
}

// Lo que dice el documento cuando no fijó un número. Son pronunciamientos, no vacíos.
const SIN_NUMERO: Record<string, string> = {
  no_aplica: 'este año no se evalúa',
  linea_base: 'se mide para saber de dónde se parte',
}

function comoSeLeeLaMeta(meta: Meta | null | undefined): string | null {
  if (meta === null || meta === undefined) return 'sin meta fijada para este año'
  if (meta.clase === 'numero' && meta.valor !== null) {
    return `meta ${dosDecimales.format(meta.valor)}`
  }
  return SIN_NUMERO[meta.clase] ?? null
}

type Props = {
  estado: EstadoDeMedicion
  meta: Meta | null
  /** Con el detalle se muestra además qué dice la meta, para las pantallas que tienen aire. */
  conDetalle?: boolean
}

export default function EstadoDeLaMeta({ estado, meta, conDetalle = false }: Props) {
  // Si lo que llega no es ninguno de los cuatro estados —una respuesta vieja guardada
  // en caché, o el banco de pruebas— se muestra como «sin meta» y no se cae la pantalla
  // entera. Un chip de menos se nota; una pantalla en blanco deja sin nada a quien
  // estaba mirando un indicador.
  const aspecto = COMO_SE_VE[estado] ?? COMO_SE_VE.sin_meta
  const explicacion = comoSeLeeLaMeta(meta)

  return (
    <span className={`chip ${aspecto.clase}`} title={explicacion ?? undefined}>
      {/* El glifo acompaña al color: quien no distingue verde de rojo igual los separa. */}
      <span className="glifo" aria-hidden="true">{aspecto.glifo}</span>
      {aspecto.texto}
      {conDetalle && explicacion !== null && (
        <span className="chip-detalle"> · {explicacion}</span>
      )}
    </span>
  )
}
