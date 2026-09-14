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

export default function App() {
  // 1. Los cajones: empiezan vacios.
  const [medicion, setMedicion] = useState<Medicion | null>(null)
  const [error, setError] = useState<string | null>(null)

  // 2. Al abrirse la pantalla, pedir la medicion al servicio.
  useEffect(() => {
    fetch('/api/mediciones/4')
      .then((respuesta) => {
        if (!respuesta.ok) throw new Error(`el servicio respondio ${respuesta.status}`)
        return respuesta.json()
      })
      .then(setMedicion)
      .catch((e) => setError(e.message))
  }, [])

  // 3. Dibujar segun lo que haya en los cajones.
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
    </main>
  )
}
