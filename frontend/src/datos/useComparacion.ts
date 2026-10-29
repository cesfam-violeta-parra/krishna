// El indice de un año al lado del de otro, para el Índice IAAPS. Sin otro año elegido no
// se pide nada.

import { useEffect, useState } from 'react'
import { api } from './api'
import type { ComparacionDeIndices } from './tipos'

export function useComparacion(establecimiento: number | null, anio: number, con: number | null) {
  const [recibida, setRecibida] = useState<ComparacionDeIndices | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (establecimiento === null || con === null) return
    // Si se cambia de año antes de que llegue la respuesta, la que llega tarde no pisa a la
    // nueva.
    let vigente = true
    api
      .comparacion(establecimiento, anio, con)
      .then((comparacion) => {
        if (!vigente) return
        setRecibida(comparacion)
        setError(null)
      })
      .catch((e: Error) => vigente && setError(e.message))
    return () => {
      vigente = false
    }
  }, [establecimiento, anio, con])

  const vigente = recibida !== null && recibida.anio === anio && recibida.con === con
  return { comparacion: vigente ? recibida : null, error: con === null ? null : error }
}
