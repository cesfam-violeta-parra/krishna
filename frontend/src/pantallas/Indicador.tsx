// Piso 3 del recorrido: un indicador con su evolucion entre meses y sus meses con
// medicion. La formula, el denominador y las casillas son de cada mes y estan en la
// pantalla del mes.

import type { CSSProperties } from 'react'
import type { Medicion, Resumen } from '../datos/tipos'
import { MESES, dosDecimales, familiasDe } from '../formatos'
import EncabezadoDePagina from '../partes/EncabezadoDePagina'
import Evolucion from '../partes/Evolucion'

// Los meses de un indicador, agrupados por anio y del mas nuevo al mas viejo. El orden
// lo trae la lista: viene por anio y mes descendentes.
function aniosDe(entradas: Resumen[], codigo: string): [number, Resumen[]][] {
  const anios = new Map<number, Resumen[]>()
  for (const entrada of entradas.filter((e) => e.codigo === codigo)) {
    const meses = anios.get(entrada.anio)
    if (meses) meses.push(entrada)
    else anios.set(entrada.anio, [entrada])
  }
  return Array.from(anios)
}

export default function Indicador(props: {
  entradas: Resumen[]
  codigo: string
  familia: string | null
  // La medicion mas reciente, cuando ya llego: de ahi sale la advertencia.
  medicion: Medicion | null
  alAbrirMes: (id: number) => void
  alVolverAIndicadores: () => void
  alVolverALaFamilia: (familia: string) => void
}) {
  const { entradas, codigo, familia, medicion, alAbrirMes } = props
  const { alVolverAIndicadores, alVolverALaFamilia } = props

  const suyas = entradas.filter((e) => e.codigo === codigo)
  const enunciado = suyas[0]?.enunciado ?? ''
  const color = familiasDe(entradas.map((e) => e.familia)).find((f) => f.nombre === familia)?.color

  // La evolucion compara meses, asi que va del mas antiguo al mas nuevo.
  const evolucion = [...suyas].sort((a, b) => a.anio - b.anio || a.mes - b.mes)

  return (
    <>
      <EncabezadoDePagina
        migas={[
          { texto: 'Indicadores', alIr: alVolverAIndicadores },
          ...(familia ? [{ texto: familia, alIr: () => alVolverALaFamilia(familia) }] : []),
          { texto: codigo },
        ]}
        titulo={codigo}
        bajada={enunciado}
      />

      {medicion?.codigo === codigo && medicion.advertencia && (
        <div className="nota">{medicion.advertencia}</div>
      )}

      {evolucion.length > 1 && (
        <Evolucion
          codigo={codigo}
          meses={evolucion}
          elegida={medicion?.codigo === codigo ? medicion.id : null}
          alElegir={alAbrirMes}
        />
      )}

      <section aria-labelledby="titulo-meses">
        <h2 className="titulo-meses" id="titulo-meses">
          <span>Meses</span>
          <span className="titulo-meses-cuenta">
            {suyas.length === 1 ? '1 medicion' : `${suyas.length} mediciones`}
          </span>
        </h2>

        {aniosDe(entradas, codigo).map(([anio, meses]) => (
          <div className="anio" key={anio}>
            <h3 className="anio-rotulo">
              <span>{anio}</span>
              <span className="anio-linea" aria-hidden="true" />
            </h3>
            <div className="meses">
              {meses.map((mes) => (
                <button
                  className="mes-cuadro"
                  key={mes.id}
                  style={{ '--color-familia': color } as CSSProperties}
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
    </>
  )
}
