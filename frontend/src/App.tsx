import { useEffect, useState } from 'react'
import PanelLateral from './PanelLateral'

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

// Lo que responde el servicio en /mediciones/{id}.
type Medicion = Resumen & {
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
  valor: number | null
}

type Linaje = {
  medicion: number
  total: number
  casillas: Casilla[]
}

const MESES = [
  'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
  'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
]

// La orientacion tecnica IAAPS pide los resultados con dos decimales.
const dosDecimales = new Intl.NumberFormat('es-CL', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const entero = new Intl.NumberFormat('es-CL')
const fechaYHora = new Intl.DateTimeFormat('es-CL', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'America/Santiago',
})

function pedir(direccion: string) {
  return fetch(direccion).then((respuesta) => {
    if (!respuesta.ok) throw new Error(`el servicio respondio ${respuesta.status}`)
    return respuesta.json()
  })
}

export default function App() {
  const [lista, setLista] = useState<Resumen[]>([])
  const [elegida, setElegida] = useState<number | null>(null)
  const [medicion, setMedicion] = useState<Medicion | null>(null)
  const [historial, setHistorial] = useState<Version[]>([])
  const [linaje, setLinaje] = useState<Linaje | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Al abrirse: la lista de mediciones vigentes, y se elige la mas reciente.
  useEffect(() => {
    pedir('/api/mediciones')
      .then((mediciones: Resumen[]) => {
        setLista(mediciones)
        if (mediciones.length > 0) setElegida(mediciones[0].id)
      })
      .catch((e) => setError(e.message))
  }, [])

  // Cada vez que se elige otra medicion: traer su ficha y su historial, y olvidar
  // las casillas de la anterior.
  useEffect(() => {
    if (elegida === null) return
    setMedicion(null)
    setHistorial([])
    setLinaje(null)
    pedir(`/api/mediciones/${elegida}`)
      .then(setMedicion)
      .catch((e) => setError(e.message))
    pedir(`/api/mediciones/${elegida}/historial`)
      .then(setHistorial)
      .catch((e) => setError(e.message))
  }, [elegida])

  function verCasillas() {
    pedir(`/api/mediciones/${elegida}/linaje`)
      .then(setLinaje)
      .catch((e) => setError(e.message))
  }

  const sumaCasillas = linaje?.casillas.reduce((suma, c) => suma + (c.valor ?? 0), 0) ?? 0

  return (
    <div className="app">
      <PanelLateral entradas={lista} elegida={elegida} alElegir={setElegida} />

      <div>
        <header className="barra">
          {medicion && (
            <span className="periodo">
              <strong>{medicion.establecimiento}</strong> · {MESES[medicion.mes - 1]} {medicion.anio} · corte {medicion.corte}
            </span>
          )}
          <span className="aviso-prueba">Datos de prueba: los libros son sinteticos</span>
        </header>

        <main className="contenido">
          {error && <div className="tarjeta error">No se pudo cargar: {error}</div>}
          {!error && medicion === null && <p className="cargando">Cargando...</p>}

          {medicion && (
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
                  <div className="valor-fila">
                    <span className="chip sin-dato">
                      <span className="glifo" aria-hidden="true">○</span>
                      No calculable
                    </span>
                    <p className="causa">{medicion.causa_no_calculable}</p>
                  </div>
                ) : (
                  <div className="valor-fila">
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
                    {linaje === null ? (
                      <button className="boton" onClick={verCasillas}>Ver las casillas</button>
                    ) : (
                      <>
                        <p className="casillas-resumen">
                          <span className="cifra">{entero.format(linaje.total)}</span> casillas, que suman{' '}
                          <span className="cifra">{entero.format(sumaCasillas)}</span>
                        </p>
                        <div className="tabla-envoltura">
                          <table className="tabla">
                            <thead>
                              <tr>
                                <th>Celda</th>
                                <th>Hoja y seccion</th>
                                <th>Fila</th>
                                <th>Edad</th>
                                <th>Sexo</th>
                                <th className="numero">Valor</th>
                              </tr>
                            </thead>
                            <tbody>
                              {linaje.casillas.map((casilla) => (
                                <tr key={`${casilla.hoja}-${casilla.celda}`}>
                                  <td>{casilla.celda}</td>
                                  <td>{casilla.hoja} · {casilla.seccion}</td>
                                  <td>{casilla.etiqueta_fila}</td>
                                  <td>{casilla.encabezado.rango_etario}</td>
                                  <td>{casilla.encabezado.sexo}</td>
                                  <td className="numero">{casilla.valor}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </>
                    )}
                  </div>
                </div>
              </section>

              {historial.length > 1 && (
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
                        {historial.map((v) => (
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
