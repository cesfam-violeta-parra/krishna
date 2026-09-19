import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import CargarLibro from './CargarLibro'
import Catalogo from './Catalogo'
import Evolucion from './Evolucion'
import { MESES, dosDecimales } from './formatos'
import PanelLateral from './PanelLateral'
import type { Vista } from './PanelLateral'

// Lo que responde el servicio en /mediciones.
type Resumen = {
  id: number
  codigo: string
  familia: string
  enunciado: string
  establecimiento: string
  anio: number
  mes: number
  corte: number
  valor: number | null
  no_calculable: boolean
}

// Lo que responde el servicio en /mediciones/{id}. La familia no viene en la ficha:
// se toma de la lista.
type Medicion = Omit<Resumen, 'familia'> & {
  version_definicion: number
  numerador: number | null
  denominador: number | null
  causa_no_calculable: string | null
  calculado_en: string
  advertencia: string | null
  numerador_descripcion: string | null
  denominador_descripcion: string | null
  fuente_denominador: string | null
  anio_poblacion: number | null
  reemplaza_a: number | null
  motivo_reemplazo: string | null
  reemplazada_por: number | null
}

// Lo que responde el servicio en /mediciones/{id}/historial: una fila por version.
type Version = {
  id: number
  calculado_en: string
  valor: number | null
  no_calculable: boolean
  motivo_reemplazo: string | null
  vigente: boolean
}

// Lo que responde el servicio en /mediciones/{id}/linaje.
type Casilla = {
  hoja: string
  seccion: string
  celda: string
  etiqueta_fila: string
  encabezado: Record<string, string>
  niveles: string[]
  valor: number | null
}

type Linaje = {
  medicion: number
  total: number
  casillas: Casilla[]
}

// Lo que responde el servicio en /mediciones/{id}/carga.
type Observacion = {
  hoja: string
  seccion: string
  celda: string
  etiqueta_fila: string
  severidad: 'bloqueante' | 'advertencia'
  mensaje: string
  valor_encontrado: string | null
}

type Carga = {
  medicion: number
  id: number
  cargado_en: string
  cargado_por: string
  estado: 'recibida' | 'validada' | 'en_cuarentena'
  anio: number
  mes: number
  observaciones: Observacion[]
}

// Lo que responde el servicio en POST /cargas/{id}/recalcular. Una seccion en
// cuarentena no se recalcula: esa viene con medicion en null.
type Recalculo = {
  carga: number
  motivo: string
  mediciones: { codigo: string; medicion: number | null; resumen: string }[]
}


const entero = new Intl.NumberFormat('es-CL')
const fechaYHora = new Intl.DateTimeFormat('es-CL', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'America/Santiago',
})

// Lo que significa el estado de una carga, dicho para quien mira la ficha.
const ESTADOS_DE_CARGA: Record<Carga['estado'], string> = {
  validada: 'Validada: el libro paso la revision sin observaciones bloqueantes',
  en_cuarentena: 'En cuarentena: el libro tiene observaciones bloqueantes',
  recibida: 'Sin validar: se cargo antes de que existiera la revision',
}

// El encabezado de la columna de una casilla, en el orden del formato. Se omite el
// grupo cuando se llama asi, porque repite lo mismo en toda la seccion.
function columnaDe(casilla: Casilla) {
  return casilla.niveles
    .filter((nivel) => nivel !== 'grupo')
    .map((nivel) => casilla.encabezado[nivel])
    .filter(Boolean)
    .join(' · ')
}

// La medicion que pide la direccion del navegador, si la trae.
function medicionDeLaDireccion(): number | null {
  const encontrado = /^#\/medicion\/(\d+)$/.exec(window.location.hash)
  return encontrado === null ? null : Number(encontrado[1])
}

// Copiar al portapapeles, y decir si se pudo. El portapapeles moderno no siempre esta:
// el navegador solo lo entrega en sitios seguros, y parra todavia anda en http. Aunque
// este, puede negarse, por ejemplo si la pestana no tiene el foco. Por eso hay segundo
// intento con el metodo antiguo, que funciona en cualquier parte.
async function copiarAlPortapapeles(texto: string) {
  try {
    if (navigator.clipboard !== undefined) {
      await navigator.clipboard.writeText(texto)
      return true
    }
  } catch {
    /* Lo nego: se intenta a la antigua. */
  }

  const caja = document.createElement('textarea')
  caja.value = texto
  caja.style.position = 'fixed'
  caja.style.opacity = '0'
  document.body.append(caja)
  caja.select()
  const copiado = document.execCommand('copy')
  caja.remove()
  return copiado
}

function pedir(direccion: string) {
  return fetch(direccion).then((respuesta) => {
    if (!respuesta.ok) throw new Error(`el servicio respondio ${respuesta.status}`)
    return respuesta.json()
  })
}

export default function App() {
  const [lista, setLista] = useState<Resumen[]>([])
  // La direccion manda al abrir: asi un enlace compartido llega a su medicion.
  const [elegida, setElegida] = useState<number | null>(medicionDeLaDireccion)
  const [medicion, setMedicion] = useState<Medicion | null>(null)
  const [historial, setHistorial] = useState<Version[]>([])
  const [linaje, setLinaje] = useState<Linaje | null>(null)
  const [carga, setCarga] = useState<Carga | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [vista, setVista] = useState<Vista>('mes')
  // La familia y el indicador que se estan recorriendo en el dashboard.
  const [familiaAbierta, setFamiliaAbierta] = useState<string | null>(null)
  const [codigoAbierto, setCodigoAbierto] = useState<string | null>(null)
  // La cifra esta a la vista o se fue de pantalla al bajar por la ficha.
  const [cifraALaVista, setCifraALaVista] = useState(true)
  const [copiado, setCopiado] = useState<'si' | 'no' | null>(null)
  // El panel que pide el motivo antes de recalcular (RN3).
  const [pidiendoMotivo, setPidiendoMotivo] = useState(false)
  const [motivo, setMotivo] = useState('')
  const [enviandoRecalculo, setEnviandoRecalculo] = useState(false)
  const [errorRecalculo, setErrorRecalculo] = useState<string | null>(null)
  const panelDeRecalculo = useRef<HTMLDivElement>(null)
  const filaDelValor = useRef<HTMLDivElement>(null)

  // Al abrirse: la lista de mediciones vigentes, y se elige la mas reciente.
  useEffect(() => {
    pedir('/api/mediciones')
      .then((mediciones: Resumen[]) => {
        setLista(mediciones)
        // Si la direccion no pidio ninguna, se abre la mas reciente.
        if (mediciones.length > 0) setElegida((antes) => antes ?? mediciones[0].id)
      })
      .catch((e) => setError(e.message))
  }, [])

  // Cada vez que se elige otra medicion: traer su ficha y su historial. Mientras
  // llegan se sigue viendo la anterior, para que la pagina no salte al comienzo.
  // Si se elige otra antes de que el servicio responda, la respuesta vieja se ignora.
  useEffect(() => {
    if (elegida === null) return
    let vigente = true
    pedir(`/api/mediciones/${elegida}`)
      .then((m: Medicion) => {
        if (vigente) setMedicion(m)
      })
      .catch((e) => {
        if (vigente) setError(e.message)
      })
    pedir(`/api/mediciones/${elegida}/historial`)
      .then((h: Version[]) => {
        if (vigente) setHistorial(h)
      })
      .catch((e) => {
        if (vigente) setError(e.message)
      })

    pedir(`/api/mediciones/${elegida}/carga`)
      .then((c: Carga) => {
        if (vigente) setCarga(c)
      })
      .catch((e) => {
        if (vigente) setError(e.message)
      })
    return () => {
      vigente = false
    }
  }, [elegida])

  // La direccion lleva la medicion que se esta mirando. Sirve para dos cosas: compartir
  // el enlace de una cifra, y que el boton de atras del navegador vuelva a la anterior.
  useEffect(() => {
    // La direccion nombra al mes. En los otros pisos no hay nada que compartir todavia.
    if (elegida === null || vista !== 'mes') return
    const direccion = `#/medicion/${elegida}`
    if (window.location.hash === direccion) return
    if (window.location.hash === '') window.history.replaceState(null, '', direccion)
    else window.history.pushState(null, '', direccion)
  }, [elegida, vista])

  // Atras y adelante del navegador: la direccion manda de vuelta.
  useEffect(() => {
    function alVolver() {
      const pedida = medicionDeLaDireccion()
      if (pedida === null) return
      setElegida(pedida)
      setVista('mes')
    }
    window.addEventListener('popstate', alVolver)
    return () => window.removeEventListener('popstate', alVolver)
  }, [])

  // La ficha es larga: al bajar a mirar las casillas, la cifra queda arriba y se pierde
  // de vista. Cuando eso pasa, la barra la muestra, porque la barra si acompana.
  // Cuenta la vista, no solo si hay medicion: al ir a la portada la fila del valor se
  // desmonta, y al volver es otra. Si el observador se quedara mirando la vieja, la
  // cifra se quedaria pegada en la barra para siempre.
  const hayFicha = vista === 'mes' && medicion !== null
  useEffect(() => {
    const fila = filaDelValor.current
    if (fila === null) return
    const observador = new IntersectionObserver(
      ([entrada]) => setCifraALaVista(entrada.isIntersecting),
      // La barra tapa los primeros pixeles: la cifra se considera perdida cuando pasa
      // por debajo de ella, no cuando toca el borde de la ventana.
      { rootMargin: '-60px 0px 0px 0px' },
    )
    observador.observe(fila)
    return () => observador.disconnect()
  }, [hayFicha])

  // El panel del motivo se cierra al hacer clic afuera o con Escape.
  useEffect(() => {
    if (!pidiendoMotivo) return
    function alPresionar(evento: PointerEvent) {
      if (!panelDeRecalculo.current?.contains(evento.target as Node)) setPidiendoMotivo(false)
    }
    function alTeclear(evento: KeyboardEvent) {
      if (evento.key === 'Escape') setPidiendoMotivo(false)
    }
    document.addEventListener('pointerdown', alPresionar)
    document.addEventListener('keydown', alTeclear)
    return () => {
      document.removeEventListener('pointerdown', alPresionar)
      document.removeEventListener('keydown', alTeclear)
    }
  }, [pidiendoMotivo])

  // Despues de cargar un libro, la lista tiene que traer la medicion recien calculada.
  function recargarLista() {
    pedir('/api/mediciones')
      .then(setLista)
      .catch((e) => setError(e.message))
  }

  function verCasillas() {
    pedir(`/api/mediciones/${elegida}/linaje`)
      .then(setLinaje)
      .catch((e) => setError(e.message))
  }

  // Los meses vigentes del mismo indicador, del mas antiguo al mas nuevo.
  const evolucion = medicion
    ? lista.filter((m) => m.codigo === medicion.codigo).sort((a, b) => a.anio - b.anio || a.mes - b.mes)
    : []
  const familia = medicion ? lista.find((m) => m.codigo === medicion.codigo)?.familia : undefined

  // Las casillas y el historial se muestran solo si son de la medicion en pantalla.
  const linajeEnPantalla = linaje !== null && linaje.medicion === medicion?.id ? linaje : null
  const historialEnPantalla = historial.some((v) => v.id === medicion?.id) ? historial : []
  
  const cargaEnPantalla = carga !== null && carga.medicion === medicion?.id ? carga : null

  // Los meses de al lado, para saltar sin abrir el arbol. evolucion va del mas antiguo
  // al mas nuevo, asi que el anterior es el de atras en la lista.
  const posicion = evolucion.findIndex((m) => m.id === elegida)
  const mesAnterior = posicion > 0 ? evolucion[posicion - 1] : null
  const mesSiguiente = posicion !== -1 && posicion < evolucion.length - 1 ? evolucion[posicion + 1] : null

  const establecimiento = lista[0]?.establecimiento ?? 'Sin mediciones todavia'

  function irAIndicadores() {
    setFamiliaAbierta(null)
    setCodigoAbierto(null)
    setVista('indicadores')
  }

  function irAFamilia(nombre: string) {
    setFamiliaAbierta(nombre)
    setCodigoAbierto(null)
    setVista('familia')
  }

  // El indicador: su definicion, su evolucion y sus meses. La familia se saca de la
  // lista, porque se puede llegar aqui desde el arbol sin pasar por la familia.
  //
  // Ademas se elige su medicion mas reciente aunque no se muestre la ficha: de ahi
  // salen la formula y la version de la definicion que van arriba.
  function irAIndicador(codigo: string) {
    const suyas = lista.filter((m) => m.codigo === codigo)
    setFamiliaAbierta(suyas[0]?.familia ?? familiaAbierta)
    setCodigoAbierto(codigo)
    if (suyas.length > 0) setElegida(suyas[0].id)
    setVista('indicador')
  }

  function irAMes(id: number) {
    setElegida(id)
    setVista('mes')
  }

  function nombreDelMes(m: Resumen) {
    return `${MESES[m.mes - 1]} ${m.anio}`
  }

  // El aviso dura dos segundos y dice la verdad: si no se pudo copiar, lo dice.
  function copiarEnlace() {
    copiarAlPortapapeles(window.location.href).then((pudo) => {
      setCopiado(pudo ? 'si' : 'no')
      setTimeout(() => setCopiado(null), 2000)
    })
  }

  // Recalcular no pisa nada: crea una medicion nueva que reemplaza a la vigente y deja
  // el motivo anotado (RN3). Por eso hay que ir a la nueva cuando el servicio responde.
  function recalcular(evento: FormEvent) {
    evento.preventDefault()
    if (cargaEnPantalla === null || motivo.trim() === '') return

    setEnviandoRecalculo(true)
    setErrorRecalculo(null)
    fetch(`/api/cargas/${cargaEnPantalla.id}/recalcular`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ motivo: motivo.trim() }),
    })
      .then(async (respuesta) => {
        const contenido = await respuesta.json().catch(() => null)
        if (!respuesta.ok) {
          throw new Error(contenido?.detail ?? `el servicio respondio ${respuesta.status}`)
        }
        return contenido as Recalculo
      })
      .then((resultado) => {
        setPidiendoMotivo(false)
        setMotivo('')
        recargarLista()
        const nueva = resultado.mediciones.find((m) => m.codigo === medicion?.codigo)
        if (nueva?.medicion != null) setElegida(nueva.medicion)
      })
      .catch((e) => setErrorRecalculo(e.message))
      .finally(() => setEnviandoRecalculo(false))
  }

  function irAlLibro() {
    document.getElementById('libro-de-origen')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const sumaCasillas = linajeEnPantalla?.casillas.reduce((suma, c) => suma + (c.valor ?? 0), 0) ?? 0

  return (
    <div className="app">
      <PanelLateral
        entradas={lista}
        elegida={elegida}
        alElegir={irAMes}
        vista={vista}
        alCambiarVista={(cual) => {
          if (cual === 'indicadores') irAIndicadores()
          else setVista(cual)
        }}
        familiaAbierta={familiaAbierta}
        alAbrirFamilia={irAFamilia}
        codigoAbierto={codigoAbierto}
        alAbrirIndicador={irAIndicador}
      />

      <div>
        <header className="barra">
          <div className="barra-izquierda">
            {vista === 'carga' && (
              <div className="ubicacion">
                <nav aria-label="Ubicacion">
                  <ol className="migas">
                    <li aria-current="page">Cargar libro</li>
                  </ol>
                </nav>
                <div className="contexto">Serie A · libros del CESFAM</div>
              </div>
            )}
            {(vista === 'indicadores' || vista === 'familia' || vista === 'indicador') && (
              <div className="ubicacion">
                <nav aria-label="Ubicacion">
                  <ol className="migas">
                    {vista === 'indicadores' ? (
                      <li aria-current="page">Indicadores</li>
                    ) : (
                      <li>
                        <button className="miga" onClick={irAIndicadores}>Indicadores</button>
                      </li>
                    )}
                    {familiaAbierta && vista === 'familia' && <li aria-current="page">{familiaAbierta}</li>}
                    {familiaAbierta && vista === 'indicador' && (
                      <li>
                        <button className="miga" onClick={() => irAFamilia(familiaAbierta)}>{familiaAbierta}</button>
                      </li>
                    )}
                    {vista === 'indicador' && <li aria-current="page">{codigoAbierto}</li>}
                  </ol>
                </nav>
                <div className="contexto">{establecimiento}</div>
              </div>
            )}
            {vista === 'mes' && medicion && (
              <>
                <div className="ubicacion">
                  <nav aria-label="Ubicacion">
                    <ol className="migas">
                      <li>
                        <button className="miga" onClick={irAIndicadores}>Indicadores</button>
                      </li>
                      {familia && (
                        <li>
                          <button className="miga" onClick={() => irAFamilia(familia)}>{familia}</button>
                        </li>
                      )}
                      <li>
                        <button className="miga" onClick={() => irAIndicador(medicion.codigo)}>
                          {medicion.codigo}
                        </button>
                      </li>
                      <li aria-current="page">{MESES[medicion.mes - 1]} {medicion.anio}</li>
                    </ol>
                  </nav>
                  <div className="contexto">{medicion.establecimiento} · corte {medicion.corte}</div>
                </div>

                <div className="salto-mes">
                  <button
                    className="boton-icono"
                    onClick={() => mesAnterior && setElegida(mesAnterior.id)}
                    disabled={mesAnterior === null}
                    title={mesAnterior === null ? 'No hay un mes anterior' : `Ir a ${nombreDelMes(mesAnterior)}`}
                    aria-label={mesAnterior === null ? 'No hay un mes anterior' : `Ir a ${nombreDelMes(mesAnterior)}`}
                  >
                    ‹
                  </button>
                  <button
                    className="boton-icono"
                    onClick={() => mesSiguiente && setElegida(mesSiguiente.id)}
                    disabled={mesSiguiente === null}
                    title={mesSiguiente === null ? 'No hay un mes siguiente' : `Ir a ${nombreDelMes(mesSiguiente)}`}
                    aria-label={mesSiguiente === null ? 'No hay un mes siguiente' : `Ir a ${nombreDelMes(mesSiguiente)}`}
                  >
                    ›
                  </button>
                </div>

                {/* La cifra aparece aqui recien cuando se fue de pantalla. */}
                {!cifraALaVista && (
                  <div className="cifra-barra">
                    {medicion.no_calculable ? (
                      <span className="chip sin-dato">
                        <span className="glifo" aria-hidden="true">○</span>
                        No calculable
                      </span>
                    ) : (
                      <>
                        <span className="cifra">{dosDecimales.format(medicion.valor ?? 0)}</span>
                        <span className="cifra-barra-rotulo">valor del mes</span>
                      </>
                    )}
                  </div>
                )}
              </>
            )}
          </div>

          {/* A la derecha van las acciones. Es el lugar donde entra el usuario y el
              cerrar sesion cuando llegue el acceso por rol. */}
          <div className="barra-derecha">
            {vista === 'mes' && medicion && (
              <>
                <button className="boton-barra" onClick={copiarEnlace} title="Copiar la direccion de esta medicion">
                  {copiado === null && 'Copiar enlace'}
                  {copiado === 'si' && 'Enlace copiado'}
                  {copiado === 'no' && 'No se pudo copiar'}
                </button>
                <button
                  className="boton-barra"
                  onClick={irAlLibro}
                  disabled={cargaEnPantalla === null}
                  title={cargaEnPantalla === null ? 'Esta medicion no tiene libro a la vista' : 'Bajar al libro del que salio'}
                >
                  Libro de origen
                </button>

                <div className="accion-con-panel" ref={panelDeRecalculo}>
                  <button
                    className="boton-barra"
                    aria-expanded={pidiendoMotivo}
                    disabled={cargaEnPantalla === null}
                    onClick={() => {
                      setPidiendoMotivo(!pidiendoMotivo)
                      setErrorRecalculo(null)
                    }}
                    title={
                      cargaEnPantalla === null
                        ? 'Esta medicion no tiene libro a la vista'
                        : 'Volver a calcular esta medicion desde el mismo libro'
                    }
                  >
                    Recalcular
                  </button>

                  {pidiendoMotivo && (
                    <form className="panel-motivo" onSubmit={recalcular}>
                      <label htmlFor="motivo-del-recalculo">¿Por que se recalcula?</label>
                      <p className="panel-nota">
                        Se vuelve a calcular desde el mismo libro, sin leerlo de nuevo. La medicion de
                        ahora no se borra: queda en el historial con este motivo al lado.
                      </p>
                      <input
                        id="motivo-del-recalculo"
                        value={motivo}
                        onChange={(evento) => setMotivo(evento.target.value)}
                        placeholder="Llego la poblacion inscrita validada"
                      />
                      {errorRecalculo && <p className="panel-error">No se pudo recalcular: {errorRecalculo}</p>}
                      <div className="panel-botones">
                        <button type="button" className="boton-barra" onClick={() => setPidiendoMotivo(false)}>
                          Cancelar
                        </button>
                        <button type="submit" className="boton" disabled={motivo.trim() === '' || enviandoRecalculo}>
                          {enviandoRecalculo ? 'Recalculando...' : 'Recalcular'}
                        </button>
                      </div>
                    </form>
                  )}
                </div>
              </>
            )}
            <span
              className="aviso-prueba"
              title="Los libros cargados son sinteticos: prueban que el flujo funciona, no que la cifra sea la del establecimiento"
            >
              Datos de prueba
            </span>
          </div>
        </header>

        <main className="contenido">
          {error && <div className="tarjeta error">No se pudo cargar: {error}</div>}
          {vista === 'carga' && <CargarLibro alCargar={recargarLista} />}
          {(vista === 'indicadores' || vista === 'familia') && (
            <Catalogo
              entradas={lista}
              familia={vista === 'indicadores' ? null : familiaAbierta}
              codigo={null}
              alAbrirFamilia={irAFamilia}
              alAbrirIndicador={irAIndicador}
              alAbrirMes={irAMes}
            />
          )}
          {vista === 'indicador' && codigoAbierto && (
            <>
              <section className="tarjeta" aria-labelledby="titulo-indicador">
                <h1 className="titulo" id="titulo-indicador">
                  {codigoAbierto} · {lista.find((m) => m.codigo === codigoAbierto)?.enunciado}
                </h1>
                {/* La formula y la version salen de la medicion mas reciente, que se
                    pide al entrar aqui. Mientras llega, la pantalla ya sirve. */}
                {medicion?.codigo === codigoAbierto && (
                  <>
                    <p className="subtitulo">
                      Definicion version {medicion.version_definicion} · familia {familiaAbierta}
                    </p>
                    <dl className="procedencia">
                      <div>
                        <dt>Formula</dt>
                        <dd>
                          {medicion.numerador_descripcion} ÷ {medicion.denominador_descripcion}
                        </dd>
                      </div>
                      <div>
                        <dt>Denominador</dt>
                        <dd>
                          {medicion.denominador_descripcion} del ano anterior · {medicion.fuente_denominador}
                        </dd>
                      </div>
                    </dl>
                    {medicion.advertencia && <div className="nota">{medicion.advertencia}</div>}
                  </>
                )}
                <p className="pie">
                  Cada mes se calcula por separado, sin acumular. Entra a un mes para ver su cifra,
                  sus casillas de origen y el libro del que salio.
                </p>
              </section>

              {evolucion.length > 1 && (
                <Evolucion codigo={codigoAbierto} meses={evolucion} elegida={elegida} alElegir={irAMes} />
              )}

              <Catalogo
                entradas={lista}
                familia={familiaAbierta}
                codigo={codigoAbierto}
                alAbrirFamilia={irAFamilia}
                alAbrirIndicador={irAIndicador}
                alAbrirMes={irAMes}
              />
            </>
          )}

          {vista === 'mes' && !error && medicion === null && <p className="cargando">Cargando...</p>}

          {vista === 'mes' && medicion && (
            <>
              {medicion.reemplazada_por !== null && (
                <div className="nota">
                  Estas viendo una version anterior de esta medicion. La vigente esta marcada en el historial.
                </div>
              )}

              <section className="tarjeta" aria-labelledby="titulo-medicion">
                <h1 className="titulo" id="titulo-medicion">{medicion.codigo} · {medicion.enunciado}</h1>
                <p className="subtitulo">
                  Definicion version {medicion.version_definicion} · calculada el {fechaYHora.format(new Date(medicion.calculado_en))}
                </p>

                {medicion.no_calculable ? (
                  <div className="valor-fila" ref={filaDelValor}>
                    <span className="chip sin-dato">
                      <span className="glifo" aria-hidden="true">○</span>
                      No calculable
                    </span>
                    <p className="causa">{medicion.causa_no_calculable}</p>
                  </div>
                ) : (
                  <div className="valor-fila" ref={filaDelValor}>
                    <span className="valor cifra">{dosDecimales.format(medicion.valor ?? 0)}</span>
                    <span className="fraccion cifra">
                      {entero.format(medicion.numerador ?? 0)}
                      <span className="barra-div">/</span>
                      {entero.format(medicion.denominador ?? 0)}
                    </span>
                    <span className="chip neutro">Valor del mes</span>
                  </div>
                )}

                <dl className="procedencia">
                  <div>
                    <dt>Numerador</dt>
                    <dd>{medicion.numerador_descripcion} · <span className="cifra">{entero.format(medicion.numerador ?? 0)}</span></dd>
                  </div>
                  {!medicion.no_calculable && (
                    <div>
                      <dt>Denominador</dt>
                      <dd>
                        {medicion.denominador_descripcion} {medicion.anio_poblacion} ·{' '}
                        <span className="cifra">{entero.format(medicion.denominador ?? 0)}</span> · {medicion.fuente_denominador}
                      </dd>
                    </div>
                  )}
                </dl>

                {medicion.advertencia && <div className="nota">{medicion.advertencia}</div>}
                {!medicion.no_calculable && (
                  <p className="pie">
                    Es el valor de un solo mes. La evaluacion por corte acumula los meses y todavia no esta implementada.
                  </p>
                )}
              </section>

              <section className="tarjeta" aria-labelledby="titulo-recorrido">
                <h2 className="titulo-seccion" id="titulo-recorrido">De donde sale</h2>
                <div className="recorrido">
                  <div className="bloque">
                    <div className="bloque-rotulo">Cifra publicada</div>
                    <div className="bloque-cifra cifra">
                      {medicion.no_calculable ? 'No calculable' : dosDecimales.format(medicion.valor ?? 0)}
                    </div>
                  </div>
                  <div className="flecha" aria-hidden="true">↓</div>
                  <div className="bloque">
                    <div className="bloque-rotulo">Formula</div>
                    <div className="formula">
                      {medicion.numerador_descripcion} ÷ {medicion.denominador_descripcion}
                    </div>
                  </div>
                  <div className="flecha" aria-hidden="true">↓</div>
                  <div className="bloque">
                    <div className="bloque-rotulo">Casillas de origen del numerador</div>
                    {linajeEnPantalla === null ? (
                      <button className="boton" onClick={verCasillas}>Ver las casillas</button>
                    ) : (
                      <>
                        <p className="casillas-resumen">
                          <span className="cifra">{entero.format(linajeEnPantalla.total)}</span> casillas, que suman{' '}
                          <span className="cifra">{entero.format(sumaCasillas)}</span>
                        </p>
                        <div className="tabla-envoltura">
                          <table className="tabla">
                            <thead>
                              <tr>
                                <th>Celda</th>
                                <th>Hoja y seccion</th>
                                <th>Fila</th>
                                <th>Columna</th>
                                <th className="numero">Valor</th>
                              </tr>
                            </thead>
                            <tbody>
                              {linajeEnPantalla.casillas.map((casilla) => (
                                <tr key={`${casilla.hoja}-${casilla.celda}`}>
                                  <td>{casilla.celda}</td>
                                  <td>{casilla.hoja} · {casilla.seccion}</td>
                                  <td>{casilla.etiqueta_fila}</td>
                                  <td>{columnaDe(casilla)}</td>
                                  <td className="numero">{casilla.valor}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </>
                    )}
                  </div>
                  {cargaEnPantalla && (
                    <>
                      <div className="flecha" aria-hidden="true">↓</div>
                      <div className="bloque" id="libro-de-origen">
                        <div className="bloque-rotulo">Libro de origen</div>
                        <p className="casillas-resumen">
                          Carga {cargaEnPantalla.id} · {MESES[cargaEnPantalla.mes - 1]} {cargaEnPantalla.anio} ·
                          cargada el {fechaYHora.format(new Date(cargaEnPantalla.cargado_en))} por {cargaEnPantalla.cargado_por}
                        </p>
                        <span className={cargaEnPantalla.estado === 'validada' ? 'chip neutro' : 'chip sin-dato'}>
                          {ESTADOS_DE_CARGA[cargaEnPantalla.estado]}
                        </span>
                        {cargaEnPantalla.observaciones.length > 0 && (
                          <ul>
                            {cargaEnPantalla.observaciones.map((o) => (
                              <li key={`${o.hoja}-${o.celda}-${o.mensaje}`}>
                                {o.hoja} · {o.seccion} · {o.celda} ({o.etiqueta_fila}), {o.severidad}: {o.mensaje} Dice «{o.valor_encontrado}».
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    </>
                  )}
                </div>
              </section>

              {historialEnPantalla.length > 1 && (
                <section className="tarjeta" aria-labelledby="titulo-historial">
                  <h2 className="titulo-seccion" id="titulo-historial">Historial</h2>
                  <div className="tabla-envoltura">
                    <table className="tabla">
                      <thead>
                        <tr>
                          <th>Version</th>
                          <th>Calculada</th>
                          <th className="numero">Valor</th>
                          <th>Motivo del cambio</th>
                        </tr>
                      </thead>
                      <tbody>
                        {historialEnPantalla.map((v) => (
                          <tr key={v.id}>
                            <td>
                              <button className="boton-texto" onClick={() => setElegida(v.id)} disabled={v.id === elegida}>
                                {v.id}{v.vigente ? ' · vigente' : ''}
                              </button>
                            </td>
                            <td>{fechaYHora.format(new Date(v.calculado_en))}</td>
                            <td className="numero">{v.no_calculable ? 'no calculable' : dosDecimales.format(v.valor ?? 0)}</td>
                            <td>{v.motivo_reemplazo ?? '—'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}
            </>
          )}
        </main>
      </div>
    </div>
  )
}
