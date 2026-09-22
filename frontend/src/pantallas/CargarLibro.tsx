import { useRef, useState } from 'react'

import { MESES } from '../formatos'
import '../estilos/carga.css'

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

// El mismo limite que ponen nginx y el servicio.
const TAMANO_MAXIMO = 25 * 1024 * 1024

// nginx corta los archivos demasiado grandes antes de que lleguen al servicio, y
// responde una pagina HTML. Leerla como JSON da un error incomprensible, asi que
// primero se mira el codigo y solo despues se intenta leer la explicacion.
async function motivoDelRechazo(respuesta: Response) {
  if (respuesta.status === 413) return 'El archivo pesa más de 25 MB.'
  try {
    const contenido = await respuesta.json()
    if (typeof contenido?.detail === 'string') return contenido.detail
  } catch {
    // La respuesta no era JSON.
  }
  return `El servicio respondió ${respuesta.status}.`
}

export default function CargarLibro({ alCargar }: { alCargar: () => void }) {
  const [estado, setEstado] = useState<'esperando' | 'cargando' | 'listo' | 'rechazado'>('esperando')
  const [resultado, setResultado] = useState<Resultado | null>(null)
  const [motivo, setMotivo] = useState<string | null>(null)
  const [encima, setEncima] = useState(false)
  const selector = useRef<HTMLInputElement>(null)

  async function enviar(archivo: File) {
    setResultado(null)
    setMotivo(null)

    // Un archivo demasiado grande se avisa aqui mismo, sin hacerlo viajar para nada.
    if (archivo.size > TAMANO_MAXIMO) {
      setMotivo('El archivo pesa más de 25 MB.')
      setEstado('rechazado')
      return
    }

    setEstado('cargando')

    const sobre = new FormData()
    sobre.append('archivo', archivo)

    try {
      const respuesta = await fetch('/api/cargas', { method: 'POST', body: sobre })
      if (!respuesta.ok) {
        setMotivo(await motivoDelRechazo(respuesta))
        setEstado('rechazado')
        return
      }
      setResultado(await respuesta.json())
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
        <p className="zona-texto">Arrastra aquí el libro, o</p>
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
