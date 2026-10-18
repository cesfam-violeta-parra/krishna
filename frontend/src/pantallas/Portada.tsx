// Piso 1 del recorrido: las cuatro familias del producto minimo viable, cada una como
// un cuadro para entrar. Aparecen siempre, tambien las que no tienen indicadores: asi
// se ve de una mirada lo que hay y lo que falta.

import type { CSSProperties } from 'react'
import { familiasDe } from '../formatos'
import EncabezadoDePagina from '../partes/EncabezadoDePagina'
import { conLuz } from '../partes/luz'

type IndicadorDeLaPortada = { codigo: string; familia: string }

function cuantosIndicadores(entradas: IndicadorDeLaPortada[], familia: string) {
  return new Set(entradas.filter((e) => e.familia === familia).map((e) => e.codigo)).size
}

function contar(cuantos: number) {
  if (cuantos === 0) return 'Sin indicadores todavía'
  return cuantos === 1 ? '1 indicador' : `${cuantos} indicadores`
}

export default function Portada(props: {
  entradas: IndicadorDeLaPortada[]
  alAbrirFamilia: (familia: string) => void
}) {
  const { entradas, alAbrirFamilia } = props
  const familias = familiasDe(entradas.map((e) => e.familia))

  return (
    <>
      <EncabezadoDePagina
        migas={[{ texto: 'Indicadores' }]}
        titulo="Indicadores"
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
              {contar(cuantosIndicadores(entradas, familia.nombre))}
              <span className="familia-flecha" aria-hidden="true">→</span>
            </span>
          </button>
        ))}
      </div>
    </>
  )
}
