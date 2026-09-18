import { useEffect, useState } from 'react'
import CargarLibro from './CargarLibro'
import Evolucion from './Evolucion'
import { MESES, dosDecimales } from './formatos'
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
  const [carga, setCarga] = useState<Carga | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [vista, setVista] = useState<'indicador' | 'carga'>('indicador')

  // Al abrirse: la lista de mediciones vigentes, y se elige la mas reciente.
  useEffect(() => {
    pedir('/api/mediciones')
      .then((mediciones: Resumen[]) => {
        setLista(mediciones)
        if (mediciones.length > 0) setElegida(mediciones[0].id)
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

  const sumaCasillas = linajeEnPantalla?.casillas.reduce((suma, c) => suma + (c.valor ?? 0), 0) ?? 0

  return (
    <div className="app">
      <PanelLateral
        entradas={lista}
        elegida={elegida}
        alElegir={(id) => {
          setElegida(id)
          setVista('indicador')
        }}
        vista={vista}
        alCambiarVista={setVista}
      />

      <div>
        <header className="barra">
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
          {vista === 'indicador' && medicion && (
            <div className="ubicacion">
              <nav aria-label="Ubicacion">
                <ol className="migas">
                  <li>Indicadores</li>
                  {familia && <li>{familia}</li>}
                  <li>{medicion.codigo}</li>
                  <li aria-current="page">{MESES[medicion.mes - 1]} {medicion.anio}</li>
                </ol>
              </nav>
              <div className="contexto">{medicion.establecimiento} · corte {medicion.corte}</div>
            </div>
          )}
          <span className="aviso-prueba">Datos de prueba: los libros son sinteticos</span>
        </header>

        <main className="contenido">
          {error && <div className="tarjeta error">No se pudo cargar: {error}</div>}
          {vista === 'carga' && <CargarLibro alCargar={recargarLista} />}
          {vista === 'indicador' && !error && medicion === null && <p className="cargando">Cargando...</p>}

          {vista === 'indicador' && medicion && (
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

              {evolucion.length > 1 && (
                <Evolucion codigo={medicion.codigo} meses={evolucion} elegida={elegida} alElegir={setElegida} />
              )}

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
                      <div className="bloque">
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
