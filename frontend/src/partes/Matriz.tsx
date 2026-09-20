// La matriz de los meses contra los años: doce columnas, un año por fila, y cada celda
// pintada segun que tan alta es su cifra dentro de todo lo que se muestra.
//
// Es la vista que mas compara por pantalla: el año entero de un vistazo, el mismo mes
// de distintos años uno debajo del otro, y los huecos donde no hay dato.
//
// El color es intensidad, no estado: no dice si esta bien o mal, porque para eso hacen
// falta las metas. Por eso cada celda lleva ademas su cifra escrita.
//
// El nombre de un mes abre debajo ese mes año tras año, y el de un año, ese año mes a
// mes. Los dos se cierran por donde se abrieron, y se pueden encimar varios.
//
// Al pasar el mouse se levantan la columna y la fila de la celda, y la celda misma se
// levanta mas: asi se sabe en todo momento de que mes y de que año es la cifra que se
// esta mirando.

import { useState } from 'react'
import type { CSSProperties } from 'react'
import type { Resumen } from '../datos/tipos'
import { MESES, dosDecimales } from '../formatos'

// Las celdas aparecen una despues de otra, de arriba a la izquierda hacia abajo a la
// derecha. Con cuatro años son cuatro decimas de segundo en total: alcanza para que se
// lea como una tabla que se arma y no como un parpadeo.
const DEMORA = 0.008

export default function Matriz(props: {
  meses: Resumen[]
  anios: number[]
  // Que columnas se dibujan. Un mes apagado por el filtro no es un mes sin cargar.
  mesesVisibles: number[]
  elegida: number | null
  mesResaltado: number | null
  // Los meses y los años cuyos paneles estan abiertos debajo de la tabla. Son varios
  // porque se pueden encimar: abrir uno no cierra al anterior.
  mesesDesplegados: number[]
  aniosDesplegados: number[]
  alResaltar: (mes: number | null) => void
  alDesplegarMes: (mes: number) => void
  alDesplegarAnio: (anio: number) => void
  alAbrirMes: (id: number) => void
}) {
  const { meses, anios, mesesVisibles, elegida, mesResaltado } = props
  const { mesesDesplegados, aniosDesplegados } = props
  const { alResaltar, alDesplegarMes, alDesplegarAnio, alAbrirMes } = props

  // El año resaltado vive aqui y no arriba, a diferencia del mes: el mes se resalta en
  // todos los graficos a la vez, y el año solo tiene filas en esta tabla.
  const [anioResaltado, setAnioResaltado] = useState<number | null>(null)

  // Al pasar por una celda se levantan su columna y su fila: el mes se sigue en los
  // demas graficos y el año, aqui.
  function mirar(mes: number | null, anio: number | null) {
    alResaltar(mes)
    setAnioResaltado(anio)
  }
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
              const abierto = mesesDesplegados.includes(columna.mes)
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
          {anios.map((anio, fila) => (
            <tr key={anio}>
              <th
                className={
                  ['matriz-anio', aniosDesplegados.includes(anio) ? 'abierto' : '', anioResaltado === anio ? 'resaltado' : '']
                    .filter(Boolean)
                    .join(' ')
                }
                onPointerEnter={() => setAnioResaltado(anio)}
                onPointerLeave={() => setAnioResaltado(null)}
              >
                <button
                  className="matriz-anio-boton"
                  aria-expanded={aniosDesplegados.includes(anio)}
                  title={`${aniosDesplegados.includes(anio) ? 'Cerrar' : 'Ver'} ${anio} mes a mes`}
                  onClick={() => alDesplegarAnio(anio)}
                >
                  {anio}
                  <span className="matriz-mes-flecha" aria-hidden="true">▾</span>
                </button>
              </th>
              {columnas.map(({ mes, inicial }, columna) => {
                const medicion = meses.find((m) => m.anio === anio && m.mes === mes)
                const demora = {
                  animationDelay: `${(fila * columnas.length + columna) * DEMORA}s`,
                } as CSSProperties
                const clases = ['matriz-celda']
                if (mesResaltado === mes || anioResaltado === anio) clases.push('resaltado')
                if (medicion?.id === elegida) clases.push('elegida')

                if (medicion === undefined) {
                  return (
                    <td
                      className={`${clases.join(' ')} vacia`}
                      key={inicial}
                      style={demora}
                      title={`${MESES[mes - 1]} ${anio}: sin cargar`}
                      onPointerEnter={() => mirar(mes, anio)}
                      onPointerLeave={() => mirar(null, null)}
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
                      style={demora}
                      onPointerEnter={() => mirar(mes, anio)}
                      onPointerLeave={() => mirar(null, null)}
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
                    style={demora}
                    onPointerEnter={() => mirar(mes, anio)}
                    onPointerLeave={() => mirar(null, null)}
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
