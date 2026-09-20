// Un boton que abre un panel chico debajo. Se cierra al hacer clic afuera, con Escape
// o al elegir una opcion marcada con data-cierra.
//
// Lo usan los controles de los graficos: el tipo de dibujo y el filtro de cada uno.

import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'

export default function Desplegable(props: {
  nombre: string
  etiqueta: string
  // Marca el boton cuando lo que hay adentro cambia lo que se ve. Asi se nota que un
  // grafico esta filtrado sin tener que abrirlo.
  activo?: boolean
  // El panel de los filtros lleva fichas en varias filas y necesita mas ancho.
  ancho?: boolean
  children: ReactNode
}) {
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
        className={props.activo ? 'desplegable-boton activo' : 'desplegable-boton'}
        aria-expanded={abierto}
        aria-label={`${props.nombre}: ${props.etiqueta}`}
        onClick={() => setAbierto((antes) => !antes)}
      >
        {props.etiqueta}
        <span className="desplegable-flecha" aria-hidden="true">▾</span>
      </button>
      {abierto && (
        <div
          className={props.ancho ? 'desplegable-panel ancho' : 'desplegable-panel'}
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
