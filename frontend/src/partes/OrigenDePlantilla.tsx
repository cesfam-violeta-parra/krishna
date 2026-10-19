// De donde sale una medicion de plantilla: el documento que alguien miro, su fecha y lo
// que se respondio. Es el linaje de IAAPS-1, 2.1 y 2.2, que no tienen casillas del REM.
//
// Las respuestas que cuentan y fueron un no van primero: son las que explican por que la
// cifra no llega a cien.

import { useEffect, useState } from 'react'
import { api } from '../datos/api'
import type { OrigenDePlantilla as Origen } from '../datos/tipos'

const fechaCorta = new Intl.DateTimeFormat('es-CL', {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
  timeZone: 'America/Santiago',
})

function fechaDelDocumento(iso: string) {
  const [anio, mes, dia] = iso.split('-').map(Number)
  return fechaCorta.format(new Date(Date.UTC(anio, mes - 1, dia, 12)))
}

export default function OrigenDePlantilla({ medicion }: { medicion: number }) {
  const [origen, setOrigen] = useState<Origen | null>(null)
  const [falla, setFalla] = useState<string | null>(null)

  useEffect(() => {
    let vigente = true
    api
      .plantillaDeLaMedicion(medicion)
      .then((o) => vigente && setOrigen(o))
      .catch((e: Error) => vigente && setFalla(e.message))
    return () => {
      vigente = false
    }
  }, [medicion])

  const ordenadas = [...(origen?.respuestas ?? [])].sort(
    (a, b) => Number(b.cuenta && !b.respuesta) - Number(a.cuenta && !a.respuesta),
  )

  return (
    <div className="bloque">
      <div className="bloque-rotulo">Anotación de origen</div>
      {falla && <p className="casillas-resumen">No se pudo ver la anotación: {falla}</p>}
      {!origen && !falla && <p className="casillas-resumen">Cargando la anotación…</p>}
      {origen && (
        <>
          <p className="casillas-resumen">
            {origen.fuente}, del {fechaDelDocumento(origen.fecha_del_documento)}
          </p>
          <p className="casillas-resumen">{origen.pregunta}</p>
          <div className="tabla-envoltura">
            <table className="tabla">
              <thead>
                <tr>
                  <th>Punto</th>
                  <th>Respuesta</th>
                </tr>
              </thead>
              <tbody>
                {ordenadas.map((r) => (
                  <tr key={r.nombre}>
                    <td>
                      {r.nombre}
                      {!r.cuenta && <span className="punto-no-cuenta"> · no cuenta para el índice</span>}
                    </td>
                    <td>{r.respuesta ? 'Sí' : 'No'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}
