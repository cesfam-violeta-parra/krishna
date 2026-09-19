import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { MESES, dosDecimales } from '../formatos'
import '../estilos/evolucion.css'

// Un mes del indicador, tal como viene en la lista de mediciones vigentes.
export type MesDeEvolucion = {
  id: number
  anio: number
  mes: number
  valor: number | null
  no_calculable: boolean
}

type TipoDeGrafico = 'barras' | 'linea' | 'tabla'

// Nunca graficos circulares: comparan mal cifras parecidas y no muestran el orden en el tiempo.
const TIPOS: { tipo: TipoDeGrafico; etiqueta: string }[] = [
  { tipo: 'barras', etiqueta: 'Barras' },
  { tipo: 'linea', etiqueta: 'Puntos y linea' },
  { tipo: 'tabla', etiqueta: 'Tabla' },
]

const PIES: Record<TipoDeGrafico, string> = {
  barras: 'El valor de cada mes, sin acumular. Un mes no calculable se marca con ○ y queda sin barra: nunca se dibuja como cero.',
  linea:
    'El valor de cada mes, sin acumular. La linea se corta en un mes no calculable. Este eje no parte en cero, para que se noten las diferencias: guiate por sus cifras.',
  tabla: 'El valor de cada mes, sin acumular.',
}

// Medidas del dibujo, en pixeles. El ancho no esta aqui: sale del ancho de la tarjeta.
const EJE = 52
const ARRIBA = 30
const ABAJO = 36
const ALTO = 260
const ALTO_TRAZADO = ALTO - ARRIBA - ABAJO
// Con muchos meses las columnas no se aprietan mas que esto: el dibujo pasa a
// desplazarse hacia el lado.
const COLUMNA_MINIMA = 72
const GROSOR_MAXIMO = 120

const claveDelMes = (m: MesDeEvolucion) => `${m.anio}-${m.mes}`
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

// Un boton que abre un panel chico debajo. Se cierra al hacer clic afuera, con Escape
// o al elegir una opcion marcada con data-cierra.
function Desplegable(props: { nombre: string; etiqueta: string; children: ReactNode }) {
  const [abierto, setAbierto] = useState(false)
  const contenedor = useRef<HTMLDivElement>(null)
  const boton = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!abierto) return
    function alPresionar(evento: PointerEvent) {
      if (!contenedor.current?.contains(evento.target as Node)) setAbierto(false)
    }
    function alTeclear(evento: KeyboardEvent) {
      if (evento.key !== 'Escape') return
      setAbierto(false)
      boton.current?.focus()
    }
    document.addEventListener('pointerdown', alPresionar)
    document.addEventListener('keydown', alTeclear)
    return () => {
      document.removeEventListener('pointerdown', alPresionar)
      document.removeEventListener('keydown', alTeclear)
    }
  }, [abierto])

  function cerrar() {
    setAbierto(false)
    boton.current?.focus()
  }

  return (
    <div className="desplegable" ref={contenedor}>
      <button
        ref={boton}
        className="desplegable-boton"
        aria-expanded={abierto}
        aria-label={`${props.nombre}: ${props.etiqueta}`}
        onClick={() => setAbierto((antes) => !antes)}
      >
        {props.etiqueta}
        <span className="desplegable-flecha" aria-hidden="true">▾</span>
      </button>
      {abierto && (
        <div
          className="desplegable-panel"
          role="group"
          aria-label={props.nombre}
          onClick={(evento) => {
            if ((evento.target as Element).closest('[data-cierra]')) cerrar()
          }}
        >
          {props.children}
        </div>
      )}
    </div>
  )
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

  // La linea se corta en cada mes no calculable: no se inventa un valor para unir.
  let trazo = ''
  let enTramo = false
  meses.forEach((m, posicion) => {
    if (m.no_calculable) {
      enTramo = false
      return
    }
    trazo += `${enTramo ? 'L' : 'M'}${centro(posicion)} ${y(m.valor ?? 0)} `
    enTramo = true
  })

  return (
    <div className="lienzo-envoltura" ref={envoltura}>
      {anchoDisponible > 0 && (
        <div className="lienzo" style={{ width: ancho, height: ALTO }} role="group" aria-label={`Evolucion de ${codigo}: elige un mes para abrir su ficha`}>
          <svg width={ancho} height={ALTO} aria-hidden="true">
            {marcas.map((marca, posicion) => (
              <g key={marca}>
                <line className={posicion === 0 ? 'g-base' : 'g-rejilla'} x1={EJE} x2={ancho} y1={y(marca)} y2={y(marca)} />
                <text className="g-eje" x={EJE - 10} y={y(marca)} dy="0.35em" textAnchor="end">
                  {dosDecimales.format(marca)}
                </text>
              </g>
            ))}

            {tipo === 'linea' && <path className="g-linea" d={trazo} />}

            {meses.map((m, posicion) => {
              const cx = centro(posicion)
              if (m.no_calculable) {
                return (
                  <g key={m.id}>
                    <rect className="g-sin-dato" x={cx - grosor / 2} y={base - 36} width={grosor} height={36} rx={4} />
                    <text className="g-sin-dato-glifo" x={cx} y={base - 18} dy="0.35em" textAnchor="middle">○</text>
                    <text className="g-valor sin-valor" x={cx} y={base - 46} textAnchor="middle">no calculable</text>
                  </g>
                )
              }
              const cy = y(m.valor ?? 0)
              const esElegida = m.id === elegida
              return (
                <g key={m.id} className={esElegida ? 'elegida' : undefined}>
                  {tipo === 'barras' ? (
                    <>
                      {esElegida && (
                        <rect className="g-anillo" x={cx - grosor / 2 - 4} y={cy - 4} width={grosor + 8} height={base - cy + 4} rx={6} />
                      )}
                      <rect className="g-barra" x={cx - grosor / 2} y={Math.min(cy, base - 2)} width={grosor} height={Math.max(2, base - cy)} rx={4} />
                    </>
                  ) : (
                    <>
                      {esElegida && <circle className="g-anillo" cx={cx} cy={cy} r={11} />}
                      <circle className="g-punto" cx={cx} cy={cy} r={esElegida ? 7 : 6} />
                    </>
                  )}
                  <text className="g-valor" x={cx} y={cy - (tipo === 'barras' ? 12 : 18)} textAnchor="middle">
                    {dosDecimales.format(m.valor ?? 0)}
                  </text>
                </g>
              )
            })}

            {meses.map((m, posicion) => (
              <text key={m.id} className={m.id === elegida ? 'g-mes elegida' : 'g-mes'} x={centro(posicion)} y={ALTO - 12} textAnchor="middle">
                {nombreCorto(m)}
              </text>
            ))}
          </svg>

          {meses.map((m, posicion) => (
            <button
              key={m.id}
              className="zona-mes"
              style={{ left: EJE + posicion * columna, width: columna }}
              aria-current={m.id === elegida ? 'true' : undefined}
              aria-label={`${MESES[m.mes - 1]} ${m.anio}: ${m.no_calculable ? 'no calculable' : dosDecimales.format(m.valor ?? 0)}`}
              onClick={() => alElegir(m.id)}
            />
          ))}
        </div>
      )}
    </div>
  )
}

export default function Evolucion(props: {
  codigo: string
  meses: MesDeEvolucion[]
  elegida: number | null
  alElegir: (id: number) => void
}) {
  const { codigo, meses, elegida, alElegir } = props
  const [tipo, setTipo] = useState<TipoDeGrafico>('barras')
  // Se guardan los meses que se sacaron y no los elegidos: asi un mes recien cargado
  // aparece solo en la comparacion.
  const [quitados, setQuitados] = useState<Set<string>>(new Set())

  const visibles = meses.filter((m) => !quitados.has(claveDelMes(m)))
  const etiquetaDelTipo = TIPOS.find((t) => t.tipo === tipo)?.etiqueta ?? ''

  function alternarMes(m: MesDeEvolucion) {
    setQuitados((antes) => {
      const despues = new Set(antes)
      if (despues.has(claveDelMes(m))) despues.delete(claveDelMes(m))
      else despues.add(claveDelMes(m))
      return despues
    })
  }

  return (
    <section className="tarjeta" aria-labelledby="titulo-evolucion">
      <div className="cabecera-tarjeta">
        <h2 className="titulo-seccion" id="titulo-evolucion">Evolucion</h2>

        <div className="controles-grafico">
          <Desplegable nombre="Tipo de grafico" etiqueta={etiquetaDelTipo}>
            {TIPOS.map((t) => (
              <button key={t.tipo} className="opcion" aria-pressed={t.tipo === tipo} data-cierra onClick={() => setTipo(t.tipo)}>
                <span className="opcion-marca" aria-hidden="true">{t.tipo === tipo ? '✓' : ''}</span>
                {t.etiqueta}
              </button>
            ))}
          </Desplegable>

          <Desplegable nombre="Meses a comparar" etiqueta={`Meses: ${visibles.length} de ${meses.length}`}>
            {meses.map((m) => (
              <label key={m.id} className="opcion">
                <input type="checkbox" checked={!quitados.has(claveDelMes(m))} onChange={() => alternarMes(m)} />
                {MESES[m.mes - 1]} {m.anio}
              </label>
            ))}
            {visibles.length < meses.length && (
              <div className="desplegable-pie">
                <button className="boton-texto" onClick={() => setQuitados(new Set())}>Marcar todos</button>
              </div>
            )}
          </Desplegable>
        </div>
      </div>

      {visibles.length === 0 ? (
        <p className="vacio-grafico">Marca al menos un mes en «Meses» para comparar.</p>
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
              {visibles.map((m) => (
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
        <Dibujo codigo={codigo} meses={visibles} tipo={tipo} elegida={elegida} alElegir={alElegir} />
      )}

      <p className="pie">{PIES[tipo]}</p>
    </section>
  )
}
