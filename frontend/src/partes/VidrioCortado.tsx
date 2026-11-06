// La tarjeta de vidrio de la entrada: dos esquinas cortadas en diagonal y, en cada corte,
// un trozo de vidrio suelto. La usan el inicio de sesion, la verificacion del codigo y la
// pagina del enlace del correo. Va como primer hijo de la tarjeta, detras de lo demas, y
// la tarjeta lleva la clase «con-vidrio».
//
// La forma se dibuja con las medidas reales de la tarjeta, que se leen al aparecer y cada
// vez que cambia de tamaño: con porcentajes, las esquinas redondeadas se estirarian junto
// con ella. El relleno desenfoca lo de atras y va recortado con esa forma; el borde es una
// linea dibujada encima, porque un borde comun no sigue las diagonales.
//
// La tarjeta misma no cambia de forma. Al cambiar lo que muestra, los dos trozos se
// encienden y viajan en diagonal al centro, donde se juntan en un cuadrado partido; salen
// dos anillos de luz, uno tras otro, el cuadrado se parte con un destello y los trozos
// vuelven a sus esquinas, con un brillo al llegar. Todo eso esta en vidrio-cortado.css,
// como una sola linea de tiempo; cuando empieza lo marca useCambioDelVidrio.ts.
//
// Quieta, la tarjeta tiene dos luces que recorren su borde, como cometas, y se inclina
// hacia el cursor cuando pasa por encima: el lado donde esta el cursor se acerca. Al entrar
// al sitio se proyecta como un holograma: nace de una linea de luz y se abre a lo alto.

import { Fragment, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import '../estilos/vidrio-cortado.css'
import type { Cambio } from './useCambioDelVidrio'

// Las proporciones de la referencia: el corte mide casi un quinto del ancho y el trozo
// suelto un septimo, asi que entre los dos queda una ranura pareja.
const CORTE = 0.187
const TROZO = 0.145
// El radio de las otras dos esquinas, y lo que se redondean las puntas del corte.
const RADIO = 18
const PUNTA = 8

const R2 = Math.SQRT1_2

// Lo que se inclina la tarjeta con el cursor en un borde, en grados, y cuanto de la
// distancia que le falta recorre en cada cuadro: con menos, sigue al cursor mas lento.
const INCLINACION = 7
const SUAVIDAD = 0.12

// Lo que sobresale la luz del borde hacia afuera, para que su resplandor no se corte.
const MARGEN_DE_LUZ = 10

// La forma del borde como mascara: solo ahi se ve la luz que gira detras. Con
// «desenfoque», la linea es ancha y difusa, y hace el resplandor.
function mascaraDelBorde(ancho: number, alto: number, d: string, grosor: number, desenfoque = 0): string {
  const m = MARGEN_DE_LUZ
  const filtro = desenfoque
    ? `<filter id='d' x='-10%' y='-10%' width='120%' height='120%'><feGaussianBlur stdDeviation='${desenfoque}'/></filter>`
    : ''
  const svg =
    `<svg xmlns='http://www.w3.org/2000/svg' width='${ancho + 2 * m}' height='${alto + 2 * m}'>` +
    filtro +
    `<path transform='translate(${m} ${m})' d='${d}' fill='none' stroke='white' stroke-width='${grosor}'` +
    (desenfoque ? ` filter='url(#d)'` : '') +
    '/></svg>'
  return `url("data:image/svg+xml,${encodeURIComponent(svg)}")`
}

// El contorno de la tarjeta, corrido «o» pixeles hacia adentro. El borde va medio pixel
// adentro, para que la linea de un pixel quede nitida y no repartida entre dos.
function contorno(ancho: number, alto: number, o = 0): string {
  const a = o
  const w = ancho - o
  const h = alto - o
  const c = Math.round(ancho * CORTE)
  const d = PUNTA * R2
  return [
    `M${a + d} ${a + c - d}`,
    `L${a + c - d} ${a + d}`,
    `Q${a + c} ${a} ${a + c + PUNTA} ${a}`,
    `L${w - RADIO} ${a}`,
    `A${RADIO} ${RADIO} 0 0 1 ${w} ${a + RADIO}`,
    `L${w} ${h - c - PUNTA}`,
    `Q${w} ${h - c} ${w - d} ${h - c + d}`,
    `L${w - c + d} ${h - d}`,
    `Q${w - c} ${h} ${w - c - PUNTA} ${h}`,
    `L${a + RADIO} ${h}`,
    `A${RADIO} ${RADIO} 0 0 1 ${a} ${h - RADIO}`,
    `L${a} ${a + c + PUNTA}`,
    `Q${a} ${a + c} ${a + d} ${a + c - d}`,
    'Z',
  ].join(' ')
}

// Un trozo: un triangulo con el angulo recto arriba a la izquierda y las puntas
// redondeadas. El de abajo es el mismo, girado.
function trozo(lado: number, o = 0): string {
  const a = o
  const b = lado - o * (1 + Math.SQRT2)
  const recto = lado * 0.17
  const agudo = lado * 0.12
  const d = agudo * R2
  return [
    `M${a + recto} ${a}`,
    `L${b - agudo} ${a}`,
    `Q${b} ${a} ${b - d} ${a + d}`,
    `L${a + d} ${b - d}`,
    `Q${a} ${b} ${a} ${b - agudo}`,
    `L${a} ${a + recto}`,
    `Q${a} ${a} ${a + recto} ${a}`,
    'Z',
  ].join(' ')
}

export default function VidrioCortado({ cambio = null }: { cambio?: Cambio | null }) {
  const capa = useRef<HTMLDivElement>(null)
  const [medida, setMedida] = useState<[number, number] | null>(null)
  // Los degradados del dibujo necesitan un nombre unico en la pagina; el de React trae
  // signos que no sirven en una referencia url(#...).
  const nombre = useId().replace(/[^a-zA-Z0-9]/g, '')

  // Se mide antes de pintar, para que la tarjeta no aparezca un instante sin su forma.
  useLayoutEffect(() => {
    const elemento = capa.current
    if (!elemento) return
    const medir = () =>
      setMedida((antes) => {
        const ancho = elemento.offsetWidth
        const alto = elemento.offsetHeight
        return antes && antes[0] === ancho && antes[1] === alto ? antes : [ancho, alto]
      })
    medir()
    const observador = new ResizeObserver(medir)
    observador.observe(elemento)
    return () => observador.disconnect()
  }, [])

  // La inclinacion. Se escribe directo en la tarjeta (su estilo), cuadro a cuadro, sin
  // pasar por React. Solo con mouse y sin «menos movimiento»: con el dedo no hay cursor.
  useEffect(() => {
    const tarjeta = capa.current?.parentElement
    if (!tarjeta || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    let meta = { x: 0, y: 0 }
    let ahora = { x: 0, y: 0 }
    let cuadro = 0
    const pintar = () => {
      ahora = { x: ahora.x + (meta.x - ahora.x) * SUAVIDAD, y: ahora.y + (meta.y - ahora.y) * SUAVIDAD }
      tarjeta.style.setProperty('--inclina-x', `${ahora.x.toFixed(3)}deg`)
      tarjeta.style.setProperty('--inclina-y', `${ahora.y.toFixed(3)}deg`)
      const quieta = Math.abs(meta.x - ahora.x) < 0.01 && Math.abs(meta.y - ahora.y) < 0.01
      cuadro = quieta ? 0 : requestAnimationFrame(pintar)
    }
    const seguir = () => {
      if (!cuadro) cuadro = requestAnimationFrame(pintar)
    }
    const mover = (evento: PointerEvent) => {
      if (evento.pointerType !== 'mouse') return
      const caja = tarjeta.getBoundingClientRect()
      const x = ((evento.clientX - caja.left) / caja.width - 0.5) * 2
      const y = ((evento.clientY - caja.top) / caja.height - 0.5) * 2
      // Abajo, rotar en X positivo acerca el borde de abajo; a la derecha, rotar en Y
      // negativo acerca el borde derecho.
      meta = { x: Math.max(-1, Math.min(1, y)) * INCLINACION, y: -Math.max(-1, Math.min(1, x)) * INCLINACION }
      seguir()
    }
    const soltar = () => {
      meta = { x: 0, y: 0 }
      seguir()
    }
    tarjeta.addEventListener('pointermove', mover)
    tarjeta.addEventListener('pointerleave', soltar)
    return () => {
      cancelAnimationFrame(cuadro)
      tarjeta.removeEventListener('pointermove', mover)
      tarjeta.removeEventListener('pointerleave', soltar)
      tarjeta.style.removeProperty('--inclina-x')
      tarjeta.style.removeProperty('--inclina-y')
    }
  }, [])

  const formas = useMemo(() => {
    if (!medida) return null
    const [ancho, alto] = medida
    const lado = Math.round(ancho * TROZO)
    return {
      ancho,
      alto,
      lado,
      relleno: contorno(ancho, alto),
      borde: contorno(ancho, alto, 0.5),
      trozo: trozo(lado),
      filo: trozo(lado, 0.5),
      luzFina: mascaraDelBorde(ancho, alto, contorno(ancho, alto, 0.5), 1.6),
      luzAncha: mascaraDelBorde(ancho, alto, contorno(ancho, alto, 0.5), 6, 2.5),
    }
  }, [medida])

  return (
    <div
      ref={capa}
      className="vidrio"
      data-cambio={cambio?.modo}
      aria-hidden="true"
      style={formas ? ({ '--trozo': `${formas.lado}px` } as CSSProperties) : undefined}
    >
      {formas && (
        <>
          <div className="vidrio-relleno" style={{ clipPath: `path('${formas.relleno}')` }} />
          <svg className="vidrio-borde" viewBox={`0 0 ${formas.ancho} ${formas.alto}`}>
            <defs>
              {/* Los colores de los degradados los pone vidrio-cortado.css, segun el tema. */}
              <linearGradient id={`${nombre}-borde`} x1="0" y1="0" x2="1" y2="1">
                <stop className="vidrio-borde-tono" offset="0" stopOpacity="0.62" />
                <stop className="vidrio-borde-tono" offset="0.38" stopOpacity="0.16" />
                <stop className="vidrio-borde-tono" offset="0.62" stopOpacity="0.13" />
                <stop className="vidrio-borde-tono" offset="1" stopOpacity="0.5" />
              </linearGradient>
            </defs>
            <path d={formas.borde} stroke={`url(#${nombre}-borde)`} />
          </svg>
          {/* Las dos luces que recorren el borde: un degradado que gira detras de una
              mascara con la forma del borde. Una linea fina y, debajo, su resplandor. */}
          <div className="vidrio-luz ancha" style={{ maskImage: formas.luzAncha, WebkitMaskImage: formas.luzAncha }}>
            <span />
          </div>
          <div className="vidrio-luz" style={{ maskImage: formas.luzFina, WebkitMaskImage: formas.luzFina }}>
            <span />
          </div>
          {/* Lo que se mueve vuelve a nacer con cada cambio, para que su animacion parta de
              cero aunque el anterior no haya terminado. */}
          <Fragment key={cambio?.n ?? 0}>
            <span className="vidrio-anillo uno" />
            <span className="vidrio-anillo dos" />
            <span className="vidrio-destello" />
            {(['arriba', 'abajo'] as const).map((lado) => (
              <div key={lado} className={`vidrio-trozo ${lado}`}>
                <div className="vidrio-trozo-pieza" style={{ clipPath: `path('${formas.trozo}')` }} />
                <svg className="vidrio-trozo-dibujo" viewBox={`0 0 ${formas.lado} ${formas.lado}`}>
                  <defs>
                    <linearGradient id={`${nombre}-${lado}`} x1="0" y1="0" x2="1" y2="1">
                      <stop className="vidrio-trozo-tono-1" offset="0" />
                      <stop className="vidrio-trozo-tono-2" offset="0.5" />
                      <stop className="vidrio-trozo-tono-3" offset="1" />
                    </linearGradient>
                    <linearGradient id={`${nombre}-${lado}-brillo`} x1="0" y1="0" x2="1" y2="1">
                      <stop offset="0.2" stopColor="#ffffff" stopOpacity="0" />
                      <stop offset="0.45" stopColor="#ffffff" stopOpacity="0.85" />
                      <stop offset="0.7" stopColor="#ffffff" stopOpacity="0" />
                    </linearGradient>
                  </defs>
                  <path className="vidrio-trozo-luz" d={formas.trozo} fill={`url(#${nombre}-${lado})`} />
                  <path className="vidrio-trozo-brillo" d={formas.trozo} fill={`url(#${nombre}-${lado}-brillo)`} />
                  <path className="vidrio-trozo-filo" d={formas.filo} />
                </svg>
              </div>
            ))}
            {/* La aparicion al entrar: un velo de luz con lineas de barrido, con la forma de la
                tarjeta, y la linea de luz de la que nace. */}
            <span className="vidrio-proyeccion" style={{ clipPath: `path('${formas.relleno}')` }} />
            <span className="vidrio-linea" />
          </Fragment>
        </>
      )}
    </div>
  )
}
