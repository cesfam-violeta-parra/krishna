// Todos los compromisos de gestion del establecimiento, para darles seguimiento (HU-12).
//
// La ficha de cada indicador muestra los suyos; aqui estan juntos, para que el comite vea
// en una sola mirada que se prometio, que esta pendiente y que ya vencio. Por omision se
// ven los pendientes; las observaciones van con «Todos».

import { useState } from 'react'
import { usePuede } from '../datos/sesion'
import type { Compromiso } from '../datos/tipos'
import { useCompromisos } from '../datos/useCompromisos'
import { useEstablecimientos } from '../datos/useEstablecimientos'
import { fechaCorta, fechaDelDia } from '../formatos'
import Ayuda, { Parrafo } from '../partes/Ayuda'
import { ChipDelCompromiso, LoQuePaso, Seguimiento } from '../partes/CompromisosDelIndicador'
import '../estilos/compromisos.css'

type Filtro = 'pendientes' | 'vencidos' | 'todos'

const FILTROS: { cual: Filtro; texto: string }[] = [
  { cual: 'pendientes', texto: 'Pendientes' },
  { cual: 'vencidos', texto: 'Vencidos' },
  { cual: 'todos', texto: 'Todos, con las observaciones' },
]

function entra(compromiso: Compromiso, filtro: Filtro) {
  if (filtro === 'todos') return true
  if (filtro === 'vencidos') return compromiso.vencido
  return compromiso.estado === 'pendiente'
}

// Los que vencen primero, arriba: son los que hay que mirar antes. Las observaciones,
// que no vencen, al final.
function porPlazo(a: Compromiso, b: Compromiso) {
  if (a.plazo === b.plazo) return b.id - a.id
  if (a.plazo === null) return 1
  if (b.plazo === null) return -1
  return a.plazo < b.plazo ? -1 : 1
}

export default function Compromisos({ alAbrirIndicador }: { alAbrirIndicador: (codigo: string) => void }) {
  const { elegido, error: errorDeEstablecimientos } = useEstablecimientos()
  const { compromisos, error, recargar } = useCompromisos(elegido)
  const puedeAnotar = usePuede('anotar_compromisos')
  const [filtro, setFiltro] = useState<Filtro>('pendientes')
  const falla = errorDeEstablecimientos ?? error

  const visibles = (compromisos ?? []).filter((c) => entra(c, filtro)).sort(porPlazo)

  return (
    <section className="tarjeta" aria-labelledby="titulo-compromisos-todos">
      <h1 className="titulo" id="titulo-compromisos-todos">
        Compromisos
        <Ayuda sobre="Qué son los compromisos">
          <Parrafo>
            Lo que se acordó hacer cuando un indicador iba mal: qué, quién y para cuándo, y si se cumplió. Se anotan en
            la ficha de cada indicador.
          </Parrafo>
          <Parrafo>
            Un compromiso vencido sigue pendiente después de su plazo. Nada se borra ni se corrige: lo que pasó después
            queda anotado debajo de cada uno.
          </Parrafo>
        </Ayuda>
      </h1>

      <div className="filtro-de-compromisos" role="group" aria-label="Qué compromisos mostrar">
        {FILTROS.map((f) => (
          <button
            key={f.cual}
            className="boton-chico"
            aria-pressed={filtro === f.cual}
            onClick={() => setFiltro(f.cual)}
          >
            {f.texto}
          </button>
        ))}
      </div>

      {falla && <p className="nota nota-rechazo">{falla}</p>}
      {compromisos === null && !falla && <p className="cargando">Cargando…</p>}
      {compromisos !== null && visibles.length === 0 && (
        <p className="formulario-nota">
          {filtro === 'todos'
            ? 'Todavía no hay compromisos ni observaciones. Se anotan en la ficha de cada indicador.'
            : filtro === 'vencidos'
              ? 'No hay compromisos vencidos.'
              : 'No hay compromisos pendientes.'}
        </p>
      )}

      {visibles.length > 0 && (
        <ul className="compromisos-lista sin-margen">
          {visibles.map((c) => (
            <li key={c.id} className="compromiso">
              <button className="compromiso-indicador" onClick={() => alAbrirIndicador(c.codigo)}>
                {c.codigo}
                {c.enunciado && ` · ${c.enunciado}`}
              </button>
              <div className="compromiso-cabeza">
                <ChipDelCompromiso compromiso={c} />
                <span className="compromiso-cuando">
                  Corte {c.corte} de {c.anio} · {c.anotado_por}, {fechaCorta.format(new Date(c.anotado_en))}
                </span>
              </div>
              <p className="compromiso-que">{c.descripcion}</p>
              {c.tipo === 'compromiso' && c.plazo && (
                <p className="compromiso-quien">
                  {c.responsable} · para el {fechaDelDia(c.plazo)}
                </p>
              )}
              <LoQuePaso compromiso={c} />
              {puedeAnotar && <Seguimiento compromiso={c} alAnotar={recargar} />}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
