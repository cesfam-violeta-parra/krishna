// Las plantillas de estructura y proceso: IAAPS-1, 2.1 y 2.2, que no salen del REM sino
// de un documento —la autoevaluacion MAIS, la visita de supervision del Servicio de
// Salud—. Gestión Estratégica anota aqui lo que dice el documento, una vez por corte.
//
// Cada corte vale por si mismo: la visita de julio no se suma a la de mayo. Anotar de
// nuevo un corte no borra lo anterior, que queda en el historial; y si otro anoto
// mientras se editaba, no se pisa: se avisa y el formulario parte de lo que rige.
//
// Un punto que cuenta para el indice y no se respondio no es un no: no se sabe, y no se
// puede guardar hasta responderlo. Los que no cuentan —los farmacos que se revisan en la
// visita pero no son trazadores— pueden quedar sin responder.

import { useState } from 'react'
import type { FormEvent } from 'react'

import { RechazoDelServicio, api } from '../datos/api'
import { usePuede, useSesionActual } from '../datos/sesion'
import type { AnotacionDeCorte, IndicadorDePlantilla, PuntoDePlantilla } from '../datos/tipos'
import { useEstablecimientos } from '../datos/useEstablecimientos'
import { usePlantillas } from '../datos/usePlantillas'
import { CORTES, HASTA_QUE_MES, ultimoCorteTerminado, dosDecimales, fechaCorta, porCodigo } from '../formatos'
import '../estilos/plantillas.css'
import Ayuda, { Parrafo } from '../partes/Ayuda'

// Una fecha de documento, que viene como 2026-05-20, sin correrse un dia por la zona.
function fechaDelDocumento(iso: string) {
  const [anio, mes, dia] = iso.split('-').map(Number)
  return fechaCorta.format(new Date(Date.UTC(anio, mes - 1, dia, 12)))
}

function hoyEnIso() {
  const hoy = new Date()
  const dos = (n: number) => String(n).padStart(2, '0')
  return `${hoy.getFullYear()}-${dos(hoy.getMonth() + 1)}-${dos(hoy.getDate())}`
}

// Lo que dice una anotacion, en una linea: el porcentaje y de donde sale.
function loQueDice(indicador: IndicadorDePlantilla, anotacion: AnotacionDeCorte) {
  if (indicador.plantilla.tipo === 'si_o_no') return anotacion.numerador === 1 ? 'Sí' : 'No'
  return `${anotacion.numerador} de ${anotacion.denominador} trazadores`
}

const FUENTE_DE_EJEMPLO: Record<string, string> = {
  'IAAPS-1': 'Plataforma de autoevaluación MAIS',
}

function Formulario(props: {
  indicador: IndicadorDePlantilla
  establecimiento: number
  anio: number
  corte: number
  alGuardar: () => void
  alCambiarEntreMedio: () => void
  alCancelar: () => void
}) {
  const { indicador, establecimiento, anio, corte } = props
  const vigente = indicador.anotaciones[String(corte)] ?? null
  const { tipo, pregunta, puntos } = indicador.plantilla

  const [respuestas, setRespuestas] = useState<Record<string, boolean>>(() => ({ ...(vigente?.respuestas ?? {}) }))
  // El documento y la fecha parten vacios a proposito: una anotacion nueva casi siempre
  // viene de otro documento.
  const [fuente, setFuente] = useState('')
  const [fecha, setFecha] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [rechazo, setRechazo] = useState<string | null>(null)

  const queCuentan = puntos.filter((p) => p.cuenta)
  const faltan = queCuentan.filter((p) => !(p.clave in respuestas)).length
  const si = queCuentan.filter((p) => respuestas[p.clave] === true).length
  const listo = faltan === 0 && fuente.trim() !== '' && fecha !== '' && !enviando

  function responder(clave: string, valor: boolean) {
    setRespuestas((antes) => ({ ...antes, [clave]: valor }))
  }

  function guardar(evento: FormEvent) {
    evento.preventDefault()
    if (!listo) return
    setEnviando(true)
    setRechazo(null)
    api
      .anotarPlantilla(establecimiento, indicador.codigo, {
        anio,
        corte,
        respuestas,
        fuente: fuente.trim(),
        fecha_del_documento: fecha,
        en_lugar_de: vigente?.id ?? null,
      })
      .then(props.alGuardar)
      .catch((e: Error) => {
        if (e instanceof RechazoDelServicio && e.codigo === 409) props.alCambiarEntreMedio()
        else setRechazo(e.message)
      })
      .finally(() => setEnviando(false))
  }

  // La lista se muestra por grupo, en el orden del anexo.
  const grupos: { grupo: string; puntos: PuntoDePlantilla[] }[] = []
  for (const punto of puntos) {
    const grupo = punto.grupo ?? ''
    const ultimo = grupos[grupos.length - 1]
    if (ultimo?.grupo === grupo) ultimo.puntos.push(punto)
    else grupos.push({ grupo, puntos: [punto] })
  }

  return (
    <form className="formulario-meta" onSubmit={guardar}>
      {tipo === 'si_o_no' ? (
        <fieldset className="clases-de-meta">
          <legend>{pregunta}</legend>
          {[true, false].map((valor) => (
            <label key={String(valor)}>
              <input
                type="radio"
                name={`respuesta-${indicador.codigo}`}
                checked={respuestas.respuesta === valor}
                onChange={() => responder('respuesta', valor)}
              />
              {valor ? 'Sí' : 'No'}
            </label>
          ))}
        </fieldset>
      ) : (
        <div className="puntos">
          <div className="puntos-cabeza">
            <p className="formulario-nota">{pregunta}</p>
            <button
              type="button"
              className="boton-chico"
              onClick={() => setRespuestas(Object.fromEntries(puntos.map((p) => [p.clave, true])))}
            >
              Marcar todos como disponibles
            </button>
          </div>
          {grupos.map(({ grupo, puntos: delGrupo }) => (
            <fieldset key={grupo} className="puntos-grupo">
              <legend>{grupo}</legend>
              {delGrupo.map((punto) => (
                <div key={punto.clave} className="punto">
                  <span className="punto-nombre">
                    {punto.nombre}
                    {!punto.cuenta && <span className="punto-no-cuenta">no cuenta para el índice</span>}
                  </span>
                  <span className="punto-respuesta" role="radiogroup" aria-label={punto.nombre}>
                    {[true, false].map((valor) => (
                      <label key={String(valor)}>
                        <input
                          type="radio"
                          name={`punto-${punto.clave}`}
                          checked={respuestas[punto.clave] === valor}
                          onChange={() => responder(punto.clave, valor)}
                        />
                        {valor ? 'Sí' : 'No'}
                      </label>
                    ))}
                  </span>
                </div>
              ))}
            </fieldset>
          ))}
        </div>
      )}

      <p className="formulario-nota" aria-live="polite">
        {faltan > 0
          ? `Falta responder ${faltan === 1 ? 'un punto que cuenta' : `${faltan} puntos que cuentan`}: sin eso no hay cifra.`
          : tipo === 'lista'
            ? `${si} de ${queCuentan.length} trazadores disponibles: ${dosDecimales.format((si * 100) / queCuentan.length)} %.`
            : `Vale ${respuestas.respuesta ? '100' : '0'} %.`}
      </p>

      <div className="campo">
        <label htmlFor={`fuente-${indicador.codigo}`}>
          El documento del que sale
          <Ayuda sobre="Qué documento escribir">
            El documento donde se miró lo que se anota, como el formulario de la visita de supervisión.{' '}
            {vigente
              ? `La anotación de ahora dice: ${vigente.fuente}, del ${fechaDelDocumento(vigente.fecha_del_documento)}. No se borra: queda en el historial.`
              : 'Es la primera anotación de este corte.'}
          </Ayuda>
        </label>
        <input
          id={`fuente-${indicador.codigo}`}
          autoComplete="off"
          maxLength={300}
          value={fuente}
          onChange={(evento) => setFuente(evento.target.value)}
          placeholder={FUENTE_DE_EJEMPLO[indicador.codigo] ?? 'Formulario de visita de supervisión, Servicio de Salud'}
        />
      </div>
      <div className="campo">
        <label htmlFor={`fecha-${indicador.codigo}`}>La fecha del documento</label>
        <input
          id={`fecha-${indicador.codigo}`}
          type="date"
          max={hoyEnIso()}
          value={fecha}
          onChange={(evento) => setFecha(evento.target.value)}
        />
      </div>

      {rechazo && (
        <div className="nota nota-rechazo" role="alert">
          No se guardó: {rechazo}
        </div>
      )}

      <div className="panel-botones">
        <button type="button" className="boton-suave" onClick={props.alCancelar}>
          Cancelar
        </button>
        <button type="submit" className="boton" disabled={!listo}>
          {enviando ? 'Guardando…' : 'Guardar la anotación'}
        </button>
      </div>
    </form>
  )
}

export default function Plantillas({ alAnotar }: { alAnotar: () => void }) {
  const { establecimientos, elegido, elegir, error: errorDeEstablecimientos } = useEstablecimientos()
  const { sesion } = useSesionActual()
  const puedeAnotar = usePuede('anotar_plantillas')
  const anioActual = new Date().getFullYear()
  const [anio, setAnio] = useState(anioActual)
  const [corte, setCorte] = useState(ultimoCorteTerminado)
  const { plantillas, error, recargar } = usePlantillas(elegido, anio)
  const [abierto, setAbierto] = useState<string | null>(null)
  const [aviso, setAviso] = useState<{ codigo: string; tipo: 'guardada' | 'cambio' } | null>(null)

  const establecimiento = establecimientos?.find((e) => e.id === elegido) ?? null
  const falla = errorDeEstablecimientos ?? error
  const ordenadas = [...(plantillas ?? [])].sort(porCodigo)

  // Cuantas plantillas que se evaluan en un corte todavia no tienen su anotacion.
  function porAnotar(c: number) {
    return ordenadas.filter((i) => i.cortes.includes(c) && !i.anotaciones[String(c)]).length
  }

  function cambiarDeCorte(nuevo: number) {
    setCorte(nuevo)
    setAbierto(null)
    setAviso(null)
  }

  return (
    <section className="tarjeta" aria-labelledby="titulo-plantillas">
      <h1 className="titulo" id="titulo-plantillas">
        Plantillas
        <Ayuda sobre="Qué son las plantillas">
          <Parrafo>
            IAAPS-1, 2.1 y 2.2 no salen del REM sino de un documento: la autoevaluación MAIS y la visita de supervisión
            del Servicio de Salud{establecimiento ? ` a ${establecimiento.nombre}` : ''}.
          </Parrafo>
          <Parrafo>
            Se anotan aquí, una vez por corte, y cada corte vale por sí mismo. Queda quién anotó, cuándo, con qué
            documento y de qué fecha.
          </Parrafo>
        </Ayuda>
      </h1>

      <div className="elecciones-poblacion">
        {establecimientos && establecimientos.length > 1 && (
          <label className="elegir-establecimiento">
            Establecimiento
            <select value={elegido ?? ''} onChange={(evento) => elegir(Number(evento.target.value))}>
              {establecimientos.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.nombre} · DEIS {e.codigo_deis}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="elegir-establecimiento">
          Año
          <select
            value={anio}
            onChange={(evento) => {
              setAnio(Number(evento.target.value))
              setAbierto(null)
              setAviso(null)
            }}
          >
            {[anioActual - 1, anioActual].map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="pestanas" role="tablist" aria-label="Cortes">
        {CORTES.map((c) => (
          <button
            key={c}
            role="tab"
            className="pestana"
            aria-selected={corte === c}
            onClick={() => cambiarDeCorte(c)}
          >
            Corte {c} <span className="pestana-cuenta">a {HASTA_QUE_MES[c]}</span>
            {porAnotar(c) > 0 && (
              <span className="pestana-pendiente" title="Por anotar">
                {porAnotar(c)} por anotar
              </span>
            )}
          </button>
        ))}
      </div>

      {falla && (
        <div className="nota nota-rechazo" role="alert">
          No se pudieron traer las plantillas: {falla}
        </div>
      )}
      {elegido !== null && plantillas === null && !falla && <p className="cargando">Cargando…</p>}

      {/* Un referente ve solo las de su unidad, y puede que su unidad no tenga ninguna: sin
          decirlo, la pantalla vacia parecia una falla. */}
      {plantillas && ordenadas.length === 0 && (
        <p className="formulario-nota">
          {!sesion.ve_solo_su_unidad
            ? `El catálogo de ${anio} no tiene indicadores que se anoten por plantilla.`
            : sesion.unidad === null
              ? 'Tu usuario todavía no tiene una unidad asignada, así que no ves ningún indicador.'
              : `Ningún indicador de ${sesion.unidad} se anota por plantilla en ${anio}.`}
        </p>
      )}

      {plantillas && ordenadas.length > 0 && (
        <ul className="lista-metas" role="tabpanel" aria-label={`Corte ${corte}`}>
          {ordenadas.map((indicador) => {
            const seEvalua = indicador.cortes.includes(corte)
            const anotacion = indicador.anotaciones[String(corte)] ?? null
            const editando = abierto === indicador.codigo
            return (
              <li key={indicador.codigo} className="meta">
                <div className="meta-fila">
                  <span className="meta-indicador">
                    <span className="meta-codigo">{indicador.codigo}</span>
                    <span className="meta-enunciado">{indicador.enunciado}</span>
                  </span>
                  <span className="meta-rige">
                    {!seEvalua ? (
                      <>
                        <span className="meta-valor sin-meta">No se evalúa</span>
                        <span className="meta-de-donde">
                          Solo en los cortes {indicador.cortes.join(' y ')}.
                        </span>
                      </>
                    ) : anotacion ? (
                      <>
                        <span className="meta-valor cifra">{dosDecimales.format(anotacion.valor)} %</span>
                        <span className="meta-de-donde" title={anotacion.fuente}>
                          {loQueDice(indicador, anotacion)} · {anotacion.fuente} ·{' '}
                          {fechaDelDocumento(anotacion.fecha_del_documento)}
                        </span>
                      </>
                    ) : (
                      <>
                        <span className="meta-valor sin-meta">Sin anotar</span>
                        <span className="meta-de-donde">Todavía no se anota este corte.</span>
                      </>
                    )}
                  </span>
                  <span className="meta-acciones">
                    {seEvalua && puedeAnotar && (
                      <button
                        className="boton-chico"
                        aria-expanded={editando}
                        aria-label={`${anotacion ? 'Cambiar' : 'Anotar'} el corte ${corte} de ${indicador.codigo}`}
                        onClick={() => {
                          setAviso(null)
                          setAbierto(editando ? null : indicador.codigo)
                        }}
                      >
                        {anotacion ? 'Cambiar' : 'Anotar'}
                      </button>
                    )}
                  </span>
                </div>

                {aviso?.codigo === indicador.codigo && (
                  <div className={aviso.tipo === 'cambio' ? 'nota nota-rechazo meta-aviso' : 'nota meta-aviso'} role="status">
                    {aviso.tipo === 'cambio'
                      ? 'No se guardó: alguien anotó este corte mientras lo editabas. El formulario ahora parte de lo que rige; revísalo antes de volver a guardar.'
                      : `Quedó anotado el corte ${corte} de ${indicador.codigo}.`}
                  </div>
                )}

                {editando && elegido !== null && (
                  <Formulario
                    // Si la anotacion cambio por debajo, el formulario parte de nuevo.
                    key={`${corte}-${anotacion?.id ?? 'sin-anotar'}`}
                    indicador={indicador}
                    establecimiento={elegido}
                    anio={anio}
                    corte={corte}
                    alGuardar={() => {
                      setAbierto(null)
                      setAviso({ codigo: indicador.codigo, tipo: 'guardada' })
                      recargar()
                      alAnotar()
                    }}
                    alCambiarEntreMedio={() => {
                      setAviso({ codigo: indicador.codigo, tipo: 'cambio' })
                      recargar()
                    }}
                    alCancelar={() => setAbierto(null)}
                  />
                )}
              </li>
            )
          })}
        </ul>
      )}

    </section>
  )
}
