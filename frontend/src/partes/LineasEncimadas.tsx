// Un corte de la matriz, abierto debajo de ella. Son dos cortes posibles y el mismo
// dibujo:
//
//   · por columnas: un mes a lo largo de los años —marzo de 2023, 2024, 2025 y 2026—.
//   · por filas: un año mes a mes —2025 de enero a diciembre—.
//
// Se abre desde el encabezado de su columna o de su fila. Cada línea se cierra por donde
// se abrio, o por su equis; nunca se cierra sola al abrir otra, porque ponerlas una
// encima de otra es justamente para lo que sirve.
//
// Con una linea sola, cada tramo se pinta segun hacia donde va: azul el que sube,
// violeta el que baja. Con dos o mas eso no se puede: el color pasa a decir de quien es
// cada linea, porque si dijera las dos cosas a la vez no diria ninguna. El sentido del
// tramo se sigue leyendo por donde va la linea.
//
// El color nunca dice si esta bien o mal: subir no es bueno ni malo mientras no haya una
// meta con que compararlo, y en varios indicadores subir es justamente lo malo. Por eso
// no es el verde y el rojo, que en este sistema ya significan otra cosa.
//
// El eje no parte en cero. Una tasa por habitante se mueve en centesimas y desde cero
// saldrian todos los puntos a la misma altura; el pie lo avisa.
//
// Todo lo que dice son restas entre cifras ya publicadas, nunca un calculo nuevo.

import { useState } from 'react'
import type { CSSProperties } from 'react'
import type { Resumen } from '../datos/tipos'
import { MESES, dosDecimales, entero } from '../formatos'
import { colorDeSerie } from './Filtros'
import Ayuda from './Ayuda'

const ANCHO = 1000
const ALTO = 340
const EJE = 64
const PIE = 38
// Arriba queda sitio para la tarjeta que sale al acercarse a un punto: se reserva del
// alto del dibujo, asi la banda crece y se achica con el.
const ARRIBA = 116
// Los puntos no llegan a los bordes: pegados al eje, la cifra del primero se montaba
// sobre los numeros de la escala.
const IZQUIERDA = EJE + 48
const DERECHA = ANCHO - 48
const PISO = ALTO - PIE

// Cada tramo se traza despues del anterior, asi la linea avanza de izquierda a derecha.
const DEMORA = 0.16

// Con mas de dos lineas encima, una cifra sobre cada punto es un enjambre: ahi las
// cifras quedan en la tarjeta y en las fichas de abajo.
const CIFRAS_A_LA_VISTA = 2

// Cuanto tine el relleno bajo cada linea. Con varias encimadas se aclara, porque dos
// rellenos superpuestos suman: con el tono de una sola quedarian turbios.
function tinte(cuantas: number) {
  return cuantas === 1 ? 0.26 : cuantas === 2 ? 0.16 : 0.1
}

// Todo el sistema muestra dos decimales. Un movimiento mas chico que eso redondea a
// 0,00, y escribir «subio 0,00» seria raro: se dice que se movio menos de un centesimo.
function cuanto(diferencia: number) {
  return Math.abs(diferencia) < 0.005 ? 'menos de 0,01' : dosDecimales.format(Math.abs(diferencia))
}

// La flecha que va con esa cifra. Un movimiento que se ve 0,00 no subio ni bajo: lleva «=».
// El tramo se sigue pintando segun su signo, con el cero como subida.
function flecha(diferencia: number) {
  return Math.abs(diferencia) < 0.005 ? '=' : diferencia > 0 ? '↑' : '↓'
}

const conMayuscula = (texto: string) => texto.charAt(0).toUpperCase() + texto.slice(1)

type Punto = { punto: number; medicion: Resumen | undefined }
type Salto = { desde: number; a: number; b: number; diferencia: number; sube: boolean } | null

type Serie = {
  clave: number
  nombre: string
  color: string
  puntos: Punto[]
  saltos: Salto[]
  // Los tramos seguidos con cifra, para armar el relleno de una sola pieza.
  tramos: number[][]
  conCifra: Punto[]
}

export default function LineasEncimadas(props: {
  // Que corte de la matriz se esta mirando: una columna es un mes a lo largo de los
  // años, una fila es un año mes a mes.
  mirando: 'columnas' | 'filas'
  // Lo que esta abierto, en el orden en que se fue abriendo: meses si son columnas,
  // años si son filas.
  elegidos: number[]
  // Los años y los meses que la matriz esta mostrando. De ellos salen el eje horizontal
  // y los pasos de las flechas, cada uno segun el corte.
  anios: number[]
  mesesVisibles: number[]
  mediciones: Resumen[]
  alCambiar: (clave: number) => void
  alCerrar: (clave: number) => void
  alCerrarTodo: () => void
  alAbrirMes: (id: number) => void
}) {
  const { mirando, elegidos, anios, mesesVisibles, mediciones } = props
  const { alCambiar, alCerrar, alCerrarTodo, alAbrirMes } = props

  // El punto al que se acerco el mouse: de que linea y en que posicion del eje, porque
  // puede haber varias encimadas.
  const [encima, setEncima] = useState<{ clave: number; punto: number } | null>(null)

  const porColumnas = mirando === 'columnas'
  const unaSola = elegidos.length === 1

  // El eje horizontal: los años si se mira una columna, los meses si se mira una fila.
  const dominio = porColumnas
    ? [...anios].sort((a, b) => a - b)
    : [...mesesVisibles].sort((a, b) => a - b)
  // Entre estos se mueven las flechas: los meses de la matriz para las columnas, sus
  // años para las filas.
  const pasos = porColumnas ? [...mesesVisibles].sort((a, b) => a - b) : [...anios].sort((a, b) => a - b)

  const medicionEn = (clave: number, punto: number) =>
    porColumnas
      ? mediciones.find((m) => m.anio === punto && m.mes === clave)
      : mediciones.find((m) => m.anio === clave && m.mes === punto)

  const nombreDelPunto = (punto: number) => (porColumnas ? String(punto) : MESES[punto - 1].slice(0, 3))
  const nombreDeLaSerie = (clave: number) => (porColumnas ? MESES[clave - 1] : String(clave))
  const nombreLargoDelPunto = (punto: number) => (porColumnas ? String(punto) : MESES[punto - 1])

  // La franja de cada posicion del eje: entre su cifra mas baja y la mas alta de la otra
  // dimension. En una columna es el año entero; en una fila, ese mes en todos los años.
  // Es lo que dice si la linea quedo arriba o abajo de lo que la rodea.
  const rangos = dominio.map((punto) => {
    const suyas = mediciones
      .filter((m) => (porColumnas ? m.anio === punto : m.mes === punto) && !m.no_calculable && m.valor !== null)
      .map((m) => m.valor as number)
    return suyas.length > 1 ? { menor: Math.min(...suyas), mayor: Math.max(...suyas) } : null
  })

  const cifraDe = (p: Punto | undefined) =>
    p?.medicion && !p.medicion.no_calculable ? p.medicion.valor : null

  const series: Serie[] = elegidos.map((clave, indice) => {
    const puntos: Punto[] = dominio.map((punto) => ({ punto, medicion: medicionEn(clave, punto) }))
    const saltos: Salto[] = puntos.slice(1).map((p, posicion) => {
      const a = cifraDe(puntos[posicion])
      const b = cifraDe(p)
      if (a === null || b === null) return null
      return { desde: posicion, a, b, diferencia: b - a, sube: b - a >= 0 }
    })
    // Los tramos seguidos con cifra. El relleno se arma por tramo y no salto a salto,
    // asi dos poligonos del mismo color no dejan una costura donde se tocan.
    const tramos: number[][] = []
    let actual: number[] = []
    puntos.forEach((p, posicion) => {
      if (cifraDe(p) === null) {
        if (actual.length > 0) tramos.push(actual)
        actual = []
        return
      }
      actual.push(posicion)
    })
    if (actual.length > 0) tramos.push(actual)

    return {
      clave,
      nombre: nombreDeLaSerie(clave),
      color: colorDeSerie(indice),
      puntos,
      saltos,
      tramos,
      conCifra: puntos.filter((p) => cifraDe(p) !== null),
    }
  })

  // El eje tiene que contener las dos cosas: las cifras de las lineas abiertas y las
  // franjas. Si dejara una afuera, la franja saldria cortada y diria una mentira.
  const valores = series.flatMap((s) => s.conCifra.map((p) => cifraDe(p) as number))
  const extremos = rangos.flatMap((r) => (r === null ? [] : [r.menor, r.mayor]))
  const todosLosValores = [...valores, ...extremos]
  const mayor = valores.length > 0 ? Math.max(...valores) : 1
  const menor = valores.length > 0 ? Math.min(...valores) : 0
  const margen = (mayor - menor) * 0.25 || mayor * 0.1 || 1
  const techo = todosLosValores.length > 0 ? Math.max(mayor + margen, ...todosLosValores) : mayor + margen
  const piso =
    todosLosValores.length > 0
      ? Math.min(Math.max(0, menor - margen), ...todosLosValores)
      : Math.max(0, menor - margen)

  const x = (posicion: number) =>
    dominio.length < 2
      ? (IZQUIERDA + DERECHA) / 2
      : IZQUIERDA + ((DERECHA - IZQUIERDA) / (dominio.length - 1)) * posicion
  const y = (valor: number) => PISO - ((valor - piso) / (techo - piso || 1)) * (PISO - ARRIBA)

  // De que color queda cada punto cuando hay una linea sola: el del tramo que llega
  // hasta el. El primero, y el que viene despues de un hueco, quedan en el azul.
  function direccion(serie: Serie, posicion: number) {
    const llega = posicion === 0 ? null : serie.saltos[posicion - 1]
    return llega === null || llega === undefined ? 'sube' : llega.sube ? 'sube' : 'baja'
  }

  // Las flechas solo aparecen con una linea a la vista: con dos o mas no hay «la» linea
  // que mover, y moverlas todas a la vez no querria decir nada.
  const dondeEsta = unaSola ? pasos.indexOf(elegidos[0]) : -1
  const antes = dondeEsta > 0 ? pasos[dondeEsta - 1] : null
  const despues = dondeEsta >= 0 && dondeEsta < pasos.length - 1 ? pasos[dondeEsta + 1] : null

  const mirada = encima === null ? undefined : series.find((s) => s.clave === encima.clave)
  const alMirar = mirada === undefined || encima === null ? -1 : dominio.indexOf(encima.punto)
  const puntoMirado = mirada === undefined || alMirar < 0 ? null : mirada.puntos[alMirar]
  const saltoMirado = mirada !== undefined && alMirar > 0 ? mirada.saltos[alMirar - 1] : null

  const recorrido = porColumnas ? 'año tras año' : 'mes a mes'
  const titulo = unaSola ? `${conMayuscula(series[0].nombre)}, ${recorrido}` : conMayuscula(recorrido)
  const cuantosCaben = porColumnas ? 'años' : 'meses'
  const queSonLasLineas = porColumnas ? 'meses' : 'años'
  const rotuloDeLaFranja = porColumnas ? 'El año entero' : 'El mes en todos los años'

  return (
    <section
      className="anio-tras-anio"
      aria-label={unaSola ? `${series[0].nombre} ${recorrido}` : `Varias líneas ${recorrido}`}
    >
      <div className="ata-cabecera">
        <h3 className="ata-titulo">
          {titulo}
          <span className="ata-cuantos">
            {unaSola
              ? series[0].conCifra.length === 1
                ? `1 ${cuantosCaben.slice(0, -1)} con cifra`
                : `${series[0].conCifra.length} ${cuantosCaben} con cifra`
              : `${elegidos.length} ${queSonLasLineas} encima`}
          </span>
        </h3>

        <div className="ata-mandos">
          {unaSola && (
            <div className="ata-flechas">
              <button
                className="ata-flecha"
                disabled={antes === null}
                onClick={() => antes !== null && alCambiar(antes)}
                aria-label={antes === null ? 'No hay ninguno antes' : `Ver ${nombreDeLaSerie(antes)}`}
                title={antes === null ? 'No hay ninguno antes' : nombreDeLaSerie(antes)}
              >
                <span aria-hidden="true">‹</span>
              </button>
              <button
                className="ata-flecha"
                disabled={despues === null}
                onClick={() => despues !== null && alCambiar(despues)}
                aria-label={despues === null ? 'No hay ninguno después' : `Ver ${nombreDeLaSerie(despues)}`}
                title={despues === null ? 'No hay ninguno después' : nombreDeLaSerie(despues)}
              >
                <span aria-hidden="true">›</span>
              </button>
            </div>
          )}
          <button
            className="ata-cerrar"
            onClick={alCerrarTodo}
            aria-label={unaSola ? `Cerrar ${series[0].nombre}` : `Cerrar todos los ${queSonLasLineas}`}
          >
            <span aria-hidden="true">✕</span>
          </button>
        </div>
      </div>

      {valores.length === 0 ? (
        <p className="sin-nada">
          No hay cifras de {series.map((s) => s.nombre).join(' ni ')} en lo que estás mirando.
        </p>
      ) : (
        <>
          <div className="ata-lienzo" onPointerLeave={() => setEncima(null)}>
            <svg
              className="ata-dibujo"
              viewBox={`0 0 ${ANCHO} ${ALTO}`}
              role="img"
              aria-label={`${series.map((s) => s.nombre).join(', ')}, ${recorrido}`}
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

              {/* La franja de cada posicion: entre su cifra mas baja y la mas alta. Va
                  detras de las lineas, tenue, para leerlas sobre ella y no al reves. */}
              {rangos.map((rango, posicion) =>
                rango === null ? null : (
                  <rect
                    className="ata-franja-anio"
                    key={`rango-${dominio[posicion]}`}
                    style={{ animationDelay: `${posicion * DEMORA}s` } as CSSProperties}
                    x={x(posicion) - 9}
                    y={y(rango.mayor)}
                    width={18}
                    height={Math.max(2, y(rango.menor) - y(rango.mayor))}
                    rx={9}
                  >
                    <title>{`${nombreLargoDelPunto(dominio[posicion])}: entre ${dosDecimales.format(rango.menor)} y ${dosDecimales.format(rango.mayor)}`}</title>
                  </rect>
                ),
              )}

              {/* El relleno bajo cada linea. Con una se parte por tramo, porque cada uno
                  lleva el color de su direccion; con varias va de una pieza, del color de
                  la serie y mas claro, para que dos encimados no se enturbien. */}
              {unaSola
                ? series[0].saltos.map((salto, posicion) =>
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
                  )
                : series.map((serie) => (
                    <g key={`relleno-${serie.clave}`} style={{ color: serie.color } as CSSProperties}>
                      <defs>
                        <linearGradient id={`ata-serie-${serie.clave}`} x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="currentColor" stopOpacity={tinte(series.length)} />
                          <stop offset="100%" stopColor="currentColor" stopOpacity="0" />
                        </linearGradient>
                      </defs>
                      {serie.tramos.map((tramo) =>
                        tramo.length < 2 ? null : (
                          <polygon
                            className="ata-area"
                            key={tramo[0]}
                            fill={`url(#ata-serie-${serie.clave})`}
                            points={
                              tramo.map((i) => `${x(i)},${y(cifraDe(serie.puntos[i]) as number)}`).join(' ') +
                              ` ${x(tramo[tramo.length - 1])},${PISO} ${x(tramo[0])},${PISO}`
                            }
                          />
                        ),
                      )}
                    </g>
                  ))}

              {series.map((serie) =>
                serie.saltos.map((salto, posicion) => {
                  if (salto === null) return null
                  const largo = Math.hypot(x(salto.desde + 1) - x(salto.desde), y(salto.b) - y(salto.a))
                  return (
                    <line
                      className={unaSola ? `ata-linea ${salto.sube ? 'sube' : 'baja'}` : 'ata-linea del-mes'}
                      key={`tramo-${serie.clave}-${posicion}`}
                      style={
                        {
                          '--largo': largo,
                          animationDelay: `${posicion * DEMORA}s`,
                          ...(unaSola ? {} : { color: serie.color }),
                        } as CSSProperties
                      }
                      x1={x(salto.desde)}
                      y1={y(salto.a)}
                      x2={x(salto.desde + 1)}
                      y2={y(salto.b)}
                    />
                  )
                }),
              )}

              {unaSola &&
                series[0].saltos.map((salto, posicion) =>
                  salto === null ? null : (
                    <text
                      className={salto.sube ? 'ata-salto sube' : 'ata-salto baja'}
                      key={posicion}
                      style={{ animationDelay: `${posicion * DEMORA + 0.1}s` } as CSSProperties}
                      x={(x(salto.desde) + x(salto.desde + 1)) / 2}
                      y={(y(salto.a) + y(salto.b)) / 2 - 16}
                      textAnchor="middle"
                    >
                      {flecha(salto.diferencia)}{' '}
                      {Math.abs(salto.diferencia) < 0.005 ? '<0,01' : dosDecimales.format(Math.abs(salto.diferencia))}
                    </text>
                  ),
                )}

              {puntoMirado !== null && mirada !== undefined && cifraDe(puntoMirado) !== null && (
                <line
                  className={unaSola ? `ata-guia ${direccion(mirada, alMirar)}` : 'ata-guia del-mes'}
                  style={unaSola ? undefined : ({ color: mirada.color } as CSSProperties)}
                  x1={x(alMirar)}
                  x2={x(alMirar)}
                  y1={y(cifraDe(puntoMirado) as number)}
                  y2={PISO}
                  vectorEffect="non-scaling-stroke"
                />
              )}

              {series.map((serie) =>
                serie.puntos.map((p, posicion) => {
                  const cifra = cifraDe(p)
                  const demora = { animationDelay: `${posicion * DEMORA}s` } as CSSProperties
                  if (cifra === null) {
                    // El hueco solo se dibuja con una linea: con varias, un ○ por cada
                    // una tapa el dibujo y no se sabe de quien es.
                    if (!unaSola) return null
                    return (
                      <g className="ata-hueco" key={`hueco-${serie.clave}-${p.punto}`} style={demora}>
                        <text className="g-sin-dato-glifo" x={x(posicion)} y={PISO - 14} textAnchor="middle">○</text>
                        <text className="g-valor sin-valor" x={x(posicion)} y={PISO - 36} textAnchor="middle">
                          {p.medicion === undefined ? 'sin cargar' : 'no calculable'}
                        </text>
                      </g>
                    )
                  }
                  const suyo = encima !== null && encima.clave === serie.clave && encima.punto === p.punto
                  const clases = [
                    'ata-marca',
                    unaSola ? direccion(serie, posicion) : 'del-mes',
                    suyo ? 'encima' : '',
                    encima !== null && !suyo ? 'apagada' : '',
                  ]
                  return (
                    <g
                      className={clases.filter(Boolean).join(' ')}
                      key={`punto-${serie.clave}-${p.punto}`}
                      style={unaSola ? demora : ({ ...demora, color: serie.color } as CSSProperties)}
                    >
                      <circle className="ata-halo" cx={x(posicion)} cy={y(cifra)} r={16} />
                      <circle className="ata-punto" cx={x(posicion)} cy={y(cifra)} r={7} />
                      {series.length <= CIFRAS_A_LA_VISTA && (
                        <text className="g-valor" x={x(posicion)} y={y(cifra) - 20} textAnchor="middle">
                          {dosDecimales.format(cifra)}
                        </text>
                      )}
                    </g>
                  )
                }),
              )}

              {dominio.map((punto, posicion) => (
                <text
                  key={`punto-${punto}`}
                  className={encima !== null && encima.punto === punto ? 'g-mes encima' : 'g-mes'}
                  x={x(posicion)}
                  y={ALTO - 12}
                  textAnchor="middle"
                >
                  {nombreDelPunto(punto)}
                </text>
              ))}

              {/* Lo que escucha al mouse es un circulo alrededor de cada punto, no la
                  columna entera: con la columna, la tarjeta se abria pasando lejos del
                  punto y molestaba. Con varias lineas el circulo se achica, para que dos
                  cercanas no se roben el mouse. */}
              {series.map((serie) =>
                serie.puntos.map((p, posicion) => {
                  const cifra = cifraDe(p)
                  if (cifra === null && !unaSola) return null
                  return (
                    <circle
                      className={p.medicion === undefined ? 'ata-cerca' : 'ata-cerca se-abre'}
                      key={`cerca-${serie.clave}-${p.punto}`}
                      cx={x(posicion)}
                      cy={cifra === null ? PISO - 22 : y(cifra)}
                      r={unaSola ? 28 : 18}
                      onPointerEnter={() => setEncima({ clave: serie.clave, punto: p.punto })}
                      onPointerLeave={() => setEncima(null)}
                      onClick={() => p.medicion && alAbrirMes(p.medicion.id)}
                    />
                  )
                }),
              )}
            </svg>

            {puntoMirado !== null && mirada !== undefined && encima !== null && (
              <div
                className="globo ata-globo"
                role="status"
                style={{ left: `${Math.min(Math.max((x(alMirar) / ANCHO) * 100, 15), 85)}%` }}
              >
                <div className="globo-titulo">
                  {porColumnas
                    ? `${mirada.nombre} ${encima.punto}`
                    : `${MESES[encima.punto - 1]} ${mirada.nombre}`}
                </div>
                {cifraDe(puntoMirado) === null ? (
                  <div className="globo-sin">
                    <span aria-hidden="true">○</span>
                    {puntoMirado.medicion === undefined ? 'Sin cargar' : 'No calculable'}
                  </div>
                ) : (
                  <>
                    <div className="globo-cifra cifra">{dosDecimales.format(cifraDe(puntoMirado) as number)}</div>
                    {puntoMirado.medicion?.numerador != null && puntoMirado.medicion?.denominador != null && (
                      <div className="globo-cuenta">
                        {entero.format(puntoMirado.medicion.numerador)} consultas ÷{' '}
                        {entero.format(puntoMirado.medicion.denominador)} inscritos
                      </div>
                    )}
                    <div
                      className={
                        saltoMirado === null || saltoMirado === undefined || flecha(saltoMirado.diferencia) === '='
                          ? 'globo-salto'
                          : `globo-salto ${saltoMirado.sube ? 'sube' : 'baja'}`
                      }
                    >
                      {saltoMirado === null || saltoMirado === undefined
                        ? `sin ${porColumnas ? 'año' : 'mes'} anterior con cifra`
                        : `${flecha(saltoMirado.diferencia)} ${cuanto(saltoMirado.diferencia)} respecto de ${nombreLargoDelPunto(dominio[alMirar - 1])}`}
                    </div>
                  </>
                )}
                {rangos[alMirar] !== null && (
                  <div className="globo-rango">
                    {porColumnas
                      ? `En ${encima.punto}: `
                      : `${conMayuscula(MESES[encima.punto - 1])} en todos los años: `}
                    de {dosDecimales.format(rangos[alMirar]!.menor)} a{' '}
                    {dosDecimales.format(rangos[alMirar]!.mayor)}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Una fila por linea: su color, cuanto se movio de punta a punta, sus puntos
              para abrir la ficha, y la equis que la saca. Los botones van fuera del
              dibujo: el dibujo se estira con la tarjeta y una zona de clic dentro del SVG
              quedaria corrida. Son ademas el camino del teclado. */}
          {series.map((serie) => {
            const primero = serie.conCifra[0]
            const ultimo = serie.conCifra[serie.conCifra.length - 1]
            const total =
              primero && ultimo && primero !== ultimo
                ? (cifraDe(ultimo) as number) - (cifraDe(primero) as number)
                : null
            return (
              <div className="ata-serie" key={serie.clave}>
                <div className="ata-serie-nombre">
                  {!unaSola && (
                    <span
                      className="ficha-punto"
                      aria-hidden="true"
                      style={{ '--color-serie': serie.color } as CSSProperties}
                    />
                  )}
                  <span className="ata-serie-mes">{serie.nombre}</span>
                  {total !== null && (
                    <span className="ata-serie-total">
                      {flecha(total)} {cuanto(total)} de {nombreLargoDelPunto(primero.punto)} a{' '}
                      {nombreLargoDelPunto(ultimo.punto)}
                    </span>
                  )}
                </div>

                <div className="ata-anios">
                  {serie.puntos.map((p) =>
                    p.medicion === undefined ? (
                      <span className="ata-anio vacio" key={p.punto}>
                        {nombreDelPunto(p.punto)}
                        <span className="ata-cifra">sin cargar</span>
                      </span>
                    ) : (
                      <button
                        className={
                          encima !== null && encima.clave === serie.clave && encima.punto === p.punto
                            ? 'ata-anio encima'
                            : 'ata-anio'
                        }
                        key={p.punto}
                        onClick={() => alAbrirMes(p.medicion!.id)}
                        onPointerEnter={() => setEncima({ clave: serie.clave, punto: p.punto })}
                        onPointerLeave={() => setEncima(null)}
                        onFocus={() => setEncima({ clave: serie.clave, punto: p.punto })}
                        onBlur={() => setEncima(null)}
                        title={
                          porColumnas
                            ? `Abrir ${serie.nombre} ${p.punto}`
                            : `Abrir ${MESES[p.punto - 1]} ${serie.nombre}`
                        }
                      >
                        {nombreDelPunto(p.punto)}
                        <span className="ata-cifra">
                          {p.medicion.no_calculable || p.medicion.valor === null
                            ? '○ no calculable'
                            : dosDecimales.format(p.medicion.valor)}
                        </span>
                      </button>
                    ),
                  )}
                </div>

                <button
                  className="ata-sacar"
                  onClick={() => alCerrar(serie.clave)}
                  aria-label={`Sacar ${serie.nombre}`}
                  title={`Sacar ${serie.nombre}`}
                >
                  <span aria-hidden="true">✕</span>
                </button>
              </div>
            )
          })}

          <div className="ata-leyenda">
            {unaSola && (
              <>
                <span className="leyenda sube">
                  <span className="ficha-punto" aria-hidden="true" />
                  Sube
                </span>
                <span className="leyenda baja">
                  <span className="ficha-punto" aria-hidden="true" />
                  Baja
                </span>
              </>
            )}
            <span className="leyenda rango">
              <span className="ata-leyenda-franja" aria-hidden="true" />
              {rotuloDeLaFranja}
            </span>
            <Ayuda sobre="Cómo leer estas líneas">
            {porColumnas
              ? 'La franja gris de cada año va de su mes más bajo al más alto, así se ve si el mes quedó arriba o abajo dentro de su propio año.'
              : 'La franja gris de cada mes va de su cifra más baja a la más alta entre todos los años, así se ve si el año quedó arriba o abajo de lo que ese mes suele dar.'}{' '}
            El eje se ajusta a todo eso y no parte en cero: guíate por los números.{' '}
            {unaSola
              ? 'Un tramo que sube y uno que baja se pintan distinto, pero ninguno de los dos colores dice que esté bien o mal: eso necesita una meta, y eso se ve en el estado del corte, arriba.'
              : `Con más de ${porColumnas ? 'un mes' : 'un año'} encima, el color dice de qué línea se trata y no hacia dónde va: si dijera las dos cosas a la vez no diría ninguna. El sentido se lee por dónde va la línea.`}
            </Ayuda>
          </div>
        </>
      )}
    </section>
  )
}
