// Un mes solo, a lo largo de los anos: mayo de 2023 contra mayo de 2024, 2025 y 2026.
//
// Se abre desde el encabezado de su columna en la matriz y se cierra ahi mismo o con su
// equis. Responde la pregunta que la matriz deja a medias: como viene este mes.
//
// El eje no parte en cero. Una tasa por habitante se mueve en centesimas y desde cero
// saldrian cuatro puntos a la misma altura; el pie lo avisa.
//
// Todo lo que dice son restas entre cifras ya publicadas, nunca un calculo nuevo.

import type { Resumen } from '../datos/tipos'
import { MESES, dosDecimales } from '../formatos'

const ANCHO = 1000
const ALTO = 270
const EJE = 64
const PIE = 38
const ARRIBA = 44
// Los puntos no llegan a los bordes: pegados al eje, la cifra del primero se montaba
// sobre los numeros de la escala.
const IZQUIERDA = EJE + 48
const DERECHA = ANCHO - 48

// Todo el sistema muestra dos decimales. Un movimiento mas chico que eso redondea a
// 0,00, y escribir «subio 0,00» seria raro: se dice que se movio menos de un centesimo.
function cuanto(diferencia: number) {
  return Math.abs(diferencia) < 0.005 ? 'menos de 0,01' : dosDecimales.format(Math.abs(diferencia))
}

type Punto = { anio: number; medicion: Resumen | undefined }

export default function AnioTrasAnio(props: {
  mes: number
  // Los anos que esta mostrando la matriz: este panel vive dentro de ella y obedece su
  // filtro.
  anios: number[]
  meses: Resumen[]
  alCerrar: () => void
  alAbrirMes: (id: number) => void
}) {
  const { mes, anios, meses, alCerrar, alAbrirMes } = props
  const nombre = MESES[mes - 1]
  const Nombre = nombre.charAt(0).toUpperCase() + nombre.slice(1)

  const orden = [...anios].sort((a, b) => a - b)
  const puntos: Punto[] = orden.map((anio) => ({
    anio,
    medicion: meses.find((m) => m.anio === anio && m.mes === mes),
  }))
  const conCifra = puntos.filter(
    (p) => p.medicion !== undefined && !p.medicion.no_calculable && p.medicion.valor !== null,
  )

  const valores = conCifra.map((p) => p.medicion!.valor as number)
  const mayor = valores.length > 0 ? Math.max(...valores) : 1
  const menor = valores.length > 0 ? Math.min(...valores) : 0
  const margen = (mayor - menor) * 0.25 || mayor * 0.1 || 1
  const techo = mayor + margen
  const piso = Math.max(0, menor - margen)

  const x = (posicion: number) =>
    puntos.length < 2
      ? (IZQUIERDA + DERECHA) / 2
      : IZQUIERDA + ((DERECHA - IZQUIERDA) / (puntos.length - 1)) * posicion
  const y = (valor: number) => ALTO - PIE - ((valor - piso) / (techo - piso || 1)) * (ALTO - PIE - ARRIBA)

  // La linea se corta en un ano sin cifra: no se inventa un valor para unir.
  let trazo = ''
  let enTramo = false
  puntos.forEach((p, posicion) => {
    const cifra = p.medicion && !p.medicion.no_calculable ? p.medicion.valor : null
    if (cifra === null || cifra === undefined) {
      enTramo = false
      return
    }
    trazo += `${enTramo ? 'L' : 'M'}${x(posicion)} ${y(cifra)} `
    enTramo = true
  })

  // Lo que se movio entre un ano y el siguiente, cuando los dos tienen cifra.
  const saltos = puntos.slice(1).map((p, posicion) => {
    const antes = puntos[posicion]
    const a = antes.medicion && !antes.medicion.no_calculable ? antes.medicion.valor : null
    const b = p.medicion && !p.medicion.no_calculable ? p.medicion.valor : null
    if (a === null || b === null) return null
    return { desde: posicion, a, b, diferencia: b - a }
  })

  const primero = conCifra[0]
  const ultimo = conCifra[conCifra.length - 1]
  const total =
    primero && ultimo && primero !== ultimo
      ? (ultimo.medicion!.valor as number) - (primero.medicion!.valor as number)
      : null

  return (
    <section className="anio-tras-anio" aria-label={`${nombre} año tras año`}>
      <div className="ata-cabecera">
        <h3 className="ata-titulo">
          {Nombre}, año tras año
          <span className="ata-cuantos">
            {conCifra.length === 1 ? '1 año con cifra' : `${conCifra.length} años con cifra`}
          </span>
        </h3>
        <button className="ata-cerrar" onClick={alCerrar} aria-label={`Cerrar ${nombre} año tras año`}>
          <span aria-hidden="true">✕</span>
        </button>
      </div>

      {conCifra.length === 0 ? (
        <p className="sin-nada">No hay cifras de {nombre.toLowerCase()} en los años que estás mirando.</p>
      ) : (
        <>
          <div className="lienzo-envoltura">
            <svg
              className="ata-dibujo"
              viewBox={`0 0 ${ANCHO} ${ALTO}`}
              role="img"
              aria-label={`${Nombre} de ${orden.join(', ')}`}
            >
              {[0, 0.25, 0.5, 0.75, 1].map((parte) => {
                const valor = piso + (techo - piso) * parte
                return (
                  <g key={parte}>
                    <line className="g-rejilla" x1={EJE} x2={ANCHO - 30} y1={y(valor)} y2={y(valor)} vectorEffect="non-scaling-stroke" />
                    <text className="g-eje" x={EJE - 12} y={y(valor) + 5} textAnchor="end">
                      {dosDecimales.format(valor)}
                    </text>
                  </g>
                )
              })}

              <path className="g-linea" d={trazo} vectorEffect="non-scaling-stroke" />

              {saltos.map((salto, posicion) =>
                salto === null ? null : (
                  <text
                    className="ata-salto"
                    key={posicion}
                    x={(x(salto.desde) + x(salto.desde + 1)) / 2}
                    y={(y(salto.a) + y(salto.b)) / 2 - 14}
                    textAnchor="middle"
                  >
                    {salto.diferencia >= 0 ? '↑' : '↓'}{' '}
                    {Math.abs(salto.diferencia) < 0.005 ? '<0,01' : dosDecimales.format(Math.abs(salto.diferencia))}
                  </text>
                ),
              )}

              {puntos.map((p, posicion) => {
                const cifra = p.medicion && !p.medicion.no_calculable ? p.medicion.valor : null
                if (cifra === null || cifra === undefined) {
                  return (
                    <g key={p.anio}>
                      <text className="g-sin-dato-glifo" x={x(posicion)} y={ALTO - PIE - 14} textAnchor="middle">○</text>
                      <text className="g-valor sin-valor" x={x(posicion)} y={ALTO - PIE - 36} textAnchor="middle">
                        {p.medicion === undefined ? 'sin cargar' : 'no calculable'}
                      </text>
                    </g>
                  )
                }
                return (
                  <g key={p.anio}>
                    <circle className="g-punto" cx={x(posicion)} cy={y(cifra)} r={7} />
                    <text className="g-valor" x={x(posicion)} y={y(cifra) - 18} textAnchor="middle">
                      {dosDecimales.format(cifra)}
                    </text>
                  </g>
                )
              })}

              {puntos.map((p, posicion) => (
                <text key={p.anio} className="g-mes" x={x(posicion)} y={ALTO - 12} textAnchor="middle">
                  {p.anio}
                </text>
              ))}
            </svg>
          </div>

          {/* Los botones van fuera del dibujo: el dibujo se estira con la tarjeta y una
              zona de clic dentro del SVG quedaria corrida. */}
          <div className="ata-anios">
            {puntos.map((p) =>
              p.medicion === undefined ? (
                <span className="ata-anio vacio" key={p.anio}>
                  {p.anio}
                  <span className="ata-cifra">sin cargar</span>
                </span>
              ) : (
                <button
                  className="ata-anio"
                  key={p.anio}
                  onClick={() => alAbrirMes(p.medicion!.id)}
                  title={`Abrir ${nombre} ${p.anio}`}
                >
                  {p.anio}
                  <span className="ata-cifra">
                    {p.medicion.no_calculable || p.medicion.valor === null
                      ? '○ no calculable'
                      : dosDecimales.format(p.medicion.valor)}
                  </span>
                </button>
              ),
            )}
          </div>

          <p className="pie">
            {total === null
              ? `Hay una sola cifra de ${nombre.toLowerCase()}: cuando entre otro año se va a ver el movimiento.`
              : `De ${primero.anio} a ${ultimo.anio}, ${nombre} ${total >= 0 ? 'subió' : 'bajó'} ${cuanto(total)} (de ${dosDecimales.format(primero.medicion!.valor as number)} a ${dosDecimales.format(ultimo.medicion!.valor as number)}).`}{' '}
            El eje se ajusta a estas cifras y no parte en cero: guíate por los números.
          </p>
        </>
      )}
    </section>
  )
}
