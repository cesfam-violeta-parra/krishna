// La verificacion del codigo de la app de autenticacion, a pantalla completa: la tarjeta
// de vidrio de la entrada (VidrioCortado) con seis casillas, sobre el video de fondo.
//
// Al escribir el sexto digito el codigo se manda solo. Mientras el servicio lo revisa, las
// casillas se ordenan en una grilla, se conectan con lineas y se funden en un nucleo. Si
// el codigo esta bien, el nucleo estalla en chispas y queda un visto bueno; si no, las
// casillas vuelven a su fila, tiemblan y se vacian, y abajo se dice por que.
//
// Las casillas son solo un dibujo. Lo que se escribe va en un unico campo de texto,
// invisible y encima de ellas: asi funcionan pegar «123 456», el autocompletado de un
// gestor de contraseñas y los lectores de pantalla, como en cualquier campo.
//
// Quien la usa decide que pasa despues del visto bueno. Recibe «celebrar», que muestra el
// estallido y termina cuando ya se vio; recien entonces se entra, o se pasa a la contraseña.

import { useEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import '../estilos/verificacion.css'
import VidrioCortado from './VidrioCortado'
import { useCambioDelVidrio } from './useCambioDelVidrio'

const DIGITOS = 6

// Cuanto dura cada momento del recorrido, en milisegundos. Las transiciones de
// verificacion.css duran lo mismo: si cambia uno, cambia el otro.
const TIEMPOS = { grilla: 420, lineas: 380, nucleo: 440, estallido: 1500, temblor: 460 }
// Con «menos movimiento» en el sistema no hay recorrido: se revisa y se ve el visto bueno.
const TIEMPOS_QUIETOS = { grilla: 0, lineas: 0, nucleo: 0, estallido: 900, temblor: 0 }

// Donde quedan las casillas en la grilla de dos filas por tres, y las lineas que las unen.
// Las medidas son las de verificacion.css: casillas de 50 por 58, centros a 86 y a 82.
const PASO_X = 86
const PASO_Y = 82
const LINEAS: [number, number, number, number][] = [
  [-PASO_X + 25, -PASO_Y / 2, -25, -PASO_Y / 2],
  [25, -PASO_Y / 2, PASO_X - 25, -PASO_Y / 2],
  [-PASO_X, -PASO_Y / 2 + 29, -PASO_X, PASO_Y / 2 - 29],
  [0, -PASO_Y / 2 + 29, 0, PASO_Y / 2 - 29],
  [PASO_X, -PASO_Y / 2 + 29, PASO_X, PASO_Y / 2 - 29],
  [-PASO_X + 25, PASO_Y / 2, -25, PASO_Y / 2],
  [25, PASO_Y / 2, PASO_X - 25, PASO_Y / 2],
]

const COLORES = ['#34d399', '#86efac', '#22d3ee', '#60a5fa', '#a7f3d0', '#e0f2fe']

type Fase = 'escribiendo' | 'grilla' | 'lineas' | 'nucleo' | 'exito' | 'error'

export type Titulo = { antes: string; destacado: string }

const esperar = (ms: number) => new Promise((listo) => setTimeout(listo, ms))

// Siempre la misma secuencia de numeros: las chispas salen igual cada vez, y no cambian
// de lugar si la pantalla se vuelve a dibujar.
function azar(semilla: number) {
  let s = semilla
  return () => {
    s = (s * 1664525 + 1013904223) % 4294967296
    return s / 4294967296
  }
}

function crearChispas(): CSSProperties[] {
  const r = azar(7)
  return Array.from({ length: 44 }, (_, n) => {
    const angulo = r() * Math.PI * 2
    const distancia = 70 + r() * 135
    return {
      '--dx': `${Math.round(Math.cos(angulo) * distancia)}px`,
      '--dy': `${Math.round(Math.sin(angulo) * distancia * 0.8)}px`,
      '--t': `${3 + Math.round(r() * 6)}px`,
      '--c': COLORES[n % COLORES.length],
      '--r': r() < 0.55 ? '2px' : '50%',
      '--giro': `${Math.round((r() - 0.5) * 540)}deg`,
      '--dur': `${900 + Math.round(r() * 600)}ms`,
      '--retraso': `${Math.round(r() * 140)}ms`,
      // Un tercio se queda flotando alrededor del visto bueno, como polvo que no cae.
      '--final': r() < 0.35 ? '0.55' : '0',
    } as CSSProperties
  })
}

function crearPixeles(): CSSProperties[] {
  const r = azar(3)
  return Array.from({ length: 18 }, (_, n) => {
    return {
      '--px': `${Math.round((r() - 0.5) * 26)}px`,
      '--py': `${Math.round((r() - 0.5) * 26)}px`,
      '--t': `${3 + Math.round(r() * 3)}px`,
      '--c': COLORES[(n * 2) % COLORES.length],
      '--retraso': `${Math.round(r() * 600)}ms`,
    } as CSSProperties
  })
}

export default function VerificacionDelCodigo(props: {
  titulo: Titulo
  texto: string
  nota?: string
  // Lo que va entre el titulo y las casillas: el codigo QR, cuando hay que configurar la app.
  extra?: ReactNode
  pie?: ReactNode
  exito: { titulo: Titulo; texto: string }
  alRevisar: (codigo: string, celebrar: () => Promise<void>) => Promise<unknown>
  alVolver?: () => void
  // Se llega desde el inicio de sesion, que junto los trozos de su tarjeta: esta aparece
  // con ellos juntos y los separa.
  llegaJunto?: boolean
}) {
  const { titulo, texto, nota, extra, pie, exito, alRevisar, alVolver, llegaJunto = false } = props
  const [codigo, setCodigo] = useState('')
  const [fase, setFase] = useState<Fase>('escribiendo')
  const [rechazo, setRechazo] = useState<string | null>(null)
  const [enfocado, setEnfocado] = useState(false)
  const entrada = useRef<HTMLInputElement>(null)
  // Desde el inicio de sesion llega con los trozos juntos; si es lo primero que se abre (el
  // enlace del correo), se proyecta como la entrada.
  const vidrio = useCambioDelVidrio(llegaJunto ? 'llega' : 'aparece')

  // Cada intento lleva su numero. Lo que termina de un intento viejo, o despues de que la
  // pantalla se fue, no toca nada.
  const turno = useRef(0)
  useEffect(() => {
    const turnos = turno
    return () => {
      turnos.current += 1
    }
  }, [])

  // El campo se enfoca al abrir, y no con autoFocus: ese foco llega antes de que la
  // pantalla escuche, y la primera casilla no se encendia.
  useEffect(() => {
    entrada.current?.focus()
  }, [])

  const tiempos = useMemo(
    () => (window.matchMedia('(prefers-reduced-motion: reduce)').matches ? TIEMPOS_QUIETOS : TIEMPOS),
    [],
  )
  const chispas = useMemo(() => crearChispas(), [])
  const pixeles = useMemo(() => crearPixeles(), [])

  const escribible = fase === 'escribiendo'
  const activa = escribible && enfocado ? Math.min(codigo.length, DIGITOS - 1) : -1

  async function revisar(digitos: string) {
    turno.current += 1
    const mio = turno.current
    const sigue = () => turno.current === mio

    setRechazo(null)
    setFase('grilla')
    const recorrido = (async () => {
      await esperar(tiempos.grilla)
      if (!sigue()) return
      setFase('lineas')
      await esperar(tiempos.lineas)
      if (!sigue()) return
      setFase('nucleo')
      await esperar(tiempos.nucleo)
    })()

    const celebrar = async () => {
      await recorrido
      if (!sigue()) return
      setFase('exito')
      await esperar(tiempos.estallido)
    }

    try {
      await alRevisar(digitos, celebrar)
    } catch (e) {
      await recorrido
      if (!sigue()) return
      setRechazo(e instanceof Error ? e.message : String(e))
      setFase('error')
      await esperar(tiempos.temblor)
      if (!sigue()) return
      // El codigo cambia cada treinta segundos: el que fallo no sirve de nuevo.
      setCodigo('')
      setFase('escribiendo')
      entrada.current?.focus()
    }
  }

  function cambiar(valor: string) {
    if (!escribible) return
    const digitos = valor.replace(/\D/g, '').slice(0, DIGITOS)
    setCodigo(digitos)
    if (digitos.length > 0) setRechazo(null)
    if (digitos.length === DIGITOS) void revisar(digitos)
  }

  const revisando = fase === 'grilla' || fase === 'lineas' || fase === 'nucleo'
  const elTitulo = fase === 'exito' ? exito.titulo : titulo

  return (
    <main className="verificacion" data-fase={fase}>
      <section
        className="verificacion-tarjeta con-vidrio"
        data-cambio={vidrio.cambio?.modo}
        data-en-curso={vidrio.enCurso || undefined}
        aria-labelledby="verificacion-titulo"
      >
        <VidrioCortado cambio={vidrio.cambio} />

        <div className="verificacion-icono" aria-hidden="true">
          {fase === 'exito' ? <IconoEscudo /> : <IconoTelefono />}
        </div>
        <div className="verificacion-cabecera" key={fase === 'exito' ? 'exito' : 'pedir'}>
          <h1 className="verificacion-titulo" id="verificacion-titulo">
            {elTitulo.antes} <span className="verificacion-destacado">{elTitulo.destacado}</span>
          </h1>
          <p className="verificacion-texto">{fase === 'exito' ? exito.texto : texto}</p>
          {fase !== 'exito' && nota && <p className="verificacion-nota">{nota}</p>}
        </div>

        {extra}

        <div className="casillas">
          {Array.from({ length: DIGITOS }, (_, i) => (
            <span
              key={i}
              className={['casilla', codigo[i] ? 'llena' : '', i === activa ? 'activa' : ''].join(' ')}
              style={{ '--i': i, '--col': i % 3, '--fil': Math.floor(i / 3) } as CSSProperties}
              aria-hidden="true"
            >
              {codigo[i] ?? ''}
            </span>
          ))}

          <svg className="casillas-lineas" viewBox="-130 -70 260 140" aria-hidden="true">
            {LINEAS.map(([x1, y1, x2, y2], j) => (
              <line key={j} x1={x1} y1={y1} x2={x2} y2={y2} pathLength={1} style={{ '--j': j } as CSSProperties} />
            ))}
          </svg>

          <div className="nucleo" aria-hidden="true">
            <div className="nucleo-pixeles">
              {pixeles.map((estilo, n) => (
                <span key={n} className="pixel" style={estilo} />
              ))}
            </div>
          </div>

          <div className="chispas" aria-hidden="true">
            {chispas.map((estilo, n) => (
              <span key={n} className="chispa" style={estilo} />
            ))}
          </div>

          <div className="visto" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="22" height="22">
              <path d="M5 12.5l4.2 4.2L19 7" pathLength={1} />
            </svg>
          </div>

          <input
            ref={entrada}
            className="casillas-entrada"
            aria-label="Código de 6 dígitos"
            inputMode="numeric"
            autoComplete="one-time-code"
            readOnly={!escribible}
            value={codigo}
            onChange={(evento) => cambiar(evento.target.value)}
            onFocus={() => setEnfocado(true)}
            onBlur={() => setEnfocado(false)}
          />
        </div>

        <p className="solo-lector" aria-live="polite">
          {revisando ? 'Revisando el código…' : fase === 'exito' ? exito.texto : ''}
        </p>

        {fase === 'exito' ? (
          <p className="verificacion-sello">
            <IconoCandado /> Verificado y seguro
          </p>
        ) : (
          <div className="verificacion-abajo">
            <p className="verificacion-rechazo" role="alert">
              {rechazo}
            </p>
            {pie && <p className="verificacion-pie">{pie}</p>}
            {alVolver && (
              <button
                type="button"
                className="verificacion-volver"
                onClick={() => vidrio.irse(alVolver)}
                disabled={!escribible}
              >
                Volver
              </button>
            )}
          </div>
        )}
      </section>
    </main>
  )
}

function IconoTelefono() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8">
      <rect x="7" y="2.5" width="10" height="19" rx="2.5" />
      <path d="M10.5 18h3" strokeLinecap="round" />
    </svg>
  )
}

function IconoEscudo() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8">
      <path d="M12 2.8l7.5 3v5.6c0 4.6-3.2 8.3-7.5 9.8-4.3-1.5-7.5-5.2-7.5-9.8V5.8z" strokeLinejoin="round" />
      <path d="M8.6 12.2l2.4 2.4 4.5-4.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function IconoCandado() {
  return (
    <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2">
      <rect x="5" y="10.5" width="14" height="10" rx="2.2" />
      <path d="M8.5 10.5V7.8a3.5 3.5 0 017 0v2.7" strokeLinecap="round" />
    </svg>
  )
}
