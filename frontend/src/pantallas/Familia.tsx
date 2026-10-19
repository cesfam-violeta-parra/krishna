// Piso 2 del recorrido: los indicadores de una familia.

import type { ReactNode } from 'react'
import type { IndicadorDelCatalogo } from '../datos/tipos'
import { MESES, dosDecimales, familiasDe, porCodigo } from '../formatos'
import EncabezadoDePagina from '../partes/EncabezadoDePagina'
import EstadoDeLaMeta from '../partes/EstadoDeLaMeta'

export default function Familia(props: {
  entradas: { familia: string }[]
  catalogo: IndicadorDelCatalogo[]
  familia: string
  alAbrirIndicador: (codigo: string) => void
  alVolverAIndicadores: () => void
  // El año del catalogo, para elegir otro.
  acciones?: ReactNode
}) {
  const { entradas, catalogo, familia, alAbrirIndicador, alVolverAIndicadores, acciones } = props
  const deLaFamilia = familiasDe(entradas.map((e) => e.familia)).find((f) => f.nombre === familia)

  // La lista sale del catalogo y no de las mediciones. Partir de lo calculado dejaba
  // fuera a los indicadores que todavia no se pueden calcular, y un cuadro que muestra
  // uno de catorce deja creyendo que la familia tiene uno.
  const indicadores = catalogo.filter((i) => i.familia === familia).sort(porCodigo)

  return (
    <>
      <EncabezadoDePagina
        migas={[{ texto: 'Indicadores', alIr: alVolverAIndicadores }, { texto: familia }]}
        titulo={familia}
        bajada={deLaFamilia?.descripcion}
        acciones={acciones}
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
                    <span className="fila-falta">
                      {indicador.no_calculable_porque ??
                        (indicador.de_plantilla
                          ? 'Se anota por corte en «Plantillas»; todavía no tiene ninguna anotación.'
                          : 'Todavía no tiene mediciones.')}
                    </span>
                  ) : (
                    <>
                      {MESES[(indicador.mes ?? 1) - 1]} {indicador.anio}
                      <span className="fila-meses">
                        {/* Una plantilla no se carga por mes: se anota por corte. */}
                        {indicador.de_plantilla
                          ? indicador.meses === 1
                            ? '1 corte anotado'
                            : `${indicador.meses} cortes anotados`
                          : indicador.meses === 1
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
