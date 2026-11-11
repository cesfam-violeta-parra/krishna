// Los compromisos en un tablero, con una columna por estado (RF12, HU-12).
//
// Arrastrar una tarjeta a otra columna es anotarle un seguimiento. Al soltarla pide una
// nota opcional, y recien con Guardar queda anotado: lo anotado no se borra, y arrastrar
// sin querer es facil. El titulo de una columna la abre en forma de lista.
//
// El arrastre no funciona con teclado y en un telefono es incomodo (RNF06), asi que cada
// tarjeta lleva tambien sus botones, que hacen lo mismo. Quien no puede anotar ve el
// tablero, pero sin arrastre y sin botones.

import { useState } from 'react'
import type { DragEvent } from 'react'
import type { Compromiso, EstadoDelCompromiso } from '../datos/tipos'
import { ASPECTO_DEL_COMPROMISO, porUltimoSeguimiento, QUE_SE_ANOTA } from '../formatos'
import { CuerpoDelCompromiso, NotaDelSeguimiento } from './CompromisosDelIndicador'

const COLUMNAS: EstadoDelCompromiso[] = ['pendiente', 'cumplido', 'no_cumplido']

// La tarjeta que cambia de columna. Desde que se suelta ya se ve en la nueva: con Cancelar
// vuelve, y guardada se queda hasta que llega la lista nueva, para no saltar un instante a
// la columna de antes.
type Movida = { id: number; estado: EstadoDelCompromiso; guardada: boolean }

export default function TableroDeCompromisos(props: {
  // Ordenados por plazo, que es el orden de Pendiente: lo que vence primero, arriba.
  compromisos: Compromiso[]
  puedeMover: boolean
  alAbrirIndicador: (codigo: string) => void
  alMover: () => void
  alVerColumna: (estado: EstadoDelCompromiso) => void
}) {
  const { compromisos, puedeMover } = props
  const [arrastrada, setArrastrada] = useState<Compromiso | null>(null)
  const [dondeCae, setDondeCae] = useState<EstadoDelCompromiso | null>(null)
  const [movida, setMovida] = useState<Movida | null>(null)

  // Llego la lista nueva: la tarjeta ya esta en su columna por su propio estado.
  if (movida?.guardada && compromisos.some((c) => c.id === movida.id && c.estado === movida.estado)) {
    setMovida(null)
  }

  function tarjetasDe(estado: EstadoDelCompromiso) {
    const tarjetas = compromisos.filter((c) => (c.id === movida?.id ? movida.estado : c.estado) === estado)
    if (estado !== 'pendiente') tarjetas.sort(porUltimoSeguimiento)
    // La que se acaba de mover, arriba, con su nota a la vista.
    return tarjetas.sort((a, b) => Number(b.id === movida?.id) - Number(a.id === movida?.id))
  }

  function tomar(evento: DragEvent, compromiso: Compromiso) {
    evento.dataTransfer.effectAllowed = 'move'
    // Firefox no empieza a arrastrar sin un dato. El tipo es propio para que la tarjeta no
    // se pueda soltar como texto en un campo.
    evento.dataTransfer.setData('application/x-krishna-compromiso', String(compromiso.id))
    setArrastrada(compromiso)
  }

  function pasarPor(evento: DragEvent, estado: EstadoDelCompromiso) {
    if (arrastrada === null || arrastrada.estado === estado) return
    // Sin esto el navegador no deja soltar aqui.
    evento.preventDefault()
    evento.dataTransfer.dropEffect = 'move'
    setDondeCae(estado)
  }

  function salirDe(evento: DragEvent) {
    if (!evento.currentTarget.contains(evento.relatedTarget as Node | null)) setDondeCae(null)
  }

  function soltar(evento: DragEvent, estado: EstadoDelCompromiso) {
    evento.preventDefault()
    if (arrastrada !== null && arrastrada.estado !== estado) {
      setMovida({ id: arrastrada.id, estado, guardada: false })
    }
    terminar()
  }

  function terminar() {
    setArrastrada(null)
    setDondeCae(null)
  }

  return (
    <div className="tablero-de-compromisos">
      <div className={`columnas-de-compromisos${arrastrada ? ' arrastrando' : ''}`}>
        {COLUMNAS.map((estado) => {
          const aspecto = ASPECTO_DEL_COMPROMISO[estado]
          const tarjetas = tarjetasDe(estado)
          return (
            <section
              key={estado}
              className={`columna-de-compromisos tono-${estado}${dondeCae === estado ? ' donde-cae' : ''}`}
              aria-labelledby={`columna-${estado}`}
              onDragEnter={(evento) => pasarPor(evento, estado)}
              onDragOver={(evento) => pasarPor(evento, estado)}
              onDragLeave={salirDe}
              onDrop={(evento) => soltar(evento, estado)}
            >
              <h2 id={`columna-${estado}`}>
                <button className="columna-titulo" title="Ver como lista" onClick={() => props.alVerColumna(estado)}>
                  <span className="columna-glifo" aria-hidden="true">
                    {aspecto.glifo}
                  </span>
                  {aspecto.texto}
                  <span className="columna-flecha" aria-hidden="true">
                    ›
                  </span>
                  <span className="columna-cuenta">{tarjetas.length}</span>
                </button>
              </h2>
              <ul className="columna-tarjetas">
                {tarjetas.map((c) => {
                  const moviendola = c.id === movida?.id && !movida.guardada
                  return (
                    <li
                      key={c.id}
                      className={`compromiso${c.vencido ? ' compromiso-vencido' : ''}${
                        c.id === arrastrada?.id ? ' compromiso-arrastrada' : ''
                      }`}
                      draggable={puedeMover && !moviendola}
                      onDragStart={(evento) => tomar(evento, c)}
                      onDragEnd={terminar}
                    >
                      <CuerpoDelCompromiso compromiso={c} alAbrirIndicador={props.alAbrirIndicador} enTablero />
                      {moviendola && (
                        <NotaDelSeguimiento
                          compromiso={c}
                          estado={estado}
                          alGuardar={() => {
                            setMovida({ id: c.id, estado, guardada: true })
                            props.alMover()
                          }}
                          alCancelar={() => setMovida(null)}
                        />
                      )}
                      {puedeMover && !moviendola && (
                        <div className="compromiso-acciones">
                          {COLUMNAS.filter((otro) => otro !== estado).map((otro) => (
                            <button
                              key={otro}
                              className={`boton-chico tono-${otro}`}
                              onClick={() => setMovida({ id: c.id, estado: otro, guardada: false })}
                            >
                              {QUE_SE_ANOTA[otro]}
                            </button>
                          ))}
                        </div>
                      )}
                    </li>
                  )
                })}
              </ul>
            </section>
          )
        })}
      </div>
    </div>
  )
}
