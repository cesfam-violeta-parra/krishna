// La bitacora de auditoria (HU-30): quien hizo que, cuando y sobre que. Es del
// administrador.
//
// Arriba se dice si la bitacora sigue como se escribio: la base revisa la cadena de
// huellas, y si alguien altero un registro dice cual. Debajo, los registros de lo mas
// nuevo a lo mas viejo, de a cien, con filtros por accion, por persona y por fechas.
// Cada registro trae su frase; el detalle completo se abre aparte.

import { useEffect, useState } from 'react'
import { api } from '../datos/api'
import type { Bitacora, FiltrosDeLaBitacora, IntegridadDeLaBitacora, RegistroDeAuditoria } from '../datos/tipos'
import { entero, fechaYHora } from '../formatos'
import Ayuda, { Parrafo } from '../partes/Ayuda'
import '../estilos/auditoria.css'

function Integridad({ integridad }: { integridad: IntegridadDeLaBitacora | null }) {
  if (integridad === null) return null
  if (integridad.primero_alterado !== null) {
    return (
      <div className="integridad alterada" role="alert">
        <span className="chip falla">
          <span className="glifo" aria-hidden="true">⊘</span>
          Alterada
        </span>
        Alguien cambió o borró la bitácora directamente en la base, desde el registro {integridad.primero_alterado}.
        Avisa a la Unidad TIC: desde ahí en adelante no se puede confiar en lo que dice.
      </div>
    )
  }
  return (
    <div className="integridad">
      <span className="chip en-rango">
        <span className="glifo" aria-hidden="true">●</span>
        Íntegra
      </span>
      {integridad.registros === 1
        ? '1 registro, sin alterar.'
        : `${entero.format(integridad.registros)} registros, ninguno alterado.`}
      <Ayuda sobre="Cómo se sabe que está íntegra">
        <Parrafo>
          La base no deja cambiar ni borrar un registro. Además, cada registro guarda una huella hecha con su contenido y
          con la huella del anterior, como los eslabones de una cadena.
        </Parrafo>
        <Parrafo>
          Si alguien con acceso directo a la base cambiara un registro, su huella dejaría de calzar y la cadena se
          rompería desde ahí. Esta revisión recorre la cadena entera cada vez que se abre la pantalla.
        </Parrafo>
      </Ayuda>
    </div>
  )
}

function Detalle({ registro }: { registro: RegistroDeAuditoria }) {
  const datos = Object.entries(registro.detalle)
  if (datos.length === 0) return null
  return (
    <details className="registro-detalle">
      <summary>Ver detalle</summary>
      <dl>
        {registro.objeto && (
          <div>
            <dt>Sobre</dt>
            <dd>{registro.objeto}</dd>
          </div>
        )}
        {datos.map(([clave, valor]) => (
          <div key={clave}>
            <dt>{clave.replaceAll('_', ' ')}</dt>
            <dd>{typeof valor === 'object' && valor !== null ? JSON.stringify(valor, null, 1) : String(valor ?? '—')}</dd>
          </div>
        ))}
      </dl>
    </details>
  )
}

export default function Auditoria() {
  const [filtros, setFiltros] = useState<FiltrosDeLaBitacora>({})
  const [bitacora, setBitacora] = useState<Bitacora | null>(null)
  const [registros, setRegistros] = useState<RegistroDeAuditoria[]>([])
  const [integridad, setIntegridad] = useState<IntegridadDeLaBitacora | null>(null)
  const [falla, setFalla] = useState<string | null>(null)
  const [trayendo, setTrayendo] = useState(false)

  useEffect(() => {
    api
      .integridadDeLaBitacora()
      .then(setIntegridad)
      .catch((e: Error) => setFalla(e.message))
  }, [])

  // Con otros filtros, la lista parte de nuevo desde lo mas nuevo.
  useEffect(() => {
    let vigente = true
    api
      .bitacora(filtros)
      .then((pagina) => {
        if (!vigente) return
        setBitacora(pagina)
        setRegistros(pagina.registros)
        setFalla(null)
      })
      .catch((e: Error) => vigente && setFalla(e.message))
    return () => {
      vigente = false
    }
  }, [filtros])

  function verMasAntiguos() {
    const ultimo = registros[registros.length - 1]
    if (!ultimo) return
    setTrayendo(true)
    api
      .bitacora(filtros, ultimo.posicion)
      .then((pagina) => {
        setBitacora(pagina)
        setRegistros((antes) => [...antes, ...pagina.registros])
      })
      .catch((e: Error) => setFalla(e.message))
      .finally(() => setTrayendo(false))
  }

  function filtrar(cambio: Partial<FiltrosDeLaBitacora>) {
    setFiltros((antes) => ({ ...antes, ...cambio }))
  }

  const filtrando = Object.values(filtros).some(Boolean)

  return (
    <section className="tarjeta" aria-labelledby="titulo-auditoria">
      <h1 className="titulo" id="titulo-auditoria">
        Auditoría
        <Ayuda sobre="Qué es la bitácora de auditoría">
          <Parrafo>
            Todo lo que cambia algo en KRISHNA queda aquí: quién lo hizo, cuándo y sobre qué. Los libros que se suben,
            procesan, archivan o eliminan; las cifras que se publican y recalculan; los cambios del catálogo; las metas,
            la población y las plantillas; las entradas al sistema y las exportaciones.
          </Parrafo>
          <Parrafo>
            Lo que KRISHNA hace solo, como procesar un libro de la cola, lo firma «sistema». Lo que se carga en cada
            despliegue, «despliegue».
          </Parrafo>
        </Ayuda>
      </h1>

      <Integridad integridad={integridad} />

      <div className="filtros-auditoria">
        <label>
          Acción
          <select value={filtros.accion ?? ''} onChange={(e) => filtrar({ accion: e.target.value || undefined })}>
            <option value="">Todas</option>
            {bitacora?.acciones.map((a) => (
              <option key={a.accion} value={a.accion}>
                {a.nombre}
              </option>
            ))}
          </select>
        </label>
        <label>
          Persona
          <select value={filtros.usuario ?? ''} onChange={(e) => filtrar({ usuario: e.target.value || undefined })}>
            <option value="">Todas</option>
            {bitacora?.usuarios.map((u) => (
              <option key={u} value={u}>
                {u}
              </option>
            ))}
          </select>
        </label>
        <label>
          Desde
          <input type="date" value={filtros.desde ?? ''} onChange={(e) => filtrar({ desde: e.target.value || undefined })} />
        </label>
        <label>
          Hasta
          <input type="date" value={filtros.hasta ?? ''} onChange={(e) => filtrar({ hasta: e.target.value || undefined })} />
        </label>
        {filtrando && (
          <button className="boton-chico" onClick={() => setFiltros({})}>
            Quitar filtros
          </button>
        )}
      </div>

      {falla && (
        <div className="nota nota-rechazo" role="alert">
          No se pudo traer la bitácora: {falla}
        </div>
      )}
      {bitacora === null && !falla && <p className="cargando">Cargando…</p>}
      {bitacora !== null && registros.length === 0 && (
        <p className="sin-nada">{filtrando ? 'Nada calza con esos filtros.' : 'Todavía no hay nada en la bitácora.'}</p>
      )}

      {registros.length > 0 && (
        <ol className="lista-auditoria">
          {registros.map((registro) => (
            <li key={registro.id} className="registro">
              <span className="registro-cuando">{fechaYHora.format(new Date(registro.ocurrido_en))}</span>
              <span className="registro-quien">{registro.usuario}</span>
              <span className="registro-que">
                <strong>{registro.nombre_de_la_accion}</strong>
                {registro.resumen && <span className="registro-resumen">{registro.resumen}</span>}
                <Detalle registro={registro} />
              </span>
            </li>
          ))}
        </ol>
      )}

      {bitacora?.hay_mas && (
        <button className="boton-suave ver-mas" onClick={verMasAntiguos} disabled={trayendo}>
          {trayendo ? 'Trayendo…' : 'Ver los anteriores'}
        </button>
      )}
    </section>
  )
}
