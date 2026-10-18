// Piso 2 del recorrido: los indicadores de una familia.

import type { IndicadorDelCatalogo } from '../datos/tipos'
import { MESES, dosDecimales, familiasDe } from '../formatos'
import EncabezadoDePagina from '../partes/EncabezadoDePagina'
import EstadoDeLaMeta from '../partes/EstadoDeLaMeta'

// Los codigos se ordenan por lo que son y no por como se escriben: IAAPS-2.1 va antes
// que IAAPS-10, aunque alfabeticamente sea al reves.
function porNumero(codigo: string): number[] {
  return (codigo.match(/\d+/g) ?? []).map(Number)
}

function comparar(a: IndicadorDelCatalogo, b: IndicadorDelCatalogo): number {
  const [na, nb] = [porNumero(a.codigo), porNumero(b.codigo)]
  for (let i = 0; i < Math.max(na.length, nb.length); i += 1) {
    const diferencia = (na[i] ?? -1) - (nb[i] ?? -1)
    if (diferencia !== 0) return diferencia
  }
  return a.codigo.localeCompare(b.codigo)
}

export default function Familia(props: {
  entradas: { familia: string }[]
  catalogo: IndicadorDelCatalogo[]
  familia: string
  alAbrirIndicador: (codigo: string) => void
  alVolverAIndicadores: () => void
}) {
  const { entradas, catalogo, familia, alAbrirIndicador, alVolverAIndicadores } = props
  const deLaFamilia = familiasDe(entradas.map((e) => e.familia)).find((f) => f.nombre === familia)

  // La lista sale del catalogo y no de las mediciones. Partir de lo calculado dejaba
  // fuera a los indicadores que todavia no se pueden calcular, y un cuadro que muestra
  // uno de catorce deja creyendo que la familia tiene uno.
  const indicadores = catalogo.filter((i) => i.familia === familia).sort(comparar)

  return (
    <>
      <EncabezadoDePagina
        migas={[{ texto: 'Indicadores', alIr: alVolverAIndicadores }, { texto: familia }]}
        titulo={familia}
        bajada={deLaFamilia?.descripcion}
      />

      {indicadores.length === 0 ? (
        <p className="sin-nada">
          Todavía no hay indicadores de esta familia. Por ahora el sistema calcula los de IAAPS;
          las otras tres familias del producto mínimo viable llegan más adelante.
        </p>
      ) : (
        <ul className="lista-indicadores">
          {indicadores.map((indicador) => (
            <li key={indicador.codigo}>
              <button
                className="fila-indicador"
                onClick={() => alAbrirIndicador(indicador.codigo)}
                disabled={indicador.medicion === null}
                title={
                  indicador.medicion === null
                    ? indicador.no_calculable_porque ?? 'Todavía no tiene mediciones'
                    : `Abrir ${indicador.codigo}`
                }
              >
                <span className="fila-codigo">{indicador.codigo}</span>
                <span className="fila-enunciado">{indicador.enunciado}</span>
                <span className="fila-cifra cifra">
                  {indicador.valor === null ? '—' : dosDecimales.format(indicador.valor)}
                </span>
                <span className="fila-estado">
                  <EstadoDeLaMeta estado={indicador.estado} meta={indicador.meta} />
                </span>
                <span className="fila-periodo">
                  {/* Donde iria el periodo, los que no se calculan dicen que les falta.
                      Es la unica forma de que la familia se lea entera sin mentir. */}
                  {indicador.medicion === null ? (
                    <span className="fila-falta">{indicador.no_calculable_porque}</span>
                  ) : (
                    <>
                      {MESES[(indicador.mes ?? 1) - 1]} {indicador.anio}
                      <span className="fila-meses">
                        {indicador.meses === 1
                          ? '1 mes cargado'
                          : `${indicador.meses} meses cargados`}
                      </span>
                    </>
                  )}
                </span>
                <span className="fila-flecha" aria-hidden="true">
                  {indicador.medicion === null ? '' : '→'}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
