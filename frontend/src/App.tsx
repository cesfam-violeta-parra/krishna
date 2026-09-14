import { useEffect, useState } from 'react'

// Lo que responde el servicio en /mediciones/{id}.
type Medicion = {
  id: number
  codigo: string
  enunciado: string
  establecimiento: string
  anio: number
  mes: number
  corte: number
  numerador: number | null
  denominador: number | null
  valor: number | null
  no_calculable: boolean
  causa_no_calculable: string | null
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

function pedir(direccion: string) {
  return fetch(direccion).then((respuesta) => {
    if (!respuesta.ok) throw new Error(`el servicio respondio ${respuesta.status}`)
    return respuesta.json()
  })
}

export default function App() {
  const [medicion, setMedicion] = useState<Medicion | null>(null)
  const [linaje, setLinaje] = useState<Linaje | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    pedir('/api/mediciones/4')
      .then(setMedicion)
      .catch((e) => setError(e.message))
  }, [])

  function verLinaje() {
    pedir('/api/mediciones/4/linaje')
      .then(setLinaje)
      .catch((e) => setError(e.message))
  }

  if (error) return <p>No se pudo cargar la medicion: {error}</p>
  if (!medicion) return <p>Cargando...</p>

  return (
    <main>
      <h1>{medicion.codigo} · {medicion.enunciado}</h1>
      <p>{medicion.establecimiento} · {medicion.mes}/{medicion.anio} · corte {medicion.corte}</p>
      {medicion.no_calculable ? (
        <>
          <h2>No calculable</h2>
          <p>{medicion.causa_no_calculable}</p>
        </>
      ) : (
        <h2>{medicion.valor}</h2>
      )}
      <p>Numerador: {medicion.numerador}</p>

      {linaje === null ? (
        <button onClick={verLinaje}>Ver de donde salio</button>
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
    </main>
  )
}





















































