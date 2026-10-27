// Un circulo con una «i» que guarda una aclaracion. La pantalla muestra solo lo que se
// usa —cifras, estados, botones— y lo que explica como se lee va aqui: se abre al pasar
// el mouse, al llegar con el teclado o al tocarlo en un telefono.
//
// La ventana flotante se dibuja en el body y con posicion fija, no dentro del circulo:
// asi ninguna tarjeta con overflow la corta ni la tapa. Se acomoda debajo del circulo,
// o arriba si abajo no cabe, sin salirse por los costados.
//
// Para un lector de pantalla el texto esta siempre en el boton, escondido, y se lee al
// llegar a el: no depende de que se abra la ventana.
//
// Lo de adentro va en linea —texto, <strong>, <Parrafo>—, porque la «i» suele quedar
// dentro de un titulo o de un parrafo, donde un <p> o un <div> no son validos.

import { useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { createPortal } from 'react-dom'
import '../estilos/ayuda.css'

const ANCHO = 320
const MARGEN = 12
// Lo que se espera antes de cerrar, para alcanzar a pasar el mouse del circulo a la
// ventana sin que se cierre en el camino.
const ESPERA_AL_SALIR = 150

type Lugar = { arriba: number; izquierda: number; hacia: 'abajo' | 'arriba' }

export default function Ayuda({ children, sobre = 'Más información' }: { children: ReactNode; sobre?: string }) {
  const [abierta, setAbierta] = useState(false)
  // Abierta con un toque o un clic: queda abierta hasta tocar afuera, no al mover el mouse.
  const [fijada, setFijada] = useState(false)
  const [lugar, setLugar] = useState<Lugar | null>(null)
  const boton = useRef<HTMLButtonElement>(null)
  const ventana = useRef<HTMLDivElement>(null)
  const espera = useRef<number | undefined>(undefined)
  const id = useId()

  function abrir() {
    window.clearTimeout(espera.current)
    setAbierta(true)
  }

  function cerrarLuego() {
    if (fijada) return
    window.clearTimeout(espera.current)
    espera.current = window.setTimeout(() => setAbierta(false), ESPERA_AL_SALIR)
  }

  function cerrar() {
    window.clearTimeout(espera.current)
    setAbierta(false)
    setFijada(false)
  }

  useEffect(() => () => window.clearTimeout(espera.current), [])

  // Se mide despues de dibujar la ventana, para saber su alto, y antes de que se vea.
  useLayoutEffect(() => {
    if (!abierta || !boton.current) return
    function medir() {
      if (!boton.current) return
      const circulo = boton.current.getBoundingClientRect()
      const alto = ventana.current?.offsetHeight ?? 0
      const ancho = Math.min(ANCHO, window.innerWidth - 2 * MARGEN)
      const izquierda = Math.min(
        Math.max(MARGEN, circulo.left + circulo.width / 2 - ancho / 2),
        window.innerWidth - ancho - MARGEN,
      )
      const cabeAbajo = circulo.bottom + 8 + alto <= window.innerHeight - MARGEN
      setLugar(
        cabeAbajo || circulo.top - 8 - alto < MARGEN
          ? { arriba: circulo.bottom + 8, izquierda, hacia: 'abajo' }
          : { arriba: circulo.top - 8 - alto, izquierda, hacia: 'arriba' },
      )
    }
    medir()
    window.addEventListener('scroll', medir, true)
    window.addEventListener('resize', medir)
    return () => {
      window.removeEventListener('scroll', medir, true)
      window.removeEventListener('resize', medir)
    }
  }, [abierta])

  useEffect(() => {
    if (!abierta) return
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
  }, [abierta])

  return (
    <>
      <button
        ref={boton}
        type="button"
        className={abierta ? 'ayuda abierta' : 'ayuda'}
        aria-label={sobre}
        aria-describedby={id}
        aria-expanded={abierta}
        onMouseEnter={abrir}
        onMouseLeave={cerrarLuego}
        onFocus={abrir}
        onBlur={cerrarLuego}
        onClick={(evento) => {
          // Dentro de una fila que se puede abrir, tocar la «i» no abre la fila.
          evento.stopPropagation()
          evento.preventDefault()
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
      {abierta &&
        createPortal(
          <div
            ref={ventana}
            className={`ayuda-ventana hacia-${lugar?.hacia ?? 'abajo'}`}
            role="tooltip"
            style={{
              top: lugar?.arriba ?? -9999,
              left: lugar?.izquierda ?? -9999,
              maxWidth: Math.min(ANCHO, window.innerWidth - 2 * MARGEN),
            }}
            onMouseEnter={abrir}
            onMouseLeave={cerrarLuego}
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
