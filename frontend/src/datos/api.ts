// Las llamadas al servicio, en un solo lugar. Ninguna pantalla arma una direccion por
// su cuenta: si el servicio se mueve, se corrige aqui.
//
// En parra las rutas las sirve nginx bajo api/; mientras se programa, el proxy de Vite
// hace lo mismo. Por eso las direcciones son las mismas en los dos lados.
//
// Van sin «/» al comienzo: se resuelven desde donde esta la pagina. En
// https://parra.chillan.ubiobio.cl/cvp/ «api/sesion» es /cvp/api/sesion, que la
// universidad le pasa a parra como /api/sesion; en el puerto 8006 es /api/sesion. Con la
// «/» se iba a la raiz del servidor de la universidad, donde KRISHNA no esta.

import type {
  Carga,
  CierreGuardado,
  ComparacionDeIndices,
  Compromiso,
  CompromisoPedido,
  EstadoDelCompromiso,
  CuadroSintesis,
  DetalleDeLibro,
  EnlaceDeClave,
  FaltaCodigo,
  Bitacora,
  Establecimiento,
  EstadoDelCorte,
  FiltrosDeLaBitacora,
  IntegridadDeLaBitacora,
  Sesion,
  AnotacionPedida,
  IndicadorConSuMeta,
  IndicadorDePlantilla,
  IndicadorDelCatalogo,
  IndiceDelAnio,
  LibroGuardado,
  LibroRecibido,
  Linaje,
  Medicion,
  MetaDelHistorial,
  MetaPedida,
  OrigenDePlantilla,
  PoblacionDelAnio,
  PoblacionPedida,
  PoblacionTotalPedida,
  ProyeccionDelAnio,
  Recalculo,
  Resumen,
  Version,
} from './tipos'

// Cuando la sesion se acaba —vencio, se cerro en otra pestaña, desactivaron al usuario—
// cualquier pedido vuelve con 401. Se avisa una vez a toda la pagina, que vuelve al
// inicio de sesion: ninguna pantalla tiene que saberlo.
export const SIN_SESION = 'krishna:sin-sesion'

// Sin red, el navegador dice «Failed to fetch», en ingles y sin salida.
const SIN_RED = 'No hay conexión con KRISHNA. Revisa la red y vuelve a intentar.'

async function llamar(direccion: string, opciones?: RequestInit): Promise<Response> {
  let respuesta: Response
  try {
    respuesta = await fetch(direccion, opciones)
  } catch {
    throw new Error(SIN_RED)
  }
  if (respuesta.status === 401) window.dispatchEvent(new Event(SIN_SESION))
  return respuesta
}

async function pedir<T>(direccion: string): Promise<T> {
  const respuesta = await llamar(direccion)
  if (!respuesta.ok) throw new RechazoDelServicio(await motivoDelRechazo(respuesta), respuesta.status)
  return respuesta.json()
}

// nginx corta los archivos demasiado grandes antes de que lleguen al servicio, y
// responde una pagina HTML. Leerla como JSON da un error incomprensible, asi que
// primero se mira el codigo y solo despues se intenta leer la explicacion.
async function motivoDelRechazo(respuesta: Response) {
  if (respuesta.status === 413) return 'El archivo pesa más de 25 MB.'
  // nginx frena los intentos de entrada seguidos. Los cuenta por la direccion que ve, y en
  // parra esa puede ser la misma para todos: el aviso no culpa a este computador.
  if (respuesta.status === 429) return 'Hay demasiados intentos en este momento. Espera un minuto.'
  try {
    const contenido = await respuesta.json()
    if (typeof contenido?.detail === 'string') return contenido.detail
  } catch {
    // La respuesta no era JSON.
  }
  return enPalabras(respuesta.status)
}

// Lo que quiere decir un codigo cuando el servicio no explico nada. Un numero como 502
// no le dice nada a quien esta usando el sistema: se dice que paso y que hacer.
function enPalabras(codigo: number) {
  if (codigo === 403) return 'Tu rol no permite hacer esto. Si lo necesitas, pídeselo al administrador.'
  if (codigo === 404) return 'No se encontró lo que buscabas. Puede que se haya borrado o archivado.'
  if (codigo === 502 || codigo === 503 || codigo === 504) {
    return 'KRISHNA no está respondiendo. Puede estar reiniciándose: vuelve a intentar en un minuto.'
  }
  if (codigo >= 500) return 'Algo falló en el servidor. Vuelve a intentar; si se repite, avisa al administrador.'
  return 'No se pudo completar. Vuelve a intentar.'
}

// Un rechazo del servicio con su codigo, para las pantallas que hacen algo distinto
// segun cual sea: guardar una meta que otro cambio entre medio no es lo mismo que
// guardarla mal escrita.
export class RechazoDelServicio extends Error {
  codigo: number

  constructor(mensaje: string, codigo: number) {
    super(mensaje)
    this.codigo = codigo
  }
}

// Una accion sin cuerpo. Si el servicio la rechaza, vuelve con su motivo.
async function escribir(metodo: 'POST' | 'DELETE', direccion: string): Promise<void> {
  const respuesta = await llamar(direccion, { method: metodo })
  if (!respuesta.ok) throw new Error(await motivoDelRechazo(respuesta))
}

// Un POST con lo pedido en el cuerpo, que vuelve con lo que responda el servicio.
async function enviar<T>(direccion: string, pedido?: object): Promise<T> {
  const respuesta = await llamar(direccion, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: pedido === undefined ? undefined : JSON.stringify(pedido),
  })
  if (!respuesta.ok) throw new RechazoDelServicio(await motivoDelRechazo(respuesta), respuesta.status)
  return respuesta.json()
}

// Baja un archivo que arma el servicio. Va por fetch y no por un enlace: asi un rechazo
// se dice en palabras, en vez de bajar un archivo que adentro trae el error.
async function descargar(direccion: string) {
  const respuesta = await llamar(direccion)
  if (!respuesta.ok) throw new Error(await motivoDelRechazo(respuesta))
  const disposicion = respuesta.headers.get('Content-Disposition') ?? ''
  const nombre = /filename="([^"]+)"/.exec(disposicion)?.[1] ?? 'krishna'
  const enlace = document.createElement('a')
  enlace.href = URL.createObjectURL(await respuesta.blob())
  enlace.download = nombre
  enlace.click()
  URL.revokeObjectURL(enlace.href)
}

// Las planillas que el servicio sabe armar (RF13).
export type FormatoDePlanilla = 'xlsx' | 'csv'

export const api = {
  // Quien esta adentro. Sin sesion responde 401, y eso no es un error: es el inicio.
  sesion: () => pedir<Sesion>('api/sesion'),

  // Entrar va sin llamar(): un 401 aqui es una contraseña equivocada, no una sesion
  // que se acabo.
  // Quien configuro la app de autenticacion entra en dos pasos: sin codigo, el servicio
  // responde que falta, y la pantalla lo pide y vuelve a mandar todo junto.
  async entrar(usuario: string, clave: string, codigo?: string): Promise<Sesion | FaltaCodigo> {
    const respuesta = await fetch('api/sesion', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ usuario, clave, codigo }),
    }).catch(() => {
      throw new Error(SIN_RED)
    })
    if (!respuesta.ok) throw new RechazoDelServicio(await motivoDelRechazo(respuesta), respuesta.status)
    return respuesta.json()
  },

  salir: () => escribir('DELETE', 'api/sesion'),

  // La contraseña con un enlace que llega al correo. Las tres primeras van sin sesion:
  // las usa justo quien no puede entrar. El token va en el cuerpo y no en la direccion,
  // que queda anotada en los registros de nginx.
  pedirEnlace: (usuario: string) => enviar<unknown>('api/clave/olvido', { usuario }),
  revisarEnlace: (token: string) => enviar<EnlaceDeClave>('api/clave/enlace', { token }),
  // El enlace va en dos pasos: primero el codigo de la app, despues la contraseña.
  confirmarCodigo: (token: string, codigo: string) => enviar<unknown>('api/clave/codigo', { token, codigo }),
  ponerClave: (token: string, clave: string) => enviar<{ usuario: string }>('api/clave/nueva', { token, clave }),
  // Quien esta adentro pide que le llegue el enlace a su correo, para cambiar la suya.
  cambiarMiClave: () => enviar<{ correo: string; vence_en: string }>('api/clave/cambio'),

  // Los meses de un indicador. Se piden cuando se abre ese indicador, no todos al empezar.
  medicionesDe: (codigo: string) =>
    pedir<Resumen[]>(`api/mediciones?codigo=${encodeURIComponent(codigo)}`),
  indicadores: () => pedir<IndicadorDelCatalogo[]>('api/indicadores'),
  ficha: (id: number) => pedir<Medicion>(`api/mediciones/${id}`),
  historial: (id: number) => pedir<Version[]>(`api/mediciones/${id}/historial`),
  linaje: (id: number) => pedir<Linaje>(`api/mediciones/${id}/linaje`),
  carga: (id: number) => pedir<Carga>(`api/mediciones/${id}/carga`),

  libros: () => pedir<LibroGuardado[]>('api/libros'),
  libro: (id: number) => pedir<DetalleDeLibro>(`api/libros/${id}`),

  // Subir un libro responde apenas queda guardado; procesarlo es despues, en el
  // servicio. Un rechazo aqui es de los que no dejan nada: repetido, sin mes, de un
  // establecimiento desconocido.
  async subirLibro(archivo: File): Promise<LibroRecibido> {
    const sobre = new FormData()
    sobre.append('archivo', archivo)
    const respuesta = await llamar('api/libros', { method: 'POST', body: sobre })
    if (!respuesta.ok) throw new Error(await motivoDelRechazo(respuesta))
    return respuesta.json()
  },

  async reintentarLibro(id: number): Promise<void> {
    const respuesta = await llamar(`api/libros/${id}/reintentar`, { method: 'POST' })
    if (!respuesta.ok) throw new Error(await motivoDelRechazo(respuesta))
  },

  // Archivar no borra nada; eliminar si, y solo lo archivado.
  archivarLibro: (id: number) => escribir('POST', `api/libros/${id}/archivar`),
  archivarTodos: () => escribir('POST', 'api/libros/archivar-todos'),
  sacarDelArchivo: (id: number) => escribir('POST', `api/libros/${id}/sacar-del-archivo`),
  eliminarLibro: (id: number) => escribir('DELETE', `api/libros/${id}`),
  eliminarArchivados: () => escribir('DELETE', 'api/libros/archivados'),

  establecimientos: () => pedir<Establecimiento[]>('api/establecimientos'),
  metas: (establecimiento: number) =>
    pedir<IndicadorConSuMeta[]>(`api/establecimientos/${establecimiento}/metas`),
  historialDeMeta: (establecimiento: number, codigo: string, anio: number) =>
    pedir<MetaDelHistorial[]>(
      `api/establecimientos/${establecimiento}/metas/${encodeURIComponent(codigo)}?anio=${anio}`,
    ),

  async ponerMeta(establecimiento: number, codigo: string, pedido: MetaPedida): Promise<void> {
    const respuesta = await llamar(
      `api/establecimientos/${establecimiento}/metas/${encodeURIComponent(codigo)}`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(pedido),
      },
    )
    if (!respuesta.ok) {
      throw new RechazoDelServicio(await motivoDelRechazo(respuesta), respuesta.status)
    }
  },

  plantillas: (establecimiento: number, anio: number) =>
    pedir<IndicadorDePlantilla[]>(`api/establecimientos/${establecimiento}/plantillas?anio=${anio}`),
  indice: (establecimiento: number, anio: number) =>
    pedir<IndiceDelAnio>(`api/establecimientos/${establecimiento}/indice?anio=${anio}`),
  sintesis: (establecimiento: number) => pedir<CuadroSintesis>(`api/establecimientos/${establecimiento}/sintesis`),
  estadoDelCorte: (establecimiento: number) =>
    pedir<EstadoDelCorte>(`api/establecimientos/${establecimiento}/estado-del-corte`),

  // La bitacora de auditoria: los filtros y la pagina van en la direccion.
  bitacora(filtros: FiltrosDeLaBitacora, antesDe?: number) {
    const parametros = new URLSearchParams()
    for (const [clave, valor] of Object.entries(filtros)) if (valor) parametros.set(clave, valor)
    if (antesDe !== undefined) parametros.set('antes_de', String(antesDe))
    return pedir<Bitacora>(`api/auditoria?${parametros}`)
  },
  integridadDeLaBitacora: () => pedir<IntegridadDeLaBitacora>('api/auditoria/integridad'),

  // Exportar el cuadro sintesis o el detalle de un indicador. El servicio anota cada
  // exportacion en la bitacora (RN9).
  exportarSintesis: (establecimiento: number, formato: FormatoDePlanilla) =>
    descargar(`api/establecimientos/${establecimiento}/sintesis/exportar?formato=${formato}`),
  exportarIndicador: (codigo: string, establecimiento: number, formato: FormatoDePlanilla) =>
    descargar(
      `api/indicadores/${encodeURIComponent(codigo)}/exportar?establecimiento=${establecimiento}&formato=${formato}`,
    ),

  plantillaDeLaMedicion: (id: number) => pedir<OrigenDePlantilla>(`api/mediciones/${id}/plantilla`),

  async anotarPlantilla(establecimiento: number, codigo: string, pedido: AnotacionPedida): Promise<void> {
    const respuesta = await llamar(
      `api/establecimientos/${establecimiento}/plantillas/${encodeURIComponent(codigo)}`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(pedido),
      },
    )
    if (!respuesta.ok) {
      throw new RechazoDelServicio(await motivoDelRechazo(respuesta), respuesta.status)
    }
  },

  poblacion: (establecimiento: number, anio: number) =>
    pedir<PoblacionDelAnio>(`api/establecimientos/${establecimiento}/poblacion?anio=${anio}`),

  async ponerPoblacion(establecimiento: number, pedido: PoblacionPedida): Promise<void> {
    const respuesta = await llamar(`api/establecimientos/${establecimiento}/poblacion`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(pedido),
    })
    if (!respuesta.ok) {
      throw new RechazoDelServicio(await motivoDelRechazo(respuesta), respuesta.status)
    }
  },

  async ponerPoblacionTotal(establecimiento: number, pedido: PoblacionTotalPedida): Promise<void> {
    const respuesta = await llamar(`api/establecimientos/${establecimiento}/poblacion-total`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(pedido),
    })
    if (!respuesta.ok) {
      throw new RechazoDelServicio(await motivoDelRechazo(respuesta), respuesta.status)
    }
  },

  // Cerrar un corte deja fija la ficha de cada indicador. Cerrarlo de nuevo pide motivo y
  // el cierre que se veia, para no pisar uno que otra persona hizo mientras tanto.
  async cerrarCorte(
    establecimiento: number,
    anio: number,
    corte: number,
    pedido: { motivo: string | null; en_lugar_de: number | null },
  ): Promise<void> {
    const respuesta = await llamar(`api/establecimientos/${establecimiento}/indice/${anio}/cortes/${corte}/cierre`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(pedido),
    })
    if (!respuesta.ok) {
      throw new RechazoDelServicio(await motivoDelRechazo(respuesta), respuesta.status)
    }
  },

  comparacion: (establecimiento: number, anio: number, con: number) =>
    pedir<ComparacionDeIndices>(`api/establecimientos/${establecimiento}/indice/${anio}/comparacion?con=${con}`),

  proyeccion: (establecimiento: number) =>
    pedir<ProyeccionDelAnio>(`api/establecimientos/${establecimiento}/proyeccion`),

  // Los compromisos de gestion y las observaciones. Con codigo, los de ese indicador.
  compromisos: (establecimiento: number, codigo?: string) =>
    pedir<Compromiso[]>(
      `api/establecimientos/${establecimiento}/compromisos` +
        (codigo ? `?codigo=${encodeURIComponent(codigo)}` : ''),
    ),

  async anotarCompromiso(establecimiento: number, pedido: CompromisoPedido): Promise<void> {
    const respuesta = await llamar(`api/establecimientos/${establecimiento}/compromisos`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(pedido),
    })
    if (!respuesta.ok) {
      throw new RechazoDelServicio(await motivoDelRechazo(respuesta), respuesta.status)
    }
  },

  async seguirCompromiso(id: number, estado: EstadoDelCompromiso, nota: string | null): Promise<void> {
    const respuesta = await llamar(`api/compromisos/${id}/seguimiento`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ estado, nota }),
    })
    if (!respuesta.ok) {
      throw new RechazoDelServicio(await motivoDelRechazo(respuesta), respuesta.status)
    }
  },

  cierresDelCorte: (establecimiento: number, anio: number, corte: number) =>
    pedir<CierreGuardado[]>(`api/establecimientos/${establecimiento}/indice/${anio}/cortes/${corte}/cierres`),

  // Vuelve a calcular una carga desde el mismo libro, con el motivo que se anota. Responde
  // las mediciones que salieron; si el servicio lo rechaza, su motivo tal cual, o el
  // codigo en palabras si no dio ninguno.
  async recalcular(cargaId: number, motivo: string): Promise<Recalculo> {
    const respuesta = await llamar(`api/cargas/${cargaId}/recalcular`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ motivo }),
    })
    const contenido = await respuesta.json().catch(() => null)
    if (!respuesta.ok) {
      throw new Error(contenido?.detail ?? enPalabras(respuesta.status))
    }
    return contenido as Recalculo
  },
}
