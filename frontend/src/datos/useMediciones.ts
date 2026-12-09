// Lo que la pantalla necesita del servicio: el catalogo, los meses de cada indicador
// cuando se abre, y la ficha de la medicion que se este mirando.
//
// Aqui no hay reglas ni decisiones de pantalla: solo pedir, guardar y avisar si fallo.

import { useCallback, useEffect, useRef, useState } from 'react'
import { api, RechazoDelServicio } from './api'
import type { Carga, IndicadorDelCatalogo, Linaje, Medicion, Resumen, Version } from './tipos'

// Los meses de cada indicador, pedidos cuando hacen falta y guardados en memoria.
//
// De las mediciones, al abrir el sistema se pide solo el catalogo: una fila por
// indicador, con su ultima medicion. Los meses de un indicador recien hacen falta en su
// pantalla, en la de uno de sus meses o en los destacados del Inicio, y se piden ahi, una
// vez. Con todos los indicadores y varios años, traerlos al empezar seria descargar
// cientos de filas para no mirar casi ninguna.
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

// El catalogo entero: una fila por indicador, con su ultima medicion. Se pide al abrir el
// sistema, y de ahi salen el Inicio, las pantallas de los indicadores, el buscador de la
// barra y la navegacion. Por eso si falla se avisa: sin el no hay nada que mostrar.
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

// Un error, con la medicion que lo dio.
type ErrorDeMedicion = { de: number; mensaje: string }

// casillasEnPantalla dice si se esta mirando el mes: es el unico lugar donde se piden y
// se ven las casillas.
export function useFicha(elegida: number | null, casillasEnPantalla: boolean) {
  const [medicion, setMedicion] = useState<Medicion | null>(null)
  const [historial, setHistorial] = useState<Version[]>([])
  const [carga, setCarga] = useState<Carga | null>(null)
  const [linaje, setLinaje] = useState<Linaje | null>(null)
  // Cada error se guarda con la medicion que lo dio y se entrega solo mientras esa sea la
  // elegida: el de un mes que no se pudo traer no queda encima del siguiente. El de las
  // casillas va aparte porque llega por su cuenta, a veces cuando ya se mira otro mes, y
  // no tiene que pisar el error de ese otro.
  const [error, setError] = useState<ErrorDeMedicion | null>(null)
  const [errorDeCasillas, setErrorDeCasillas] = useState<ErrorDeMedicion | null>(null)
  // Sube al cambiar la elegida, aunque sea para ir a una seccion sin ficha, y al salir del
  // mes aunque la elegida siga igual, como al subir a su indicador. Lo que llega de las
  // casillas despues de dejar su mes ya no tiene a quien mostrarse.
  const visita = useRef(0)

  // Mientras llega la nueva se sigue viendo la anterior, para que la pagina no salte al
  // comienzo. Si se elige otra antes de que el servicio responda, la respuesta vieja se
  // ignora: por eso el vigente.
  useEffect(() => {
    if (elegida === null) return
    let vigente = true
    const fallar = (e: Error) => {
      if (vigente) setError({ de: elegida, mensaje: e.message })
    }
    // El servicio busca el libro por las casillas: una medicion sin casillas responde 404
    // aunque haya salido de un libro. La ficha ya llego, asi que la medicion existe y ese
    // 404 no es un error. Cualquier otro fallo si lo es.
    const fallarLaCarga = (e: Error) => {
      if (!(e instanceof RechazoDelServicio && e.codigo === 404)) fallar(e)
      else if (vigente) setCarga(null)
    }

    // Una medicion de plantilla no sale de un libro: su origen es una anotacion, y la
    // pide su propia parte de la pantalla.
    api
      .ficha(elegida)
      .then((m) => {
        if (!vigente) return
        setMedicion(m)
        if (m.de_plantilla) setCarga(null)
        else api.carga(elegida).then((c) => vigente && setCarga(c)).catch(fallarLaCarga)
      })
      .catch(fallar)
    api.historial(elegida).then((h) => vigente && setHistorial(h)).catch(fallar)

    return () => {
      vigente = false
      visita.current += 1
      // Al dejar esta medicion se olvidan sus errores: si se vuelve a ella, se pide de nuevo
      // y vale lo que responda esa vez.
      setError(null)
      setErrorDeCasillas(null)
    }
  }, [elegida])

  // Cada visita al mes termina al cambiar la elegida o al salir de la vista del mes. Lo que
  // estaba en camino de sus casillas se descarta y su error se olvida. El efecto de arriba
  // ya lo hace al cambiar de medicion; este cubre la salida con la misma elegida, como al
  // subir a su indicador cuando el mes es su ultima medicion. La ficha no se vuelve a
  // pedir, y las casillas que ya llegaron se quedan.
  useEffect(() => {
    if (!casillasEnPantalla) return
    return () => {
      visita.current += 1
      setErrorDeCasillas(null)
    }
  }, [elegida, casillasEnPantalla])

  // El linaje son cientos de casillas: se pide solo cuando alguien lo abre. Cada intento
  // parte sin el error del anterior, asi que un reintento que sale bien quita el aviso. Si
  // responde cuando ya se dejo su mes, la respuesta se descarta: ni sus casillas ni su error
  // se muestran en otro lado.
  function verCasillas() {
    if (elegida === null) return
    const de = elegida
    const desde = visita.current
    setErrorDeCasillas(null)
    api
      .linaje(de)
      .then((linaje) => {
        if (visita.current === desde) setLinaje(linaje)
      })
      .catch((e: Error) => {
        if (visita.current === desde) setErrorDeCasillas({ de, mensaje: e.message })
      })
  }

  const deLaElegida = (e: ErrorDeMedicion | null) => (e?.de === elegida ? e.mensaje : null)
  // Si las casillas de la elegida ya llegaron, no se avisa que no se pudieron traer. Pasa
  // con dos clics seguidos en «Ver las casillas»: un intento falla y el otro sale bien, y
  // el fallo puede llegar antes o despues.
  const casillasEnMano = linaje?.medicion === elegida

  return {
    medicion,
    historial,
    carga,
    linaje,
    error: deLaElegida(error),
    errorDeCasillas: casillasEnMano ? null : deLaElegida(errorDeCasillas),
    verCasillas,
  }
}
