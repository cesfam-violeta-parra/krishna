// Donde esta parado el usuario, y como se mueve. Un solo lugar manda: la direccion del
// navegador y este estado van siempre juntos.

import { useEffect, useRef, useState } from 'react'
import type { Resumen } from '../datos/tipos'
import { direccionDe, rutaDeLaDireccion } from './rutas'
import type { Vista } from './rutas'

export function useNavegacion(lista: Resumen[]) {
  // La direccion manda al abrir: asi un enlace compartido llega a donde apunta.
  const [vista, setVista] = useState<Vista>(() => rutaDeLaDireccion()?.vista ?? 'mes')
  const [familiaAbierta, setFamiliaAbierta] = useState<string | null>(() => rutaDeLaDireccion()?.familia ?? null)
  const [codigoAbierto, setCodigoAbierto] = useState<string | null>(() => rutaDeLaDireccion()?.codigo ?? null)
  const [elegida, setElegida] = useState<number | null>(() => rutaDeLaDireccion()?.medicion ?? null)
  const yaSeAbrio = useRef(false)

  // Deja armado el piso de un indicador: su familia y su mes mas reciente, que salen de
  // la lista porque se puede llegar ahi sin haber pasado por la familia.
  function completarIndicador(codigo: string, mediciones: Resumen[]) {
    const suyas = mediciones.filter((m) => m.codigo === codigo)
    setCodigoAbierto(codigo)
    if (suyas.length > 0) {
      setFamiliaAbierta(suyas[0].familia)
      setElegida(suyas[0].id)
    }
  }

  // La direccion dice el piso, pero no todo lo que ese piso necesita: la familia de un
  // indicador, o cual es su mes mas reciente. Eso recien se sabe con la lista en mano.
  useEffect(() => {
    if (lista.length === 0 || yaSeAbrio.current) return
    yaSeAbrio.current = true

    const pedida = rutaDeLaDireccion()
    if (pedida?.vista === 'indicador' && pedida.codigo) completarIndicador(pedida.codigo, lista)
    // Sin direccion se abre la medicion mas reciente.
    else if (pedida === null) setElegida(lista[0].id)
  }, [lista])

  // Cada piso deja su huella en la direccion. Asi el enlace se puede compartir y el
  // boton de atras devuelve al piso anterior, sea cual sea.
  useEffect(() => {
    const direccion = direccionDe({
      vista,
      familia: familiaAbierta ?? undefined,
      codigo: codigoAbierto ?? undefined,
      medicion: elegida ?? undefined,
    })
    if (direccion === null || window.location.hash === direccion) return
    if (window.location.hash === '') window.history.replaceState(null, '', direccion)
    else window.history.pushState(null, '', direccion)
  }, [vista, familiaAbierta, codigoAbierto, elegida])

  // Atras y adelante del navegador: la direccion manda de vuelta. Depende de la lista
  // porque de ahi salen la familia y el mes que la direccion no nombra.
  useEffect(() => {
    function alVolver() {
      const ruta = rutaDeLaDireccion()
      if (ruta === null) return

      setVista(ruta.vista)
      if (ruta.vista === 'indicadores') {
        setFamiliaAbierta(null)
        setCodigoAbierto(null)
      } else if (ruta.vista === 'familia') {
        setFamiliaAbierta(ruta.familia ?? null)
        setCodigoAbierto(null)
      } else if (ruta.vista === 'indicador' && ruta.codigo) {
        completarIndicador(ruta.codigo, lista)
      } else if (ruta.vista === 'mes' && ruta.medicion) {
        setElegida(ruta.medicion)
      }
    }
    window.addEventListener('popstate', alVolver)
    return () => window.removeEventListener('popstate', alVolver)
  }, [lista])

  return {
    vista,
    familiaAbierta,
    codigoAbierto,
    elegida,

    irAIndicadores() {
      setFamiliaAbierta(null)
      setCodigoAbierto(null)
      setVista('indicadores')
    },
    irAFamilia(nombre: string) {
      setFamiliaAbierta(nombre)
      setCodigoAbierto(null)
      setVista('familia')
    },
    irAIndicador(codigo: string) {
      completarIndicador(codigo, lista)
      setVista('indicador')
    },
    irAMes(id: number) {
      setElegida(id)
      setVista('mes')
    },
    irACargar() {
      setVista('carga')
    },
  }
}
