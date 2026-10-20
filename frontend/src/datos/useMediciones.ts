// Lo que la pantalla necesita del servicio: el catalogo, los meses de cada indicador
// cuando se abre, y la ficha de la medicion que se este mirando.
//
// Aqui no hay reglas ni decisiones de pantalla: solo pedir, guardar y avisar si fallo.

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from './api'
import type { Carga, IndicadorDelCatalogo, Linaje, Medicion, Resumen, Version } from './tipos'

// Los meses de cada indicador, pedidos cuando se abre y guardados en memoria.
//
// Al abrir el sistema se pide solo el catalogo: una fila por indicador, con su ultima
// medicion. Los meses de un indicador recien hacen falta cuando alguien lo abre —en el
// panel, en su pantalla o en la de uno de sus meses—, y se piden ahi, una vez. Con
// cuatro familias y varios años, traerlos todos al empezar seria descargar miles de
// filas para no mirar casi ninguna.
//
// vaciar() los olvida todos, para cuando termina de procesarse un libro: lo nuevo tiene
// que aparecer. Lo que estaba en camino al vaciar se descarta al llegar, porque viene
// de antes del cambio.
//
// Se guardan por año y codigo, y se entregan los del año que se esta mirando: el mismo
// codigo puede ser otro indicador en otro año.
export function useMeses(anio: number | null) {
  const [guardados, setGuardados] = useState<ReadonlyMap<string, Resumen[]>>(new Map())
  // Lo ya pedido, haya llegado o no. Solo se mira dentro de las funciones, nunca al
  // dibujar.
  const pedidos = useRef(new Set<string>())
  const generacion = useRef(0)

  const pedir = useCallback(
    (codigo: string) => {
      if (anio === null) return
      const clave = `${anio}:${codigo}`
      if (pedidos.current.has(clave)) return
      pedidos.current.add(clave)
      const desde = generacion.current
      api
        .medicionesDe(codigo, anio)
        .then((meses) => {
          if (generacion.current !== desde) return
          setGuardados((antes) => new Map(antes).set(clave, meses))
        })
        // Si fallo, se puede volver a pedir la proxima vez que alguien lo abra.
        .catch(() => pedidos.current.delete(clave))
    },
    [anio],
  )

  const vaciar = useCallback(() => {
    generacion.current += 1
    pedidos.current = new Set()
    setGuardados(new Map())
  }, [])

  const delAnio = useMemo(() => {
    if (anio === null) return SIN_MESES
    const prefijo = `${anio}:`
    const meses = new Map<string, Resumen[]>()
    for (const [clave, deEse] of guardados) {
      if (clave.startsWith(prefijo)) meses.set(clave.slice(prefijo.length), deEse)
    }
    return meses
  }, [guardados, anio])

  return { guardados: delAnio, pedir, vaciar }
}

const SIN_MESES: ReadonlyMap<string, Resumen[]> = new Map()

// Los años que tienen catalogo, del mas nuevo al mas viejo. null mientras no llegan.
export function useAniosDelCatalogo() {
  const [anios, setAnios] = useState<number[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .aniosDelCatalogo()
      .then(setAnios)
      .catch((e: Error) => setError(e.message))
  }, [])

  return { anios, error }
}

// El catalogo de un año: una fila por indicador, con su ultima medicion de ese año. Es
// lo primero que se pide al abrir el sistema, y de ahi salen la portada, la familia, el
// arbol y la navegacion. Por eso si falla se avisa: sin el no hay nada que mostrar.
export function useCatalogo(anio: number | null) {
  const [recibido, setRecibido] = useState<{ anio: number; filas: IndicadorDelCatalogo[] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [vuelta, setVuelta] = useState(0)

  useEffect(() => {
    if (anio === null) return
    // Si se cambia de año antes de que llegue, la respuesta vieja no pisa a la nueva.
    let vigente = true
    api
      .indicadores(anio)
      .then((filas) => {
        if (!vigente) return
        setRecibido({ anio, filas })
        setError(null)
      })
      .catch((e: Error) => vigente && setError(e.message))
    return () => {
      vigente = false
    }
  }, [anio, vuelta])

  const recargar = useCallback(() => setVuelta((n) => n + 1), [])
  const catalogo = recibido !== null && recibido.anio === anio ? recibido.filas : SIN_CATALOGO

  return { catalogo, error, recargar }
}

const SIN_CATALOGO: IndicadorDelCatalogo[] = []

// alLlegar se llama con cada ficha que llega: con ella el armazon se entera del año de
// la medicion que se abrio, que puede no ser el que se estaba mirando.
export function useFicha(elegida: number | null, alLlegar?: (medicion: Medicion) => void) {
  const [medicion, setMedicion] = useState<Medicion | null>(null)
  const avisar = useRef(alLlegar)
  useEffect(() => {
    avisar.current = alLlegar
  })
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

    // Una medicion de plantilla no sale de un libro: su origen es una anotacion, y la
    // pide su propia parte de la pantalla.
    api
      .ficha(elegida)
      .then((m) => {
        if (!vigente) return
        setMedicion(m)
        avisar.current?.(m)
        if (m.de_plantilla) setCarga(null)
        else api.carga(elegida).then((c) => vigente && setCarga(c)).catch(fallar)
      })
      .catch(fallar)
    api.historial(elegida).then((h) => vigente && setHistorial(h)).catch(fallar)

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
