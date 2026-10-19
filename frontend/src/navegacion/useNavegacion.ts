// Donde esta parado el usuario, y como se mueve. Un solo lugar manda: la direccion del
// navegador y este estado van siempre juntos.

import { useEffect, useRef, useState } from 'react'
import type { IndicadorDelCatalogo } from '../datos/tipos'
import { direccionDe, rutaDeLaDireccion } from './rutas'
import type { Vista } from './rutas'

// La medicion mas reciente de todo el catalogo: la que se abre cuando se entra sin
// direccion. Cada indicador trae ya la suya; aqui solo se elige la mas nueva.
function laMasReciente(catalogo: IndicadorDelCatalogo[]) {
  let mejor: IndicadorDelCatalogo | null = null
  for (const indicador of catalogo) {
    if (indicador.medicion === null || indicador.anio === null || indicador.mes === null) continue
    const masNueva =
      mejor === null ||
      indicador.anio > mejor.anio! ||
      (indicador.anio === mejor.anio && indicador.mes > mejor.mes!) ||
      (indicador.anio === mejor.anio && indicador.mes === mejor.mes && indicador.medicion > mejor.medicion!)
    if (masNueva) mejor = indicador
  }
  return mejor?.medicion ?? null
}

// Sin direccion se entra donde trabaja cada rol: vistaDeEntrada.
export function useNavegacion(catalogo: IndicadorDelCatalogo[], vistaDeEntrada: Vista = 'mes') {
  // La direccion manda al abrir: asi un enlace compartido llega a donde apunta.
  const [vista, setVista] = useState<Vista>(() => rutaDeLaDireccion()?.vista ?? vistaDeEntrada)
  const [familiaAbierta, setFamiliaAbierta] = useState<string | null>(() => rutaDeLaDireccion()?.familia ?? null)
  const [codigoAbierto, setCodigoAbierto] = useState<string | null>(() => rutaDeLaDireccion()?.codigo ?? null)
  const [elegida, setElegida] = useState<number | null>(() => rutaDeLaDireccion()?.medicion ?? null)
  const yaSeAbrio = useRef(false)

  // Deja armado el piso de un indicador: su familia y su mes mas reciente, que salen del
  // catalogo porque se puede llegar ahi sin haber pasado por la familia. Cada fila del
  // catalogo trae ya cual es su ultima medicion, asi que no hace falta pedir sus meses.
  function completarIndicador(codigo: string, indicadores: IndicadorDelCatalogo[]) {
    const suyo = indicadores.find((i) => i.codigo === codigo)
    setCodigoAbierto(codigo)
    if (suyo) {
      setFamiliaAbierta(suyo.familia)
      if (suyo.medicion !== null) setElegida(suyo.medicion)
    }
  }

  // La direccion dice el piso, pero no todo lo que ese piso necesita: la familia de un
  // indicador, o cual es su mes mas reciente. Eso recien se sabe con el catalogo en mano.
  useEffect(() => {
    if (catalogo.length === 0 || yaSeAbrio.current) return
    yaSeAbrio.current = true

    const pedida = rutaDeLaDireccion()
    if (pedida?.vista === 'indicador' && pedida.codigo) completarIndicador(pedida.codigo, catalogo)
    // Si se entra al detalle de un mes sin direccion, se abre la medicion mas reciente.
    else if (pedida === null && vistaDeEntrada === 'mes') setElegida(laMasReciente(catalogo))
  }, [catalogo, vistaDeEntrada])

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

  // Atras y adelante del navegador: la direccion manda de vuelta. Depende del catalogo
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
        completarIndicador(ruta.codigo, catalogo)
      } else if (ruta.vista === 'mes' && ruta.medicion) {
        setElegida(ruta.medicion)
      }
    }
    window.addEventListener('popstate', alVolver)
    return () => window.removeEventListener('popstate', alVolver)
  }, [catalogo])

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
      completarIndicador(codigo, catalogo)
      setVista('indicador')
    },
    irAMes(id: number) {
      setElegida(id)
      setVista('mes')
    },
    irACargar() {
      setVista('carga')
    },
    irAMetas() {
      setVista('metas')
    },
    irAPoblacion() {
      setVista('poblacion')
    },
    irAPlantillas() {
      setVista('plantillas')
    },
    irAIndice() {
      setVista('indice')
    },
  }
}
