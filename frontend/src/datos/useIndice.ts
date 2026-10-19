// El indice IAAPS de un establecimiento en un año: la nota de cada corte.

import { useEffect, useState } from 'react'
import { api } from './api'
import type { IndiceDelAnio } from './tipos'

export function useIndice(establecimiento: number | null, anio: number) {
  const [recibido, setRecibido] = useState<IndiceDelAnio | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (establecimiento === null) return
    // Si se cambia de año antes de que llegue la respuesta, la que llega tarde no pisa
    // a la nueva.
    let vigente = true
    api
      .indice(establecimiento, anio)
      .then((indice) => {
        if (!vigente) return
        setRecibido(indice)
        setError(null)
      })
      .catch((e: Error) => vigente && setError(e.message))
    return () => {
      vigente = false
    }
  }, [establecimiento, anio])

  return { indice: recibido?.anio === anio ? recibido : null, error }
}
