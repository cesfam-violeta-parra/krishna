// Lo que la pantalla necesita del servicio: el catalogo, los meses de cada indicador
// cuando se abre, y la ficha de la medicion que se este mirando.
//
// Aqui no hay reglas ni decisiones de pantalla: solo pedir, guardar y avisar si fallo.

import { useCallback, useEffect, useRef, useState } from 'react'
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
export function useMeses() {
  const [guardados, setGuardados] = useState<ReadonlyMap<string, Resumen[]>>(new Map())
  // Lo ya pedido, haya llegado o no. Solo se mira dentro de las funciones, nunca al
  // dibujar.
  const pedidos = useRef(new Set<string>())
  const generacion = useRef(0)

  const pedir = useCallback((codigo: string) => {
    if (pedidos.current.has(codigo)) return
    pedidos.current.add(codigo)
    const desde = generacion.current
    api
      .medicionesDe(codigo)
      .then((meses) => {
        if (generacion.current !== desde) return
        setGuardados((antes) => new Map(antes).set(codigo, meses))
      })
      // Si fallo, se puede volver a pedir la proxima vez que alguien lo abra.
      .catch(() => pedidos.current.delete(codigo))
  }, [])

  const vaciar = useCallback(() => {
    generacion.current += 1
    pedidos.current = new Set()
    setGuardados(new Map())
  }, [])

  return { guardados, pedir, vaciar }
}

// El catalogo entero: una fila por indicador, con su ultima medicion. Es lo unico que se
// pide al abrir el sistema, y de ahi salen la portada, la familia, el arbol y la
// navegacion. Por eso si falla se avisa: sin el no hay nada que mostrar.
export function useCatalogo() {
  const [catalogo, setCatalogo] = useState<IndicadorDelCatalogo[]>([])
  // Si ya llego una vez. Antes, un catalogo vacio no dice que un indicador no este.
  const [cargado, setCargado] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const recargar = useCallback(() => {
    api
      .indicadores()
      .then((filas) => {
        setCatalogo(filas)
        setCargado(true)
        setError(null)
      })
      .catch((e: Error) => setError(e.message))
  }, [])

  useEffect(() => recargar(), [recargar])

  return { catalogo, cargado, error, recargar }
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

    // Una medicion de plantilla no sale de un libro: su origen es una anotacion, y la
    // pide su propia parte de la pantalla.
    api
      .ficha(elegida)
      .then((m) => {
        if (!vigente) return
        setMedicion(m)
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
