// El encabezado de una pantalla: donde estoy, como se llama esto, y que puedo hacer
// aqui. Va dentro del contenido y se va con el scroll, como cualquier otro titulo.
//
// Reemplaza a la barra superior fija. La barra llevaba las migas y las acciones en una
// franja aparte que no hacia nada mas, y se veia como un sobrante.

import type { ReactNode } from 'react'

export type Miga = { texto: string; alIr?: () => void }

export default function EncabezadoDePagina(props: {
  migas: Miga[]
  titulo: string
  bajada?: string
  // Lo que se puede hacer en esta pantalla, a la derecha del titulo.
  acciones?: ReactNode
}) {
  const { migas, titulo, bajada, acciones } = props

  return (
    <header className="encabezado">
      <nav aria-label="Ubicacion">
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
        <h1 className="titulo-pagina">{titulo}</h1>
        {acciones && <div className="encabezado-acciones">{acciones}</div>}
      </div>

      {bajada && <p className="bajada">{bajada}</p>}
    </header>
  )
}
