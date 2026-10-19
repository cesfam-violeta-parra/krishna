// Piso 1 del recorrido: las cuatro familias del producto minimo viable, cada una como
// un cuadro para entrar. Aparecen siempre, tambien las que no tienen indicadores: asi
// se ve de una mirada lo que hay y lo que falta.

import type { CSSProperties, ReactNode } from 'react'
import { familiasDe } from '../formatos'
import EncabezadoDePagina from '../partes/EncabezadoDePagina'
import { conLuz } from '../partes/luz'

// Un indicador del catalogo: medicion es null mientras no tenga ninguna cifra.
type IndicadorDeLaPortada = { codigo: string; familia: string; medicion: number | null }

// Cuenta los indicadores de una familia, y si no todos tienen cifra dice cuantos si.
// La tarjeta lleva a la pantalla de la familia, que los lista todos —tambien los que
// todavia no se pueden calcular—, y prometer dos para despues mostrar quince confunde.
function contar(indicadores: IndicadorDeLaPortada[]) {
  const total = indicadores.length
  if (total === 0) return 'Sin indicadores todavía'
  const conCifra = indicadores.filter((i) => i.medicion !== null).length
  const cuantos = total === 1 ? '1 indicador' : `${total} indicadores`
  return conCifra === total ? cuantos : `${cuantos} · ${conCifra} con cifra`
}

export default function Portada(props: {
  entradas: IndicadorDeLaPortada[]
  alAbrirFamilia: (familia: string) => void
  // El año del catalogo, para elegir otro.
  acciones?: ReactNode
}) {
  const { entradas, alAbrirFamilia, acciones } = props
  const familias = familiasDe(entradas.map((e) => e.familia))

  return (
    <>
      <EncabezadoDePagina
        migas={[{ texto: 'Indicadores' }]}
        titulo="Indicadores"
        acciones={acciones}
        bajada="Cuatro familias, cada una con sus reglas y su calendario. Entra a una para ver sus indicadores."
      />

      <div className="cuadros">
        {familias.map((familia) => (
          <button
            className="familia-cuadro"
            key={familia.nombre}
            style={{ '--color-familia': familia.color } as CSSProperties}
            onClick={() => alAbrirFamilia(familia.nombre)}
            {...conLuz}
          >
            <span className="familia-nombre">{familia.nombre}</span>
            <span className="familia-descripcion">{familia.descripcion}</span>
            <span className="familia-cuenta">
              {contar(entradas.filter((e) => e.familia === familia.nombre))}
              <span className="familia-flecha" aria-hidden="true">→</span>
            </span>
          </button>
        ))}
      </div>
    </>
  )
}
