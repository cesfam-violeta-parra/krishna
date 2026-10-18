// Las llamadas al servicio, en un solo lugar. Ninguna pantalla arma una direccion por
// su cuenta: si el servicio se mueve, se corrige aqui.
//
// En parra las rutas las sirve nginx bajo /api; mientras se programa, el proxy de Vite
// hace lo mismo. Por eso las direcciones son las mismas en los dos lados.

import type {
  Carga,
  IndicadorDelCatalogo,
  Linaje,
  Medicion,
  Recalculo,
  Resumen,
  Version,
} from './tipos'

async function pedir<T>(direccion: string): Promise<T> {
  const respuesta = await fetch(direccion)
  if (!respuesta.ok) throw new Error(`el servicio respondio ${respuesta.status}`)
  return respuesta.json()
}

export const api = {
  mediciones: () => pedir<Resumen[]>('/api/mediciones'),
  indicadores: () => pedir<IndicadorDelCatalogo[]>('/api/indicadores'),
  ficha: (id: number) => pedir<Medicion>(`/api/mediciones/${id}`),
  historial: (id: number) => pedir<Version[]>(`/api/mediciones/${id}/historial`),
  linaje: (id: number) => pedir<Linaje>(`/api/mediciones/${id}/linaje`),
  carga: (id: number) => pedir<Carga>(`/api/mediciones/${id}/carga`),

  // El recalculo es el unico que escribe, y el unico que puede volver con un motivo
  // de rechazo que hay que mostrar tal cual lo dijo el servicio.
  async recalcular(cargaId: number, motivo: string): Promise<Recalculo> {
    const respuesta = await fetch(`/api/cargas/${cargaId}/recalcular`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ motivo }),
    })
    const contenido = await respuesta.json().catch(() => null)
    if (!respuesta.ok) {
      throw new Error(contenido?.detail ?? `el servicio respondio ${respuesta.status}`)
    }
    return contenido as Recalculo
  },
}
