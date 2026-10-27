// Dos años, uno encima del otro, mes contra mes. Es la comparacion que mas se pide:
// como va este año respecto del anterior en el mismo mes.
//
// El eje se ajusta a lo que se muestra y no parte en cero, porque aqui lo que importa
// es la diferencia entre las dos lineas; el pie lo avisa.
//
// A diferencia de los otros graficos, aqui lo que escucha al mouse si es la columna del
// mes entera, y a proposito: lo que se lee no es un punto sino los dos años en ese mes,
// y la tarjeta muestra los dos con su diferencia. Acercarse a uno de los dos puntos
// dejaria fuera al otro, que es justamente con el que se esta comparando.

import { useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import type { Resumen } from '../datos/tipos'
import { MESES, dosDecimales } from '../formatos'
import { colorDelAnio } from './Filtros'
import Ayuda from './Ayuda'

const ANCHO = 1200
const ALTO = 400
const EJE = 70
const PIE = 40
// Arriba queda sitio para la tarjeta que sale al pasar por un mes, que va sobre el
// dibujo y no sobre las cifras.
const ARRIBA = 96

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

  // Los dos años no se pueden fijar al montar: en ese momento la lista de mediciones
  // todavia no llego y aniosPosibles esta vacio, asi que quedaban en nada y el grafico
  // no dibujaba ninguna serie. Mientras nadie los toca se calculan recien. En «contra»,
  // undefined es «sin tocar» y null es «ninguno», que son cosas distintas.
  const [elegidoPrincipal, setPrincipal] = useState<number | null>(null)
  const [elegidoContra, setContra] = useState<number | null | undefined>(undefined)
  const principal = elegidoPrincipal ?? aniosPosibles[0]
  const contra = elegidoContra === undefined ? aniosPosibles[1] ?? null : elegidoContra
  // El mes sobre el que esta el mouse dentro de esta tarjeta. Es aparte del resaltado
  // compartido: ese lo puede encender otro grafico, y la tarjeta solo sale aqui.
  const [encima, setEncima] = useState<number | null>(null)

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
  const y = (valor: number) => ALTO - PIE - ((valor - piso) / (techo - piso || 1)) * (ALTO - PIE - ARRIBA)

  // Los tramos seguidos con cifra. La linea y su relleno se arman tramo por tramo, asi
  // se cortan solos en un mes sin cifra: no se inventa un valor para unir.
  function tramosDe(serie: Serie) {
    const tramos: number[][] = []
    let actual: number[] = []
    serie.puntos.forEach((m, posicion) => {
      if (m === undefined) {
        if (actual.length > 0) tramos.push(actual)
        actual = []
        return
      }
      actual.push(posicion)
    })
    if (actual.length > 0) tramos.push(actual)
    return tramos
  }

  const puntoDe = (serie: Serie, posicion: number) =>
    `${x(posicion)} ${y(serie.puntos[posicion]!.valor as number)}`

  const alMirar = encima === null ? -1 : columnas.indexOf(encima)
  const enElMes = alMirar < 0 ? [] : series.map((s) => ({ serie: s, medicion: s.puntos[alMirar] }))
  const conCifra = enElMes.filter((e) => e.medicion !== undefined)
  const diferencia =
    conCifra.length === 2
      ? (conCifra[0].medicion!.valor as number) - (conCifra[1].medicion!.valor as number)
      : null

  return (
    <>
      <div className="cabecera-tarjeta">
        <h2 className="titulo-seccion" id="titulo-comparador">
          Un año contra otro
          <Ayuda sobre="Cómo leer la comparación">
            Cada línea es un año, mes contra mes. El eje se ajusta a las dos series y no parte en cero, para que se
            note la diferencia: guíate por las cifras.
          </Ayuda>
        </h2>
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
          <div
            className="comparador-lienzo"
            onPointerLeave={() => {
              setEncima(null)
              alResaltar(null)
            }}
          >
            <svg className="comparador" viewBox={`0 0 ${ANCHO} ${ALTO}`} role="img"
              aria-label={`Comparación de ${series.map((s) => s.anio).join(' contra ')}`}>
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
                    <rect className="comparador-resalte" x={x(posicion) - 24} y={ARRIBA - 8} width={48} height={ALTO - PIE - ARRIBA + 8} />
                  )}
                  <text
                    className={encima === columnas[posicion] ? 'g-mes elegida' : 'g-mes'}
                    x={x(posicion)}
                    y={ALTO - 12}
                    textAnchor="middle"
                  >
                    {inicial}
                  </text>
                </g>
              ))}

              {series.map((serie) => (
                <g key={serie.anio} style={{ color: serie.color }}>
                  <defs>
                    <linearGradient id={`cmp-${serie.anio}`} x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="currentColor" stopOpacity="0.22" />
                      <stop offset="100%" stopColor="currentColor" stopOpacity="0" />
                    </linearGradient>
                  </defs>

                  {tramosDe(serie).map((tramo) =>
                    tramo.length < 2 ? null : (
                      <path
                        className="comparador-relleno"
                        key={`relleno-${tramo[0]}`}
                        fill={`url(#cmp-${serie.anio})`}
                        d={
                          `M${tramo.map((p) => puntoDe(serie, p)).join(' L')} ` +
                          `L${x(tramo[tramo.length - 1])} ${ALTO - PIE} L${x(tramo[0])} ${ALTO - PIE} Z`
                        }
                      />
                    ),
                  )}

                  {tramosDe(serie).map((tramo) => (
                    <path
                      className="comparador-linea"
                      key={`linea-${tramo[0]}`}
                      d={`M${tramo.map((p) => puntoDe(serie, p)).join(' L')}`}
                      vectorEffect="non-scaling-stroke"
                    />
                  ))}

                  {serie.puntos.map((m, posicion) =>
                    m === undefined ? null : (
                      <circle
                        className={
                          [
                            'comparador-punto',
                            encima === columnas[posicion] ? 'grande' : '',
                            encima !== null && encima !== columnas[posicion] ? 'apagado' : '',
                          ].filter(Boolean).join(' ')
                        }
                        key={posicion}
                        cx={x(posicion)}
                        cy={y(m.valor as number)}
                        r={encima === columnas[posicion] ? 9 : 6}
                        onClick={() => alAbrirMes(m.id)}
                      />
                    ),
                  )}
                </g>
              ))}

              {alMirar >= 0 && (
                <line
                  className="comparador-guia"
                  x1={x(alMirar)}
                  x2={x(alMirar)}
                  y1={ARRIBA - 8}
                  y2={ALTO - PIE}
                  vectorEffect="non-scaling-stroke"
                />
              )}

              {/* Las zonas van al final para quedar sobre los puntos y no perder el
                  mouse al pasar por encima de uno. */}
              {columnas.map((mes, posicion) => (
                <rect
                  className="comparador-zona"
                  key={`zona-${mes}`}
                  x={x(posicion) - (ANCHO - EJE - 20) / Math.max(1, (columnas.length - 1) * 2)}
                  y={0}
                  width={(ANCHO - EJE - 20) / Math.max(1, columnas.length - 1) || ANCHO}
                  height={ALTO - 24}
                  onPointerEnter={() => {
                    setEncima(mes)
                    alResaltar(mes)
                  }}
                />
              ))}
            </svg>

            {alMirar >= 0 && (
              <div
                className="globo comparador-globo"
                role="status"
                style={{ left: `${Math.min(Math.max((x(alMirar) / ANCHO) * 100, 14), 86)}%` }}
              >
                <div className="globo-titulo">{MESES[columnas[alMirar] - 1]}</div>
                {enElMes.map(({ serie, medicion }) => (
                  <div
                    className="globo-serie"
                    key={serie.anio}
                    style={{ '--color-serie': serie.color } as CSSProperties}
                  >
                    <span className="ficha-punto" aria-hidden="true" />
                    <span className="globo-serie-anio">{serie.anio}</span>
                    <span className="globo-serie-cifra cifra">
                      {medicion === undefined ? '—' : dosDecimales.format(medicion.valor as number)}
                    </span>
                  </div>
                ))}
                {/* Cuando la diferencia no llega a un centesimo, las dos cifras pueden
                    verse una unidad aparte por el redondeo a dos decimales. Se dice, en
                    vez de dejar al lector con dos numeros que no cuadran. */}
                <div className="globo-rango">
                  {diferencia === null
                    ? 'falta la cifra de uno de los dos años'
                    : Math.abs(diferencia) < 0.005
                      ? 'Se llevan menos de 0,01: lo que se ve es el redondeo.'
                      : `${conCifra[0].serie.anio} está ${dosDecimales.format(Math.abs(diferencia))} ${
                          diferencia >= 0 ? 'arriba' : 'abajo'
                        } de ${conCifra[1].serie.anio}.`}
                </div>
              </div>
            )}
          </div>

          <div className="comparador-leyenda">
            {series.map((serie) => (
              <span className="leyenda" key={serie.anio} style={{ '--color-serie': serie.color } as CSSProperties}>
                <span className="ficha-punto" aria-hidden="true" />
                {serie.anio}
              </span>
            ))}
          </div>
        </>
      )}
    </>
  )
}
