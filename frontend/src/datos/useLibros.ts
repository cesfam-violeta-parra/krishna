// Los libros REM: subirlos y seguir lo que les pasa.
//
// Subir un libro solo lo guarda, y responde en menos de un segundo. Procesarlo —leer
// sus casillas, validarlas y calcular los indicadores— lo hace el servicio despues, de
// a uno, aunque se cierre la pestaña. Aqui hay dos listas:
//
//   las subidas, que viven solo en esta pestaña: los archivos elegidos que todavia no
//   llegan al servicio, el que esta viajando, y los que el servicio rechazo al
//   guardarlos, que no dejaron nada y por eso no aparecen en la otra lista.
//
//   los libros guardados, que son del servicio: todo lo que alguna vez se subio, con su
//   estado. Mientras alguno espere o se este procesando, se vuelve a pedir cada pocos
//   segundos; cuando no queda ninguno, se deja de pedir.
//
// Vive en el armazon y no en la pantalla de libros para que la subida siga aunque se
// cambie de pantalla, y para que la barra de arriba pueda decir cuantos faltan.

import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api'
import type { EstadoDeLibro, LibroGuardado } from './tipos'

// El mismo limite que ponen nginx y el servicio. Se revisa aqui para no hacer viajar
// un archivo que va a volver rechazado.
const TAMANO_MAXIMO = 25 * 1024 * 1024

const CADA_CUANTO = 3000

export type Subida = {
  clave: string
  nombre: string
  estado: 'en_espera' | 'subiendo' | 'rechazada'
  motivo?: string
}

const PENDIENTES: EstadoDeLibro[] = ['recibida', 'procesando']
const TERMINADOS: EstadoDeLibro[] = ['validada', 'en_cuarentena']

// activo es falso para quien no maneja libros: no se pide nada, y la lista queda vacia.
export function useLibros(alTerminarAlguno: () => void, activo = true) {
  // null mientras la primera respuesta no llega: no es lo mismo que una lista vacia.
  const [libros, setLibros] = useState<LibroGuardado[] | null>(null)
  const [subidas, setSubidas] = useState<Subida[]>([])
  const [error, setError] = useState<string | null>(null)

  const cola = useRef<{ clave: string; archivo: File }[]>([])
  const enviando = useRef(false)
  const siguiente = useRef(0)

  const pedirLista = useCallback(() => {
    api
      .libros()
      .then((nuevos) => {
        setLibros(nuevos)
        setError(null)
      })
      .catch((e: Error) => setError(e.message))
  }, [])

  useEffect(() => {
    if (activo) pedirLista()
  }, [pedirLista, activo])

  // Mientras algo espere o viaje, la lista se vuelve a pedir sola. Lo archivado no
  // espera nada: no se procesa.
  const pendientes = (libros ?? []).filter(
    (l) => PENDIENTES.includes(l.estado) && l.archivada_en === null,
  ).length
  const subiendo = subidas.some((s) => s.estado !== 'rechazada')
  useEffect(() => {
    if (pendientes === 0 && !subiendo) return
    const reloj = setInterval(pedirLista, CADA_CUANTO)
    return () => clearInterval(reloj)
  }, [pendientes, subiendo, pedirLista])

  // Cuando un libro termina de procesarse, lo que muestran las otras pantallas cambio.
  // Se avisa una vez por tanda, no por libro. La primera lista que llega no cuenta: lo
  // que ya estaba procesado al abrir no es novedad. Y la primera es la que llega, no la
  // vacia de antes de pedirla, que haria parecer nuevos a todos.
  const avisar = useRef(alTerminarAlguno)
  useEffect(() => {
    avisar.current = alTerminarAlguno
  })
  const terminadosAntes = useRef<Set<number> | null>(null)
  useEffect(() => {
    if (libros === null) return
    const ahora = new Set(libros.filter((l) => TERMINADOS.includes(l.estado)).map((l) => l.id))
    const antes = terminadosAntes.current
    terminadosAntes.current = ahora
    if (antes !== null && [...ahora].some((id) => !antes.has(id))) avisar.current()
  }, [libros])

  // Si se cierra la pestaña a mitad de una subida, lo que no alcanzo a llegar se pierde.
  // Lo que ya se guardo no: eso lo procesa el servicio igual.
  useEffect(() => {
    if (!subiendo) return
    function advertir(evento: BeforeUnloadEvent) {
      evento.preventDefault()
    }
    window.addEventListener('beforeunload', advertir)
    return () => window.removeEventListener('beforeunload', advertir)
  }, [subiendo])

  function marcar(clave: string, cambio: Partial<Subida> | null) {
    setSubidas((todas) =>
      cambio === null
        ? todas.filter((s) => s.clave !== clave)
        : todas.map((s) => (s.clave === clave ? { ...s, ...cambio } : s)),
    )
  }

  // Los archivos viajan de a uno. Guardar tarda menos de un segundo, asi que no hay
  // nada que ganar mandandolos juntos, y de a uno el orden de llegada es el de eleccion.
  async function enviarLaCola() {
    if (enviando.current) return
    enviando.current = true
    try {
      while (cola.current.length > 0) {
        const { clave, archivo } = cola.current.shift()!
        marcar(clave, { estado: 'subiendo' })
        try {
          await api.subirLibro(archivo)
          // Guardado: desde ahora lo muestra la lista del servicio.
          marcar(clave, null)
        } catch (e) {
          marcar(clave, {
            estado: 'rechazada',
            motivo: e instanceof Error ? e.message : 'No se pudo enviar el archivo.',
          })
        }
        pedirLista()
      }
    } finally {
      enviando.current = false
    }
  }

  function subir(archivos: File[]) {
    const nuevas: Subida[] = []
    for (const archivo of archivos) {
      const clave = `subida-${(siguiente.current += 1)}`
      if (archivo.size > TAMANO_MAXIMO) {
        nuevas.push({ clave, nombre: archivo.name, estado: 'rechazada', motivo: 'El archivo pesa más de 25 MB.' })
        continue
      }
      nuevas.push({ clave, nombre: archivo.name, estado: 'en_espera' })
      cola.current.push({ clave, archivo })
    }
    setSubidas((todas) => [...todas, ...nuevas])
    void enviarLaCola()
  }

  function descartar(clave: string) {
    marcar(clave, null)
  }

  async function reintentar(id: number) {
    try {
      await api.reintentarLibro(id)
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo reintentar.')
    }
    pedirLista()
  }

  // Archivar, sacar del archivo o eliminar cambia que cifras cuentan: las otras
  // pantallas tienen que volver a pedirlas.
  async function cambiarArchivo(accion: () => Promise<void>, siFalla: string) {
    try {
      await accion()
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : siFalla)
    }
    pedirLista()
    avisar.current()
  }

  return {
    libros: libros ?? [],
    // Si ya llego la primera lista: antes de eso, cero libros no quiere decir nada.
    yaLlegaron: libros !== null,
    subidas,
    error,
    // Lo que el servicio todavia no termina, mas lo que todavia no llega al servicio.
    porProcesar: pendientes + subidas.filter((s) => s.estado !== 'rechazada').length,
    subir,
    descartar,
    reintentar,
    archivar: (id: number) => cambiarArchivo(() => api.archivarLibro(id), 'No se pudo archivar.'),
    archivarTodos: () => cambiarArchivo(api.archivarTodos, 'No se pudieron archivar.'),
    sacarDelArchivo: (id: number) =>
      cambiarArchivo(() => api.sacarDelArchivo(id), 'No se pudo sacar del archivo.'),
    // Deshace un «Archivar todos» de una vez, en vez de devolverlos uno por uno.
    devolverTodos: (ids: number[]) =>
      cambiarArchivo(async () => {
        for (const id of ids) await api.sacarDelArchivo(id)
      }, 'No se pudieron devolver todos.'),
    eliminar: (id: number) => cambiarArchivo(() => api.eliminarLibro(id), 'No se pudo eliminar.'),
    eliminarArchivados: () => cambiarArchivo(api.eliminarArchivados, 'No se pudieron eliminar.'),
  }
}
