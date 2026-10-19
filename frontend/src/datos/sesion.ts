// Quien esta adentro, al alcance de cualquier pantalla sin pasarlo de mano en mano.
//
// La pantalla pregunta con usePuede si ofrecer un boton. Esconderlo es solo cortesia:
// el que manda es el servicio, que revisa el permiso de nuevo en cada pedido.

import { createContext, useContext } from 'react'
import type { Permiso, Sesion } from './tipos'

export const SesionActual = createContext<{ sesion: Sesion; salir: () => void } | null>(null)

export function useSesionActual() {
  const actual = useContext(SesionActual)
  if (actual === null) throw new Error('useSesionActual se usa dentro de una sesión abierta')
  return actual
}

export function usePuede(permiso: Permiso) {
  return useSesionActual().sesion.permisos.includes(permiso)
}
