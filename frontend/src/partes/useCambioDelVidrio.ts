// El cambio de la tarjeta de vidrio de la entrada (VidrioCortado): la animacion que pasa
// de un formulario a otro. Es una sola linea de tiempo, medida cuadro a cuadro en el video
// de referencia y escrita entera en vidrio-cortado.css; aqui solo se marca cuando empieza,
// y se avisa cuando ya se ve lo nuevo y cuando termino.
//
// El ultimo cambio queda marcado aunque haya terminado: sus animaciones quedan en su
// cuadro final, que es la tarjeta quieta. Si se borrara la marca, las piezas que tienen
// una animacion propia al aparecer la volverian a correr. Lo que si se apaga al terminar es
// «enCurso»: mientras dura, lo de adentro no responde al mouse, para que nada invisible
// —la «i» de una cara que todavia no aparece— se abra al pasar por encima.
//
// Cuatro modos:
// - «aparece»: al entrar al sitio, la tarjeta se proyecta como un holograma, desde una
//   linea de luz.
// - «cambia»: la tarjeta pasa de una cara a otra (entrar ↔ pedir el enlace).
// - «se-va»: la tarjeta junta sus trozos y, en ese momento, se pasa a otra pantalla.
// - «llega»: la otra pantalla aparece con los trozos juntos, desde la mitad de la
//   animacion, y los separa. Asi el paso al codigo de la app se ve como un solo cambio.
//
// Con «menos movimiento» en el sistema no hay animacion: todo pasa de inmediato.

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

export type ModoDelCambio = 'aparece' | 'cambia' | 'se-va' | 'llega'
export type Cambio = { n: number; modo: ModoDelCambio }
type Avisos = { alAparecer?: () => void; alTerminar?: () => void }

// En milisegundos desde el clic. «mitad» es cuando los trozos ya estan juntos y aparece el
// primer anillo; «aparece», cuando empieza a verse lo nuevo; «total», cuando ya llego lo
// ultimo; «proyeccion», lo que dura la aparicion al entrar. Son los de vidrio-cortado.css:
// si cambian alla, cambian aqui.
const TIEMPOS = { mitad: 620, aparece: 780, total: 1400, proyeccion: 1150 }

// Como nace la tarjeta: quieta, llegando con los trozos juntos o proyectandose.
export function useCambioDelVidrio(inicio: 'quieta' | 'llega' | 'aparece' = 'quieta') {
  const quieto = useMemo(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches, [])
  const nace = quieto ? 'quieta' : inicio
  const [cambio, setCambio] = useState<Cambio | null>(nace === 'quieta' ? null : { n: 1, modo: nace })
  const [enCurso, setEnCurso] = useState(nace !== 'quieta')
  const vuelta = useRef(1)
  const relojes = useRef<number[]>([])

  const limpiar = useCallback(() => {
    relojes.current.forEach((reloj) => window.clearTimeout(reloj))
    relojes.current = []
  }, [])

  const programar = useCallback((ms: number, hacer: () => void) => {
    relojes.current.push(window.setTimeout(hacer, ms))
  }, [])

  // Si nace llegando o proyectandose, la animacion ya va corriendo: falta avisar cuando
  // termina.
  useEffect(() => {
    if (nace === 'llega') programar(TIEMPOS.total - TIEMPOS.mitad, () => setEnCurso(false))
    if (nace === 'aparece') programar(TIEMPOS.proyeccion, () => setEnCurso(false))
    return limpiar
  }, [nace, programar, limpiar])

  const empezar = useCallback(
    (modo: ModoDelCambio, avisos: Avisos, desde: number) => {
      limpiar()
      vuelta.current += 1
      setCambio({ n: vuelta.current, modo })
      setEnCurso(true)
      if (avisos.alAparecer) programar(TIEMPOS.aparece - desde, avisos.alAparecer)
      programar(TIEMPOS.total - desde, () => {
        setEnCurso(false)
        avisos.alTerminar?.()
      })
    },
    [limpiar, programar],
  )

  const cambiar = useCallback(
    (avisos: Avisos = {}) => {
      if (quieto) {
        avisos.alAparecer?.()
        avisos.alTerminar?.()
        return
      }
      empezar('cambia', avisos, 0)
    },
    [empezar, quieto],
  )

  const llegar = useCallback(
    (avisos: Avisos = {}) => {
      if (quieto) {
        avisos.alAparecer?.()
        avisos.alTerminar?.()
        return
      }
      empezar('llega', avisos, TIEMPOS.mitad)
    },
    [empezar, quieto],
  )

  const irse = useCallback(
    (despues: () => void) => {
      if (quieto) {
        despues()
        return
      }
      limpiar()
      vuelta.current += 1
      setCambio({ n: vuelta.current, modo: 'se-va' })
      setEnCurso(true)
      programar(TIEMPOS.mitad, despues)
    },
    [limpiar, programar, quieto],
  )

  // Volver a proyectar la tarjeta, por ejemplo cuando su contenido llega despues de abrir.
  const aparecer = useCallback(() => {
    if (quieto) return
    limpiar()
    vuelta.current += 1
    setCambio({ n: vuelta.current, modo: 'aparece' })
    setEnCurso(true)
    programar(TIEMPOS.proyeccion, () => setEnCurso(false))
  }, [limpiar, programar, quieto])

  return { cambio, enCurso, cambiar, llegar, irse, aparecer }
}
