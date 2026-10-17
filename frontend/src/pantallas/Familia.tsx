// Piso 2 del recorrido: los indicadores de una familia.

import type { Resumen } from '../datos/tipos'
import { MESES, dosDecimales, familiasDe } from '../formatos'
import EncabezadoDePagina from '../partes/EncabezadoDePagina'
import EstadoDeLaMeta from '../partes/EstadoDeLaMeta'

// Un indicador, armado a partir de sus mediciones: la mas reciente manda.
type Indicador = {
  codigo: string
  enunciado: string
  ultima: Resumen
  meses: number
}

function indicadoresDe(entradas: Resumen[], familia: string): Indicador[] {
  const porCodigo = new Map<string, Resumen[]>()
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

export default function Familia(props: {
  entradas: Resumen[]
  familia: string
  alAbrirIndicador: (codigo: string) => void
  alVolverAIndicadores: () => void
}) {
  const { entradas, familia, alAbrirIndicador, alVolverAIndicadores } = props
  const deLaFamilia = familiasDe(entradas.map((e) => e.familia)).find((f) => f.nombre === familia)
  const indicadores = indicadoresDe(entradas, familia)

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
                title={`Abrir ${indicador.codigo}`}
              >
                <span className="fila-codigo">{indicador.codigo}</span>
                <span className="fila-enunciado">{indicador.enunciado}</span>
                <span className="fila-cifra cifra">
                  {indicador.ultima.no_calculable
                    ? '—'
                    : dosDecimales.format(indicador.ultima.valor ?? 0)}
                </span>
                <span className="fila-estado">
                  <EstadoDeLaMeta
                    estado={indicador.ultima.estado}
                    meta={indicador.ultima.meta}
                  />
                </span>
                <span className="fila-periodo">
                  {MESES[indicador.ultima.mes - 1]} {indicador.ultima.anio}
                  <span className="fila-meses">
                    {indicador.meses === 1 ? '1 mes cargado' : `${indicador.meses} meses cargados`}
                  </span>
                </span>
                <span className="fila-flecha" aria-hidden="true">→</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
