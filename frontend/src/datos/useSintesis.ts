// El cuadro sintesis de un establecimiento, en el año que corre.

import { useEffect, useState } from 'react'
import { api } from './api'
import type { CuadroSintesis } from './tipos'

export function useSintesis(establecimiento: number | null) {
  const [recibido, setRecibido] = useState<{ de: number; cuadro: CuadroSintesis } | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (establecimiento === null) return
    // Si se cambia de establecimiento antes de que llegue la respuesta, la que llega
    // tarde no pisa a la nueva.
    let vigente = true
    api
      .sintesis(establecimiento)
      .then((cuadro) => {
        if (!vigente) return
        setRecibido({ de: establecimiento, cuadro })
        setError(null)
      })
      .catch((e: Error) => vigente && setError(e.message))
    return () => {
      vigente = false
    }
  }, [establecimiento])

  return { cuadro: recibido?.de === establecimiento ? recibido.cuadro : null, error }
}
