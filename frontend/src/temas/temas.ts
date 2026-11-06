// Los temas de KRISHNA (docs/TEMAS.md). Cada uno trae su paleta, que vive en las hojas de
// estilos y se enciende con el atributo data-tema de <html>, y su fondo: un video en bucle,
// su primer cuadro y una miniatura para la lista de temas.
//
// El tema elegido se guarda en el navegador. Si el navegador no deja guardar, o lo guardado
// no es un tema que exista, se ve el primero.

import { useSyncExternalStore } from 'react'
import videoMedianoche from '../imagenes/fondo-paleta1.mp4'
import cuadroMedianoche from '../imagenes/fondo-paleta1.jpg'
import miniaturaMedianoche from '../imagenes/fondo-paleta1-mini.jpg'
import videoJinx from '../imagenes/fondo-paleta2.mp4'
import cuadroJinx from '../imagenes/fondo-paleta2.jpg'
import miniaturaJinx from '../imagenes/fondo-paleta2-mini.jpg'
import videoNavidad from '../imagenes/fondo-paleta3.mp4'
import cuadroNavidad from '../imagenes/fondo-paleta3.jpg'
import miniaturaNavidad from '../imagenes/fondo-paleta3-mini.jpg'
import videoFiestasPatrias from '../imagenes/fondo-paleta4.mp4'
import cuadroFiestasPatrias from '../imagenes/fondo-paleta4.jpg'
import miniaturaFiestasPatrias from '../imagenes/fondo-paleta4-mini.jpg'
import videoHalloween from '../imagenes/fondo-paleta5.mp4'
import cuadroHalloween from '../imagenes/fondo-paleta5.jpg'
import miniaturaHalloween from '../imagenes/fondo-paleta5-mini.jpg'

export type Tema = {
  id: string
  nombre: string
  video: string
  // Se ve mientras el video carga, y es todo el fondo para quien pidio menos movimiento.
  cuadro: string
  miniatura: string
}

export const TEMAS: Tema[] = [
  {
    id: 'medianoche',
    nombre: 'Medianoche',
    video: videoMedianoche,
    cuadro: cuadroMedianoche,
    miniatura: miniaturaMedianoche,
  },
  { id: 'jinx', nombre: 'Jinx', video: videoJinx, cuadro: cuadroJinx, miniatura: miniaturaJinx },
  // El nombre es provisorio (docs/TEMAS.md).
  { id: 'navidad', nombre: 'Navidad', video: videoNavidad, cuadro: cuadroNavidad, miniatura: miniaturaNavidad },
  {
    id: 'fiestas-patrias',
    nombre: 'Fiestas Patrias',
    video: videoFiestasPatrias,
    cuadro: cuadroFiestasPatrias,
    miniatura: miniaturaFiestasPatrias,
  },
  {
    id: 'halloween',
    nombre: 'Halloween',
    video: videoHalloween,
    cuadro: cuadroHalloween,
    miniatura: miniaturaHalloween,
  },
]

const CLAVE = 'krishna.tema'

function guardado(): Tema {
  try {
    const id = window.localStorage.getItem(CLAVE)
    return TEMAS.find((tema) => tema.id === id) ?? TEMAS[0]
  } catch {
    return TEMAS[0]
  }
}

let actual = guardado()
const avisar = new Set<() => void>()

function ponerEnLaPagina(tema: Tema) {
  document.documentElement.dataset.tema = tema.id
}

// main.tsx lo llama antes de dibujar, para que la pagina no aparezca un instante con otro tema.
export function ponerElTemaGuardado() {
  ponerEnLaPagina(actual)
}

function cambiarA(tema: Tema) {
  actual = tema
  ponerEnLaPagina(tema)
  avisar.forEach((aviso) => aviso())
}

// La tarjeta de la entrada que esta a la vista puede hacer que el cambio de tema pase por su
// animacion: se cierra en una linea de luz, llama a «cambiarTema» y se vuelve a abrir con los
// colores nuevos (useCambioDelVidrio). Es una pila porque una tarjeta puede quedar debajo de
// otra —la de entrar, debajo de la del codigo— y volver a la vista cuando la otra se va.
type Transicion = (cambiarTema: () => void) => void
const transiciones: Transicion[] = []
// El tema pedido mientras la tarjeta se cierra: pedirlo de nuevo no reinicia el cierre.
let pedido: Tema | null = null

export function animarCambiosDeTema(transicion: Transicion) {
  transiciones.push(transicion)
  return () => {
    const donde = transiciones.lastIndexOf(transicion)
    if (donde >= 0) transiciones.splice(donde, 1)
  }
}

export function elegirTema(id: string) {
  const tema = TEMAS.find((t) => t.id === id)
  if (!tema || tema === (pedido ?? actual)) return
  const cambiarTema = () => {
    pedido = null
    try {
      window.localStorage.setItem(CLAVE, tema.id)
    } catch {
      // Sin poder guardar, el tema cambia igual y dura hasta cerrar la pestaña.
    }
    cambiarA(tema)
  }
  const transicion = transiciones[transiciones.length - 1]
  if (!transicion) return cambiarTema()
  pedido = tema
  transicion(cambiarTema)
}

// Si se elige otro tema en otra pestaña, esta cambia tambien.
window.addEventListener('storage', (evento) => {
  if (evento.key === CLAVE && guardado() !== actual) cambiarA(guardado())
})

function escuchar(aviso: () => void) {
  avisar.add(aviso)
  return () => {
    avisar.delete(aviso)
  }
}

export function useTema(): Tema {
  return useSyncExternalStore(escuchar, () => actual)
}
