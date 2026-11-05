// Si hay alguien adentro: se pregunta al abrir, y cambia al entrar, al salir o cuando el
// servicio dice que la sesion se acabo.

import { useCallback, useEffect, useState } from 'react'
import { RechazoDelServicio, SIN_SESION, api } from './api'
import type { Sesion } from './tipos'

type Estado =
  | { cual: 'revisando' }
  | { cual: 'afuera' }
  | { cual: 'adentro'; sesion: Sesion }
  // El servicio no respondio: no se sabe si hay sesion, y mostrar el inicio de sesion
  // haria creer que la contraseña es el problema.
  | { cual: 'sin_servicio'; motivo: string }

export function useSesion() {
  const [estado, setEstado] = useState<Estado>({ cual: 'revisando' })

  const preguntar = useCallback(() => {
    api
      .sesion()
      .then((sesion) => setEstado({ cual: 'adentro', sesion }))
      .catch((e: Error) =>
        setEstado(
          e instanceof RechazoDelServicio && e.codigo === 401
            ? { cual: 'afuera' }
            : { cual: 'sin_servicio', motivo: e.message },
        ),
      )
  }, [])

  // Al abrir el estado ya parte en «revisando»; volver a intentar lo pone de nuevo.
  useEffect(() => preguntar(), [preguntar])

  function revisar() {
    setEstado({ cual: 'revisando' })
    preguntar()
  }

  useEffect(() => {
    const echar = () => setEstado({ cual: 'afuera' })
    window.addEventListener(SIN_SESION, echar)
    return () => window.removeEventListener(SIN_SESION, echar)
  }, [])

  // Dice si entro, o si la contraseña esta bien y falta el codigo de la app. «antes» corre
  // con la sesion ya abierta y antes de mostrar lo de adentro: la verificacion del codigo
  // lo usa para alcanzar a mostrar que el codigo estaba bien.
  async function entrar(
    usuario: string,
    clave: string,
    codigo?: string,
    antes?: () => Promise<void>,
  ): Promise<'adentro' | 'falta_codigo'> {
    const respuesta = await api.entrar(usuario, clave, codigo)
    if ('falta_codigo' in respuesta) return 'falta_codigo'
    if (antes) await antes()
    setEstado({ cual: 'adentro', sesion: respuesta })
    return 'adentro'
  }

  // Aunque el servicio no conteste, quien pidio salir sale de la pantalla. La direccion
  // se limpia: quien entre despues parte en su propio inicio y no donde quedo el otro.
  // Si la sesion vence sola, la direccion se queda, para volver ahi al entrar de nuevo.
  function salir() {
    window.history.replaceState(null, '', window.location.pathname + window.location.search)
    api.salir().finally(() => setEstado({ cual: 'afuera' }))
  }

  return { estado, entrar, salir, revisar }
}
