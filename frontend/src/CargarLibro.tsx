import { useRef, useState } from 'react'

import { MESES } from './formatos'

// Lo que responde el servicio en POST /cargas.
type Resultado = {
  carga: number
  anio: number
  mes: number
  casillas: number
  informe: string[]
  mediciones: string[]
}

const entero = new Intl.NumberFormat('es-CL')

export default function CargarLibro({ alCargar }: { alCargar: () => void }) {
  const [estado, setEstado] = useState<'esperando' | 'cargando' | 'listo' | 'rechazado'>('esperando')
  const [resultado, setResultado] = useState<Resultado | null>(null)
  const [motivo, setMotivo] = useState<string | null>(null)
  const [encima, setEncima] = useState(false)
  const selector = useRef<HTMLInputElement>(null)

  async function enviar(archivo: File) {
    setEstado('cargando')
    setResultado(null)
    setMotivo(null)

    const sobre = new FormData()
    sobre.append('archivo', archivo)

    try {
      const respuesta = await fetch('/api/cargas', { method: 'POST', body: sobre })
      const contenido = await respuesta.json()
      if (!respuesta.ok) {
        // El servicio explica en 'detail' por que rechazo el libro.
        setMotivo(contenido.detail ?? `El servicio respondio ${respuesta.status}`)
        setEstado('rechazado')
        return
      }
      setResultado(contenido)
      setEstado('listo')
      // La lista del panel tiene que mostrar la medicion recien calculada.
      alCargar()
    } catch (falla) {
      setMotivo(falla instanceof Error ? falla.message : 'No se pudo enviar el archivo')
      setEstado('rechazado')
    }
  }

  return (
    <section className="tarjeta" aria-labelledby="titulo-carga">
      <h1 className="titulo" id="titulo-carga">Cargar un libro REM</h1>
      <p className="subtitulo">
        El libro se guarda tal como viene, se revisan sus casillas y se calculan los indicadores del mes.
      </p>

      <div
        className={encima ? 'zona-de-arrastre encima' : 'zona-de-arrastre'}
        onDragOver={(evento) => {
          evento.preventDefault()
          setEncima(true)
        }}
        onDragLeave={() => setEncima(false)}
        onDrop={(evento) => {
          evento.preventDefault()
          setEncima(false)
          const archivo = evento.dataTransfer.files[0]
          if (archivo) enviar(archivo)
        }}
      >
        <p className="zona-texto">Arrastra aqui el libro, o</p>
        <button className="boton" onClick={() => selector.current?.click()} disabled={estado === 'cargando'}>
          {estado === 'cargando' ? 'Cargando...' : 'Elegir el archivo'}
        </button>
        <input
          ref={selector}
          className="solo-lector"
          type="file"
          accept=".xlsm,.xlsx"
          aria-label="Libro REM"
          onChange={(evento) => {
            const archivo = evento.target.files?.[0]
            if (archivo) enviar(archivo)
            // Asi se puede volver a elegir el mismo archivo si hizo falta corregirlo.
            evento.target.value = ''
          }}
        />
        <p className="pie">Libros de la serie A, en formato .xlsm o .xlsx, de hasta 25 MB.</p>
      </div>

      {estado === 'cargando' && <p className="cargando" aria-live="polite">Leyendo el libro y calculando...</p>}

      {estado === 'rechazado' && (
        <div className="nota nota-rechazo" role="alert">
          <strong>El libro no se cargo.</strong> {motivo} No quedo nada guardado.
        </div>
      )}

      {estado === 'listo' && resultado && (
        <div className="resultado-carga" aria-live="polite">
          <p className="casillas-resumen">
            <strong>Carga {resultado.carga}</strong> · {MESES[resultado.mes - 1]} {resultado.anio} ·{' '}
            <span className="cifra">{entero.format(resultado.casillas)}</span> casillas guardadas
          </p>
          <ul className="lineas-informe">
            {resultado.informe.map((linea) => (
              <li key={linea}>{linea}</li>
            ))}
            {resultado.mediciones.map((linea) => (
              <li key={linea}>{linea}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
