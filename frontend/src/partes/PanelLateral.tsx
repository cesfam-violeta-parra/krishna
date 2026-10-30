import { useCallback, useEffect, useRef, useState } from 'react'
import type { KeyboardEvent as TecladoReact, PointerEvent as PunteroReact, ReactNode } from 'react'
import { usePuede, useSesionActual } from '../datos/sesion'
import { MESES, esTrabajoFuturo, familiasDe } from '../formatos'
import type { Vista } from '../navegacion/rutas'
import CambiarMiClave from './CambiarMiClave'
import '../estilos/panel.css'

// Lo minimo que el panel necesita saber de cada medicion para armar el arbol.
// Un mes de un indicador, como hoja del arbol.
export type EntradaDelArbol = {
  id: number
  codigo: string
  familia: string
  enunciado: string
  anio: number
  mes: number
}

// Un indicador, como rama del arbol. Sus meses no vienen aqui: se piden al abrirlo.
// Uno sin cifras tambien esta: se ve, se encuentra al buscar y abre su ficha, pero no
// despliega meses.
export type IndicadorDelArbol = {
  codigo: string
  familia: string
  enunciado: string
  sinCifra?: boolean
}

const ANCHO_COLAPSADO = 60
const ANCHO_INICIAL = 290
const ANCHO_MINIMO = 220
const ANCHO_MAXIMO = 480
// Bajo este ancho de ventana el panel desplegado no empuja al contenido —no quedaria
// sitio para nada—: se abre encima, y se cierra solo al elegir algo.
const ANGOSTO = '(max-width: 760px)'
// Donde se recuerda si el panel quedo abierto o cerrado, en este navegador.
const PREFERENCIA = 'krishna:panel'

function esAngosta() {
  return window.matchMedia(ANGOSTO).matches
}

// En una pantalla ancha el panel parte desplegado, para que se lea donde esta cada cosa
// sin adivinar iconos; en una mediana parte cerrado, para dejarle sitio al contenido. Si
// alguien ya lo abrio o lo cerro, se respeta. En un telefono parte siempre cerrado.
const ANCHA = 1100

function partirColapsado() {
  if (esAngosta()) return true
  try {
    const recordado = window.localStorage.getItem(PREFERENCIA)
    if (recordado !== null) return recordado === 'colapsado'
  } catch {
    // Sin almacenamiento se decide por el ancho.
  }
  return window.innerWidth < ANCHA
}

function recordar(colapsado: boolean) {
  if (esAngosta()) return
  try {
    window.localStorage.setItem(PREFERENCIA, colapsado ? 'colapsado' : 'desplegado')
  } catch {
    // Sin almacenamiento, el panel solo no recuerda: no es para detenerse.
  }
}

// Si la ventana se vuelve angosta con el panel abierto, se cierra: abierto taparia todo.
function useAngosta(alAngostarse: () => void) {
  const [angosta, setAngosta] = useState(esAngosta)
  useEffect(() => {
    const consulta = window.matchMedia(ANGOSTO)
    const alCambiar = () => {
      setAngosta(consulta.matches)
      if (consulta.matches) alAngostarse()
    }
    consulta.addEventListener('change', alCambiar)
    return () => consulta.removeEventListener('change', alCambiar)
  }, [alAngostarse])
  return angosta
}

// Para buscar sin que importen las mayusculas ni las tildes.
function normalizar(texto: string) {
  return texto.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
}

type NombreIcono =
  | 'indicadores' | 'subir' | 'familia' | 'indicador' | 'anio' | 'mes' | 'buscar' | 'colapsar'
  | 'desplegar' | 'chevron' | 'meta' | 'poblacion' | 'plantilla' | 'indice' | 'sintesis' | 'auditoria' | 'compromiso'
  | 'salir'

function Icono({ nombre, color }: { nombre: NombreIcono; color?: string }) {
  const dibujos: Record<NombreIcono, ReactNode> = {
    indicadores: (
      <>
        <rect x="2" y="2" width="5" height="5" rx="1.2" fill="currentColor" />
        <rect x="9" y="2" width="5" height="5" rx="1.2" fill="currentColor" />
        <rect x="2" y="9" width="5" height="5" rx="1.2" fill="currentColor" />
        <rect x="9" y="9" width="5" height="5" rx="1.2" fill="currentColor" />
      </>
    ),
    subir: (
      <>
        <path d="M8 2.5v8" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        <path d="M4.8 5.7L8 2.5l3.2 3.2" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M2.5 11.5v1.2a1 1 0 001 1h9a1 1 0 001-1v-1.2" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      </>
    ),
    familia: <path d="M1.5 4h4.2l1.6 1.6h7.2v7.4h-13z" fill="currentColor" />,
    indicador: (
      <>
        <rect x="2" y="8" width="3" height="6" rx="0.6" fill="currentColor" />
        <rect x="6.5" y="4.5" width="3" height="9.5" rx="0.6" fill="currentColor" />
        <rect x="11" y="2" width="3" height="12" rx="0.6" fill="currentColor" />
      </>
    ),
    anio: (
      <>
        <rect x="2.25" y="3.25" width="11.5" height="10.5" rx="1.6" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <path d="M2.25 6.75h11.5" stroke="currentColor" strokeWidth="1.5" />
        <rect x="4.75" y="9" width="6.5" height="2.75" rx="0.8" fill="currentColor" />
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
    meta: (
      <>
        <circle cx="8" cy="8" r="5.7" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="8" cy="8" r="2.4" fill="currentColor" />
      </>
    ),
    poblacion: (
      <>
        <circle cx="5.6" cy="5.2" r="2.3" fill="currentColor" />
        <path d="M1.6 13.2c0-2.4 1.8-4.1 4-4.1s4 1.7 4 4.1z" fill="currentColor" />
        <circle cx="11.2" cy="5.8" r="1.9" fill="currentColor" opacity="0.7" />
        <path d="M9.4 9.5c.5-.3 1.1-.5 1.8-.5 1.9 0 3.2 1.5 3.2 3.6h-3.6" fill="currentColor" opacity="0.7" />
      </>
    ),
    plantilla: (
      <>
        <rect x="3" y="2.5" width="10" height="12" rx="1.6" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <path d="M6 2.5h4v2H6z" fill="currentColor" />
        <path d="M5.6 8.2l1.4 1.4 2.8-2.8" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M5.8 12h4.4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </>
    ),
    indice: (
      <>
        <path d="M2.2 11.8a5.8 5.8 0 0111.6 0" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <path d="M8 11.8l2.9-3.9" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        <circle cx="8" cy="11.8" r="1.4" fill="currentColor" />
      </>
    ),
    // Tres barras apiladas de largo distinto: cuantos hay en cada estado, por familia.
    sintesis: (
      <>
        <rect x="2" y="3" width="12" height="2.4" rx="1.2" fill="currentColor" opacity="0.45" />
        <rect x="2" y="3" width="7" height="2.4" rx="1.2" fill="currentColor" />
        <rect x="2" y="6.8" width="12" height="2.4" rx="1.2" fill="currentColor" opacity="0.45" />
        <rect x="2" y="6.8" width="9.5" height="2.4" rx="1.2" fill="currentColor" />
        <rect x="2" y="10.6" width="12" height="2.4" rx="1.2" fill="currentColor" opacity="0.45" />
        <rect x="2" y="10.6" width="4.5" height="2.4" rx="1.2" fill="currentColor" />
      </>
    ),
    // Una lista con un visto en la primera linea: lo que se prometio y lo que ya se cumplio.
    compromiso: (
      <>
        <path d="M3 4.2l1.3 1.3L6.6 3.2" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M8.5 4.3h5M8.5 8h5M8.5 11.7h5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <circle cx="4.6" cy="8" r="1.4" fill="none" stroke="currentColor" strokeWidth="1.3" />
        <circle cx="4.6" cy="11.7" r="1.4" fill="none" stroke="currentColor" strokeWidth="1.3" />
      </>
    ),
    // Un escudo con un visto: lo que resguarda que nada se cambie sin quedar anotado.
    auditoria: (
      <>
        <path
          d="M8 1.8l5 2v4.1c0 3.1-2.1 5.4-5 6.3-2.9-.9-5-3.2-5-6.3V3.8l5-2z"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinejoin="round"
        />
        <path d="M5.8 8.1l1.5 1.5 3-3" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </>
    ),
    salir: (
      <>
        <path d="M6.5 2.75H3.75a1 1 0 00-1 1v8.5a1 1 0 001 1H6.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <path d="M7 8h6.5M10.75 5.25L13.5 8l-2.75 2.75" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </>
    ),
    chevron: (
      <path d="M6.25 4L10.25 8l-4 4" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    ),
  }
  return (
    <svg className="icono" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" style={color ? { color } : undefined}>
      {dibujos[nombre]}
    </svg>
  )
}

// El numero de la insignia con lo que significa, para el titulo.
function contar(valor: number, singular: string, plural: string) {
  return { valor, titulo: `${valor} ${valor === 1 ? singular : plural}` }
}

// Una rama del arbol, con dos botones que hacen cosas distintas: la flecha despliega y
// contrae, y el nombre abre esa pantalla en el dashboard. Antes el clic hacia las dos
// cosas a la vez y no se podia mirar el arbol sin cambiar lo que se estaba viendo.
function Rama(props: {
  etiqueta: string
  titulo?: string
  nivel: number
  icono: ReactNode
  abierta: boolean
  alAlternar: () => void
  // Sin esto, el nombre tambien despliega: es el caso de las ramas que no tienen
  // pantalla propia, como el anio.
  alAbrir?: () => void
  cantidad?: { valor: number; titulo: string }
  activa?: boolean
  children: ReactNode
}) {
  return (
    <li>
      <div className={props.activa ? `rama-fila nivel-${props.nivel} activa` : `rama-fila nivel-${props.nivel}`}>
        <button
          className="rama-glifo"
          aria-expanded={props.abierta}
          aria-label={`${props.abierta ? 'Contraer' : 'Desplegar'} ${props.etiqueta}`}
          onClick={props.alAlternar}
        >
          <Icono nombre="chevron" />
        </button>
        <button
          className="rama"
          aria-current={props.activa ? 'page' : undefined}
          onClick={props.alAbrir ?? props.alAlternar}
          title={props.titulo ?? props.etiqueta}
        >
          {props.icono}
          <span className="rama-texto">{props.etiqueta}</span>
          {props.cantidad !== undefined && (
            <span className="contador" title={props.cantidad.titulo}>
              {props.cantidad.valor}
            </span>
          )}
        </button>
      </div>
      {props.abierta && <ul>{props.children}</ul>}
    </li>
  )
}

// Las iniciales del nombre, para cuando el panel esta colapsado y no cabe entero.
function iniciales(nombre: string) {
  return nombre
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((parte) => parte[0].toUpperCase())
    .join('')
}

// El pie del panel: quien esta adentro, como cambiar su contraseña y como salir.
// Colapsado no cabe el nombre: van sus iniciales, y al tocarlas el panel se despliega y
// muestra el resto.
function PieDeUsuario({ colapsado, alDesplegar }: { colapsado: boolean; alDesplegar: () => void }) {
  const { sesion, salir } = useSesionActual()
  // Quien ve solo lo de su unidad la lleva al lado del rol: dice por que ve lo que ve.
  const rol = sesion.unidad ? `${sesion.nombre_del_rol} · ${sesion.unidad}` : sesion.nombre_del_rol
  const quien = `${sesion.nombre} · ${rol}`

  if (colapsado) {
    return (
      <div className="pie-usuario">
        <button className="avatar" onClick={alDesplegar} title={quien} aria-label={`${quien}. Desplegar el panel`}>
          {iniciales(sesion.nombre)}
        </button>
      </div>
    )
  }
  return (
    <div className="pie-usuario">
      <span className="avatar" aria-hidden="true">
        {iniciales(sesion.nombre)}
      </span>
      <span className="pie-quien">
        <span className="pie-nombre">{sesion.nombre}</span>
        <span className="pie-rol">{rol}</span>
      </span>
      <CambiarMiClave />
      <button className="boton-riel" onClick={salir} title="Cerrar sesión" aria-label="Cerrar sesión">
        <Icono nombre="salir" />
      </button>
    </div>
  )
}

export default function PanelLateral(props: {
  indicadores: IndicadorDelArbol[]
  // Los meses de un indicador, si ya llegaron; undefined mientras no se han pedido o
  // vienen en camino.
  mesesDe: (codigo: string) => EntradaDelArbol[] | undefined
  alPedirMeses: (codigo: string) => void
  elegida: number | null
  alElegir: (id: number) => void
  vista: Vista
  alCambiarVista: (vista: Vista) => void
  familiaAbierta: string | null
  alAbrirFamilia: (familia: string) => void
  codigoAbierto: string | null
  alAbrirIndicador: (codigo: string) => void
  // Cuantos libros faltan por procesar: los que viajan y los que esperan su turno.
  librosPorProcesar: number
  // El panel manda su ancho hacia arriba: quien arma la columna de la grilla es el
  // armazon, y es ahi donde la transicion se puede animar.
  alCambiarAncho: (ancho: number) => void
}) {
  const { indicadores, mesesDe, alPedirMeses, elegida, vista, familiaAbierta, codigoAbierto, alCambiarAncho } = props

  // En una ventana angosta, elegir algo cierra el panel: si no, taparia lo elegido.
  function yCerrarSiAngosta<T extends unknown[]>(accion: (...args: T) => void) {
    return (...args: T) => {
      accion(...args)
      if (esAngosta()) setColapsado(true)
    }
  }
  const alCambiarVista = yCerrarSiAngosta(props.alCambiarVista)
  const alAbrirFamilia = yCerrarSiAngosta(props.alAbrirFamilia)
  const alAbrirIndicador = yCerrarSiAngosta(props.alAbrirIndicador)
  const alElegir = yCerrarSiAngosta(props.alElegir)

  // Libros REM, el indice y la sintesis no son de todos los roles: a quien no le tocan
  // no se le ofrecen. Metas, poblacion y plantillas las ve cualquiera; cambiarlas, no.
  const veLibros = usePuede('manejar_libros')
  const veIndice = usePuede('ver_indice')
  const veSintesis = usePuede('ver_sintesis')
  const veAuditoria = usePuede('ver_auditoria')
  const veCompromisos = usePuede('ver_compromisos')

  // Al desplegarse el arbol parte con todo cerrado.
  const [colapsado, setColapsadoSinRecordar] = useState(partirColapsado)
  function setColapsado(nuevo: boolean) {
    setColapsadoSinRecordar(nuevo)
    recordar(nuevo)
  }
  const cerrarSinRecordar = useCallback(() => setColapsadoSinRecordar(true), [])
  const angosta = useAngosta(cerrarSinRecordar)
  const [ancho, setAncho] = useState(ANCHO_INICIAL)
  const [abiertas, setAbiertas] = useState<Set<string>>(new Set())
  const [busqueda, setBusqueda] = useState('')
  // Colapsado, el icono de Indicadores abre un menu flotante a la altura del boton.
  const [flotante, setFlotante] = useState<{ arriba: number } | null>(null)
  // Verdadero solo mientras se arrastra el borde derecho: apaga la animacion del ancho.
  const [arrastrando, setArrastrando] = useState(false)
  const buscador = useRef<HTMLInputElement>(null)
  const menuFlotante = useRef<HTMLDivElement>(null)
  // Cuantas veces se pidio ir al buscador. El buscador existe recien cuando el panel se
  // despliega, asi que el foco se da despues de dibujar, en un efecto, y no con un
  // temporizador que nadie cancela. Al colapsar vuelve a cero, para que desplegar sin
  // buscar no lleve el foco al buscador.
  const [irAlBuscador, setIrAlBuscador] = useState(0)

  useEffect(() => {
    if (irAlBuscador > 0 && !colapsado) buscador.current?.focus()
  }, [irAlBuscador, colapsado])

  // El panel es una celda de una grilla, y ahi el navegador no anima el ancho de la
  // celda —ni siquiera empieza la transicion, esta medido—: lo que si se anima es la
  // columna. Por eso el ancho viaja hacia arriba, a quien arma la grilla, y el panel
  // solo la llena.
  useEffect(() => {
    alCambiarAncho(colapsado || angosta ? ANCHO_COLAPSADO : ancho)
  }, [colapsado, angosta, ancho, alCambiarAncho])

  // Arrastrando el borde, el ancho tiene que seguir al dedo sin transicion: con ella
  // iria siempre unas centesimas atras y se sentiria pegajoso.
  useEffect(() => {
    document.documentElement.toggleAttribute('data-panel-arrastrando', arrastrando)
  }, [arrastrando])

  // La tecla / abre el buscador desde cualquier parte, salvo mientras se escribe.
  useEffect(() => {
    function alTeclear(evento: KeyboardEvent) {
      if (evento.key !== '/' || evento.metaKey || evento.ctrlKey || evento.altKey) return
      if ((evento.target as Element).closest('input, textarea, select, [contenteditable="true"]')) return
      evento.preventDefault()
      setColapsadoSinRecordar(false)
      setFlotante(null)
      setIrAlBuscador((veces) => veces + 1)
    }
    document.addEventListener('keydown', alTeclear)
    return () => document.removeEventListener('keydown', alTeclear)
  }, [])

  // El menu flotante se cierra al hacer clic afuera o con Escape.
  useEffect(() => {
    if (flotante === null) return
    function alPresionar(evento: PointerEvent) {
      const objetivo = evento.target as Element
      if (!menuFlotante.current?.contains(objetivo) && !objetivo.closest('.riel-seccion')) setFlotante(null)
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

  const familias = familiasDe(indicadores.map((i) => i.familia))
  const porProcesarTexto =
    props.librosPorProcesar > 0 ? `Libros REM: ${props.librosPorProcesar} por procesar` : 'Libros REM'

  const consulta = normalizar(busqueda.trim())
  const buscando = consulta.length > 0

  // Mientras se busca, todo lo que coincide queda abierto.
  const estaAbierta = (clave: string) => buscando || abiertas.has(clave)

  // Los meses de un indicador se piden cuando su rama se abre. Va en un efecto y no en
  // el clic porque una rama tambien se abre sola: mientras se busca, todas las que
  // coinciden quedan abiertas.
  const codigosAbiertos = indicadores
    .filter((i) => !i.sinCifra && estaAbierta(`indicador:${i.codigo}`))
    .map((i) => i.codigo)
    .join('|')
  useEffect(() => {
    if (codigosAbiertos === '') return
    for (const codigo of codigosAbiertos.split('|')) alPedirMeses(codigo)
  }, [codigosAbiertos, alPedirMeses])

  function alternar(clave: string) {
    setAbiertas((antes) => {
      const despues = new Set(antes)
      if (despues.has(clave)) despues.delete(clave)
      else despues.add(clave)
      return despues
    })
  }

  // Flechas arriba y abajo recorren el arbol; derecha abre o baja al primer hijo;
  // izquierda cierra o sube al padre. Inicio y Fin van al primero y al ultimo.
  function navegarConTeclado(evento: TecladoReact<HTMLElement>) {
    const botones = Array.from(evento.currentTarget.querySelectorAll<HTMLButtonElement>('.rama, .hoja'))
    const actual = document.activeElement as HTMLButtonElement
    const indice = botones.indexOf(actual)
    if (indice === -1) return

    function enfocar(posicion: number) {
      evento.preventDefault()
      botones[Math.max(0, Math.min(botones.length - 1, posicion))].focus()
    }

    // El que despliega es el boton de la flecha, al lado del nombre.
    const esRama = actual.classList.contains('rama')
    const flecha = actual.previousElementSibling as HTMLButtonElement | null
    const abierta = flecha?.getAttribute('aria-expanded') === 'true'

    if (evento.key === 'ArrowDown') enfocar(indice + 1)
    else if (evento.key === 'ArrowUp') enfocar(indice - 1)
    else if (evento.key === 'Home') enfocar(0)
    else if (evento.key === 'End') enfocar(botones.length - 1)
    else if (evento.key === 'ArrowRight' && esRama) {
      evento.preventDefault()
      if (!abierta) flecha?.click()
      else enfocar(indice + 1)
    } else if (evento.key === 'ArrowLeft') {
      evento.preventDefault()
      if (esRama && abierta && !buscando) flecha?.click()
      else {
        actual
          .closest('ul')
          ?.closest('li')
          ?.querySelector<HTMLButtonElement>(':scope > .rama-fila > .rama')
          ?.focus()
      }
    }
  }

  function indicadoresDe(familia: string): IndicadorDelArbol[] {
    const unicos = indicadores.filter((i) => i.familia === familia)
    if (!buscando || normalizar(familia).includes(consulta)) return unicos
    return unicos.filter((i) => normalizar(`${i.codigo} ${i.enunciado}`).includes(consulta))
  }

  const familiasVisibles = familias.filter(
    (f) => !buscando || normalizar(f.nombre).includes(consulta) || indicadoresDe(f.nombre).length > 0,
  )

  // Los periodos de un indicador agrupados por anio, del mas nuevo al mas viejo.
  // El orden lo trae la lista: viene por anio y mes descendentes.
  function aniosDe(codigo: string): [number, EntradaDelArbol[]][] {
    const anios = new Map<number, EntradaDelArbol[]>()
    for (const entrada of mesesDe(codigo) ?? []) {
      const meses = anios.get(entrada.anio)
      if (meses) meses.push(entrada)
      else anios.set(entrada.anio, [entrada])
    }
    return Array.from(anios)
  }

  function ramasDe(familia: { nombre: string; color: string }) {
    const indicadores = indicadoresDe(familia.nombre)
    if (indicadores.length === 0) {
      return <li className="vacio">{esTrabajoFuturo(familia.nombre) ? 'Trabajo futuro' : 'Sin indicadores todavía'}</li>
    }
    // La rama muestra el codigo del indicador; el enunciado completo queda en el titulo.
    return indicadores.map(({ codigo, enunciado, sinCifra }) =>
      sinCifra ? (
        <li key={codigo}>
          <div
            className={
              vista === 'indicador' && codigoAbierto === codigo
                ? 'rama-fila nivel-2 sin-cifra activa'
                : 'rama-fila nivel-2 sin-cifra'
            }
          >
            <span className="rama-glifo" aria-hidden="true" />
            <button
              className="rama"
              aria-current={vista === 'indicador' && codigoAbierto === codigo ? 'page' : undefined}
              title={`${enunciado} · todavía sin cifras`}
              onClick={() => {
                alAbrirIndicador(codigo)
                setFlotante(null)
              }}
            >
              <Icono nombre="indicador" color={familia.color} />
              <span className="rama-texto">{codigo}</span>
              <span className="contador sin-cifra">sin cifras</span>
            </button>
          </div>
        </li>
      ) : (
      <Rama
        key={codigo}
        etiqueta={codigo}
        titulo={enunciado}
        nivel={2}
        icono={<Icono nombre="indicador" color={familia.color} />}
        abierta={estaAbierta(`indicador:${codigo}`)}
        activa={vista === 'indicador' && codigoAbierto === codigo}
        alAlternar={() => alternar(`indicador:${codigo}`)}
        alAbrir={() => {
          alAbrirIndicador(codigo)
          setFlotante(null)
        }}
      >
        {mesesDe(codigo) === undefined && <li className="vacio">Cargando…</li>}
        {aniosDe(codigo).map(([anio, meses]) => (
          <Rama
            key={anio}
            etiqueta={String(anio)}
            nivel={3}
            icono={<Icono nombre="anio" color={familia.color} />}
            abierta={estaAbierta(`anio:${codigo}:${anio}`)}
            alAlternar={() => alternar(`anio:${codigo}:${anio}`)}
            cantidad={contar(meses.length, 'mes', 'meses')}
          >
            {meses.map((e) => (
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
                  {/* El anio ya lo dice la rama de arriba. */}
                  <span>{MESES[e.mes - 1]}</span>
                </button>
              </li>
            ))}
          </Rama>
        ))}
      </Rama>
      ),
    )
  }

  // Las familias con su arbol, que van dentro de Indicadores en el panel y en el menu flotante.
  function ramasDeFamilias() {
    return (
      <>
        {familiasVisibles.map((f) => (
          <Rama
            key={f.nombre}
            etiqueta={f.nombre}
            nivel={1}
            icono={<Icono nombre="familia" color={f.color} />}
            abierta={estaAbierta(`familia:${f.nombre}`)}
            activa={vista === 'familia' && familiaAbierta === f.nombre}
            alAlternar={() => alternar(`familia:${f.nombre}`)}
            alAbrir={() => {
              alAbrirFamilia(f.nombre)
              setFlotante(null)
            }}
            cantidad={contar(
              indicadores.filter((i) => i.familia === f.nombre).length,
              'indicador', 'indicadores',
            )}
          >
            {ramasDe(f)}
          </Rama>
        ))}
        {buscando && familiasVisibles.length === 0 && <li className="vacio en-familias">Nada coincide con "{busqueda}"</li>}
      </>
    )
  }

  function empezarArrastre(evento: PunteroReact<HTMLDivElement>) {
    evento.preventDefault()
    const inicioX = evento.clientX
    const inicioAncho = ancho
    // Abrir y cerrar el panel se anima; arrastrar su borde, no. Con la transicion
    // puesta, el ancho iria siempre unas centesimas atras del dedo y el arrastre se
    // sentiria pegajoso.
    setArrastrando(true)
    function mover(e: PointerEvent) {
      setAncho(Math.min(ANCHO_MAXIMO, Math.max(ANCHO_MINIMO, inicioAncho + e.clientX - inicioX)))
    }
    function soltar() {
      setArrastrando(false)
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
    if (conBuscador) setIrAlBuscador((veces) => veces + 1)
  }

  if (colapsado) {
    return (
      <aside className="lateral colapsado">
        <img
          className="marca-k"
          src="/icono-neon.png"
          alt="KRISHNA"
          width={38}
          height={38}
          title="KRISHNA — Plataforma de Gobernanza de Indicadores para la APS"
        />
        <button className="boton-riel" onClick={() => desplegar(true)} title="Buscar indicador (tecla /)" aria-label="Buscar indicador">
          <Icono nombre="buscar" />
        </button>
        <div className="riel-separador" />
        {veSintesis && (
          <button
            className="boton-riel"
            aria-current={vista === 'sintesis' ? 'page' : undefined}
            onClick={() => alCambiarVista('sintesis')}
            title="Cuadro síntesis"
            aria-label="Cuadro síntesis"
          >
            <Icono nombre="sintesis" />
          </button>
        )}
        <button
          className="boton-riel riel-seccion"
          aria-expanded={flotante !== null}
          aria-current={vista === 'indicadores' ? 'page' : undefined}
          aria-label="Indicadores"
          title="Indicadores"
          onClick={(evento) => {
            const arriba = evento.currentTarget.getBoundingClientRect().top
            setFlotante(flotante === null ? { arriba } : null)
            alCambiarVista('indicadores')
          }}
        >
          <Icono nombre="indicadores" />
        </button>
        {veIndice && (
          <button
            className="boton-riel"
            aria-current={vista === 'indice' ? 'page' : undefined}
            onClick={() => alCambiarVista('indice')}
            title="Índice IAAPS"
            aria-label="Índice IAAPS"
          >
            <Icono nombre="indice" />
          </button>
        )}
        {veLibros && (
          <button
            className="boton-riel"
            aria-current={vista === 'carga' ? 'page' : undefined}
            onClick={() => alCambiarVista('carga')}
            title={porProcesarTexto}
            aria-label={porProcesarTexto}
          >
            <Icono nombre="subir" />
            {props.librosPorProcesar > 0 && <span className="riel-cuenta">{props.librosPorProcesar}</span>}
          </button>
        )}
        <button
          className="boton-riel"
          aria-current={vista === 'metas' ? 'page' : undefined}
          onClick={() => alCambiarVista('metas')}
          title="Metas"
          aria-label="Metas"
        >
          <Icono nombre="meta" />
        </button>
        <button
          className="boton-riel"
          aria-current={vista === 'poblacion' ? 'page' : undefined}
          onClick={() => alCambiarVista('poblacion')}
          title="Población"
          aria-label="Población"
        >
          <Icono nombre="poblacion" />
        </button>
        <button
          className="boton-riel"
          aria-current={vista === 'plantillas' ? 'page' : undefined}
          onClick={() => alCambiarVista('plantillas')}
          title="Plantillas"
          aria-label="Plantillas"
        >
          <Icono nombre="plantilla" />
        </button>
        {veCompromisos && (
          <button
            className="boton-riel"
            aria-current={vista === 'compromisos' ? 'page' : undefined}
            onClick={() => alCambiarVista('compromisos')}
            title="Compromisos"
            aria-label="Compromisos"
          >
            <Icono nombre="compromiso" />
          </button>
        )}
        {veAuditoria && (
          <button
            className="boton-riel"
            aria-current={vista === 'auditoria' ? 'page' : undefined}
            onClick={() => alCambiarVista('auditoria')}
            title="Auditoría"
            aria-label="Auditoría"
          >
            <Icono nombre="auditoria" />
          </button>
        )}

        {/* Desplegar no es una seccion mas del arbol: es lo que manda sobre el panel.
            Arriba, metido entre el logotipo y el buscador, se leia como un icono de
            navegacion mas. Va abajo, separado de lo que navega. */}
        <button
          className="boton-riel abajo"
          onClick={() => desplegar(false)}
          title="Desplegar el panel"
          aria-label="Desplegar el panel"
        >
          <Icono nombre="desplegar" />
        </button>
        <PieDeUsuario colapsado alDesplegar={() => desplegar(false)} />

        {flotante && (
          <div
            className="flotante"
            ref={menuFlotante}
            style={{ top: flotante.arriba }}
            role="dialog"
            aria-label="Indicadores"
            onKeyDown={navegarConTeclado}
          >
            <div className="flotante-titulo">
              <Icono nombre="indicadores" />
              Indicadores
            </div>
            <ul>{ramasDeFamilias()}</ul>
          </div>
        )}
      </aside>
    )
  }

  return (
    <>
    {angosta && (
      <button className="lateral-fondo" aria-label="Cerrar el panel" onClick={() => setColapsado(true)} />
    )}
    <aside className={angosta ? 'lateral sobrepuesto' : 'lateral'}>
      {/* Este logotipo esta dibujado para fondo oscuro —trazo claro y resplandor—, asi
          que va directo sobre el panel: no necesita la banda clara que necesitaba el de
          tinta azul. */}
      <div className="banda-marca">
        <img className="marca-logo" src="/logo-neon.png" alt="KRISHNA" width={248} height={86} />
      </div>

      <div className="marca-sub">Plataforma de Gobernanza de Indicadores para la APS</div>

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
        <kbd className="atajo" aria-hidden="true">/</kbd>
      </label>

      <nav className="arbol" aria-label="Navegacion" onKeyDown={navegarConTeclado}>
        <ul>
          {veSintesis && (
            <li>
              <div className={vista === 'sintesis' ? 'rama-fila nivel-0 activa' : 'rama-fila nivel-0'}>
                <span className="rama-glifo" aria-hidden="true" />
                <button
                  className="rama"
                  aria-current={vista === 'sintesis' ? 'page' : undefined}
                  onClick={() => alCambiarVista('sintesis')}
                >
                  <Icono nombre="sintesis" />
                  <span className="rama-texto">Cuadro síntesis</span>
                </button>
              </div>
            </li>
          )}
          <Rama
            etiqueta="Indicadores"
            nivel={0}
            icono={<Icono nombre="indicadores" />}
            abierta={estaAbierta('seccion:indicadores')}
            activa={vista === 'indicadores'}
            alAlternar={() => alternar('seccion:indicadores')}
            alAbrir={() => alCambiarVista('indicadores')}
            cantidad={contar(indicadores.length, 'indicador', 'indicadores')}
          >
            {ramasDeFamilias()}
          </Rama>
          {veIndice && (
            <li>
              <div className={vista === 'indice' ? 'rama-fila nivel-0 activa' : 'rama-fila nivel-0'}>
                <span className="rama-glifo" aria-hidden="true" />
                <button
                  className="rama"
                  aria-current={vista === 'indice' ? 'page' : undefined}
                  onClick={() => alCambiarVista('indice')}
                >
                  <Icono nombre="indice" />
                  <span className="rama-texto">Índice IAAPS</span>
                </button>
              </div>
            </li>
          )}
          {veLibros && (
            <li>
              {/* Cargar libro no despliega nada: deja el lugar de la flecha vacio para
                  que su icono quede alineado con el de las ramas. */}
              <div className={vista === 'carga' ? 'rama-fila nivel-0 activa' : 'rama-fila nivel-0'}>
                <span className="rama-glifo" aria-hidden="true" />
                <button
                  className="rama"
                  aria-current={vista === 'carga' ? 'page' : undefined}
                  onClick={() => alCambiarVista('carga')}
                >
                  <Icono nombre="subir" />
                  <span className="rama-texto">Libros REM</span>
                  {props.librosPorProcesar > 0 && (
                    <span className="contador" title={`${props.librosPorProcesar} por procesar`}>
                      {props.librosPorProcesar}
                    </span>
                  )}
                </button>
              </div>
            </li>
          )}
          <li>
            <div className={vista === 'metas' ? 'rama-fila nivel-0 activa' : 'rama-fila nivel-0'}>
              <span className="rama-glifo" aria-hidden="true" />
              <button
                className="rama"
                aria-current={vista === 'metas' ? 'page' : undefined}
                onClick={() => alCambiarVista('metas')}
              >
                <Icono nombre="meta" />
                <span className="rama-texto">Metas</span>
              </button>
            </div>
          </li>
          <li>
            <div className={vista === 'poblacion' ? 'rama-fila nivel-0 activa' : 'rama-fila nivel-0'}>
              <span className="rama-glifo" aria-hidden="true" />
              <button
                className="rama"
                aria-current={vista === 'poblacion' ? 'page' : undefined}
                onClick={() => alCambiarVista('poblacion')}
              >
                <Icono nombre="poblacion" />
                <span className="rama-texto">Población</span>
              </button>
            </div>
          </li>
          <li>
            <div className={vista === 'plantillas' ? 'rama-fila nivel-0 activa' : 'rama-fila nivel-0'}>
              <span className="rama-glifo" aria-hidden="true" />
              <button
                className="rama"
                aria-current={vista === 'plantillas' ? 'page' : undefined}
                onClick={() => alCambiarVista('plantillas')}
              >
                <Icono nombre="plantilla" />
                <span className="rama-texto">Plantillas</span>
              </button>
            </div>
          </li>
          {veCompromisos && (
            <li>
              <div className={vista === 'compromisos' ? 'rama-fila nivel-0 activa' : 'rama-fila nivel-0'}>
                <span className="rama-glifo" aria-hidden="true" />
                <button
                  className="rama"
                  aria-current={vista === 'compromisos' ? 'page' : undefined}
                  onClick={() => alCambiarVista('compromisos')}
                >
                  <Icono nombre="compromiso" />
                  <span className="rama-texto">Compromisos</span>
                </button>
              </div>
            </li>
          )}
          {veAuditoria && (
            <li>
              <div className={vista === 'auditoria' ? 'rama-fila nivel-0 activa' : 'rama-fila nivel-0'}>
                <span className="rama-glifo" aria-hidden="true" />
                <button
                  className="rama"
                  aria-current={vista === 'auditoria' ? 'page' : undefined}
                  onClick={() => alCambiarVista('auditoria')}
                >
                  <Icono nombre="auditoria" />
                  <span className="rama-texto">Auditoría</span>
                </button>
              </div>
            </li>
          )}
        </ul>
      </nav>

      {/* Colapsar va al pie, en el mismo lugar donde esta desplegar cuando el panel
          esta contraido: los dos mandan sobre el panel y no sobre lo que se navega, y
          asi la flecha no se mueve de sitio al abrir y cerrar. */}
      <button
        className="boton-riel abajo con-texto"
        onClick={() => {
          setColapsado(true)
          setBusqueda('')
          setIrAlBuscador(0)
        }}
        title="Colapsar el panel"
        aria-label="Colapsar el panel"
      >
        <Icono nombre="colapsar" />
        <span>Colapsar</span>
      </button>

      <PieDeUsuario colapsado={false} alDesplegar={() => desplegar(false)} />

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
    </>
  )
}
