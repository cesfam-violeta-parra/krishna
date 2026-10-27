// El estado de cada indicador en su ultimo corte, el mismo en todas las pantallas.
//
// Se pide una vez para todo el sistema y se vuelve a pedir cuando algo cambia las cifras:
// un libro nuevo, una meta, una anotacion. Por eso recibe una vuelta que sube con cada
// cambio.

import { useEffect, useState } from 'react'
import { api } from './api'
import type { EstadoDelCorte } from './tipos'

export function useEstadoDelCorte(establecimiento: number | null, vuelta: number) {
  const [estado, setEstado] = useState<EstadoDelCorte | null>(null)

  useEffect(() => {
    if (establecimiento === null) return
    let vigente = true
    api
      .estadoDelCorte(establecimiento)
      .then((recibido) => vigente && setEstado(recibido))
      // Sin el estado, las pantallas muestran las cifras sin veredicto: no es para detenerse.
      .catch(() => vigente && setEstado(null))
    return () => {
      vigente = false
    }
  }, [establecimiento, vuelta])

  return estado
}
