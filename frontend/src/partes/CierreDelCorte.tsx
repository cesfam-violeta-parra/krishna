// El cierre de un corte, arriba de su nota en el indice: si esta cerrado, quien lo cerro y
// que cambio desde entonces; si no, el boton para cerrarlo.
//
// Cerrar deja fija la ficha de cada indicador —la cifra, la meta y la poblacion con que se
// juzgo—, y desde ese momento las pantallas muestran lo cerrado. Lo que cambie despues,
// un libro atrasado o una meta corregida, no lo toca: se dice aqui, y para que cuente hay
// que cerrar de nuevo diciendo por que. El cierre anterior queda y se puede ver.

import { useState } from 'react'
import { api } from '../datos/api'
import { usePuede } from '../datos/sesion'
import type { CambioDesdeElCierre, CierreGuardado, EstadoEnLaSintesis, NotaDeCorte } from '../datos/tipos'
import { HASTA_QUE_MES, dosDecimales, fechaYHora } from '../formatos'
import Ayuda, { Parrafo } from './Ayuda'
import { ASPECTO_DEL_ESTADO } from './EstadoEnSuCorte'

function cifra(valor: number | string | null) {
  if (valor === null) return 'sin cifra'
  return typeof valor === 'number' ? dosDecimales.format(valor) : valor
}

function estado(valor: number | string | null) {
  return ASPECTO_DEL_ESTADO[valor as EstadoEnLaSintesis]?.texto ?? String(valor)
}

// Lo que cambio, dicho como se lee.
function queCambio(cambio: CambioDesdeElCierre) {
  switch (cambio.que) {
    case 'cifra':
      return `la cifra era ${cifra(cambio.al_cerrar)} y hoy es ${cifra(cambio.hoy)}`
    case 'estado':
      return `estaba «${estado(cambio.al_cerrar)}» y hoy está «${estado(cambio.hoy)}»`
    case 'meta':
      return `la meta era ${cifra(cambio.al_cerrar)} y hoy es ${cifra(cambio.hoy)}`
    case 'nuevo':
      return 'no estaba en el catálogo al cerrar'
    default:
      return 'ya no está en el catálogo'
  }
}

export default function CierreDelCorte({
  establecimiento,
  anio,
  nota,
  alCerrar,
}: {
  establecimiento: number
  anio: number
  nota: NotaDeCorte
  alCerrar: () => void
}) {
  const puedeCerrar = usePuede('cerrar_cortes')
  const [preguntando, setPreguntando] = useState(false)
  const [motivo, setMotivo] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [falla, setFalla] = useState<string | null>(null)
  const [historial, setHistorial] = useState<CierreGuardado[] | null>(null)
  const cierre = nota.cierre
  const hasta = HASTA_QUE_MES[nota.corte]

  function cancelar() {
    setPreguntando(false)
    setMotivo('')
    setFalla(null)
  }

  async function cerrar() {
    setEnviando(true)
    setFalla(null)
    try {
      await api.cerrarCorte(establecimiento, anio, nota.corte, {
        motivo: cierre ? motivo.trim() : null,
        en_lugar_de: cierre?.id ?? null,
      })
      cancelar()
      setHistorial(null)
      alCerrar()
    } catch (e) {
      setFalla(e instanceof Error ? e.message : 'No se pudo cerrar el corte.')
    } finally {
      setEnviando(false)
    }
  }

  function verHistorial() {
    api
      .cierresDelCorte(establecimiento, anio, nota.corte)
      .then(setHistorial)
      .catch((e: Error) => setFalla(e.message))
  }

  const queEsCerrar = (
    <Ayuda sobre="Qué es cerrar un corte">
      <Parrafo>
        Cerrar un corte deja fija la ficha de cada indicador: la cifra, la meta y la población con que se juzgó, y lo
        que se esperaba. Es lo que se informa.
      </Parrafo>
      <Parrafo>
        Lo que cambie después —un libro que llega atrasado, una meta corregida— no toca lo cerrado. Se avisa aquí, y para
        que cuente hay que cerrarlo de nuevo diciendo por qué. El cierre anterior queda guardado.
      </Parrafo>
    </Ayuda>
  )

  if (!cierre && !nota.terminado) {
    return (
      <div className="cierre">
        <span className="chip neutro">
          <span className="glifo" aria-hidden="true">◷</span>
          En curso
        </span>
        <span className="cierre-texto">El corte a {hasta} todavía no termina: se podrá cerrar cuando termine.</span>
        {queEsCerrar}
      </div>
    )
  }

  if (!cierre) {
    return (
      <div className="cierre">
        <span className="chip sin-dato">
          <span className="glifo" aria-hidden="true">○</span>
          Sin cerrar
        </span>
        <span className="cierre-texto">Lo que se ve son las cifras de hoy: cambian si llega un libro o se corrige una meta.</span>
        {queEsCerrar}
        {puedeCerrar && !preguntando && (
          <button className="boton-chico cierre-boton" onClick={() => setPreguntando(true)}>
            Cerrar el corte
          </button>
        )}
        {preguntando && (
          <div className="confirmar cierre-confirmar" role="alertdialog" aria-label="Cerrar el corte">
            <p>
              Queda fija la ficha de cada indicador con lo que se ve hoy: su cifra, su meta y su población. Lo que cambie
              después no la toca.
            </p>
            <div className="panel-botones">
              <button className="boton-suave" onClick={cancelar} autoFocus>
                Cancelar
              </button>
              <button className="boton" onClick={cerrar} disabled={enviando}>
                {enviando ? 'Cerrando…' : 'Cerrar el corte'}
              </button>
            </div>
          </div>
        )}
        {falla && (
          <p className="cierre-falla" role="alert">
            {falla}
          </p>
        )}
      </div>
    )
  }

  const cambios = cierre.cambios
  return (
    <div className="cierre cerrado">
      <span className="chip neutro">
        <span className="glifo" aria-hidden="true">✓</span>
        Cerrado
      </span>
      <span className="cierre-texto">
        el {fechaYHora.format(new Date(cierre.cerrado_en))} por {cierre.cerrado_por}
        {cierre.motivo && <span className="cierre-motivo"> · {cierre.motivo}</span>}
      </span>
      {queEsCerrar}

      {cambios.length === 0 ? (
        <span className="cierre-sin-cambios">Nada cambió desde entonces.</span>
      ) : (
        <details className="cierre-cambios">
          <summary>
            Desde el cierre {cambios.length === 1 ? 'cambió un dato' : `cambiaron ${cambios.length} datos`}
          </summary>
          <ul>
            {cambios.map((cambio) => (
              <li key={`${cambio.codigo}-${cambio.que}`}>
                <span className="meta-codigo">{cambio.codigo}</span> {queCambio(cambio)}
              </li>
            ))}
          </ul>
        </details>
      )}

      {cierre.cierres > 1 && historial === null && (
        <button className="boton-texto" onClick={verHistorial}>
          Ver los {cierre.cierres} cierres
        </button>
      )}
      {historial && (
        <ol className="cierre-historial">
          {historial.map((anterior) => (
            <li key={anterior.id}>
              {fechaYHora.format(new Date(anterior.cerrado_en))} · {anterior.cerrado_por}
              {anterior.vigente ? ' · el que rige' : ''}
              {anterior.motivo && <span className="cierre-motivo"> · {anterior.motivo}</span>}
            </li>
          ))}
        </ol>
      )}

      {puedeCerrar && cambios.length > 0 && !preguntando && (
        <button className="boton-chico cierre-boton" onClick={() => setPreguntando(true)}>
          Cerrar de nuevo
        </button>
      )}
      {preguntando && (
        <div className="confirmar cierre-confirmar" role="alertdialog" aria-label="Cerrar de nuevo">
          <label className="cierre-motivo-campo">
            ¿Por qué se cierra de nuevo?
            <textarea
              value={motivo}
              onChange={(evento) => setMotivo(evento.target.value)}
              maxLength={500}
              rows={2}
              placeholder="Por ejemplo: llegó el libro de julio corregido"
              autoFocus
            />
          </label>
          <p>El cierre de ahora queda guardado, y se puede seguir viendo.</p>
          <div className="panel-botones">
            <button className="boton-suave" onClick={cancelar}>
              Cancelar
            </button>
            <button className="boton" onClick={cerrar} disabled={enviando || !motivo.trim()}>
              {enviando ? 'Cerrando…' : 'Cerrar de nuevo'}
            </button>
          </div>
        </div>
      )}
      {falla && (
        <p className="cierre-falla" role="alert">
          {falla}
        </p>
      )}
    </div>
  )
}
