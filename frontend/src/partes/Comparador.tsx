// Dos años, uno encima del otro, mes contra mes. Es la comparacion que mas se pide:
// como va este año respecto del anterior en el mismo mes.
//
// El eje se ajusta a lo que se muestra y no parte en cero, porque aqui lo que importa
// es la diferencia entre las dos lineas; el pie lo avisa.

import { useState } from 'react'
import type { ReactNode } from 'react'
import type { Resumen } from '../datos/tipos'
import { MESES, dosDecimales } from '../formatos'
import { colorDelAnio } from './Filtros'

const ANCHO = 1200
const ALTO = 340
const EJE = 70
const PIE = 40

type Serie = { anio: number; color: string; puntos: (Resumen | undefined)[] }

export default function Comparador(props: {
  meses: Resumen[]
  aniosPosibles: number[]
  mesResaltado: number | null
  // El filtro de esta tarjeta. Los meses ya llegan filtrados: aqui solo va el control.
  controles?: ReactNode
  alResaltar: (mes: number | null) => void
  alAbrirMes: (id: number) => void
}) {
  const { meses, aniosPosibles, mesResaltado, controles, alResaltar, alAbrirMes } = props

  const [principal, setPrincipal] = useState<number>(aniosPosibles[0])
  const [contra, setContra] = useState<number | null>(aniosPosibles[1] ?? null)

  // Las columnas son los meses que dejo el filtro de esta tarjeta, no siempre las doce.
  const columnas = Array.from(new Set(meses.map((m) => m.mes))).sort((a, b) => a - b)
  const iniciales = columnas.map((mes) => MESES[mes - 1].slice(0, 3))

  const series: Serie[] = [principal, contra]
    .filter((anio): anio is number => anio !== null && anio !== undefined)
    .map((anio) => ({
      anio,
      color: colorDelAnio(aniosPosibles, anio),
      puntos: columnas.map((mes) =>
        meses.find((m) => m.anio === anio && m.mes === mes && !m.no_calculable && m.valor !== null),
      ),
    }))

  const valores = series.flatMap((s) => s.puntos.filter(Boolean).map((m) => m!.valor as number))
  const mayor = valores.length > 0 ? Math.max(...valores) : 1
  const menor = valores.length > 0 ? Math.min(...valores) : 0
  const margen = (mayor - menor) * 0.2 || mayor * 0.1 || 1
  const techo = mayor + margen
  const piso = Math.max(0, menor - margen)

  const x = (posicion: number) =>
    columnas.length < 2
      ? (EJE + ANCHO - 20) / 2
      : EJE + ((ANCHO - EJE - 20) / (columnas.length - 1)) * posicion
  const y = (valor: number) => ALTO - PIE - ((valor - piso) / (techo - piso || 1)) * (ALTO - PIE - 24)

  function linea(serie: Serie) {
    const tramos: string[] = []
    let abierto = false
    serie.puntos.forEach((m, posicion) => {
      if (m === undefined) {
        abierto = false
        return
      }
      tramos.push(`${abierto ? 'L' : 'M'}${x(posicion)} ${y(m.valor as number)}`)
      abierto = true
    })
    return tramos.join(' ')
  }

  return (
    <>
      <div className="cabecera-tarjeta">
        <h2 className="titulo-seccion" id="titulo-comparador">Un año contra otro</h2>
        <div className="controles-grafico">
          <select
            className="selector"
            value={principal}
            aria-label="Primer año"
            onChange={(evento) => setPrincipal(Number(evento.target.value))}
          >
            {aniosPosibles.map((anio) => (
              <option key={anio} value={anio}>{anio}</option>
            ))}
          </select>
          <span className="comparador-contra">contra</span>
          <select
            className="selector"
            value={contra ?? ''}
            aria-label="Año con el que comparar"
            onChange={(evento) => setContra(evento.target.value === '' ? null : Number(evento.target.value))}
          >
            <option value="">ninguno</option>
            {aniosPosibles.filter((a) => a !== principal).map((anio) => (
              <option key={anio} value={anio}>{anio}</option>
            ))}
          </select>
          {controles}
        </div>
      </div>

      {aniosPosibles.length < 2 ? (
        <p className="sin-nada">
          Hay un solo año cargado. Cuando entre otro, aquí se van a ver los dos mes contra mes.
        </p>
      ) : (
        <>
          <div className="lienzo-envoltura">
            <svg className="comparador" viewBox={`0 0 ${ANCHO} ${ALTO}`} role="img"
              aria-label={`Comparacion de ${series.map((s) => s.anio).join(' contra ')}`}>
              {[0, 0.25, 0.5, 0.75, 1].map((parte) => {
                const valor = piso + (techo - piso) * parte
                return (
                  <g key={parte}>
                    <line className="g-rejilla" x1={EJE} x2={ANCHO - 20} y1={y(valor)} y2={y(valor)} vectorEffect="non-scaling-stroke" />
                    <text className="g-eje" x={EJE - 12} y={y(valor) + 6} textAnchor="end">
                      {dosDecimales.format(valor)}
                    </text>
                  </g>
                )
              })}

              {iniciales.map((inicial, posicion) => (
                <g key={inicial}>
                  {mesResaltado === columnas[posicion] && (
                    <rect className="comparador-resalte" x={x(posicion) - 24} y={16} width={48} height={ALTO - PIE - 16} />
                  )}
                  <text className="g-mes" x={x(posicion)} y={ALTO - 12} textAnchor="middle">{inicial}</text>
                  <rect
                    className="comparador-zona"
                    x={x(posicion) - 24}
                    y={0}
                    width={48}
                    height={ALTO - 24}
                    onPointerEnter={() => alResaltar(columnas[posicion])}
                    onPointerLeave={() => alResaltar(null)}
                  />
                </g>
              ))}

              {series.map((serie) => (
                <g key={serie.anio} style={{ color: serie.color }}>
                  <path className="comparador-linea" d={linea(serie)} vectorEffect="non-scaling-stroke" />
                  {serie.puntos.map((m, posicion) =>
                    m === undefined ? null : (
                      <circle
                        className={mesResaltado === columnas[posicion] ? 'comparador-punto grande' : 'comparador-punto'}
                        key={posicion}
                        cx={x(posicion)}
                        cy={y(m.valor as number)}
                        r={mesResaltado === columnas[posicion] ? 9 : 6}
                        onPointerEnter={() => alResaltar(columnas[posicion])}
                        onPointerLeave={() => alResaltar(null)}
                        onClick={() => alAbrirMes(m.id)}
                      >
                        <title>{`${MESES[columnas[posicion] - 1]} ${serie.anio}: ${dosDecimales.format(m.valor as number)}`}</title>
                      </circle>
                    ),
                  )}
                </g>
              ))}
            </svg>
          </div>

          <div className="comparador-leyenda">
            {series.map((serie) => (
              <span className="leyenda" key={serie.anio} style={{ '--color-serie': serie.color } as React.CSSProperties}>
                <span className="ficha-punto" aria-hidden="true" />
                {serie.anio}
              </span>
            ))}
            <span className="comparador-aviso">El eje se ajusta a las dos series y no parte en cero.</span>
          </div>
        </>
      )}
    </>
  )
}
