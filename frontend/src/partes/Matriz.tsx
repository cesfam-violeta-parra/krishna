// La matriz de los meses contra los anos: doce columnas, un ano por fila, y cada celda
// pintada segun que tan alta es su cifra dentro de todo lo que se muestra.
//
// Es la vista que mas compara por pantalla: el ano entero de un vistazo, el mismo mes
// de distintos anos uno debajo del otro, y los huecos donde no hay dato.
//
// El color es intensidad, no estado: no dice si esta bien o mal, porque para eso hacen
// falta las metas. Por eso cada celda lleva ademas su cifra escrita.
//
// El nombre de un mes abre debajo el panel de ese mes ano tras ano, y lo vuelve a cerrar.

import type { Resumen } from '../datos/tipos'
import { MESES, dosDecimales } from '../formatos'

export default function Matriz(props: {
  meses: Resumen[]
  anios: number[]
  // Que columnas se dibujan. Un mes apagado por el filtro no es un mes sin cargar.
  mesesVisibles: number[]
  elegida: number | null
  mesResaltado: number | null
  // El mes cuyo panel de «ano tras ano» esta abierto debajo de la tabla, si hay alguno.
  mesDesplegado: number | null
  alResaltar: (mes: number | null) => void
  alDesplegarMes: (mes: number) => void
  alAbrirMes: (id: number) => void
}) {
  const { meses, anios, mesesVisibles, elegida, mesResaltado, mesDesplegado } = props
  const { alResaltar, alDesplegarMes, alAbrirMes } = props
  const columnas = mesesVisibles.map((mes) => ({ mes, inicial: MESES[mes - 1].slice(0, 3) }))

  const calculables = meses.filter((m) => !m.no_calculable && m.valor !== null)
  const mayor = Math.max(...calculables.map((m) => m.valor as number), 0)
  const menor = Math.min(...calculables.map((m) => m.valor as number), mayor)

  // Seis pasos de azul, del mas claro al mas oscuro. No es una mezcla continua porque
  // en el tramo del medio ni el texto oscuro ni el blanco alcanzan el contraste que
  // pide el sistema: estos seis estan medidos, y cada uno sabe con que tinta se lee.
  // El rango se reparte entre lo que se esta mirando, para que las diferencias chicas
  // tambien se noten. Con un solo valor, todo queda al medio.
  function paso(valor: number) {
    if (mayor === menor) return 3
    return 1 + Math.round(((valor - menor) / (mayor - menor)) * 5)
  }

  return (
    <div className="matriz-envoltura">
      <table className="matriz">
        <thead>
          <tr>
            <th className="matriz-esquina"><span className="solo-lector">Año</span></th>
            {columnas.map((columna) => {
              const abierto = mesDesplegado === columna.mes
              return (
                <th
                  key={columna.mes}
                  className={
                    ['matriz-mes', mesResaltado === columna.mes ? 'resaltado' : '', abierto ? 'abierto' : '']
                      .filter(Boolean)
                      .join(' ')
                  }
                  onPointerEnter={() => alResaltar(columna.mes)}
                  onPointerLeave={() => alResaltar(null)}
                >
                  <button
                    className="matriz-mes-boton"
                    aria-expanded={abierto}
                    title={`${abierto ? 'Cerrar' : 'Ver'} ${MESES[columna.mes - 1]} año tras año`}
                    onClick={() => alDesplegarMes(columna.mes)}
                  >
                    {columna.inicial}
                    <span className="matriz-mes-flecha" aria-hidden="true">▾</span>
                  </button>
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody>
          {anios.map((anio) => (
            <tr key={anio}>
              <th className="matriz-anio">{anio}</th>
              {columnas.map(({ mes, inicial }) => {
                const medicion = meses.find((m) => m.anio === anio && m.mes === mes)
                const clases = ['matriz-celda']
                if (mesResaltado === mes) clases.push('resaltado')
                if (medicion?.id === elegida) clases.push('elegida')

                if (medicion === undefined) {
                  return (
                    <td
                      className={`${clases.join(' ')} vacia`}
                      key={inicial}
                      title={`${MESES[mes - 1]} ${anio}: sin cargar`}
                      onPointerEnter={() => alResaltar(mes)}
                      onPointerLeave={() => alResaltar(null)}
                    >
                      <span aria-hidden="true">·</span>
                      <span className="solo-lector">Sin cargar</span>
                    </td>
                  )
                }

                if (medicion.no_calculable || medicion.valor === null) {
                  return (
                    <td
                      className={`${clases.join(' ')} sin-cifra`}
                      key={inicial}
                      onPointerEnter={() => alResaltar(mes)}
                      onPointerLeave={() => alResaltar(null)}
                    >
                      <button
                        onClick={() => alAbrirMes(medicion.id)}
                        title={`${MESES[mes - 1]} ${anio}: no calculable`}
                      >
                        <span aria-hidden="true">○</span>
                        <span className="solo-lector">No calculable</span>
                      </button>
                    </td>
                  )
                }

                return (
                  <td
                    className={clases.join(' ')}
                    key={inicial}
                    onPointerEnter={() => alResaltar(mes)}
                    onPointerLeave={() => alResaltar(null)}
                  >
                    <button
                      className={`paso-${paso(medicion.valor)}`}
                      onClick={() => alAbrirMes(medicion.id)}
                      title={`${MESES[mes - 1]} ${anio}: ${dosDecimales.format(medicion.valor)} · corte ${medicion.corte}`}
                    >
                      {dosDecimales.format(medicion.valor)}
                    </button>
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>

      <div className="matriz-escala">
        <span>{calculables.length > 0 ? dosDecimales.format(menor) : '—'}</span>
        <span className="matriz-degradado" aria-hidden="true" />
        <span>{calculables.length > 0 ? dosDecimales.format(mayor) : '—'}</span>
      </div>
    </div>
  )
}
