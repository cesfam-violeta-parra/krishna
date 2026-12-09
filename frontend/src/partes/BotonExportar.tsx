// Exportar lo que se esta mirando como planilla (RF13): Excel para leer y llevar al acta,
// CSV para otros sistemas. Cada exportacion queda en la bitacora de auditoria con quien
// la hizo (RN9), y la «i» lo dice antes de exportar.
//
// Que se exporta lo dice la pantalla con alExportar, que llama a datos/api.ts: el boton
// no sabe de direcciones.

import { useState } from 'react'
import type { FormatoDePlanilla } from '../datos/api'
import Ayuda, { Parrafo } from './Ayuda'
import Desplegable from './Desplegable'

const FORMATOS: { formato: FormatoDePlanilla; etiqueta: string }[] = [
  { formato: 'xlsx', etiqueta: 'Excel (.xlsx)' },
  { formato: 'csv', etiqueta: 'CSV, para otros sistemas' },
]

export default function BotonExportar({
  alExportar,
  que,
}: {
  alExportar: (formato: FormatoDePlanilla) => Promise<void>
  que: string
}) {
  const [bajando, setBajando] = useState(false)
  const [falla, setFalla] = useState<string | null>(null)

  async function exportar(formato: FormatoDePlanilla) {
    setBajando(true)
    setFalla(null)
    try {
      await alExportar(formato)
    } catch (e) {
      setFalla(e instanceof Error ? e.message : 'No se pudo exportar.')
    } finally {
      setBajando(false)
    }
  }

  return (
    <span className="boton-exportar">
      <Desplegable nombre={`Exportar ${que}`} etiqueta={bajando ? 'Exportando…' : 'Exportar'}>
        {FORMATOS.map((f) => (
          <button key={f.formato} className="opcion" data-cierra onClick={() => exportar(f.formato)}>
            <span className="opcion-marca" aria-hidden="true">↓</span>
            {f.etiqueta}
          </button>
        ))}
      </Desplegable>
      <Ayuda sobre="Qué se exporta">
        <Parrafo>
          {que.charAt(0).toUpperCase() + que.slice(1)} como planilla. Excel sirve para leerlo o llevarlo a un acta; CSV,
          para cargarlo en otro sistema.
        </Parrafo>
        <Parrafo>Cada exportación queda registrada en la bitácora de auditoría, con quién la hizo y cuándo.</Parrafo>
      </Ayuda>
      {falla && (
        <span className="exportar-falla" role="alert">
          {falla}
        </span>
      )}
    </span>
  )
}
