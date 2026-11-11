// El boton de los temas, en la esquina de abajo a la derecha de la entrada. Al tocarlo se
// abre hacia arriba la lista de temas, cada uno con su nombre y una miniatura de su fondo.
//
// Elegir un tema lo pone al tiempo y deja la lista abierta, para poder comparar. La lista
// se cierra con el mismo boton, tocando afuera o con Escape; las flechas recorren los temas.

import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import '../estilos/elegir-tema.css'
// La paleta blanca que dibujo el usuario (paletaIcon.png), reducida a 72 px: tres veces el
// tamaño en que se ve.
import iconoPaleta from '../imagenes/icono-paleta.png'
import { TEMAS, elegirTema, useTema } from '../temas/temas'

export default function ElegirTema() {
  const tema = useTema()
  const [abierta, setAbierta] = useState(false)
  const caja = useRef<HTMLDivElement>(null)
  const boton = useRef<HTMLButtonElement>(null)
  const lista = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!abierta) return
    lista.current?.querySelector<HTMLButtonElement>('[aria-checked="true"]')?.focus()
    const tocarAfuera = (evento: PointerEvent) => {
      if (!caja.current?.contains(evento.target as Node)) setAbierta(false)
    }
    const escape = (evento: globalThis.KeyboardEvent) => {
      if (evento.key !== 'Escape') return
      setAbierta(false)
      boton.current?.focus()
    }
    document.addEventListener('pointerdown', tocarAfuera)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('pointerdown', tocarAfuera)
      document.removeEventListener('keydown', escape)
    }
  }, [abierta])

  function recorrer(evento: KeyboardEvent) {
    if (evento.key !== 'ArrowDown' && evento.key !== 'ArrowUp') return
    evento.preventDefault()
    const opciones = [...(lista.current?.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]') ?? [])]
    const ahora = opciones.indexOf(document.activeElement as HTMLButtonElement)
    const paso = evento.key === 'ArrowDown' ? 1 : -1
    opciones[(ahora + paso + opciones.length) % opciones.length]?.focus()
  }

  return (
    <div className="elegir-tema" ref={caja}>
      {abierta && (
        <div className="temas-lista" role="menu" aria-label="Temas" ref={lista} onKeyDown={recorrer}>
          {TEMAS.map((opcion) => (
            <button
              key={opcion.id}
              type="button"
              role="menuitemradio"
              aria-checked={opcion.id === tema.id}
              className="temas-opcion"
              onClick={() => elegirTema(opcion.id)}
            >
              <span className="temas-nombre">
                {opcion.nombre}
                {opcion.id === tema.id && <IconoVisto />}
              </span>
              <img className="temas-miniatura" src={opcion.miniatura} alt="" width={112} height={63} />
            </button>
          ))}
        </div>
      )}
      <button
        ref={boton}
        type="button"
        className="temas-boton"
        aria-label="Temas"
        aria-haspopup="menu"
        aria-expanded={abierta}
        onClick={() => setAbierta((antes) => !antes)}
      >
        <img className="temas-icono" src={iconoPaleta} alt="" width={24} height={24} />
      </button>
    </div>
  )
}

function IconoVisto() {
  return (
    <svg className="temas-visto" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2.4" aria-hidden="true">
      <path d="M5 12.5l4.2 4.2L19 7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}
