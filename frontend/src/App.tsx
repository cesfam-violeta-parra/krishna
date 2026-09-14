import { useEffect, useState } from 'react'

// Lo que responde el servicio en /mediciones.
type Resumen = {
  id: number
  codigo: string
  establecimiento: string
  anio: number
  mes: number
  corte: number
  valor: number | null
  no_calculable: boolean
}

// Lo que responde el servicio en /mediciones/{id}.
type Medicion = Resumen & {
  enunciado: string
  numerador: number | null
  denominador: number | null
  causa_no_calculable: string | null
  advertencia: string | null
  fuente_denominador: string | null
  reemplaza_a: number | null
  motivo_reemplazo: string | null
  reemplazada_por: number | null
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
  const [linaje, setLinaje] = useState<Linaje | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Al abrirse: la lista de mediciones, y se elige la mas reciente.
  useEffect(() => {
    pedir('/api/mediciones')
      .then((mediciones: Resumen[]) => {
        setLista(mediciones)
        if (mediciones.length > 0) setElegida(mediciones[0].id)
      })
      .catch((e) => setError(e.message))
  }, [])

  // Cada vez que se elige otra medicion: traer su ficha y olvidar el linaje anterior.
  useEffect(() => {
    if (elegida === null) return
    setMedicion(null)
    setLinaje(null)
    pedir(`/api/mediciones/${elegida}`)
      .then(setMedicion)
      .catch((e) => setError(e.message))
  }, [elegida])

  function verLinaje() {
    pedir(`/api/mediciones/${elegida}/linaje`)
      .then(setLinaje)
      .catch((e) => setError(e.message))
  }

  if (error) return <p>No se pudo cargar: {error}</p>

  return (
    <main>
      <p><strong>Datos de prueba.</strong> Los libros son sinteticos: estas cifras no describen al CESFAM.</p>

      <nav>
        {lista.map((m) => (
          <button key={m.id} onClick={() => setElegida(m.id)} disabled={m.id === elegida}>
            {m.codigo} · {MESES[m.mes - 1]} {m.anio} · {m.no_calculable ? 'no calculable' : dosDecimales.format(m.valor ?? 0)}
          </button>
        ))}
      </nav>

      {medicion === null ? (
        <p>Cargando...</p>
      ) : (
        <section>
          <h1>{medicion.codigo} · {medicion.enunciado}</h1>
          <p>{medicion.establecimiento} · {MESES[medicion.mes - 1]} {medicion.anio} · corte {medicion.corte}</p>

          {medicion.reemplazada_por !== null && (
            <p>
              <strong>Version anterior.</strong> Fue reemplazada por la medicion {medicion.reemplazada_por}.{' '}
              <button onClick={() => setElegida(medicion.reemplazada_por)}>Ver la vigente</button>
            </p>
          )}
          {medicion.reemplaza_a !== null && (
            <p>
              Reemplaza a la medicion {medicion.reemplaza_a}. Motivo: {medicion.motivo_reemplazo}{' '}
              <button onClick={() => setElegida(medicion.reemplaza_a)}>Ver la anterior</button>
            </p>
          )}

          {medicion.no_calculable ? (
            <>
              <h2>No calculable</h2>
              <p>{medicion.causa_no_calculable}</p>
            </>
          ) : (
            <>
              <h2>{dosDecimales.format(medicion.valor ?? 0)}</h2>
              <p>
                {entero.format(medicion.numerador ?? 0)} consultas ÷ {entero.format(medicion.denominador ?? 0)} personas inscritas
              </p>
              <p>Poblacion: {medicion.fuente_denominador}</p>
              {medicion.advertencia && <p>Advertencia: {medicion.advertencia}</p>}
              <p>Es el valor de un solo mes. La evaluacion por corte acumula los meses y todavia no esta implementada.</p>
            </>
          )}

          {linaje === null ? (
            <button onClick={verLinaje}>Ver de donde salio el numerador</button>
          ) : (
            <section>
              <h2>De donde salio: {linaje.total} casillas</h2>
              <table>
                <thead>
                  <tr>
                    <th>Celda</th>
                    <th>Hoja</th>
                    <th>Fila</th>
                    <th>Edad</th>
                    <th>Sexo</th>
                    <th>Valor</th>
                  </tr>
                </thead>
                <tbody>
                  {linaje.casillas.map((casilla) => (
                    <tr key={`${casilla.hoja}-${casilla.celda}`}>
                      <td>{casilla.celda}</td>
                      <td>{casilla.hoja} {casilla.seccion}</td>
                      <td>{casilla.etiqueta_fila}</td>
                      <td>{casilla.encabezado.rango_etario}</td>
                      <td>{casilla.encabezado.sexo}</td>
                      <td>{casilla.valor}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}
        </section>
      )}
    </main>
  )
}
