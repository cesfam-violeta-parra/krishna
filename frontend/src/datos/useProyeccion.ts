// Hacia donde va el año que corre, para la familia y la ficha de cada indicador.
//
// Igual que el estado del corte, se pide una vez para todo el sistema y se vuelve a pedir
// cuando algo cambia las cifras: recibe la misma vuelta.

import { useEffect, useState } from 'react'
import { api } from './api'
import type { ProyeccionDelAnio } from './tipos'

export function useProyeccion(establecimiento: number | null, vuelta: number) {
  const [proyeccion, setProyeccion] = useState<ProyeccionDelAnio | null>(null)

  useEffect(() => {
    if (establecimiento === null) return
    let vigente = true
    api
      .proyeccion(establecimiento)
      .then((recibida) => vigente && setProyeccion(recibida))
      // Sin proyeccion, las pantallas muestran lo medido: es una estimacion, no un dato.
      .catch(() => vigente && setProyeccion(null))
    return () => {
      vigente = false
    }
  }, [establecimiento, vuelta])

  return proyeccion
}
