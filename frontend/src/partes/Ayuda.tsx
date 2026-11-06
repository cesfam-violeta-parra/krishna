// Un circulo con una «i» que guarda una aclaracion. La pantalla muestra solo lo que se
// usa —cifras, estados, botones— y lo que explica como se lee va aqui.
//
// Con el mouse, la ventana se ve solo mientras el cursor esta sobre el circulo: al salir
// de el, se cierra, aunque vaya hacia la ventana. Con el teclado se abre mientras el
// circulo tiene el foco, y en un telefono con un toque, hasta tocar afuera. Escape la
// cierra siempre.
//
// Abre y cierra como un holograma (ayuda.css): nace como una linea de luz junto al
// circulo, se despliega con lineas de barrido y un parpadeo, y al cerrarse se recoge en la
// misma linea. Mientras se recoge sigue dibujada; despues se quita. Con «menos movimiento»
// en el sistema aparece y desaparece sin animacion.
//
// La ventana se dibuja en el body y con posicion fija, no dentro del circulo: asi ninguna
// tarjeta con overflow la corta ni la tapa. Se acomoda debajo del circulo, o arriba si
// abajo no cabe, sin salirse por los costados.
//
// Para un lector de pantalla el texto esta siempre en el boton, escondido, y se lee al
// llegar a el: no depende de que se abra la ventana.
//
// Lo de adentro va en linea —texto, <strong>, <Parrafo>—, porque la «i» suele quedar
// dentro de un titulo o de un parrafo, donde un <p> o un <div> no son validos.

import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import { createPortal } from 'react-dom'
import '../estilos/ayuda.css'

const ANCHO = 320
const MARGEN = 12
// Lo que dura el cierre holografico; el de ayuda.css. Despues la ventana se quita.
const DURA_EL_CIERRE = 220

type Lugar = { arriba: number; izquierda: number; hacia: 'abajo' | 'arriba'; origen: number }
type Estado = 'cerrada' | 'abierta' | 'cerrando'

export default function Ayuda({ children, sobre = 'Más información' }: { children: ReactNode; sobre?: string }) {
  const [estado, setEstado] = useState<Estado>('cerrada')
  // Abierta con un toque: queda abierta hasta tocar afuera.
  const [fijada, setFijada] = useState(false)
  const [lugar, setLugar] = useState<Lugar | null>(null)
  const boton = useRef<HTMLButtonElement>(null)
  const ventana = useRef<HTMLDivElement>(null)
  const reloj = useRef<number | undefined>(undefined)
  // Si lo ultimo que toco el circulo fue un dedo o un lapiz, y no el mouse.
  const conDedo = useRef(false)
  const id = useId()
  const quieto = useMemo(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches, [])

  const abierta = estado === 'abierta'
  const dibujada = estado !== 'cerrada'

  function abrir() {
    window.clearTimeout(reloj.current)
    setEstado('abierta')
  }

  const cerrar = useCallback(() => {
    window.clearTimeout(reloj.current)
    setFijada(false)
    setEstado((antes) => (antes === 'cerrada' ? antes : 'cerrando'))
    reloj.current = window.setTimeout(
      () => setEstado((antes) => (antes === 'cerrando' ? 'cerrada' : antes)),
      quieto ? 0 : DURA_EL_CIERRE,
    )
  }, [quieto])

  useEffect(() => () => window.clearTimeout(reloj.current), [])

  // Se mide despues de dibujar la ventana, para saber su alto, y antes de que se vea.
  useLayoutEffect(() => {
    if (!dibujada || !boton.current) return
    function medir() {
      if (!boton.current) return
      const circulo = boton.current.getBoundingClientRect()
      const alto = ventana.current?.offsetHeight ?? 0
      const ancho = Math.min(ANCHO, window.innerWidth - 2 * MARGEN)
      const izquierda = Math.min(
        Math.max(MARGEN, circulo.left + circulo.width / 2 - ancho / 2),
        window.innerWidth - ancho - MARGEN,
      )
      // Desde donde se proyecta el holograma: el centro del circulo, medido desde el borde
      // izquierdo de la ventana.
      const origen = circulo.left + circulo.width / 2 - izquierda
      const cabeAbajo = circulo.bottom + 8 + alto <= window.innerHeight - MARGEN
      setLugar(
        cabeAbajo || circulo.top - 8 - alto < MARGEN
          ? { arriba: circulo.bottom + 8, izquierda, hacia: 'abajo', origen }
          : { arriba: circulo.top - 8 - alto, izquierda, hacia: 'arriba', origen },
      )
    }
    medir()
    window.addEventListener('scroll', medir, true)
    window.addEventListener('resize', medir)
    return () => {
      window.removeEventListener('scroll', medir, true)
      window.removeEventListener('resize', medir)
    }
  }, [dibujada])

  useEffect(() => {
    if (!dibujada) return
    function alPresionar(evento: PointerEvent) {
      const donde = evento.target as Node
      if (!boton.current?.contains(donde) && !ventana.current?.contains(donde)) cerrar()
    }
    function alTeclear(evento: KeyboardEvent) {
      if (evento.key === 'Escape') cerrar()
    }
    document.addEventListener('pointerdown', alPresionar)
    document.addEventListener('keydown', alTeclear)
    return () => {
      document.removeEventListener('pointerdown', alPresionar)
      document.removeEventListener('keydown', alTeclear)
    }
  }, [dibujada, cerrar])

  return (
    <>
      <button
        ref={boton}
        type="button"
        className={abierta ? 'ayuda abierta' : 'ayuda'}
        aria-label={sobre}
        aria-describedby={id}
        aria-expanded={abierta}
        onPointerEnter={(evento) => {
          if (evento.pointerType === 'mouse') abrir()
        }}
        onPointerLeave={(evento) => {
          if (evento.pointerType === 'mouse' && !fijada) cerrar()
        }}
        onPointerDown={(evento) => {
          conDedo.current = evento.pointerType !== 'mouse'
        }}
        onFocus={() => {
          // Solo el foco del teclado la abre: el de un clic ya la abrio el mouse al entrar.
          if (boton.current?.matches(':focus-visible')) abrir()
        }}
        onBlur={() => {
          if (!fijada) cerrar()
        }}
        onClick={(evento) => {
          // Dentro de una fila que se puede abrir, tocar la «i» no abre la fila.
          evento.stopPropagation()
          evento.preventDefault()
          if (!conDedo.current) return
          if (fijada) cerrar()
          else {
            setFijada(true)
            abrir()
          }
        }}
      >
        <span aria-hidden="true">i</span>
        <span id={id} hidden>
          {children}
        </span>
      </button>
      {dibujada &&
        createPortal(
          <div
            ref={ventana}
            className={`ayuda-ventana hacia-${lugar?.hacia ?? 'abajo'}`}
            data-estado={estado}
            role="tooltip"
            style={
              {
                top: lugar?.arriba ?? -9999,
                left: lugar?.izquierda ?? -9999,
                maxWidth: Math.min(ANCHO, window.innerWidth - 2 * MARGEN),
                '--origen-x': `${lugar?.origen ?? 0}px`,
              } as CSSProperties
            }
          >
            {children}
          </div>,
          document.body,
        )}
    </>
  )
}

// Un parrafo de una aclaracion: se ve como bloque, pero es un span.
export function Parrafo({ children }: { children: ReactNode }) {
  return <span className="parrafo">{children}</span>
}
