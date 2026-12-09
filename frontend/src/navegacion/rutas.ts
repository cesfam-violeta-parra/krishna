// La direccion del navegador guarda en que piso del recorrido se esta parado, no solo
// que medicion se mira. Asi el boton de atras devuelve al lugar donde uno venia —el
// indicador, la familia— y no al mes anterior.

// Los pisos del recorrido de los indicadores: las familias, los indicadores de una
// familia, un indicador con sus meses, y el detalle de un mes. Aparte, el inicio y las
// demas secciones de la barra —el cuadro sintesis, el indice, los libros REM, las metas,
// la poblacion, las plantillas, la auditoria y los compromisos—, que no son pisos de nada.
export type Vista =
  | 'inicio'
  | 'indicadores'
  | 'familia'
  | 'indicador'
  | 'mes'
  | 'carga'
  | 'metas'
  | 'poblacion'
  | 'plantillas'
  | 'indice'
  | 'sintesis'
  | 'auditoria'
  | 'compromisos'

export type Ruta = { vista: Vista; familia?: string; codigo?: string; medicion?: number }

export function rutaDeLaDireccion(): Ruta | null {
  const partes = window.location.hash.replace(/^#\//, '').split('/')
  const que = partes[1] === undefined ? undefined : decodeURIComponent(partes[1])

  if (partes[0] === 'inicio') return { vista: 'inicio' }
  if (partes[0] === 'indicadores') return { vista: 'indicadores' }
  if (partes[0] === 'carga') return { vista: 'carga' }
  if (partes[0] === 'metas') return { vista: 'metas' }
  if (partes[0] === 'poblacion') return { vista: 'poblacion' }
  if (partes[0] === 'plantillas') return { vista: 'plantillas' }
  if (partes[0] === 'indice') return { vista: 'indice' }
  if (partes[0] === 'sintesis') return { vista: 'sintesis' }
  if (partes[0] === 'auditoria') return { vista: 'auditoria' }
  if (partes[0] === 'compromisos') return { vista: 'compromisos' }
  if (partes[0] === 'familia' && que) return { vista: 'familia', familia: que }
  if (partes[0] === 'indicador' && que) return { vista: 'indicador', codigo: que }
  if (partes[0] === 'medicion' && que && /^\d+$/.test(que)) {
    return { vista: 'mes', medicion: Number(que) }
  }
  return null
}

// El enlace para poner la contraseña llega por correo y abre #/clave/<token>. No es una
// vista del sistema: se abre sin sesion, antes de la puerta.
export function tokenDeClave(): string | null {
  const encontrado = window.location.hash.match(/^#\/clave\/([A-Za-z0-9_-]+)$/)
  return encontrado ? encontrado[1] : null
}

export function direccionDe(ruta: Ruta): string | null {
  if (ruta.vista === 'inicio') return '#/inicio'
  if (ruta.vista === 'indicadores') return '#/indicadores'
  if (ruta.vista === 'carga') return '#/carga'
  if (ruta.vista === 'metas') return '#/metas'
  if (ruta.vista === 'poblacion') return '#/poblacion'
  if (ruta.vista === 'plantillas') return '#/plantillas'
  if (ruta.vista === 'indice') return '#/indice'
  if (ruta.vista === 'sintesis') return '#/sintesis'
  if (ruta.vista === 'auditoria') return '#/auditoria'
  if (ruta.vista === 'compromisos') return '#/compromisos'
  if (ruta.vista === 'familia' && ruta.familia) return `#/familia/${encodeURIComponent(ruta.familia)}`
  if (ruta.vista === 'indicador' && ruta.codigo) return `#/indicador/${encodeURIComponent(ruta.codigo)}`
  if (ruta.vista === 'mes' && ruta.medicion) return `#/medicion/${ruta.medicion}`
  return null
}
