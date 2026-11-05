// El filtro de un grafico. Cada dibujo lleva el suyo, en su propia cabecera: lo que se
// apaga aqui no toca a los de al lado, asi se puede dejar uno mirando un solo mes y el
// otro mirando el año entero.
//
// Estan hechos para crecer: los años se suman de a uno cada año, asi que cada grupo
// trae su «todos» y su «ninguno» en vez de obligar a apagar de a uno.

import { useState } from 'react'
import type { CSSProperties } from 'react'
import type { Resumen } from '../datos/tipos'
import { MESES } from '../formatos'
import Desplegable from './Desplegable'

export type Filtro = {
  anios: number[]
  cortes: number[]
  meses: number[]
  conNoCalculables: boolean
}

// Que grupos muestra cada grafico: al comparador no le sirve el de años, que ya elige
// con sus dos selectores, y a los cortes no les sirve el de meses.
export type Grupo = 'anios' | 'meses' | 'cortes' | 'sinCifra'

export const TODOS_LOS_MESES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]

// Los colores con que se distingue una serie de otra en los graficos. Son tonos de azul
// y violeta: los del estado del indicador —verde, ambar, rojo— no se usan para otra cosa.
// Van como variables para que el diseno oscuro ponga los suyos (oscuro.css); el segundo
// valor es el del diseno claro.
export const COLORES_DE_SERIE = [
  'var(--serie-1, #0e5a9c)',
  'var(--serie-2, #8b5cf6)',
  'var(--serie-3, #0e7c8f)',
  'var(--serie-4, #b45cc9)',
  'var(--serie-5, #3f6fb5)',
  'var(--serie-6, #7a5a2e)',
]

export function colorDeSerie(posicion: number) {
  return COLORES_DE_SERIE[(posicion < 0 ? 0 : posicion) % COLORES_DE_SERIE.length]
}

export function colorDelAnio(anios: number[], anio: number) {
  return colorDeSerie(anios.indexOf(anio))
}

export function todoDe(aniosPosibles: number[], cortesPosibles: number[]): Filtro {
  return {
    anios: aniosPosibles,
    cortes: cortesPosibles,
    meses: TODOS_LOS_MESES,
    conNoCalculables: true,
  }
}

export function aplicar(meses: Resumen[], filtro: Filtro) {
  return meses.filter(
    (m) =>
      filtro.anios.includes(m.anio) &&
      filtro.cortes.includes(m.corte) &&
      filtro.meses.includes(m.mes) &&
      (filtro.conNoCalculables || !m.no_calculable),
  )
}

// El año en el que se para un grafico que muestra uno solo: el corriente si esta
// cargado y, si todavia no lo esta —enero recien empezado, o el libro que no ha
// llegado—, el ultimo que si tiene meses. Nunca deja el grafico vacio.
export function anioCorriente(aniosPosibles: number[]) {
  const hoy = new Date().getFullYear()
  return aniosPosibles.includes(hoy) ? hoy : aniosPosibles[0]
}

// El filtro de un grafico, con lo que hace falta para dibujarlo y para saber si esta
// tocado. No se puede fijar al montar: en ese momento la lista todavia no llego y
// quedaria apagandolo todo, asi que mientras nadie lo toca se calcula recien.
export function useFiltro(
  aniosPosibles: number[],
  cortesPosibles: number[],
  // Con que años arranca este grafico. Por omision, con todos.
  aniosAlEmpezar?: number[],
) {
  const [elegido, setElegido] = useState<Filtro | null>(null)
  const todo = todoDe(aniosPosibles, cortesPosibles)
  const inicial =
    aniosAlEmpezar === undefined || aniosAlEmpezar.length === 0
      ? todo
      : { ...todo, anios: aniosPosibles.filter((anio) => aniosAlEmpezar.includes(anio)) }
  return { filtro: elegido ?? inicial, cambiar: setElegido }
}

// Lo que dice el boton: los grupos que estan recortados, y nada mas. Si no hay ninguno,
// el grafico muestra todo y el boton lo dice con su nombre.
function recortes(filtro: Filtro, aniosPosibles: number[], cortesPosibles: number[], grupos: Grupo[]) {
  const partes: string[] = []
  if (grupos.includes('anios') && filtro.anios.length < aniosPosibles.length) {
    partes.push(filtro.anios.length === 1 ? String(filtro.anios[0]) : `${filtro.anios.length} años`)
  }
  if (grupos.includes('meses') && filtro.meses.length < TODOS_LOS_MESES.length) {
    partes.push(filtro.meses.length === 1 ? MESES[filtro.meses[0] - 1] : `${filtro.meses.length} meses`)
  }
  if (grupos.includes('cortes') && filtro.cortes.length < cortesPosibles.length) {
    partes.push(filtro.cortes.length === 1 ? `corte ${filtro.cortes[0]}` : `${filtro.cortes.length} cortes`)
  }
  if (grupos.includes('sinCifra') && !filtro.conNoCalculables) partes.push('sin los ○')
  return partes
}

// Enciende o apaga uno, sin dejar el grupo vacio: sin nada encendido no queda nada que
// mirar, y el grafico se veria roto.
function alternar<T>(elegidos: T[], uno: T, todos: T[]) {
  const despues = elegidos.includes(uno) ? elegidos.filter((o) => o !== uno) : [...elegidos, uno]
  if (despues.length === 0) return elegidos
  return todos.filter((o) => despues.includes(o))
}

function GrupoDeFichas(props: {
  rotulo: string
  opciones: { valor: number; texto: string; color?: string }[]
  elegidos: number[]
  alAlternar: (valor: number) => void
  alTodos: () => void
  compacto?: boolean
}) {
  const { rotulo, opciones, elegidos, alAlternar, alTodos, compacto } = props
  const todosEncendidos = elegidos.length === opciones.length

  return (
    <div className="filtro">
      <button
        className="filtro-rotulo"
        onClick={alTodos}
        title={todosEncendidos ? `Dejar solo uno de ${rotulo.toLowerCase()}` : `Encender todos los ${rotulo.toLowerCase()}`}
      >
        {rotulo}
        <span className="filtro-cuenta">{elegidos.length}/{opciones.length}</span>
      </button>
      <div className="filtro-fichas">
        {opciones.map((opcion) => (
          <button
            className={
              [
                'ficha',
                elegidos.includes(opcion.valor) ? 'encendida' : '',
                compacto ? 'chica' : '',
              ].filter(Boolean).join(' ')
            }
            key={opcion.valor}
            aria-pressed={elegidos.includes(opcion.valor)}
            onClick={() => alAlternar(opcion.valor)}
            style={opcion.color ? ({ '--color-serie': opcion.color } as CSSProperties) : undefined}
          >
            {opcion.color && <span className="ficha-punto" aria-hidden="true" />}
            {opcion.texto}
          </button>
        ))}
      </div>
    </div>
  )
}

export default function FiltroDeGrafico(props: {
  grupos: Grupo[]
  aniosPosibles: number[]
  cortesPosibles: number[]
  filtro: Filtro
  alCambiar: (filtro: Filtro) => void
}) {
  const { grupos, aniosPosibles, cortesPosibles, filtro, alCambiar } = props
  const partes = recortes(filtro, aniosPosibles, cortesPosibles, grupos)

  return (
    <Desplegable
      nombre="Filtro de este gráfico"
      etiqueta={partes.length === 0 ? 'Filtros' : partes.join(' · ')}
      activo={partes.length > 0}
      ancho
    >
      {grupos.includes('anios') && aniosPosibles.length > 1 && (
        <GrupoDeFichas
          rotulo="Años"
          opciones={aniosPosibles.map((anio) => ({
            valor: anio,
            texto: String(anio),
            color: colorDelAnio(aniosPosibles, anio),
          }))}
          elegidos={filtro.anios}
          alAlternar={(anio) => alCambiar({ ...filtro, anios: alternar(filtro.anios, anio, aniosPosibles) })}
          alTodos={() =>
            alCambiar({
              ...filtro,
              anios: filtro.anios.length === aniosPosibles.length ? [aniosPosibles[0]] : aniosPosibles,
            })
          }
        />
      )}

      {grupos.includes('meses') && (
        <GrupoDeFichas
          rotulo="Meses"
          compacto
          opciones={TODOS_LOS_MESES.map((mes) => ({ valor: mes, texto: MESES[mes - 1].slice(0, 3) }))}
          elegidos={filtro.meses}
          alAlternar={(mes) => alCambiar({ ...filtro, meses: alternar(filtro.meses, mes, TODOS_LOS_MESES) })}
          alTodos={() =>
            alCambiar({ ...filtro, meses: filtro.meses.length === 12 ? [TODOS_LOS_MESES[0]] : TODOS_LOS_MESES })
          }
        />
      )}

      {grupos.includes('cortes') && cortesPosibles.length > 1 && (
        <GrupoDeFichas
          rotulo="Cortes"
          compacto
          opciones={cortesPosibles.map((corte) => ({ valor: corte, texto: String(corte) }))}
          elegidos={filtro.cortes}
          alAlternar={(corte) => alCambiar({ ...filtro, cortes: alternar(filtro.cortes, corte, cortesPosibles) })}
          alTodos={() =>
            alCambiar({
              ...filtro,
              cortes: filtro.cortes.length === cortesPosibles.length ? [cortesPosibles[0]] : cortesPosibles,
            })
          }
        />
      )}

      {grupos.includes('sinCifra') && (
        <div className="filtro">
          <span className="filtro-rotulo estatico">Sin cifra</span>
          <div className="filtro-fichas">
            <button
              className={filtro.conNoCalculables ? 'ficha encendida' : 'ficha'}
              aria-pressed={filtro.conNoCalculables}
              onClick={() => alCambiar({ ...filtro, conNoCalculables: !filtro.conNoCalculables })}
              title="Mostrar u ocultar los meses no calculables"
            >
              <span className="glifo" aria-hidden="true">○</span>
              {filtro.conNoCalculables ? 'A la vista' : 'Ocultos'}
            </button>
          </div>
        </div>
      )}

      <div className="desplegable-pie">
        <button
          className="boton-texto"
          disabled={partes.length === 0}
          onClick={() => alCambiar(todoDe(aniosPosibles, cortesPosibles))}
        >
          Mostrar todo en este gráfico
        </button>
      </div>
    </Desplegable>
  )
}
