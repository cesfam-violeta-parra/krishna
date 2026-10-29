// La proyeccion de un indicador: donde cierra el año si sigue al ritmo que lleva.
//
// Es una estimacion y se ve como tal: mas chica que la cifra medida, en gris, con «~»
// delante y con el supuesto dicho en su «i». El informe lo pide asi: una proyeccion con
// el mismo peso que un valor observado llevaria a decidir sobre algo que nadie midio. Por
// lo mismo no usa el verde ni el rojo, que dicen si una cifra medida alcanza.

import type { ProyeccionDeIndicador } from '../datos/tipos'
import { MESES, cifraCon } from '../formatos'
import Ayuda, { Parrafo } from './Ayuda'

const COMO_SE_DICE: Record<ProyeccionDeIndicador['estado'], string | null> = {
  cumplido: 'ya cumplió la meta del año',
  en_trayectoria: 'en trayectoria',
  en_riesgo: 'en riesgo',
  sin_meta: 'sin meta para comparar',
  no_calculable: null,
}

// El supuesto, segun la clase del indicador.
function supuesto(proyeccion: ProyeccionDeIndicador) {
  const hasta = proyeccion.ultimo_mes ? MESES[proyeccion.ultimo_mes - 1] : null
  if (proyeccion.clase === 'acumula') {
    const meses = proyeccion.meses === 1 ? 'el único mes cargado' : `los ${proyeccion.meses} meses cargados`
    return (
      `Supone que el indicador sigue al ritmo de ${meses}${hasta ? `, hasta ${hasta}` : ''}: lo que lleva se ` +
      'lleva a los doce meses. Si se concentra en algunos meses —una campaña—, la estimación falla.'
    )
  }
  if (proyeccion.clase === 'foto') {
    return 'Es una foto de la serie P, cuántas personas hay en control: se estima que cierra como la última.'
  }
  return 'Es una proporción y no crece con los meses: se estima que cierra como está hoy.'
}

function queEs(proyeccion: ProyeccionDeIndicador) {
  return (
    <Ayuda sobre="Cómo se proyecta">
      <Parrafo>Es una estimación, no una cifra medida. {supuesto(proyeccion)}</Parrafo>
      <Parrafo>El estado del indicador sigue siendo el del último corte terminado.</Parrafo>
    </Ayuda>
  )
}

// En la ficha: una linea debajo de la cifra del corte.
export function ProyeccionDelIndicador({
  proyeccion,
  factor,
}: {
  proyeccion: ProyeccionDeIndicador
  factor: number | null
}) {
  if (proyeccion.al_cierre === null) return null
  const estado = COMO_SE_DICE[proyeccion.estado]
  return (
    <span className="proyeccion">
      Proyección a diciembre: <span className="cifra">~{cifraCon(proyeccion.al_cierre, factor)}</span>
      {proyeccion.meta !== null && ` · meta ${cifraCon(proyeccion.meta, factor)}`}
      {estado && <span className={`proyeccion-estado ${proyeccion.estado}`}> · {estado}</span>}
      {queEs(proyeccion)}
    </span>
  )
}

// En la lista de la familia: mas corta todavia.
export function ProyeccionCorta({
  proyeccion,
  factor,
}: {
  proyeccion: ProyeccionDeIndicador
  factor: number | null
}) {
  if (proyeccion.al_cierre === null) return null
  const estado = COMO_SE_DICE[proyeccion.estado]
  return (
    <span className="proyeccion proyeccion-corta">
      a dic. ~{cifraCon(proyeccion.al_cierre, factor)}
      {estado && proyeccion.estado !== 'sin_meta' && (
        <span className={`proyeccion-estado ${proyeccion.estado}`}> · {estado}</span>
      )}
    </span>
  )
}
