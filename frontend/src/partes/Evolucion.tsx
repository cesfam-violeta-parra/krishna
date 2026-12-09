// La evolución del indicador entre meses: barras, puntos y línea, o tabla.
//
// Se dibuja con el mismo trato que el panel de un mes año tras año: relleno degradado
// bajo la línea, el dibujo armándose de izquierda a derecha al aparecer, y una tarjeta
// al acercarse a un mes con la cifra y la fracción de la que sale.
//
// Lo que escucha al mouse no es la columna entera sino una banda pegada a la marca —la
// barra, o el punto—, porque una zona del alto completo abre la tarjeta cuando el mouse
// pasa lejos del dato y molesta. Esa misma banda es el botón: abre la ficha al hacer
// clic y es lo que recibe el foco del teclado.

import { useEffect, useRef, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import { MESES, dosDecimales, entero } from '../formatos'
import Ayuda from './Ayuda'
import Desplegable from './Desplegable'

// Un mes del indicador, tal como viene en la lista de mediciones vigentes.
export type MesDeEvolucion = {
  id: number
  anio: number
  mes: number
  valor: number | null
  no_calculable: boolean
  // Las dos cifras de las que sale el valor. Van en la tarjeta flotante, para no obligar
  // a abrir la ficha del mes solo para verlas.
  numerador?: number | null
  denominador?: number | null
}

type TipoDeGrafico = 'barras' | 'linea' | 'tabla'

// Nunca graficos circulares: comparan mal cifras parecidas y no muestran el orden en el tiempo.
const TIPOS: { tipo: TipoDeGrafico; etiqueta: string }[] = [
  { tipo: 'barras', etiqueta: 'Barras' },
  { tipo: 'linea', etiqueta: 'Puntos y línea' },
  { tipo: 'tabla', etiqueta: 'Tabla' },
]

const PIES: Record<TipoDeGrafico, string> = {
  barras: 'El valor de cada mes, sin acumular. Un mes no calculable se marca con ○ y queda sin barra: nunca se dibuja como cero.',
  linea:
    'El valor de cada mes, sin acumular. La línea se corta en un mes no calculable. Este eje no parte en cero, para que se noten las diferencias: guíate por sus cifras.',
  tabla: 'El valor de cada mes, sin acumular.',
}

// Medidas del dibujo, en pixeles. El ancho no esta aqui: sale del ancho de la tarjeta.
const EJE = 52
// Arriba queda sitio para la tarjeta que sale al acercarse a un mes, que va sobre el
// dibujo y no sobre las cifras.
const ARRIBA = 96
const ABAJO = 36
const ALTO = 320
const ALTO_TRAZADO = ALTO - ARRIBA - ABAJO
// Con muchos meses las columnas no se aprietan mas que esto: el dibujo pasa a
// desplazarse hacia el lado.
const COLUMNA_MINIMA = 72
const GROSOR_MAXIMO = 120
// Cada marca aparece despues de la anterior, asi el dibujo se arma de izquierda a
// derecha y se lee el orden en que pasaron las cosas.
const DEMORA = 0.045
// En modo linea el punto es chico: la banda que lo escucha se centra en el y mide esto.
const BANDA_DEL_PUNTO = 72

const nombreCorto = (m: MesDeEvolucion) => `${MESES[m.mes - 1].slice(0, 3)} ${m.anio}`

// Un paso comodo para las marcas del eje: 1, 2 o 5 por una potencia de diez.
function pasoRedondo(bruto: number) {
  const potencia = 10 ** Math.floor(Math.log10(bruto))
  const fraccion = bruto / potencia
  return (fraccion <= 1 ? 1 : fraccion <= 2 ? 2 : fraccion <= 5 ? 5 : 10) * potencia
}

// El rango del eje vertical y sus marcas. Las barras parten siempre en cero, porque
// su largo es el valor; la linea se ajusta a los datos. El paso nunca baja de 0,01
// porque los valores se muestran con dos decimales.
function escala(valores: number[], desdeCero: boolean) {
  const datos = valores.length > 0 ? valores : [0]
  const maximo = Math.max(...datos)
  const minimo = desdeCero ? Math.min(0, ...datos) : Math.min(...datos)
  const paso = Math.max(0.01, pasoRedondo((maximo - minimo || Math.abs(maximo) || 1) / 4))
  const bajo = Math.floor(minimo / paso + 1e-9) * paso
  let alto = Math.ceil(maximo / paso - 1e-9) * paso
  if (alto <= bajo) alto = bajo + paso

  const marcas: number[] = []
  for (let k = 0; bajo + k * paso <= alto + paso / 2; k++) {
    marcas.push(Math.round((bajo + k * paso) * 1e6) / 1e6)
  }
  return { bajo, alto, marcas }
}

// Los tramos seguidos de meses con cifra. La linea y su relleno se arman tramo por
// tramo, asi se cortan solos en un mes no calculable: no se inventa un valor para unir.
function tramosDe(meses: MesDeEvolucion[]) {
  const tramos: number[][] = []
  let actual: number[] = []
  meses.forEach((m, posicion) => {
    if (m.no_calculable || m.valor === null) {
      if (actual.length > 0) tramos.push(actual)
      actual = []
      return
    }
    actual.push(posicion)
  })
  if (actual.length > 0) tramos.push(actual)
  return tramos
}

function Dibujo(props: {
  codigo: string
  meses: MesDeEvolucion[]
  tipo: 'barras' | 'linea'
  elegida: number | null
  alElegir: (id: number) => void
}) {
  const { codigo, meses, tipo, elegida, alElegir } = props
  const envoltura = useRef<HTMLDivElement>(null)
  const [anchoDisponible, setAnchoDisponible] = useState(0)
  // El mes al que se acerco el mouse. Manda la tarjeta flotante y el realce de la marca.
  const [encima, setEncima] = useState<number | null>(null)

  // El dibujo ocupa todo el ancho de la tarjeta y se vuelve a armar si la ventana cambia.
  useEffect(() => {
    const nodo = envoltura.current
    if (nodo === null) return
    const observador = new ResizeObserver(([entrada]) => setAnchoDisponible(entrada.contentRect.width))
    observador.observe(nodo)
    return () => observador.disconnect()
  }, [])

  const columna = Math.max(COLUMNA_MINIMA, (anchoDisponible - EJE) / meses.length)
  const ancho = EJE + columna * meses.length
  const grosor = Math.min(GROSOR_MAXIMO, columna * 0.42)

  const valores = meses.filter((m) => !m.no_calculable).map((m) => m.valor ?? 0)
  const { bajo, alto, marcas } = escala(valores, tipo === 'barras')
  const base = ARRIBA + ALTO_TRAZADO
  const y = (valor: number) => ARRIBA + ALTO_TRAZADO * (1 - (valor - bajo) / (alto - bajo))
  const centro = (posicion: number) => EJE + posicion * columna + columna / 2

  const tramos = tramosDe(meses)
  const puntoDe = (posicion: number) => `${centro(posicion)} ${y(meses[posicion].valor ?? 0)}`
  const largoDe = (tramo: number[]) =>
    tramo.slice(1).reduce((suma, posicion, i) => {
      const antes = tramo[i]
      return suma + Math.hypot(
        centro(posicion) - centro(antes),
        y(meses[posicion].valor ?? 0) - y(meses[antes].valor ?? 0),
      )
    }, 0)

  const alMirar = meses.findIndex((m) => m.id === encima)
  const mirado = alMirar < 0 ? null : meses[alMirar]
  const antes = alMirar > 0 ? meses[alMirar - 1] : null
  const variacion =
    mirado !== null && antes !== null &&
    !mirado.no_calculable && !antes.no_calculable &&
    mirado.valor !== null && antes.valor !== null
      ? mirado.valor - antes.valor
      : null

  // La banda que escucha y abre cada mes: pegada a su marca, no del alto de la columna.
  function banda(m: MesDeEvolucion) {
    if (m.no_calculable || m.valor === null) return { top: base - 52, height: 52 }
    const cy = y(m.valor)
    if (tipo === 'barras') {
      const arriba = Math.max(ARRIBA, cy - 10)
      return { top: arriba, height: base - arriba }
    }
    return { top: Math.max(0, cy - BANDA_DEL_PUNTO / 2), height: BANDA_DEL_PUNTO }
  }

  return (
    <div className="lienzo-envoltura" ref={envoltura}>
      {anchoDisponible > 0 && (
        <div
          className="lienzo"
          style={{ width: ancho, height: ALTO }}
          role="group"
          aria-label={`Evolución de ${codigo}: elige un mes para abrir su ficha`}
          onPointerLeave={() => setEncima(null)}
        >
          <svg width={ancho} height={ALTO} aria-hidden="true">
            <defs>
              <linearGradient id="evo-relleno" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--azul)" stopOpacity="0.24" />
                <stop offset="100%" stopColor="var(--azul)" stopOpacity="0" />
              </linearGradient>
              <linearGradient id="evo-barra" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--azul)" />
                <stop offset="100%" stopColor="#3f86c4" />
              </linearGradient>
            </defs>

            {marcas.map((marca, posicion) => (
              <g key={marca}>
                <line className={posicion === 0 ? 'g-base' : 'g-rejilla'} x1={EJE} x2={ancho} y1={y(marca)} y2={y(marca)} />
                <text className="g-eje" x={EJE - 10} y={y(marca)} dy="0.35em" textAnchor="end">
                  {dosDecimales.format(marca)}
                </text>
              </g>
            ))}

            {tipo === 'linea' &&
              tramos.map((tramo) =>
                tramo.length < 2 ? null : (
                  <path
                    className="evo-relleno"
                    key={`relleno-${tramo[0]}`}
                    d={
                      `M${tramo.map(puntoDe).join(' L')} ` +
                      `L${centro(tramo[tramo.length - 1])} ${base} L${centro(tramo[0])} ${base} Z`
                    }
                  />
                ),
              )}

            {tipo === 'linea' &&
              tramos.map((tramo) => (
                <path
                  className="evo-linea"
                  key={`linea-${tramo[0]}`}
                  style={{ '--largo': Math.max(1, largoDe(tramo)) } as CSSProperties}
                  d={`M${tramo.map(puntoDe).join(' L')}`}
                />
              ))}

            {mirado !== null && !mirado.no_calculable && mirado.valor !== null && (
              <line
                className="evo-guia"
                x1={centro(alMirar)}
                x2={centro(alMirar)}
                y1={y(mirado.valor)}
                y2={base}
              />
            )}

            {meses.map((m, posicion) => {
              const cx = centro(posicion)
              const demora = { animationDelay: `${posicion * DEMORA}s` } as CSSProperties
              if (m.no_calculable || m.valor === null) {
                return (
                  <g className="evo-marca hueco" key={m.id} style={demora}>
                    <rect className="g-sin-dato" x={cx - grosor / 2} y={base - 36} width={grosor} height={36} rx={4} />
                    <text className="g-sin-dato-glifo" x={cx} y={base - 18} dy="0.35em" textAnchor="middle">○</text>
                    <text className="g-valor sin-valor" x={cx} y={base - 46} textAnchor="middle">no calculable</text>
                  </g>
                )
              }
              const cy = y(m.valor)
              const esElegida = m.id === elegida
              const suyo = encima === m.id
              const clases = [
                'evo-marca',
                esElegida ? 'elegida' : '',
                suyo ? 'encima' : '',
                encima !== null && !suyo ? 'apagada' : '',
              ]
              return (
                <g className={clases.filter(Boolean).join(' ')} key={m.id} style={demora}>
                  {tipo === 'barras' ? (
                    <>
                      {esElegida && (
                        <rect className="g-anillo" x={cx - grosor / 2 - 4} y={cy - 4} width={grosor + 8} height={base - cy + 4} rx={6} />
                      )}
                      <rect
                        className="g-barra"
                        x={cx - grosor / 2}
                        y={Math.min(cy, base - 2)}
                        width={grosor}
                        height={Math.max(2, base - cy)}
                        rx={4}
                        style={{ transformOrigin: `${cx}px ${base}px` } as CSSProperties}
                      />
                    </>
                  ) : (
                    <>
                      <circle className="evo-halo" cx={cx} cy={cy} r={16} />
                      {esElegida && <circle className="g-anillo" cx={cx} cy={cy} r={11} />}
                      <circle className="g-punto" cx={cx} cy={cy} r={esElegida ? 7 : 6} />
                    </>
                  )}
                  <text className="g-valor" x={cx} y={cy - (tipo === 'barras' ? 12 : 18)} textAnchor="middle">
                    {dosDecimales.format(m.valor)}
                  </text>
                </g>
              )
            })}

            {meses.map((m, posicion) => (
              <text
                key={m.id}
                className={m.id === elegida || m.id === encima ? 'g-mes elegida' : 'g-mes'}
                x={centro(posicion)}
                y={ALTO - 12}
                textAnchor="middle"
              >
                {nombreCorto(m)}
              </text>
            ))}
          </svg>

          {mirado !== null && (
            <div
              className="globo evo-globo"
              role="status"
              style={{ left: Math.min(Math.max(centro(alMirar), 112), Math.max(112, ancho - 112)) }}
            >
              <div className="globo-titulo">
                {MESES[mirado.mes - 1]} {mirado.anio}
              </div>
              {mirado.no_calculable || mirado.valor === null ? (
                <div className="globo-sin">
                  <span aria-hidden="true">○</span>
                  No calculable
                </div>
              ) : (
                <>
                  <div className="globo-cifra cifra">{dosDecimales.format(mirado.valor)}</div>
                  {mirado.numerador != null && mirado.denominador != null && (
                    <div className="globo-cuenta">
                      {entero.format(mirado.numerador)} consultas ÷ {entero.format(mirado.denominador)} inscritos
                    </div>
                  )}
                  <div
                    className={
                      variacion === null || Math.abs(variacion) < 0.005
                        ? 'globo-salto'
                        : `globo-salto ${variacion > 0 ? 'sube' : 'baja'}`
                    }
                  >
                    {/* Un movimiento que se ve 0,00 no subio ni bajo: lleva «=», como en Inicio. */}
                    {variacion === null || antes === null
                      ? 'sin mes anterior con cifra'
                      : Math.abs(variacion) < 0.005
                        ? `= menos de 0,01 respecto de ${MESES[antes.mes - 1]}`
                        : `${variacion > 0 ? '↑' : '↓'} ${dosDecimales.format(Math.abs(variacion))} respecto de ${MESES[antes.mes - 1]}`}
                  </div>
                </>
              )}
            </div>
          )}

          {/* La banda de cada mes: escucha al mouse, abre su ficha al hacer clic y es lo
              que recibe el foco del teclado. Va pegada a la marca, no del alto de la
              columna, para que la tarjeta no salga pasando lejos del dato. */}
          {meses.map((m, posicion) => {
            const caja = banda(m)
            return (
              <button
                key={m.id}
                className="zona-mes"
                style={{ left: EJE + posicion * columna, width: columna, top: caja.top, height: caja.height }}
                aria-current={m.id === elegida ? 'true' : undefined}
                aria-label={`${MESES[m.mes - 1]} ${m.anio}: ${m.no_calculable ? 'no calculable' : dosDecimales.format(m.valor ?? 0)}`}
                onPointerEnter={() => setEncima(m.id)}
                onFocus={() => setEncima(m.id)}
                onBlur={() => setEncima(null)}
                onClick={() => alElegir(m.id)}
              />
            )
          })}
        </div>
      )}
    </div>
  )
}

// Si el menor de la serie pasa de las tres cuartas partes del mayor, las barras desde
// cero quedan practicamente iguales entre si.
function seAplastan(meses: MesDeEvolucion[]) {
  const valores = meses.filter((m) => !m.no_calculable && m.valor !== null).map((m) => m.valor as number)
  if (valores.length < 3) return false
  const mayor = Math.max(...valores)
  return mayor > 0 && Math.min(...valores) / mayor > 0.75
}

export default function Evolucion(props: {
  codigo: string
  meses: MesDeEvolucion[]
  elegida: number | null
  // El filtro de esta tarjeta, que se dibuja al lado del tipo de grafico. Los meses ya
  // llegan filtrados: aqui solo se muestra el control.
  controles?: ReactNode
  alElegir: (id: number) => void
}) {
  const { codigo, meses, elegida, controles, alElegir } = props
  // Con barras desde cero, una serie que se mueve poco —una tasa por habitante, por
  // ejemplo— sale con doce barras identicas y no dice nada. En ese caso se abre con
  // puntos y linea, que ajusta el eje y deja ver el movimiento; el pie avisa que el eje
  // no parte en cero, y las barras quedan a un clic.
  const [tipo, setTipo] = useState<TipoDeGrafico>(() => (seAplastan(meses) ? 'linea' : 'barras'))
  const etiquetaDelTipo = TIPOS.find((t) => t.tipo === tipo)?.etiqueta ?? ''

  return (
    <section className="tarjeta" aria-labelledby="titulo-evolucion">
      <div className="cabecera-tarjeta">
        <h2 className="titulo-seccion" id="titulo-evolucion">
          Evolución
          <Ayuda sobre="Cómo leer la evolución">{PIES[tipo]}</Ayuda>
        </h2>

        <div className="controles-grafico">
          <Desplegable nombre="Tipo de gráfico" etiqueta={etiquetaDelTipo}>
            {TIPOS.map((t) => (
              <button key={t.tipo} className="opcion" aria-pressed={t.tipo === tipo} data-cierra onClick={() => setTipo(t.tipo)}>
                <span className="opcion-marca" aria-hidden="true">{t.tipo === tipo ? '✓' : ''}</span>
                {t.etiqueta}
              </button>
            ))}
          </Desplegable>
          {controles}
        </div>
      </div>

      {meses.length === 0 ? (
        <p className="vacio-grafico">El filtro de este gráfico dejó fuera todos los meses.</p>
      ) : tipo === 'tabla' ? (
        <div className="tabla-envoltura">
          <table className="tabla">
            <thead>
              <tr>
                <th>Mes</th>
                <th className="numero">Valor</th>
              </tr>
            </thead>
            <tbody>
              {meses.map((m) => (
                <tr key={m.id}>
                  <td>
                    <button className="boton-texto" onClick={() => alElegir(m.id)} disabled={m.id === elegida}>
                      {MESES[m.mes - 1]} {m.anio}{m.id === elegida ? ' · abierta' : ''}
                    </button>
                  </td>
                  <td className="numero">
                    {m.no_calculable ? <span className="sin-valor-tabla">○ no calculable</span> : dosDecimales.format(m.valor ?? 0)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <Dibujo codigo={codigo} meses={meses} tipo={tipo} elegida={elegida} alElegir={alElegir} />
      )}

    </section>
  )
}
