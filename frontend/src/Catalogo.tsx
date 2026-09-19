// El explorador del dashboard: las mismas ramas del panel lateral, pero para recorrer
// a lo grande.
//
// Tiene tres pisos, los mismos del arbol: las cuatro familias del producto minimo
// viable, los indicadores de una familia, y los meses de un indicador. Del mes en
// adelante se encarga la ficha.

import type { CSSProperties } from 'react'
import { MESES, dosDecimales, familiasDe } from './formatos'

// Lo minimo que el explorador necesita de cada medicion. Es la misma forma que llega
// de /mediciones, recortada a lo que se usa aqui.
export type EntradaDelCatalogo = {
  id: number
  codigo: string
  familia: string
  enunciado: string
  anio: number
  mes: number
  corte: number
  valor: number | null
  no_calculable: boolean
}

// Un indicador, armado a partir de sus mediciones: la mas reciente manda.
type Indicador = {
  codigo: string
  enunciado: string
  ultima: EntradaDelCatalogo
  meses: number
}

function indicadoresDe(entradas: EntradaDelCatalogo[], familia: string): Indicador[] {
  const porCodigo = new Map<string, EntradaDelCatalogo[]>()
  for (const entrada of entradas.filter((e) => e.familia === familia)) {
    const suyas = porCodigo.get(entrada.codigo)
    if (suyas) suyas.push(entrada)
    else porCodigo.set(entrada.codigo, [entrada])
  }

  // La lista llega de la mas nueva a la mas antigua, asi que la primera es la ultima.
  return Array.from(porCodigo, ([codigo, mediciones]) => ({
    codigo,
    enunciado: mediciones[0].enunciado,
    ultima: mediciones[0],
    meses: mediciones.length,
  }))
}

function contarIndicadores(cuantos: number) {
  if (cuantos === 0) return 'Sin indicadores todavia'
  return cuantos === 1 ? '1 indicador' : `${cuantos} indicadores`
}

// Los meses de un indicador, agrupados por anio y del mas nuevo al mas viejo. El orden
// lo trae la lista: viene por anio y mes descendentes.
function aniosDe(entradas: EntradaDelCatalogo[], codigo: string): [number, EntradaDelCatalogo[]][] {
  const anios = new Map<number, EntradaDelCatalogo[]>()
  for (const entrada of entradas.filter((e) => e.codigo === codigo)) {
    const meses = anios.get(entrada.anio)
    if (meses) meses.push(entrada)
    else anios.set(entrada.anio, [entrada])
  }
  return Array.from(anios)
}

export default function Catalogo(props: {
  entradas: EntradaDelCatalogo[]
  familia: string | null
  codigo: string | null
  alAbrirFamilia: (familia: string) => void
  alAbrirIndicador: (codigo: string) => void
  alAbrirMes: (id: number) => void
}) {
  const { entradas, familia, codigo, alAbrirFamilia, alAbrirIndicador, alAbrirMes } = props
  const familias = familiasDe(entradas.map((e) => e.familia))
  const colorDeLaFamilia = familias.find((f) => f.nombre === familia)?.color

  // Piso 1: las familias.
  if (familia === null) {
    return (
      <section aria-labelledby="titulo-catalogo">
        <h1 className="titulo-portada" id="titulo-catalogo">Indicadores</h1>
        <p className="bajada">
          Cuatro familias, cada una con sus reglas y su calendario. Entra a una para ver
          sus indicadores.
        </p>

        <div className="cuadros">
          {familias.map((f) => {
            const cuantos = indicadoresDe(entradas, f.nombre).length
            return (
              <button
                className="familia-cuadro"
                key={f.nombre}
                style={{ '--color-familia': f.color } as CSSProperties}
                onClick={() => alAbrirFamilia(f.nombre)}
              >
                <span className="familia-nombre">{f.nombre}</span>
                <span className="familia-descripcion">{f.descripcion}</span>
                <span className="familia-cuenta">
                  {contarIndicadores(cuantos)}
                  <span className="familia-flecha" aria-hidden="true">→</span>
                </span>
              </button>
            )
          })}
        </div>
      </section>
    )
  }

  // Piso 3: los meses de un indicador, agrupados por anio.
  if (codigo !== null) {
    const enunciado = entradas.find((e) => e.codigo === codigo)?.enunciado ?? ''

    return (
      <section aria-labelledby="titulo-meses">
        <h2 className="titulo-meses" id="titulo-meses">
          Meses con medicion
          <span className="titulo-meses-nota">{enunciado}</span>
        </h2>

        {aniosDe(entradas, codigo).map(([anio, meses]) => (
          <div className="anio" key={anio}>
            <h2 className="anio-rotulo">{anio}</h2>
            <div className="meses">
              {meses.map((mes) => (
                <button
                  className="mes-cuadro"
                  key={mes.id}
                  style={{ '--color-familia': colorDeLaFamilia } as CSSProperties}
                  onClick={() => alAbrirMes(mes.id)}
                  title={`Abrir ${MESES[mes.mes - 1]} ${mes.anio}`}
                >
                  <span className="mes-nombre">{MESES[mes.mes - 1]}</span>
                  {mes.no_calculable ? (
                    <span className="chip sin-dato">
                      <span className="glifo" aria-hidden="true">○</span>
                      No calculable
                    </span>
                  ) : (
                    <span className="mes-cifra cifra">{dosDecimales.format(mes.valor ?? 0)}</span>
                  )}
                  <span className="mes-pie">corte {mes.corte}</span>
                </button>
              ))}
            </div>
          </div>
        ))}
      </section>
    )
  }

  // Piso 2: los indicadores de esa familia.
  const deLaFamilia = familias.find((f) => f.nombre === familia)
  const indicadores = indicadoresDe(entradas, familia)

  return (
    <section aria-labelledby="titulo-familia">
      <h1 className="titulo-portada" id="titulo-familia">{familia}</h1>
      {deLaFamilia?.descripcion && <p className="bajada">{deLaFamilia.descripcion}</p>}

      {indicadores.length === 0 ? (
        <p className="sin-nada">
          Todavia no hay indicadores de esta familia. Por ahora el sistema calcula los de
          IAAPS; las otras tres familias del producto minimo viable llegan mas adelante.
        </p>
      ) : (
        <div className="cuadros">
          {indicadores.map((indicador) => (
            <button
              className="cuadro"
              key={indicador.codigo}
              style={{ '--color-familia': deLaFamilia?.color } as CSSProperties}
              onClick={() => alAbrirIndicador(indicador.codigo)}
              title={`Abrir ${indicador.codigo}`}
            >
              <span className="familia-nombre">{indicador.codigo}</span>
              <span className="familia-descripcion">{indicador.enunciado}</span>
              {indicador.ultima.no_calculable ? (
                <span className="chip sin-dato">
                  <span className="glifo" aria-hidden="true">○</span>
                  No calculable
                </span>
              ) : (
                <span className="cuadro-cifra cifra">
                  {dosDecimales.format(indicador.ultima.valor ?? 0)}
                </span>
              )}
              <span className="familia-cuenta">
                {MESES[indicador.ultima.mes - 1]} {indicador.ultima.anio} ·{' '}
                {indicador.meses === 1 ? '1 mes cargado' : `${indicador.meses} meses cargados`}
                <span className="familia-flecha" aria-hidden="true">→</span>
              </span>
            </button>
          ))}
        </div>
      )}
    </section>
  )
}
