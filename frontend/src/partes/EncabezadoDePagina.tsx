// El encabezado de una pantalla: donde estoy, como se llama esto, y que puedo hacer
// aqui. Va dentro del contenido y se va con el scroll, como cualquier otro titulo.
//
// Las migas y las acciones van aqui, junto al titulo, y no en la barra de arriba: esa es
// la navegacion de toda la aplicacion, y esto es de cada pantalla.
//
// Lo que explica la pantalla no va escrito debajo del titulo: va en la «i» de su lado.
// Si se llego desde otra seccion —el cuadro sintesis, el indice—, arriba se ofrece
// volver a ella, porque las migas solo suben por el recorrido de los indicadores.

import type { ReactNode } from 'react'
import Ayuda from './Ayuda'

export type Miga = { texto: string; alIr?: () => void }

export default function EncabezadoDePagina(props: {
  migas: Miga[]
  titulo: string
  bajada?: string
  // Lo que explica la pantalla, en la «i» junto al titulo.
  ayuda?: ReactNode
  volver?: { texto: string; alIr: () => void } | null
  // Lo que se puede hacer en esta pantalla, a la derecha del titulo.
  acciones?: ReactNode
}) {
  const { migas, titulo, bajada, ayuda, volver, acciones } = props

  return (
    <header className="encabezado">
      {volver && (
        <button className="volver" onClick={volver.alIr}>
          <span aria-hidden="true">←</span> {volver.texto}
        </button>
      )}
      <nav aria-label="Ubicación">
        <ol className="migas">
          {migas.map((miga, posicion) => (
            <li key={miga.texto} aria-current={posicion === migas.length - 1 ? 'page' : undefined}>
              {miga.alIr === undefined ? (
                miga.texto
              ) : (
                <button className="miga" onClick={miga.alIr}>{miga.texto}</button>
              )}
            </li>
          ))}
        </ol>
      </nav>

      <div className="encabezado-titulo">
        <h1 className="titulo-pagina">
          {titulo}
          {ayuda && <Ayuda sobre={`Qué es ${titulo}`}>{ayuda}</Ayuda>}
        </h1>
        {acciones && <div className="encabezado-acciones">{acciones}</div>}
      </div>

      {bajada && <p className="bajada">{bajada}</p>}
    </header>
  )
}
