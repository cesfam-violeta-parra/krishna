// La poblacion por sexo y edad de un establecimiento en un año: la que rige, sus
// anteriores y la total registrada para comparar.

import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import type { PoblacionDelAnio } from './tipos'

export function usePoblacion(establecimiento: number | null, anio: number) {
  const [poblacion, setPoblacion] = useState<PoblacionDelAnio | null>(null)
  const [error, setError] = useState<string | null>(null)
  // Cambia cada vez que hay que volver a pedirla: despues de guardar, o cuando otro la
  // cambio mientras se editaba.
  const [vuelta, setVuelta] = useState(0)

  useEffect(() => {
    if (establecimiento === null) return
    // Si se cambia de año antes de que llegue la respuesta, la que llega tarde no pisa
    // a la nueva.
    let vigente = true
    api
      .poblacion(establecimiento, anio)
      .then((recibida) => {
        if (!vigente) return
        setPoblacion(recibida)
        setError(null)
      })
      .catch((e: Error) => vigente && setError(e.message))
    return () => {
      vigente = false
    }
  }, [establecimiento, anio, vuelta])

  const recargar = useCallback(() => setVuelta((n) => n + 1), [])

  // La que llego es de otro año mientras la del año pedido viene en camino.
  const delAnio = poblacion?.anio === anio ? poblacion : null

  return { poblacion: delAnio, error, recargar }
}
