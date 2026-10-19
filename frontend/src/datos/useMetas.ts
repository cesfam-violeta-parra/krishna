// Las metas de un establecimiento: cada indicador del catalogo con la que hoy le rige.
//
// Vive en la pantalla de metas y no en el armazon, porque ninguna otra pantalla la
// necesita: las demas reciben la meta pegada a cada medicion. Cuando aqui se guarda
// una, el armazon recarga el catalogo para que esas tambien la vean.

import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import type { IndicadorConSuMeta } from './tipos'
import { useEstablecimientos } from './useEstablecimientos'

export function useMetas() {
  const { establecimientos, elegido, elegir: elegirEstablecimiento, error: errorDeEstablecimientos } =
    useEstablecimientos()
  const [metas, setMetas] = useState<IndicadorConSuMeta[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  // Cambia cada vez que hay que volver a pedir las metas, aunque sea el mismo
  // establecimiento: despues de guardar una, o cuando otro la cambio entre medio.
  const [vuelta, setVuelta] = useState(0)

  useEffect(() => {
    if (elegido === null) return
    // Si se cambia de establecimiento antes de que llegue la respuesta, la que llega
    // tarde no pisa a la nueva.
    let vigente = true
    api
      .metas(elegido)
      .then((lista) => {
        if (!vigente) return
        setMetas(lista)
        setError(null)
      })
      .catch((e: Error) => vigente && setError(e.message))
    return () => {
      vigente = false
    }
  }, [elegido, vuelta])

  const elegir = useCallback(
    (id: number) => {
      setMetas(null)
      elegirEstablecimiento(id)
    },
    [elegirEstablecimiento],
  )

  const recargar = useCallback(() => setVuelta((n) => n + 1), [])

  return { establecimientos, elegido, elegir, metas, error: error ?? errorDeEstablecimientos, recargar }
}
