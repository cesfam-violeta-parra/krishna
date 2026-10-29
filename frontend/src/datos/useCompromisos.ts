// Los compromisos de gestion y las observaciones de un establecimiento. Con codigo, los de
// ese indicador, que es lo que muestra su ficha; sin codigo, todos, para la pantalla de
// seguimiento.

import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import type { Compromiso } from './tipos'

export function useCompromisos(establecimiento: number | null, codigo?: string) {
  const [recibidos, setRecibidos] = useState<{ clave: string; lista: Compromiso[] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  // Cambia despues de anotar un compromiso o su seguimiento, para volver a pedirlos.
  const [vuelta, setVuelta] = useState(0)
  const clave = `${establecimiento}:${codigo ?? ''}`

  useEffect(() => {
    if (establecimiento === null) return
    // Si se cambia de indicador antes de que llegue la respuesta, la que llega tarde no
    // pisa a la nueva.
    let vigente = true
    api
      .compromisos(establecimiento, codigo)
      .then((lista) => {
        if (!vigente) return
        setRecibidos({ clave, lista })
        setError(null)
      })
      .catch((e: Error) => vigente && setError(e.message))
    return () => {
      vigente = false
    }
  }, [establecimiento, codigo, clave, vuelta])

  const recargar = useCallback(() => setVuelta((n) => n + 1), [])

  return { compromisos: recibidos?.clave === clave ? recibidos.lista : null, error, recargar }
}
