// Lo que se puede hacer sobre un mes: copiar su enlace, bajar al libro del que salio y
// recalcularlo.
//
// Recalcular pide el motivo antes de hacer nada, porque la medicion nueva reemplaza a
// la vigente y el motivo queda anotado junto a ella (RN3).

import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../datos/api'
import { usePuede } from '../datos/sesion'
import type { Carga } from '../datos/tipos'
import { copiarAlPortapapeles } from '../navegacion/portapapeles'

export default function AccionesDelMes(props: {
  carga: Carga | null
  codigo: string
  // Llega la medicion nueva que reemplazo a la que se estaba mirando, si hubo una.
  alRecalcular: (nueva: number | null) => void
}) {
  const { carga, codigo, alRecalcular } = props
  // El libro de origen y recalcular son de quien maneja los libros.
  const manejaLibros = usePuede('manejar_libros')

  const [menuAbierto, setMenuAbierto] = useState(false)
  const [copiado, setCopiado] = useState<'si' | 'no' | null>(null)
  const [pidiendoMotivo, setPidiendoMotivo] = useState(false)
  const [motivo, setMotivo] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [errorRecalculo, setErrorRecalculo] = useState<string | null>(null)
  const panel = useRef<HTMLDivElement>(null)

  // El menu y el panel del motivo se cierran al hacer clic afuera o con Escape.
  useEffect(() => {
    if (!pidiendoMotivo && !menuAbierto) return
    function cerrar() {
      setPidiendoMotivo(false)
      setMenuAbierto(false)
    }
    function alPresionar(evento: PointerEvent) {
      if (!panel.current?.contains(evento.target as Node)) cerrar()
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
  }, [pidiendoMotivo, menuAbierto])

  // El aviso dura dos segundos y dice la verdad: si no se pudo copiar, lo dice. Si se
  // vuelve a copiar antes, el reloj parte de nuevo; y si la pantalla se cierra, se apaga.
  const relojDelAviso = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(relojDelAviso.current), [])

  function copiarEnlace() {
    copiarAlPortapapeles(window.location.href).then((pudo) => {
      setCopiado(pudo ? 'si' : 'no')
      window.clearTimeout(relojDelAviso.current)
      relojDelAviso.current = window.setTimeout(() => setCopiado(null), 2000)
    })
  }

  function irAlLibro() {
    document.getElementById('libro-de-origen')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  function recalcular(evento: FormEvent) {
    evento.preventDefault()
    if (carga === null || motivo.trim() === '') return

    setEnviando(true)
    setErrorRecalculo(null)
    api.recalcular(carga.id, motivo.trim())
      .then((resultado) => {
        setPidiendoMotivo(false)
        setMotivo('')
        alRecalcular(resultado.mediciones.find((m) => m.codigo === codigo)?.medicion ?? null)
      })
      .catch((e: Error) => setErrorRecalculo(e.message))
      .finally(() => setEnviando(false))
  }

  return (
    <>
      <div className="accion-con-panel" ref={panel}>
        <button
          className="boton-icono"
          aria-expanded={menuAbierto || pidiendoMotivo}
          aria-label="Acciones de esta medición"
          title="Acciones de esta medición"
          onClick={() => {
            setMenuAbierto(!menuAbierto && !pidiendoMotivo)
            setPidiendoMotivo(false)
            setErrorRecalculo(null)
          }}
        >
          ⋯
        </button>

        {menuAbierto && (
          <div className="menu-acciones" role="menu">
            <button
              role="menuitem"
              onClick={() => {
                copiarEnlace()
                setMenuAbierto(false)
              }}
            >
              Copiar enlace
            </button>
            {manejaLibros && (
              <>
                <button
                  role="menuitem"
                  disabled={carga === null}
                  onClick={() => {
                    irAlLibro()
                    setMenuAbierto(false)
                  }}
                >
                  Libro de origen
                </button>
                <button
                  role="menuitem"
                  disabled={carga === null}
                  onClick={() => {
                    setMenuAbierto(false)
                    setPidiendoMotivo(true)
                  }}
                >
                  Recalcular…
                </button>
              </>
            )}
          </div>
        )}

        {pidiendoMotivo && (
          <form className="panel-motivo" onSubmit={recalcular}>
            <label htmlFor="motivo-del-recalculo">¿Por qué se recalcula?</label>
            <p className="panel-nota">
              Se vuelve a calcular desde el mismo libro, sin leerlo de nuevo. La medición de ahora
              no se borra: queda en el historial con este motivo al lado.
            </p>
            <input
              id="motivo-del-recalculo"
              value={motivo}
              onChange={(evento) => setMotivo(evento.target.value)}
              placeholder="Llegó la población inscrita validada"
            />
            {errorRecalculo && <p className="panel-error">No se pudo recalcular: {errorRecalculo}</p>}
            <div className="panel-botones">
              <button type="button" className="boton-suave" onClick={() => setPidiendoMotivo(false)}>
                Cancelar
              </button>
              <button type="submit" className="boton" disabled={motivo.trim() === '' || enviando}>
                {enviando ? 'Recalculando…' : 'Recalcular'}
              </button>
            </div>
          </form>
        )}
      </div>

      {/* Lo que paso al copiar se dice dos veces. A la vista, con su animacion, y para el
          lector de pantalla en una region que esta siempre en la pagina y solo cambia su
          texto: una region que aparece ya con el texto puesto no siempre se anuncia. La
          region no ocupa lugar en la fila, porque .solo-lector va con position: absolute. */}
      {copiado !== null && (
        <span className="aviso-copiado" aria-hidden="true">
          {copiado === 'si' ? 'Enlace copiado' : 'No se pudo copiar'}
        </span>
      )}
      <span className="solo-lector" role="status">
        {copiado === 'si' ? 'Enlace copiado' : copiado === 'no' ? 'No se pudo copiar' : ''}
      </span>
    </>
  )
}
