// Un mes solo, a lo largo de los años: mayo de 2023 contra mayo de 2024, 2025 y 2026.
//
// Se abre desde el encabezado de su columna en la matriz y se cierra ahi mismo o con su
// equis. Responde la pregunta que la matriz deja a medias: como viene este mes.
//
// El eje no parte en cero. Una tasa por habitante se mueve en centesimas y desde cero
// saldrian cuatro puntos a la misma altura; el pie lo avisa.
//
// Cada tramo de la linea se pinta segun hacia donde va, y el area de abajo se rellena
// con el mismo color, desvanecida. El color dice la direccion, no si esta bien o mal:
// subir no es bueno ni malo mientras no haya una meta con que compararlo, y en varios
// indicadores subir es justamente lo malo. Por eso no es el verde y el rojo, que en este
// sistema ya significan otra cosa, y por eso el tramo lleva ademas su flecha.
//
// Lo que se mueve —la linea que se traza, los puntos que aparecen— es para que se lea el
// orden en que pasaron las cosas, no para adornar. Con prefers-reduced-motion todo sale
// puesto de una vez.
//
// Todo lo que dice son restas entre cifras ya publicadas, nunca un calculo nuevo.

import { useState } from 'react'
import type { CSSProperties } from 'react'
import type { Resumen } from '../datos/tipos'
import { MESES, dosDecimales, entero } from '../formatos'

const ANCHO = 1000
const ALTO = 340
const EJE = 64
const PIE = 38
// Arriba queda sitio para la tarjeta que sale al pasar el mouse: se reserva del alto del
// dibujo, asi la banda crece y se achica con el, y la tarjeta no le cae encima a la
// linea por mas angosta que quede la ventana.
const ARRIBA = 116
// Los puntos no llegan a los bordes: pegados al eje, la cifra del primero se montaba
// sobre los numeros de la escala.
const IZQUIERDA = EJE + 48
const DERECHA = ANCHO - 48
const PISO = ALTO - PIE

// Cada tramo se traza despues del anterior, asi la linea avanza de izquierda a derecha.
const DEMORA = 0.16

// Todo el sistema muestra dos decimales. Un movimiento mas chico que eso redondea a
// 0,00, y escribir «subio 0,00» seria raro: se dice que se movio menos de un centesimo.
function cuanto(diferencia: number) {
  return Math.abs(diferencia) < 0.005 ? 'menos de 0,01' : dosDecimales.format(Math.abs(diferencia))
}

// Ademas del mes que se esta mirando, cada año trae entre que cifras se movio entero:
// es lo que dice si ese septiembre fue alto o bajo dentro de su propio año.
type Punto = {
  anio: number
  medicion: Resumen | undefined
  rango: { menor: number; mayor: number } | null
}

export default function AnioTrasAnio(props: {
  mes: number
  // Los años que esta mostrando la matriz: este panel vive dentro de ella y obedece su
  // filtro.
  anios: number[]
  meses: Resumen[]
  alCerrar: () => void
  alAbrirMes: (id: number) => void
}) {
  const { mes, anios, meses, alCerrar, alAbrirMes } = props
  const nombre = MESES[mes - 1]
  const Nombre = nombre.charAt(0).toUpperCase() + nombre.slice(1)

  // El año sobre el que esta el mouse. Manda la tarjeta flotante y el realce del punto.
  const [encima, setEncima] = useState<number | null>(null)

  const orden = [...anios].sort((a, b) => a - b)
  const puntos: Punto[] = orden.map((anio) => {
    // El rango sale de los meses que la matriz esta mostrando de ese año, no de los doce:
    // si su filtro dejo fuera medio año, la franja habla de la mitad que quedo.
    const delAnio = meses
      .filter((m) => m.anio === anio && !m.no_calculable && m.valor !== null)
      .map((m) => m.valor as number)
    return {
      anio,
      medicion: meses.find((m) => m.anio === anio && m.mes === mes),
      rango: delAnio.length > 1 ? { menor: Math.min(...delAnio), mayor: Math.max(...delAnio) } : null,
    }
  })
  const conCifra = puntos.filter(
    (p) => p.medicion !== undefined && !p.medicion.no_calculable && p.medicion.valor !== null,
  )

  // El eje tiene que contener las dos cosas: las cifras del mes y las franjas de los
  // años. Si dejara una afuera, la franja saldria cortada y diria una mentira.
  const valores = conCifra.map((p) => p.medicion!.valor as number)
  const extremos = puntos.flatMap((p) => (p.rango === null ? [] : [p.rango.menor, p.rango.mayor]))
  const todosLosValores = [...valores, ...extremos]
  const mayor = valores.length > 0 ? Math.max(...valores) : 1
  const menor = valores.length > 0 ? Math.min(...valores) : 0
  const margen = (mayor - menor) * 0.25 || mayor * 0.1 || 1
  const techo = Math.max(mayor + margen, ...todosLosValores)
  const piso = Math.min(Math.max(0, menor - margen), ...todosLosValores)

  const x = (posicion: number) =>
    puntos.length < 2
      ? (IZQUIERDA + DERECHA) / 2
      : IZQUIERDA + ((DERECHA - IZQUIERDA) / (puntos.length - 1)) * posicion
  const y = (valor: number) => PISO - ((valor - piso) / (techo - piso || 1)) * (PISO - ARRIBA)

  const cifraDe = (p: Punto | undefined) =>
    p?.medicion && !p.medicion.no_calculable ? p.medicion.valor : null

  // Lo que se movio entre un año y el siguiente, cuando los dos tienen cifra. La linea
  // se arma con estos mismos tramos, asi que se corta sola en un año sin cifra: no se
  // inventa un valor para unir.
  const saltos = puntos.slice(1).map((p, posicion) => {
    const a = cifraDe(puntos[posicion])
    const b = cifraDe(p)
    if (a === null || b === null) return null
    return { desde: posicion, a, b, diferencia: b - a, sube: b - a >= 0 }
  })

  // De que color queda cada punto: el del tramo que llega hasta el. El primero, y el que
  // viene despues de un hueco, no tienen tramo que los explique y quedan en el azul.
  function direccion(posicion: number) {
    const llega = posicion === 0 ? null : saltos[posicion - 1]
    return llega === null || llega === undefined ? 'sube' : llega.sube ? 'sube' : 'baja'
  }

  const primero = conCifra[0]
  const ultimo = conCifra[conCifra.length - 1]
  const total =
    primero && ultimo && primero !== ultimo
      ? (ultimo.medicion!.valor as number) - (primero.medicion!.valor as number)
      : null

  const alMirar = puntos.findIndex((p) => p.anio === encima)
  const mirado = alMirar < 0 ? null : puntos[alMirar]
  const saltoDelMirado = alMirar > 0 ? saltos[alMirar - 1] : null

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
          <div className="ata-lienzo" onPointerLeave={() => setEncima(null)}>
            <svg
              className="ata-dibujo"
              viewBox={`0 0 ${ANCHO} ${ALTO}`}
              role="img"
              aria-label={`${Nombre} de ${orden.join(', ')}`}
            >
              <defs>
                {/* El relleno se desvanece hacia abajo: acompana a la linea sin competir
                    con las cifras, que es lo que hay que leer. */}
                <linearGradient id="ata-sube" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--direccion-sube)" stopOpacity="0.26" />
                  <stop offset="100%" stopColor="var(--direccion-sube)" stopOpacity="0" />
                </linearGradient>
                <linearGradient id="ata-baja" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--direccion-baja)" stopOpacity="0.26" />
                  <stop offset="100%" stopColor="var(--direccion-baja)" stopOpacity="0" />
                </linearGradient>
              </defs>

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

              {/* La franja de cada año: entre su mes mas bajo y su mas alto. Va detras
                  de la linea, tenue, para que se lea el mes sobre el año y no al reves. */}
              {puntos.map((p, posicion) =>
                p.rango === null ? null : (
                  <rect
                    className="ata-franja-anio"
                    key={`rango-${p.anio}`}
                    style={{ animationDelay: `${posicion * DEMORA}s` } as CSSProperties}
                    x={x(posicion) - 9}
                    y={y(p.rango.mayor)}
                    width={18}
                    height={Math.max(2, y(p.rango.menor) - y(p.rango.mayor))}
                    rx={9}
                  >
                    <title>{`${p.anio}: entre ${dosDecimales.format(p.rango.menor)} y ${dosDecimales.format(p.rango.mayor)}`}</title>
                  </rect>
                ),
              )}

              {saltos.map((salto, posicion) =>
                salto === null ? null : (
                  <polygon
                    className="ata-area"
                    key={`area-${posicion}`}
                    style={{ animationDelay: `${posicion * DEMORA}s` } as CSSProperties}
                    fill={`url(#ata-${salto.sube ? 'sube' : 'baja'})`}
                    points={
                      `${x(salto.desde)},${y(salto.a)} ${x(salto.desde + 1)},${y(salto.b)} ` +
                      `${x(salto.desde + 1)},${PISO} ${x(salto.desde)},${PISO}`
                    }
                  />
                ),
              )}

              {saltos.map((salto, posicion) => {
                if (salto === null) return null
                const largo = Math.hypot(x(salto.desde + 1) - x(salto.desde), y(salto.b) - y(salto.a))
                return (
                  <line
                    className={salto.sube ? 'ata-linea sube' : 'ata-linea baja'}
                    key={`tramo-${posicion}`}
                    style={{ '--largo': largo, animationDelay: `${posicion * DEMORA}s` } as CSSProperties}
                    x1={x(salto.desde)}
                    y1={y(salto.a)}
                    x2={x(salto.desde + 1)}
                    y2={y(salto.b)}
                  />
                )
              })}

              {saltos.map((salto, posicion) =>
                salto === null ? null : (
                  <text
                    className={salto.sube ? 'ata-salto sube' : 'ata-salto baja'}
                    key={posicion}
                    style={{ animationDelay: `${posicion * DEMORA + 0.1}s` } as CSSProperties}
                    x={(x(salto.desde) + x(salto.desde + 1)) / 2}
                    y={(y(salto.a) + y(salto.b)) / 2 - 16}
                    textAnchor="middle"
                  >
                    {salto.diferencia >= 0 ? '↑' : '↓'}{' '}
                    {Math.abs(salto.diferencia) < 0.005 ? '<0,01' : dosDecimales.format(Math.abs(salto.diferencia))}
                  </text>
                ),
              )}

              {mirado && cifraDe(mirado) !== null && (
                <line
                  className={`ata-guia ${direccion(alMirar)}`}
                  x1={x(alMirar)}
                  x2={x(alMirar)}
                  y1={y(cifraDe(mirado) as number)}
                  y2={PISO}
                  vectorEffect="non-scaling-stroke"
                />
              )}

              {puntos.map((p, posicion) => {
                const cifra = cifraDe(p)
                const demora = { animationDelay: `${posicion * DEMORA}s` } as CSSProperties
                if (cifra === null) {
                  return (
                    <g className="ata-hueco" key={p.anio} style={demora}>
                      <text className="g-sin-dato-glifo" x={x(posicion)} y={PISO - 14} textAnchor="middle">○</text>
                      <text className="g-valor sin-valor" x={x(posicion)} y={PISO - 36} textAnchor="middle">
                        {p.medicion === undefined ? 'sin cargar' : 'no calculable'}
                      </text>
                    </g>
                  )
                }
                const suyo = encima === p.anio
                return (
                  <g
                    className={`ata-marca ${direccion(posicion)}${suyo ? ' encima' : ''}${encima !== null && !suyo ? ' apagada' : ''}`}
                    key={p.anio}
                    style={demora}
                  >
                    <circle className="ata-halo" cx={x(posicion)} cy={y(cifra)} r={16} />
                    <circle className="ata-punto" cx={x(posicion)} cy={y(cifra)} r={7} />
                    <text className="g-valor" x={x(posicion)} y={y(cifra) - 20} textAnchor="middle">
                      {dosDecimales.format(cifra)}
                    </text>
                  </g>
                )
              })}

              {puntos.map((p, posicion) => (
                <text
                  key={`anio-${p.anio}`}
                  className={encima === p.anio ? 'g-mes encima' : 'g-mes'}
                  x={x(posicion)}
                  y={ALTO - 12}
                  textAnchor="middle"
                >
                  {p.anio}
                </text>
              ))}

              {/* Lo que escucha el mouse es un circulo alrededor de cada punto, no la
                  columna entera: con la columna, la tarjeta se abria pasando lejos del
                  punto y molestaba. El radio es cuatro veces el del punto, para no
                  obligar a acertarle al pixel. Tambien abre el mes, que es lo que uno
                  intenta hacer al ver un punto; el camino del teclado son las fichas de
                  abajo, que un circulo del dibujo no puede ser. */}
              {puntos.map((p, posicion) => {
                const cifra = cifraDe(p)
                return (
                  <circle
                    className={p.medicion === undefined ? 'ata-cerca' : 'ata-cerca se-abre'}
                    key={`cerca-${p.anio}`}
                    cx={x(posicion)}
                    cy={cifra === null ? PISO - 22 : y(cifra)}
                    r={28}
                    onPointerEnter={() => setEncima(p.anio)}
                    onPointerLeave={() => setEncima(null)}
                    onClick={() => p.medicion && alAbrirMes(p.medicion.id)}
                  />
                )
              })}
            </svg>

            {mirado && (
              <div
                className="ata-globo"
                role="status"
                style={{
                  // Va en la misma caja que el dibujo, asi que se posiciona en
                  // porcentaje: cuando la tarjeta se estira, la tarjetita sigue al punto.
                  left: `${Math.min(Math.max((x(alMirar) / ANCHO) * 100, 15), 85)}%`,
                }}
              >
                <div className="ata-globo-titulo">
                  {Nombre} {mirado.anio}
                </div>
                {cifraDe(mirado) === null ? (
                  <div className="ata-globo-sin">
                    <span aria-hidden="true">○</span>
                    {mirado.medicion === undefined ? 'Sin cargar' : 'No calculable'}
                  </div>
                ) : (
                  <>
                    <div className="ata-globo-cifra cifra">{dosDecimales.format(cifraDe(mirado) as number)}</div>
                    {mirado.medicion?.numerador != null && mirado.medicion?.denominador != null && (
                      <div className="ata-globo-cuenta">
                        {entero.format(mirado.medicion.numerador)} consultas ÷{' '}
                        {entero.format(mirado.medicion.denominador)} inscritos
                      </div>
                    )}
                    <div
                      className={
                        saltoDelMirado === null || saltoDelMirado === undefined
                          ? 'ata-globo-salto'
                          : `ata-globo-salto ${saltoDelMirado.sube ? 'sube' : 'baja'}`
                      }
                    >
                      {saltoDelMirado === null || saltoDelMirado === undefined
                        ? 'sin año anterior con cifra'
                        : `${saltoDelMirado.sube ? '↑' : '↓'} ${cuanto(saltoDelMirado.diferencia)} respecto de ${puntos[alMirar - 1].anio}`}
                    </div>
                  </>
                )}
                {mirado.rango !== null && (
                  <div className="ata-globo-rango">
                    En {mirado.anio}: de {dosDecimales.format(mirado.rango.menor)} a{' '}
                    {dosDecimales.format(mirado.rango.mayor)}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Los botones van fuera del dibujo: el dibujo se estira con la tarjeta y una
              zona de clic dentro del SVG quedaria corrida. Son ademas el camino del
              teclado, que sobre el dibujo no existe. */}
          <div className="ata-anios">
            {puntos.map((p) =>
              p.medicion === undefined ? (
                <span className="ata-anio vacio" key={p.anio}>
                  {p.anio}
                  <span className="ata-cifra">sin cargar</span>
                </span>
              ) : (
                <button
                  className={encima === p.anio ? 'ata-anio encima' : 'ata-anio'}
                  key={p.anio}
                  onClick={() => alAbrirMes(p.medicion!.id)}
                  onPointerEnter={() => setEncima(p.anio)}
                  onPointerLeave={() => setEncima(null)}
                  onFocus={() => setEncima(p.anio)}
                  onBlur={() => setEncima(null)}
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

          <div className="ata-leyenda">
            <span className="leyenda sube">
              <span className="ficha-punto" aria-hidden="true" />
              Sube
            </span>
            <span className="leyenda baja">
              <span className="ficha-punto" aria-hidden="true" />
              Baja
            </span>
            <span className="leyenda rango">
              <span className="ata-leyenda-franja" aria-hidden="true" />
              El año entero
            </span>
            <span className="ata-aviso">el color dice hacia dónde va, no si está bien o mal</span>
          </div>

          <p className="pie">
            {total === null
              ? `Hay una sola cifra de ${nombre.toLowerCase()}: cuando entre otro año se va a ver el movimiento.`
              : `De ${primero.anio} a ${ultimo.anio}, ${nombre} ${total >= 0 ? 'subió' : 'bajó'} ${cuanto(total)} (de ${dosDecimales.format(primero.medicion!.valor as number)} a ${dosDecimales.format(ultimo.medicion!.valor as number)}).`}{' '}
            La franja gris de cada año va de su mes más bajo al más alto, así se ve si {nombre} quedó
            arriba o abajo dentro de su propio año. El eje se ajusta a todo eso y no parte en cero:
            guíate por los números. Un tramo que sube y uno que baja se pintan distinto, pero ninguno
            de los dos colores dice que esté bien o mal: eso necesita una meta, y las metas llegan en
            el incremento 2.
          </p>
        </>
      )}
    </section>
  )
}
