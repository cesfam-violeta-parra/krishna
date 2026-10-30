// Cambiar la propia contraseña, desde el pie del panel. No se cambia aqui mismo: se pide
// un enlace, que llega al correo de la persona, y la contraseña nueva se pone ahi. Tener
// la sesion abierta no basta, porque puede ser un computador que otro dejo abierto.

import { useEffect, useRef, useState } from 'react'
import { api } from '../datos/api'
import { useSesionActual } from '../datos/sesion'

type Estado =
  | { cual: 'preguntando' }
  | { cual: 'mandando' }
  | { cual: 'mandado'; correo: string }
  | { cual: 'rechazado'; motivo: string }

export default function CambiarMiClave() {
  const { sesion } = useSesionActual()
  const [abierto, setAbierto] = useState(false)
  const [estado, setEstado] = useState<Estado>({ cual: 'preguntando' })
  const panel = useRef<HTMLDivElement>(null)

  // Se cierra al tocar afuera o con Escape, como el panel del motivo de un recalculo.
  useEffect(() => {
    if (!abierto) return
    function alPresionar(evento: PointerEvent) {
      if (!panel.current?.contains(evento.target as Node)) setAbierto(false)
    }
    function alTeclear(evento: KeyboardEvent) {
      if (evento.key === 'Escape') setAbierto(false)
    }
    document.addEventListener('pointerdown', alPresionar)
    document.addEventListener('keydown', alTeclear)
    return () => {
      document.removeEventListener('pointerdown', alPresionar)
      document.removeEventListener('keydown', alTeclear)
    }
  }, [abierto])

  function mandar() {
    setEstado({ cual: 'mandando' })
    api
      .cambiarMiClave()
      .then((respuesta) => setEstado({ cual: 'mandado', correo: respuesta.correo }))
      .catch((e: Error) => setEstado({ cual: 'rechazado', motivo: e.message }))
  }

  return (
    <div className="cambiar-clave" ref={panel}>
      <button
        className="boton-riel"
        aria-expanded={abierto}
        onClick={() => {
          setAbierto(!abierto)
          if (estado.cual !== 'mandado') setEstado({ cual: 'preguntando' })
        }}
        title="Cambiar mi contraseña"
        aria-label="Cambiar mi contraseña"
      >
        <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
          <circle cx="5.25" cy="10.75" r="2.75" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <path
            d="M7.2 8.8L13 3M11 5l1.75 1.75M9.4 6.6l1.4 1.4"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
          />
        </svg>
      </button>

      {abierto && (
        <div className="panel-motivo panel-clave" role="dialog" aria-label="Cambiar mi contraseña">
          <strong className="panel-clave-titulo">Cambiar mi contraseña</strong>
          {sesion.correo === null ? (
            <p className="panel-nota">
              El enlace para cambiarla llega al correo, y no tienes uno registrado. Pídele al administrador del sistema
              que lo agregue.
            </p>
          ) : estado.cual === 'mandado' ? (
            <p className="panel-nota">
              Listo: te mandamos el enlace a <strong>{estado.correo}</strong>. Vence en una hora. Si no llega, revisa la
              carpeta de spam.
            </p>
          ) : (
            <>
              <p className="panel-nota">
                Te mandamos un enlace a <strong>{sesion.correo}</strong>, y en él pones la contraseña nueva. Vence en
                una hora.
              </p>
              {estado.cual === 'rechazado' && <p className="panel-error">{estado.motivo}</p>}
              <div className="panel-botones">
                <button type="button" className="boton-suave" onClick={() => setAbierto(false)}>
                  Cancelar
                </button>
                <button type="button" className="boton" disabled={estado.cual === 'mandando'} onClick={mandar}>
                  {estado.cual === 'mandando' ? 'Mandando…' : 'Mandar el enlace'}
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  )
}
