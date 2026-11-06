// El fondo de toda la aplicacion: un video corto en bucle, ondas de luz azul que se mueven
// lento sobre un azul casi negro, con estrellas. Va fijo detras de todo, en la entrada y
// adentro, y se monta una sola vez: no se vuelve a cargar al pasar de una pantalla a otra.
//
// Sin sonido, sin controles y en bucle; para un lector de pantalla no existe. Mientras
// carga, y para quien pidio menos movimiento en su sistema, se ve su primer cuadro quieto.
//
// El video se preparo desde fondo-paleta1.mp4 (1920×1080, 120 cuadros por segundo, 3,8 MB):
// a 30 cuadros y sin audio pesa 0,77 MB, y el bucle empalma sin salto visible.

import { useMemo } from 'react'
import '../estilos/fondo.css'
import video from '../imagenes/fondo-paleta1.mp4'

export default function FondoEnMovimiento() {
  const quieto = useMemo(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches, [])
  return (
    <div className="fondo" aria-hidden="true">
      {!quieto && (
        <video
          className="fondo-video"
          src={video}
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
