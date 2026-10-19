// Las plantillas de un establecimiento en un año: cada indicador que se anota por corte,
// con lo que se anoto en cada uno.

import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import type { IndicadorDePlantilla } from './tipos'

export function usePlantillas(establecimiento: number | null, anio: number) {
  const [recibidas, setRecibidas] = useState<{ anio: number; lista: IndicadorDePlantilla[] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  // Cambia cada vez que hay que volver a pedirlas: despues de anotar, o cuando otro
  // anoto mientras se editaba.
  const [vuelta, setVuelta] = useState(0)

  useEffect(() => {
    if (establecimiento === null) return
    // Si se cambia de año antes de que llegue la respuesta, la que llega tarde no pisa
    // a la nueva.
    let vigente = true
    api
      .plantillas(establecimiento, anio)
      .then((lista) => {
        if (!vigente) return
        setRecibidas({ anio, lista })
        setError(null)
      })
      .catch((e: Error) => vigente && setError(e.message))
    return () => {
      vigente = false
    }
  }, [establecimiento, anio, vuelta])

  const recargar = useCallback(() => setVuelta((n) => n + 1), [])

  return { plantillas: recibidas?.anio === anio ? recibidas.lista : null, error, recargar }
}
