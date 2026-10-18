// Lo que la pantalla necesita del servicio, en dos ganchos: la lista de mediciones
// vigentes, y la ficha de la que se este mirando.
//
// Aqui no hay reglas ni decisiones de pantalla: solo pedir, guardar y avisar si fallo.

import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import type { Carga, IndicadorDelCatalogo, Linaje, Medicion, Resumen, Version } from './tipos'

export function useLista() {
  const [lista, setLista] = useState<Resumen[]>([])
  const [error, setError] = useState<string | null>(null)

  const recargar = useCallback(() => {
    api.mediciones().then(setLista).catch((e: Error) => setError(e.message))
  }, [])

  useEffect(() => recargar(), [recargar])

  return { lista, error, recargar }
}

// El catalogo entero, para poder mostrar una familia completa y no solo lo calculado.
export function useCatalogo() {
  const [catalogo, setCatalogo] = useState<IndicadorDelCatalogo[]>([])

  // Si esta ruta falla, la pantalla sigue andando con las mediciones: es informacion
  // de mas, no el dato principal.
  const recargar = useCallback(() => {
    api.indicadores().then(setCatalogo).catch(() => setCatalogo([]))
  }, [])

  useEffect(() => recargar(), [recargar])

  return { catalogo, recargar }
}


export function useFicha(elegida: number | null) {
  const [medicion, setMedicion] = useState<Medicion | null>(null)
  const [historial, setHistorial] = useState<Version[]>([])
  const [carga, setCarga] = useState<Carga | null>(null)
  const [linaje, setLinaje] = useState<Linaje | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Mientras llega la nueva se sigue viendo la anterior, para que la pagina no salte al
  // comienzo. Si se elige otra antes de que el servicio responda, la respuesta vieja se
  // ignora: por eso el vigente.
  useEffect(() => {
    if (elegida === null) return
    let vigente = true
    const fallar = (e: Error) => {
      if (vigente) setError(e.message)
    }

    api.ficha(elegida).then((m) => vigente && setMedicion(m)).catch(fallar)
    api.historial(elegida).then((h) => vigente && setHistorial(h)).catch(fallar)
    api.carga(elegida).then((c) => vigente && setCarga(c)).catch(fallar)

    return () => {
      vigente = false
    }
  }, [elegida])

  // El linaje son cientos de casillas: se pide solo cuando alguien lo abre.
  function verCasillas() {
    if (elegida === null) return
    api.linaje(elegida).then(setLinaje).catch((e: Error) => setError(e.message))
  }

  return { medicion, historial, carga, linaje, error, verCasillas }
}
