import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent as TecladoReact, PointerEvent as PunteroReact, ReactNode } from 'react'

// Lo minimo que el panel necesita saber de cada medicion para armar el arbol.
export type EntradaDelArbol = {
  id: number
  codigo: string
  familia: string
  enunciado: string
  anio: number
  mes: number
}

// Las cuatro familias del producto minimo viable, con su color. Aparecen aunque
// todavia no tengan indicadores. Los colores evitan el verde, el ambar y el rojo,
// que ya significan estados del indicador, y se ven sobre el azul del panel.
const FAMILIAS = [
  { nombre: 'IAAPS', color: '#7fc8f8' },
  { nombre: 'COMGES', color: '#c3a6ff' },
  { nombre: 'Metas Sanitarias', color: '#f0a6e0' },
  { nombre: 'PRAPS', color: '#b9c8d8' },
]
const COLOR_OTRA_FAMILIA = '#cfe2f2'

const MESES = [
  'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
  'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
]

const ANCHO_INICIAL = 290
const ANCHO_MINIMO = 220
const ANCHO_MAXIMO = 480

// Para buscar sin que importen las mayusculas ni las tildes.
function normalizar(texto: string) {
  return texto.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
}

type NombreIcono = 'familia' | 'indicador' | 'mes' | 'buscar' | 'colapsar' | 'desplegar'

function Icono({ nombre, color }: { nombre: NombreIcono; color?: string }) {
  const dibujos: Record<NombreIcono, ReactNode> = {
    familia: <path d="M1.5 4h4.2l1.6 1.6h7.2v7.4h-13z" fill="currentColor" />,
    indicador: (
      <>
        <rect x="2" y="8" width="3" height="6" rx="0.6" fill="currentColor" />
        <rect x="6.5" y="4.5" width="3" height="9.5" rx="0.6" fill="currentColor" />
        <rect x="11" y="2" width="3" height="12" rx="0.6" fill="currentColor" />
      </>
    ),
    mes: (
      <>
        <rect x="2.25" y="3.25" width="11.5" height="10.5" rx="1.6" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <path d="M2.25 6.75h11.5M5.5 1.75v3M10.5 1.75v3" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </>
    ),
    buscar: (
      <>
        <circle cx="7" cy="7" r="4.4" fill="none" stroke="currentColor" strokeWidth="1.6" />
        <path d="M10.3 10.3l3.3 3.3" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      </>
    ),
    colapsar: (
      <path d="M9.5 3.5L5 8l4.5 4.5M13 3.5L8.5 8l4.5 4.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    ),
    desplegar: (
      <path d="M6.5 3.5L11 8l-4.5 4.5M3 3.5L7.5 8 3 12.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    ),
  }
  return (
    <svg className="icono" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" style={color ? { color } : undefined}>
      {dibujos[nombre]}
    </svg>
  )
}

// Una rama del arbol: se abre y se cierra con un clic.
function Rama(props: {
  etiqueta: string
  nivel: number
  icono: ReactNode
  abierta: boolean
  alAlternar: () => void
  children: ReactNode
}) {
  return (
    <li>
      <button
        className={`rama nivel-${props.nivel}`}
        aria-expanded={props.abierta}
        onClick={props.alAlternar}
        title={props.etiqueta}
      >
        <span className="rama-glifo" aria-hidden="true">▸</span>
        {props.icono}
        <span className="rama-texto">{props.etiqueta}</span>
      </button>
      {props.abierta && <ul>{props.children}</ul>}
    </li>
  )
}

export default function PanelLateral(props: {
  entradas: EntradaDelArbol[]
  elegida: number | null
  alElegir: (id: number) => void
}) {
  const { entradas, elegida, alElegir } = props

  // Parte colapsado a iconos, y al desplegarse el arbol parte con todo cerrado.
  const [colapsado, setColapsado] = useState(true)
  const [ancho, setAncho] = useState(ANCHO_INICIAL)
  const [abiertas, setAbiertas] = useState<Set<string>>(new Set())
  const [busqueda, setBusqueda] = useState('')
  const [flotante, setFlotante] = useState<{ familia: string; arriba: number } | null>(null)
  const buscador = useRef<HTMLInputElement>(null)
  const menuFlotante = useRef<HTMLDivElement>(null)

  // El menu flotante se cierra al hacer clic afuera o con Escape.
  useEffect(() => {
    if (flotante === null) return
    function alPresionar(evento: PointerEvent) {
      const objetivo = evento.target as Element
      if (!menuFlotante.current?.contains(objetivo) && !objetivo.closest('.riel-familia')) setFlotante(null)
    }
    function alTeclear(evento: KeyboardEvent) {
      if (evento.key === 'Escape') setFlotante(null)
    }
    document.addEventListener('pointerdown', alPresionar)
    document.addEventListener('keydown', alTeclear)
    return () => {
      document.removeEventListener('pointerdown', alPresionar)
      document.removeEventListener('keydown', alTeclear)
    }
  }, [flotante])

  const familias = [
    ...FAMILIAS,
    ...Array.from(new Set(entradas.map((e) => e.familia)))
      .filter((nombre) => !FAMILIAS.some((f) => f.nombre === nombre))
      .map((nombre) => ({ nombre, color: COLOR_OTRA_FAMILIA })),
  ]

  const consulta = normalizar(busqueda.trim())
  const buscando = consulta.length > 0

  // Mientras se busca, todo lo que coincide queda abierto.
  const estaAbierta = (clave: string) => buscando || abiertas.has(clave)

  function alternar(clave: string) {
    setAbiertas((antes) => {
      const despues = new Set(antes)
      if (despues.has(clave)) despues.delete(clave)
      else despues.add(clave)
      return despues
    })
  }

  function indicadoresDe(familia: string): [string, string][] {
    const unicos = Array.from(new Map(entradas.filter((e) => e.familia === familia).map((e) => [e.codigo, e.enunciado])))
    if (!buscando || normalizar(familia).includes(consulta)) return unicos
    return unicos.filter(([codigo, enunciado]) => normalizar(`${codigo} ${enunciado}`).includes(consulta))
  }

  const familiasVisibles = familias.filter(
    (f) => !buscando || normalizar(f.nombre).includes(consulta) || indicadoresDe(f.nombre).length > 0,
  )

  function ramasDe(familia: { nombre: string; color: string }) {
    const indicadores = indicadoresDe(familia.nombre)
    if (indicadores.length === 0) return <li className="vacio">Sin indicadores todavia</li>
    return indicadores.map(([codigo, enunciado]) => (
      <Rama
        key={codigo}
        etiqueta={`${codigo} · ${enunciado}`}
        nivel={2}
        icono={<Icono nombre="indicador" color={familia.color} />}
        abierta={estaAbierta(`indicador:${codigo}`)}
        alAlternar={() => alternar(`indicador:${codigo}`)}
      >
        {entradas
          .filter((e) => e.codigo === codigo)
          .map((e) => (
            <li key={e.id}>
              <button
                className={e.id === elegida ? 'hoja activo' : 'hoja'}
                aria-current={e.id === elegida ? 'page' : undefined}
                onClick={() => {
                  alElegir(e.id)
                  setFlotante(null)
                }}
              >
                <Icono nombre="mes" color={familia.color} />
                <span>{MESES[e.mes - 1]} {e.anio}</span>
              </button>
            </li>
          ))}
      </Rama>
    ))
  }

  function empezarArrastre(evento: PunteroReact<HTMLDivElement>) {
    evento.preventDefault()
    const inicioX = evento.clientX
    const inicioAncho = ancho
    function mover(e: PointerEvent) {
      setAncho(Math.min(ANCHO_MAXIMO, Math.max(ANCHO_MINIMO, inicioAncho + e.clientX - inicioX)))
    }
    function soltar() {
      window.removeEventListener('pointermove', mover)
      window.removeEventListener('pointerup', soltar)
    }
    window.addEventListener('pointermove', mover)
    window.addEventListener('pointerup', soltar)
  }

  function ajustarConTeclado(evento: TecladoReact<HTMLDivElement>) {
    if (evento.key === 'ArrowLeft') setAncho((a) => Math.max(ANCHO_MINIMO, a - 16))
    if (evento.key === 'ArrowRight') setAncho((a) => Math.min(ANCHO_MAXIMO, a + 16))
  }

  function desplegar(conBuscador: boolean) {
    setColapsado(false)
    setFlotante(null)
    // El buscador existe recien cuando el panel se despliega.
    if (conBuscador) setTimeout(() => buscador.current?.focus(), 0)
  }

  if (colapsado) {
    const familiaFlotante = flotante ? familias.find((f) => f.nombre === flotante.familia) : undefined
    return (
      <aside className="lateral colapsado">
        <div className="marca-k" title="KRISHNA — Plataforma de Gobernanza de Indicadores para la APS">K</div>
        <button className="boton-riel" onClick={() => desplegar(false)} title="Desplegar el panel" aria-label="Desplegar el panel">
          <Icono nombre="desplegar" />
        </button>
        <button className="boton-riel" onClick={() => desplegar(true)} title="Buscar indicador" aria-label="Buscar indicador">
          <Icono nombre="buscar" />
        </button>
        <div className="riel-separador" />
        {familias.map((f) => (
          <button
            key={f.nombre}
            className="boton-riel riel-familia"
            aria-expanded={flotante?.familia === f.nombre}
            aria-label={f.nombre}
            title={f.nombre}
            onClick={(evento) => {
              const arriba = evento.currentTarget.getBoundingClientRect().top
              setFlotante(flotante?.familia === f.nombre ? null : { familia: f.nombre, arriba })
            }}
          >
            <Icono nombre="familia" color={f.color} />
          </button>
        ))}
        <div className="pie-usuario" />

        {flotante && familiaFlotante && (
          <div className="flotante" ref={menuFlotante} style={{ top: flotante.arriba }} role="dialog" aria-label={familiaFlotante.nombre}>
            <div className="flotante-titulo">
              <Icono nombre="familia" color={familiaFlotante.color} />
              {familiaFlotante.nombre}
            </div>
            <ul>{ramasDe(familiaFlotante)}</ul>
          </div>
        )}
      </aside>
    )
  }

  return (
    <aside className="lateral" style={{ width: ancho }}>
      <div className="cabecera-lateral">
        <div>
          <div className="marca">KRISHNA</div>
          <div className="marca-sub">Plataforma de Gobernanza de Indicadores para la APS</div>
        </div>
        <button className="boton-riel" onClick={() => setColapsado(true)} title="Colapsar el panel" aria-label="Colapsar el panel">
          <Icono nombre="colapsar" />
        </button>
      </div>

      <label className="buscador">
        <Icono nombre="buscar" />
        <input
          ref={buscador}
          type="search"
          placeholder="Buscar indicador..."
          aria-label="Buscar indicador"
          value={busqueda}
          onChange={(evento) => {
            setBusqueda(evento.target.value)
            // Al borrar la busqueda, el arbol vuelve a quedar todo cerrado.
            if (evento.target.value.trim() === '') setAbiertas(new Set())
          }}
        />
      </label>

      <nav className="arbol" aria-label="Indicadores">
        <div className="arbol-rotulo">Indicadores</div>
        <ul>
          {familiasVisibles.map((f) => (
            <Rama
              key={f.nombre}
              etiqueta={f.nombre}
              nivel={1}
              icono={<Icono nombre="familia" color={f.color} />}
              abierta={estaAbierta(`familia:${f.nombre}`)}
              alAlternar={() => alternar(`familia:${f.nombre}`)}
            >
              {ramasDe(f)}
            </Rama>
          ))}
          {buscando && familiasVisibles.length === 0 && <li className="vacio">Nada coincide con "{busqueda}"</li>}
        </ul>
      </nav>

      <div className="pie-usuario" />

      <div
        className="tirador"
        role="separator"
        aria-orientation="vertical"
        aria-label="Ancho del panel"
        aria-valuenow={ancho}
        aria-valuemin={ANCHO_MINIMO}
        aria-valuemax={ANCHO_MAXIMO}
        tabIndex={0}
        onPointerDown={empezarArrastre}
        onKeyDown={ajustarConTeclado}
      />
    </aside>
  )
}
