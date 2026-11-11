// El fondo de toda la aplicacion: el video corto en bucle del tema elegido (temas/temas.ts).
// Va fijo detras de todo, en la entrada y adentro, y se monta una sola vez: no se vuelve a
// cargar al pasar de una pantalla a otra, solo al cambiar de tema.
//
// Sin sonido, sin controles y en bucle; para un lector de pantalla no existe. Mientras
// carga, y para quien pidio menos movimiento en su sistema, se ve su primer cuadro quieto.
//
// Los videos se prepararon a 30 cuadros por segundo y sin audio, desde los originales de
// 120 cuadros: fondo-paleta1.mp4 (Medianoche) quedo en 0,77 MB y fondo-paleta2.mp4 (Jinx),
// que tiene mucha mas textura, en 2,4 MB. Los dos empalman el bucle sin salto visible.

import { useLayoutEffect, useMemo, useRef } from 'react'
import '../estilos/fondo.css'
import { useTema } from '../temas/temas'

export default function FondoEnMovimiento() {
  const quieto = useMemo(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches, [])
  const video = useRef<HTMLVideoElement>(null)
  const tema = useTema()

  // React deja «muted» como propiedad del video y no como atributo, y Safari mira el
  // atributo para dejar que un video arranque solo: sin el, en Safari el fondo quedaba
  // quieto. Se pone a mano antes de que el video alcance a cargar, y se le pide que
  // arranque. Si el navegador igual no deja —ahorro de energia, o el sitio con la
  // reproduccion automatica apagada—, arranca con el primer toque o tecla. Corre de nuevo
  // con cada tema, porque el video de otro tema es otro elemento.
  useLayoutEffect(() => {
    const elemento = video.current
    if (!elemento) return
    elemento.muted = true
    elemento.defaultMuted = true
    elemento.setAttribute('muted', '')
    const arrancar = () => {
      elemento.play().catch(() => {})
    }
    elemento.play().catch(() => {
      window.addEventListener('pointerdown', arrancar, { once: true })
      window.addEventListener('keydown', arrancar, { once: true })
    })
    return () => {
      window.removeEventListener('pointerdown', arrancar)
      window.removeEventListener('keydown', arrancar)
    }
  }, [tema.id])

  return (
    <div className="fondo" aria-hidden="true" style={{ backgroundImage: `url(${tema.cuadro})` }}>
      {!quieto && (
        <video
          key={tema.id}
          ref={video}
          className="fondo-video"
          src={tema.video}
          autoPlay
          muted
          loop
          playsInline
          preload="auto"
          disablePictureInPicture
          tabIndex={-1}
        />
      )}
    </div>
  )
}
