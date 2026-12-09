// Todos los compromisos de gestion del establecimiento, para darles seguimiento (RF12).
//
// La ficha de cada indicador muestra los suyos; aqui estan juntos, para que el comite vea
// en una sola mirada que se prometio, que esta pendiente y que ya vencio. Se ven en un
// tablero, con una columna por estado, o en una lista, y cada navegador recuerda cual se
// eligio con los botones. El titulo de una columna abre la lista filtrada por esa columna:
// eso es mirar un momento, y no cambia lo que se recuerda.
//
// Las observaciones no tienen estado: en el tablero van debajo, y en la lista, con «Todos».

import { useState } from 'react'
import { usePuede } from '../datos/sesion'
import type { Compromiso, EstadoDelCompromiso } from '../datos/tipos'
import { useCompromisos } from '../datos/useCompromisos'
import { useEstablecimientos } from '../datos/useEstablecimientos'
import { porUltimoSeguimiento } from '../formatos'
import Ayuda, { Parrafo } from '../partes/Ayuda'
import { CuerpoDelCompromiso, Seguimiento } from '../partes/CompromisosDelIndicador'
import TableroDeCompromisos from '../partes/TableroDeCompromisos'
import '../estilos/compromisos.css'

type Vista = 'tablero' | 'lista'
type Filtro = EstadoDelCompromiso | 'vencidos' | 'todos'

const VISTAS: { cual: Vista; texto: string }[] = [
  { cual: 'tablero', texto: 'Tablero' },
  { cual: 'lista', texto: 'Lista' },
]

const SIN_NADA = 'Todavía no hay compromisos ni observaciones. Se anotan en la ficha de cada indicador.'

const FILTROS: { cual: Filtro; texto: string; vacio: string }[] = [
  { cual: 'pendiente', texto: 'Pendientes', vacio: 'No hay compromisos pendientes.' },
  { cual: 'vencidos', texto: 'Vencidos', vacio: 'No hay compromisos vencidos.' },
  { cual: 'cumplido', texto: 'Cumplidos', vacio: 'No hay compromisos cumplidos.' },
  { cual: 'no_cumplido', texto: 'No se cumplieron', vacio: 'Ningún compromiso quedó sin cumplirse.' },
  { cual: 'todos', texto: 'Todos, con las observaciones', vacio: SIN_NADA },
]

const PREFERENCIA = 'krishna:compromisos'

function vistaRecordada(): Vista {
  try {
    return window.localStorage.getItem(PREFERENCIA) === 'lista' ? 'lista' : 'tablero'
  } catch {
    // Sin almacenamiento parte en el tablero.
    return 'tablero'
  }
}

function recordar(vista: Vista) {
  try {
    window.localStorage.setItem(PREFERENCIA, vista)
  } catch {
    // Sin almacenamiento, la pantalla solo no recuerda: no es para detenerse.
  }
}

function entra(compromiso: Compromiso, filtro: Filtro) {
  if (filtro === 'todos') return true
  if (filtro === 'vencidos') return compromiso.vencido
  return compromiso.estado === filtro
}

// Los que vencen primero, arriba: son los que hay que mirar antes. Las observaciones,
// que no vencen, al final.
function porPlazo(a: Compromiso, b: Compromiso) {
  if (a.plazo === b.plazo) return b.id - a.id
  if (a.plazo === null) return 1
  if (b.plazo === null) return -1
  return a.plazo < b.plazo ? -1 : 1
}

function Lista(props: {
  compromisos: Compromiso[]
  puedeAnotar: boolean
  alAbrirIndicador: (codigo: string) => void
  alAnotar: () => void
}) {
  return (
    <ul className="compromisos-lista sin-margen">
      {props.compromisos.map((c) => (
        <li
          key={c.id}
          className={`compromiso${c.estado ? ` tono-${c.estado}` : ''}${c.vencido ? ' compromiso-vencido' : ''}`}
        >
          <CuerpoDelCompromiso compromiso={c} alAbrirIndicador={props.alAbrirIndicador} />
          {props.puedeAnotar && <Seguimiento compromiso={c} alAnotar={props.alAnotar} />}
        </li>
      ))}
    </ul>
  )
}

export default function Compromisos({ alAbrirIndicador }: { alAbrirIndicador: (codigo: string) => void }) {
  const { elegido, error: errorDeEstablecimientos } = useEstablecimientos()
  const { compromisos, error, recargar } = useCompromisos(elegido)
  const puedeAnotar = usePuede('anotar_compromisos')
  const [vista, setVista] = useState<Vista>(vistaRecordada)
  const [filtro, setFiltro] = useState<Filtro>('pendiente')
  const falla = errorDeEstablecimientos ?? error

  const ordenados = [...(compromisos ?? [])].sort(porPlazo)
  const visibles = ordenados.filter((c) => entra(c, filtro))
  // Lo ya cerrado, en el mismo orden que en su columna.
  if (filtro === 'cumplido' || filtro === 'no_cumplido') visibles.sort(porUltimoSeguimiento)
  const observaciones = ordenados.filter((c) => c.tipo === 'observacion')

  return (
    <section className="tarjeta compromisos-todos" aria-labelledby="titulo-compromisos-todos">
      <div className="cabecera-tarjeta">
        <h1 className="titulo" id="titulo-compromisos-todos">
          Compromisos
          <Ayuda sobre="Qué son los compromisos">
            <Parrafo>
              Lo que se acordó hacer cuando un indicador iba mal: qué, quién y para cuándo, y si se cumplió. Se
              anotan en la ficha de cada indicador.
            </Parrafo>
            <Parrafo>
              Un compromiso vencido sigue pendiente después de su plazo. Nada se borra ni se corrige: lo que pasó
              después queda anotado debajo de cada uno.
            </Parrafo>
          </Ayuda>
        </h1>
        <div className="vistas-de-compromisos" role="group" aria-label="Cómo ver los compromisos">
          {VISTAS.map((v) => (
            <button
              key={v.cual}
              aria-pressed={vista === v.cual}
              onClick={() => {
                setVista(v.cual)
                recordar(v.cual)
              }}
            >
              {v.texto}
            </button>
          ))}
        </div>
      </div>

      {falla && (
        <p className="nota nota-rechazo" role="alert">
          No se pudieron traer los compromisos: {falla}
        </p>
      )}
      {compromisos === null && !falla && <p className="cargando">Cargando…</p>}

      {compromisos !== null && vista === 'tablero' && (
        <>
          {compromisos.length === 0 ? (
            <p className="formulario-nota">{SIN_NADA}</p>
          ) : (
            puedeAnotar && (
              <p className="formulario-nota pista-del-tablero">
                Arrastra una tarjeta a otra columna para anotar qué pasó.
              </p>
            )
          )}
          <TableroDeCompromisos
            compromisos={ordenados.filter((c) => c.tipo === 'compromiso')}
            puedeMover={puedeAnotar}
            alAbrirIndicador={alAbrirIndicador}
            alMover={recargar}
            alVerColumna={(estado) => {
              setFiltro(estado)
              setVista('lista')
            }}
          />
          {observaciones.length > 0 && (
            <>
              <h2 className="titulo-seccion observaciones-del-tablero">Observaciones</h2>
              <Lista
                compromisos={observaciones}
                puedeAnotar={puedeAnotar}
                alAbrirIndicador={alAbrirIndicador}
                alAnotar={recargar}
              />
            </>
          )}
        </>
      )}

      {compromisos !== null && vista === 'lista' && (
        <>
          <div className="filtro-de-compromisos" role="group" aria-label="Qué compromisos mostrar">
            {FILTROS.map((f) => (
              <button
                key={f.cual}
                className={`boton-chico tono-${f.cual}`}
                aria-pressed={filtro === f.cual}
                onClick={() => setFiltro(f.cual)}
              >
                {f.texto}
              </button>
            ))}
          </div>
          {visibles.length === 0 && (
            <p className="formulario-nota">{FILTROS.find((f) => f.cual === filtro)?.vacio}</p>
          )}
          {visibles.length > 0 && (
            <Lista
              compromisos={visibles}
              puedeAnotar={puedeAnotar}
              alAbrirIndicador={alAbrirIndicador}
              alAnotar={recargar}
            />
          )}
        </>
      )}
    </section>
  )
}
