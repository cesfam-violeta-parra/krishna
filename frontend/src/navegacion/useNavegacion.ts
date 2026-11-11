// Donde esta parado el usuario, y como se mueve. Un solo lugar manda: la direccion del
// navegador y este estado van siempre juntos.

import { useEffect, useRef, useState } from 'react'
import type { IndicadorDelCatalogo } from '../datos/tipos'
import { direccionDe, rutaDeLaDireccion, tokenDeClave } from './rutas'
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

// Los pisos del recorrido de los indicadores. A uno de ellos se puede llegar desde otra
// seccion —el cuadro sintesis, el indice, un libro—, y entonces se ofrece volver ahi.
const PISOS: Vista[] = ['indicadores', 'familia', 'indicador', 'mes']

// La ruta de la direccion, si el rol la puede ver.
function rutaPermitida(permitida: (vista: Vista) => boolean) {
  const ruta = rutaDeLaDireccion()
  return ruta !== null && permitida(ruta.vista) ? ruta : null
}

// Sin direccion se entra donde trabaja cada rol: vistaDeEntrada. Una direccion que
// apunta a una seccion que el rol no tiene tampoco se abre: se entra a la suya. Pasa
// cuando alguien cierra sesion en una pantalla y entra otra persona con otro rol.
export function useNavegacion(
  catalogo: IndicadorDelCatalogo[],
  vistaDeEntrada: Vista = 'mes',
  permitida: (vista: Vista) => boolean = () => true,
) {
  // La direccion manda al abrir: asi un enlace compartido llega a donde apunta.
  const [vista, setVista] = useState<Vista>(() => rutaPermitida(permitida)?.vista ?? vistaDeEntrada)
  const [familiaAbierta, setFamiliaAbierta] = useState<string | null>(() => rutaPermitida(permitida)?.familia ?? null)
  const [codigoAbierto, setCodigoAbierto] = useState<string | null>(() => rutaPermitida(permitida)?.codigo ?? null)
  const [elegida, setElegida] = useState<number | null>(() => rutaPermitida(permitida)?.medicion ?? null)
  // La seccion desde donde se entro al recorrido de los indicadores, si fue desde una.
  const [vieneDe, setVieneDe] = useState<Vista | null>(null)
  const yaSeAbrio = useRef(false)
  // La direccion de lo que esta en pantalla, para devolverla si se escribe una que no
  // lleva a ninguna pantalla.
  const direccionEnPantalla = useRef<string | null>(null)

  // Al pasar a un piso desde fuera del recorrido se anota de donde se vino; al salir
  // del recorrido se olvida.
  function irA(nueva: Vista) {
    if (!PISOS.includes(nueva)) setVieneDe(null)
    else if (!PISOS.includes(vista)) setVieneDe(vista)
    else if (nueva === 'indicadores' || nueva === 'familia') setVieneDe(null)
    setVista(nueva)
  }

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

    const pedida = rutaPermitida(permitida)
    if (pedida?.vista === 'indicador' && pedida.codigo) completarIndicador(pedida.codigo, catalogo)
    // Si se entra al detalle de un mes sin direccion, se abre la medicion mas reciente.
    else if (pedida === null && vistaDeEntrada === 'mes') setElegida(laMasReciente(catalogo))
  }, [catalogo, vistaDeEntrada, permitida])

  // Cada piso deja su huella en la direccion. Asi el enlace se puede compartir y el
  // boton de atras devuelve al piso anterior, sea cual sea.
  useEffect(() => {
    const direccion = direccionDe({
      vista,
      familia: familiaAbierta ?? undefined,
      codigo: codigoAbierto ?? undefined,
      medicion: elegida ?? undefined,
    })
    if (direccion === null) return
    direccionEnPantalla.current = direccion
    if (window.location.hash === direccion) return
    if (window.location.hash === '') window.history.replaceState(null, '', direccion)
    else window.history.pushState(null, '', direccion)
  }, [vista, familiaAbierta, codigoAbierto, elegida])

  // Atras y adelante del navegador, o una direccion escrita a mano: la direccion manda de
  // vuelta. Depende del catalogo porque de ahi salen la familia y el mes que la direccion
  // no nombra.
  useEffect(() => {
    function alVolver() {
      const ruta = rutaDeLaDireccion()
      // Una direccion que no lleva a ninguna pantalla no cambia lo que se ve, y vuelve la
      // de lo que se esta viendo.
      if (ruta === null) {
        // Salvo el enlace para poner la contraseña: ese lo abre App, encima de todo.
        if (tokenDeClave() !== null) return
        if (direccionEnPantalla.current) window.history.replaceState(null, '', direccionEnPantalla.current)
        return
      }
      // Una seccion que el rol no tiene se abre igual, y la pantalla dice que no es de su
      // rol. Al abrir el sistema no: ahi la direccion suele ser la que dejo otra persona.
      if (!PISOS.includes(ruta.vista)) setVieneDe(null)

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
    vieneDe,

    irAInicio() {
      irA('inicio')
    },
    irAIndicadores() {
      setFamiliaAbierta(null)
      setCodigoAbierto(null)
      irA('indicadores')
    },
    irAFamilia(nombre: string) {
      setFamiliaAbierta(nombre)
      setCodigoAbierto(null)
      irA('familia')
    },
    irAIndicador(codigo: string) {
      completarIndicador(codigo, catalogo)
      irA('indicador')
    },
    irAMes(id: number) {
      setElegida(id)
      irA('mes')
    },
    irACargar() {
      irA('carga')
    },
    irAMetas() {
      irA('metas')
    },
    irAPoblacion() {
      irA('poblacion')
    },
    irAPlantillas() {
      irA('plantillas')
    },
    irAIndice() {
      irA('indice')
    },
    irASintesis() {
      irA('sintesis')
    },
    irAAuditoria() {
      irA('auditoria')
    },
    irACompromisos() {
      irA('compromisos')
    },
  }
}
