// Los establecimientos que la base conoce, y cual se esta mirando.
//
// Lo usan las pantallas que trabajan sobre un establecimiento —las metas, la
// poblacion—. Con uno solo se elige solo; con varios, la pantalla muestra para elegir.

import { useEffect, useState } from 'react'
import { api } from './api'
import type { Establecimiento } from './tipos'

export function useEstablecimientos() {
  const [establecimientos, setEstablecimientos] = useState<Establecimiento[] | null>(null)
  const [elegido, setElegido] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .establecimientos()
      .then((lista) => {
        setEstablecimientos(lista)
        setElegido((antes) => antes ?? lista[0]?.id ?? null)
      })
      .catch((e: Error) => setError(e.message))
  }, [])

  return { establecimientos, elegido, elegir: setElegido, error }
}
