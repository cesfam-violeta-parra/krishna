// Cuanto subio o bajo cada mes respecto del mes anterior: barras que salen de una
// linea central, hacia arriba si subio y hacia abajo si bajo.
//
// Muestra el movimiento, que es justo lo que una serie plana esconde. La resta es entre
// dos cifras ya publicadas; no hay calculo nuevo.
//
// Ni el alza ni la baja se pintan de verde o rojo: sin meta, subir no es bueno ni malo.

import type { Resumen } from '../datos/tipos'
import { MESES, dosDecimales } from '../formatos'

export type Salto = {
  mes: number
  anio: number
  id: number
  desde: string
  variacion: number | null
}

export function saltosDe(meses: Resumen[]): Salto[] {
  // Llegan del mas antiguo al mas nuevo: cada uno se compara con el de antes.
  return meses.slice(1).map((m, posicion) => {
    const anterior = meses[posicion]
    const hay = m.valor !== null && !m.no_calculable && anterior.valor !== null && !anterior.no_calculable
    return {
      mes: m.mes,
      anio: m.anio,
      id: m.id,
      desde: `${MESES[anterior.mes - 1]} ${anterior.anio}`,
      variacion: hay ? (m.valor as number) - (anterior.valor as number) : null,
    }
  })
}

export default function Variacion(props: {
  saltos: Salto[]
  mesResaltado: number | null
  alResaltar: (mes: number | null) => void
  alAbrirMes: (id: number) => void
}) {
  const { saltos, mesResaltado, alResaltar, alAbrirMes } = props
  const mayor = Math.max(...saltos.map((s) => Math.abs(s.variacion ?? 0)), 0)

  return (
    <div className="variacion">
      {saltos.map((salto) => {
        const alto = mayor > 0 && salto.variacion !== null ? Math.max(2, (Math.abs(salto.variacion) / mayor) * 100) : 0
        // En el dibujo una variacion cero va hacia arriba. Con dos decimales, una de menos de
        // medio centesimo se ve 0,00: su titulo dice que no cambio, igual que el de una cero.
        const sube = (salto.variacion ?? 0) >= 0
        return (
          <button
            className={mesResaltado === salto.mes ? 'salto resaltado' : 'salto'}
            key={`${salto.anio}-${salto.mes}`}
            onPointerEnter={() => alResaltar(salto.mes)}
            onPointerLeave={() => alResaltar(null)}
            onClick={() => alAbrirMes(salto.id)}
            title={
              salto.variacion === null
                ? `${MESES[salto.mes - 1]} ${salto.anio}: no se puede comparar con ${salto.desde}`
                : Math.abs(salto.variacion) < 0.005
                  ? `${MESES[salto.mes - 1]} ${salto.anio}: no cambió respecto de ${salto.desde}`
                  : `${MESES[salto.mes - 1]} ${salto.anio}: ${sube ? 'subió' : 'bajó'} ${dosDecimales.format(Math.abs(salto.variacion))} respecto de ${salto.desde}`
            }
          >
            <span className="salto-arriba">
              {salto.variacion !== null && sube && (
                <span className="salto-barra sube" style={{ height: `${alto}%` }} />
              )}
            </span>
            <span className="salto-linea" aria-hidden="true" />
            <span className="salto-abajo">
              {salto.variacion !== null && !sube && (
                <span className="salto-barra baja" style={{ height: `${alto}%` }} />
              )}
              {salto.variacion === null && <span className="salto-sin-dato" aria-hidden="true">○</span>}
            </span>
            <span className="salto-mes">{MESES[salto.mes - 1].slice(0, 3)}</span>
          </button>
        )
      })}
    </div>
  )
}
