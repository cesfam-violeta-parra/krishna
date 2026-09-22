// El resplandor de color que llevan algunos botones —los cuadros de las familias, la
// cifra del ultimo mes— sigue al mouse por encima del boton en vez de quedarse en su
// esquina.
//
// Aqui solo se anota cuanto se corrio el mouse respecto del punto donde el resplandor
// descansa. Quien lo pinta es la hoja de estilos, que es la que sabe de que tamaño y de
// que color es cada uno.
//
// Se anota un desplazamiento y no una posicion a proposito. El CSS lo aplica con
// transform, que el navegador resuelve moviendo una capa ya dibujada; si en cambio se
// moviera el degradado —cambiando su centro, o el top y el left del circulo— habria que
// volver a pintarlo en cada cuadro, y ese repintado parcial es el que dejaba vetas
// arrastradas detras del cursor.
//
// Dos cuidados mas: se anota una sola vez por cuadro de animacion, porque el mouse
// dispara muchos mas eventos que cuadros dibuja la pantalla; y la posicion no lleva
// transicion, porque con ella el resplandor va siempre unas centesimas atras del cursor
// y eso se lee como lentitud, no como suavidad.
//
// El resplandor decora y no informa: lo que hay que saber esta escrito al lado, porque
// estos colores no alcanzan el contraste que exige un dato.

import type { PointerEvent } from 'react'

const encolados = new WeakMap<HTMLElement, number>()
const reposos = new WeakMap<HTMLElement, { x: number; y: number }>()

// Donde descansa el resplandor cuando no hay mouse encima, en partes del ancho y del
// alto del boton. Lo declara el CSS de cada uno; aqui solo se lee, una vez.
function reposoDe(nodo: HTMLElement) {
  const guardado = reposos.get(nodo)
  if (guardado !== undefined) return guardado
  const estilo = getComputedStyle(nodo)
  const reposo = {
    x: Number(estilo.getPropertyValue('--luz-reposo-x')) || 0,
    y: Number(estilo.getPropertyValue('--luz-reposo-y')) || 0,
  }
  reposos.set(nodo, reposo)
  return reposo
}

export function seguirLaLuz(evento: PointerEvent<HTMLElement>) {
  // Con el dedo no hay «encima»: el toque ya es el clic, y mover el resplandor debajo
  // del dedo no se ve.
  if (evento.pointerType === 'touch') return

  const nodo = evento.currentTarget
  const x = evento.clientX
  const y = evento.clientY
  if (encolados.has(nodo)) return

  encolados.set(
    nodo,
    requestAnimationFrame(() => {
      encolados.delete(nodo)
      const caja = nodo.getBoundingClientRect()
      const reposo = reposoDe(nodo)
      nodo.style.setProperty('--luz-x', `${x - caja.left - reposo.x * caja.width}px`)
      nodo.style.setProperty('--luz-y', `${y - caja.top - reposo.y * caja.height}px`)
    }),
  )
}

export function soltarLaLuz(evento: PointerEvent<HTMLElement>) {
  const nodo = evento.currentTarget
  const encolado = encolados.get(nodo)
  if (encolado !== undefined) {
    cancelAnimationFrame(encolado)
    encolados.delete(nodo)
  }
  nodo.style.removeProperty('--luz-x')
  nodo.style.removeProperty('--luz-y')
}

// Lo que hay que ponerle a un boton con resplandor, para no repetir los dos eventos.
export const conLuz = {
  onPointerMove: seguirLaLuz,
  onPointerLeave: soltarLaLuz,
}
