// Las metas: lo que el Servicio de Salud le exige al establecimiento en cada indicador.
//
// Llegan por oficio y cuando llegan, asi que se pueden poner aqui mismo, el dia que
// llega el documento, sin esperar a que alguien edite el catalogo y despliegue.
//
// Tres cosas que la pantalla no deja pasar, y que el servicio vuelve a revisar:
// ninguna meta sin el documento que la fija; cambiar una no borra la anterior, que
// queda en el historial; y si otro la cambio mientras se editaba, no se pisa: se avisa
// y se muestra la que rige ahora.
//
// La meta no es cumplimiento, y por eso aqui no hay verde ni rojo: esos dos colores
// dicen si una medicion alcanza su meta, y esta pantalla no mide nada.

import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { RechazoDelServicio, api } from '../datos/api'
import { usePuede } from '../datos/sesion'
import type { IndicadorConSuMeta, Meta, MetaDelHistorial, OrigenDeMeta } from '../datos/tipos'
import { useMetas } from '../datos/useMetas'
import { fechaCorta, porCodigo } from '../formatos'
import '../estilos/metas.css'
import Ayuda, { Parrafo } from '../partes/Ayuda'

// Una meta se muestra como se escribio: 11,2 y no 11,20. Con dos decimales fijos, una
// meta de 100 % se leeria «100,00» y una de 1 consulta por habitante, «1,00».
const comoNumero = new Intl.NumberFormat('es-CL', { maximumFractionDigits: 4 })
const SIN_NUMERO: Record<Exclude<Meta['clase'], 'numero'>, string> = {
  no_aplica: 'No aplica',
  linea_base: 'Línea base',
}

const DE_DONDE: Record<OrigenDeMeta, string> = {
  catalogo: 'del catálogo',
  pantalla: 'puesta a mano',
}

// En la fila el origen va primero: el documento puede ser largo y se corta, y que una
// meta se haya puesto a mano es lo que no se puede perder de vista.
const DE_DONDE_AL_INICIO: Record<OrigenDeMeta, string> = {
  catalogo: 'Del catálogo',
  pantalla: 'Puesta a mano',
}

const COMO_SE_CUMPLE = {
  hacia_arriba: 'Se cumple al llegar a la meta o pasarla.',
  hacia_abajo: 'Se cumple al quedar en la meta o por debajo.',
}

function loQueDice(meta: Meta) {
  if (meta.clase === 'numero' && meta.valor !== null) return comoNumero.format(meta.valor)
  return SIN_NUMERO[meta.clase as keyof typeof SIN_NUMERO] ?? meta.clase
}

// Se acepta la coma, que es como se escribe aqui, y tambien el punto. Uno solo: con
// «1.000» no se sabria si es mil o uno. Un «%» al final se acepta y se quita: es como
// viene escrita la meta en el oficio.
function leerNumero(texto: string): string | null {
  const limpio = texto.trim().replace(/\s*%$/, '')
  if (!/^\d+([.,]\d+)?$/.test(limpio)) return null
  return limpio.replace(',', '.')
}

type Abierta = { clave: string; que: 'editar' | 'historial' }

function claveDe(indicador: IndicadorConSuMeta) {
  return `${indicador.codigo}·${indicador.anio_normativo}`
}

function Formulario(props: {
  indicador: IndicadorConSuMeta
  establecimiento: number
  alGuardar: () => void
  // Otro guardo una mientras se editaba. El formulario se vuelve a armar con la que
  // rige ahora, asi que el aviso lo muestra la fila y no el formulario.
  alCambiarEntreMedio: () => void
  alCancelar: () => void
}) {
  const { indicador, establecimiento, alGuardar, alCambiarEntreMedio, alCancelar } = props
  const vigente = indicador.meta
  const admiteNumero = indicador.sentido !== null

  const [clase, setClase] = useState<Meta['clase']>(
    vigente?.clase ?? (admiteNumero ? 'numero' : 'linea_base'),
  )
  const [valor, setValor] = useState(
    vigente?.clase === 'numero' && vigente.valor !== null ? comoNumero.format(vigente.valor) : '',
  )
  // El documento parte vacio a proposito: una meta nueva casi siempre viene de un
  // oficio nuevo, y si se arrastrara el anterior seria facil guardarla a nombre de un
  // documento que no la dice.
  const [fuente, setFuente] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [rechazo, setRechazo] = useState<string | null>(null)

  const numero = clase === 'numero' ? leerNumero(valor) : null
  const numeroMalEscrito = clase === 'numero' && valor.trim() !== '' && numero === null
  const listo = fuente.trim() !== '' && (clase !== 'numero' || numero !== null) && !enviando

  function guardar(evento: FormEvent) {
    evento.preventDefault()
    if (!listo) return

    setEnviando(true)
    setRechazo(null)
    api
      .ponerMeta(establecimiento, indicador.codigo, {
        anio_normativo: indicador.anio_normativo,
        clase,
        valor: clase === 'numero' ? numero : null,
        fuente: fuente.trim(),
        en_lugar_de: vigente?.id ?? null,
      })
      .then(alGuardar)
      .catch((e: Error) => {
        // Otro guardo una mientras tanto: se trae la que rige ahora, para que se vea
        // que se va a reemplazar antes de volver a intentar.
        if (e instanceof RechazoDelServicio && e.codigo === 409) alCambiarEntreMedio()
        else setRechazo(e.message)
      })
      .finally(() => setEnviando(false))
  }

  const idDe = (que: string) => `${que}-${claveDe(indicador)}`

  return (
    <form className="formulario-meta" onSubmit={guardar}>
      <fieldset className="clases-de-meta">
        <legend>
          La meta es
          <Ayuda sobre="Qué significa cada opción">
            <Parrafo>
              <strong>Un número</strong>: la cifra que el documento exige.
            </Parrafo>
            <Parrafo>
              <strong>No aplica</strong>: el documento dice que este año no se exige nada.
            </Parrafo>
            <Parrafo>
              <strong>Línea base</strong>: este año se mide para conocer el punto de partida, sin exigir una cifra.
            </Parrafo>
            {!admiteNumero && (
              <Parrafo>
                Este indicador no dice hacia dónde se cumple, así que no admite un número. Eso se declara en el
                catálogo.
              </Parrafo>
            )}
          </Ayuda>
        </legend>
        <label>
          <input
            type="radio"
            name={idDe('clase')}
            checked={clase === 'numero'}
            disabled={!admiteNumero}
            onChange={() => setClase('numero')}
          />
          Un número
        </label>
        <label>
          <input
            type="radio"
            name={idDe('clase')}
            checked={clase === 'no_aplica'}
            onChange={() => setClase('no_aplica')}
          />
          No aplica
        </label>
        <label>
          <input
            type="radio"
            name={idDe('clase')}
            checked={clase === 'linea_base'}
            onChange={() => setClase('linea_base')}
          />
          Línea base
        </label>
      </fieldset>

      {clase === 'numero' && (
        <div className="campo">
          <label htmlFor={idDe('valor')}>
            El número
            <Ayuda sobre="Cómo escribir el número">
              En la misma unidad en que se mide el indicador, por ejemplo 11,2 o 94,5 %.{' '}
              {indicador.sentido && COMO_SE_CUMPLE[indicador.sentido]}
              {indicador.meta_nacional && ` La meta nacional es ${indicador.meta_nacional}.`}
            </Ayuda>
          </label>
          <input
            id={idDe('valor')}
            inputMode="decimal"
            autoComplete="off"
            value={valor}
            onChange={(evento) => setValor(evento.target.value)}
            aria-invalid={numeroMalEscrito}
            aria-describedby={numeroMalEscrito ? idDe('ayuda-valor') : undefined}
          />
          {numeroMalEscrito && (
            <p className="formulario-nota formulario-error" id={idDe('ayuda-valor')}>
              Escríbelo como número, por ejemplo 11,2.
            </p>
          )}
        </div>
      )}

      <div className="campo">
        <label htmlFor={idDe('fuente')}>
          El documento que la fija
          <Ayuda sobre="Qué documento escribir">
            El oficio o la resolución que fija la meta, con su número y fecha.{' '}
            {vigente
              ? `La de ahora dice: ${vigente.fuente}. No se borra: queda en el historial.`
              : 'Es la primera meta de este indicador para este año.'}
          </Ayuda>
        </label>
        <input
          id={idDe('fuente')}
          autoComplete="off"
          maxLength={300}
          value={fuente}
          onChange={(evento) => setFuente(evento.target.value)}
          placeholder="Ord. N°312 del 2 de octubre de 2026"
        />
      </div>

      {rechazo && (
        <div className="nota nota-rechazo" role="alert">
          No se guardó: {rechazo}
        </div>
      )}

      <div className="panel-botones">
        <button type="button" className="boton-suave" onClick={alCancelar}>
          Cancelar
        </button>
        <button type="submit" className="boton" disabled={!listo}>
          {enviando ? 'Guardando…' : 'Guardar la meta'}
        </button>
      </div>
    </form>
  )
}

// El historial se pide recien al abrirlo.
function Historial({ establecimiento, indicador }: { establecimiento: number; indicador: IndicadorConSuMeta }) {
  const [metas, setMetas] = useState<MetaDelHistorial[] | null>(null)
  const [falla, setFalla] = useState<string | null>(null)
  const { codigo, anio_normativo } = indicador

  useEffect(() => {
    let vigente = true
    api
      .historialDeMeta(establecimiento, codigo, anio_normativo)
      .then((lista) => vigente && setMetas(lista))
      .catch((e: Error) => vigente && setFalla(e.message))
    return () => {
      vigente = false
    }
  }, [establecimiento, codigo, anio_normativo])

  if (falla) return <p className="meta-historial">No se pudo ver el historial: {falla}</p>
  if (!metas) return <p className="meta-historial">Cargando el historial…</p>

  return (
    <ol className="meta-historial">
      {metas.map((m) => (
        <li key={m.id} className={m.vigente ? 'rige' : undefined}>
          <span className="historial-valor cifra">{loQueDice(m)}</span>
          <span className="historial-fuente">{m.fuente}</span>
          <span className="historial-cuando">
            {DE_DONDE[m.origen] ?? m.origen}
            {m.registrado_por && ` por ${m.registrado_por}`}, {fechaCorta.format(new Date(m.registrado_en))}
            {m.vigente && ' · rige'}
          </span>
        </li>
      ))}
    </ol>
  )
}

export default function Metas({ alCambiarUnaMeta }: { alCambiarUnaMeta: () => void }) {
  const { establecimientos, elegido, elegir, metas, error, recargar } = useMetas()
  // Ver las metas es de todos; ponerlas, de quien tiene el permiso.
  const puedePoner = usePuede('poner_metas')
  const [abierta, setAbierta] = useState<Abierta | null>(null)
  const [guardada, setGuardada] = useState<string | null>(null)
  // La fila donde otro guardo una meta mientras se editaba.
  const [cambioEntreMedio, setCambioEntreMedio] = useState<string | null>(null)
  // Para ir directo a lo que falta: solo los indicadores sin meta.
  const [soloSinMeta, setSoloSinMeta] = useState(false)

  const establecimiento = establecimientos?.find((e) => e.id === elegido) ?? null
  const ordenadas = [...(metas ?? [])].sort(
    (a, b) => a.familia.localeCompare(b.familia) || b.anio_normativo - a.anio_normativo || porCodigo(a, b),
  )
  // Una seccion por familia y año: las metas de 2026 no se mezclan con las de 2027.
  const grupos: { titulo: string; anio: number; indicadores: IndicadorConSuMeta[] }[] = []
  for (const indicador of ordenadas) {
    const titulo = `${indicador.familia} ${indicador.anio_normativo}`
    const ultimo = grupos[grupos.length - 1]
    if (ultimo?.titulo === titulo) ultimo.indicadores.push(indicador)
    else grupos.push({ titulo, anio: indicador.anio_normativo, indicadores: [indicador] })
  }
  // El año mas nuevo va abierto; los anteriores, plegados: se consultan, no se trabajan.
  const anioMasNuevo = Math.max(0, ...grupos.map((g) => g.anio))
  const faltanDelNuevo = grupos
    .filter((g) => g.anio === anioMasNuevo)
    .flatMap((g) => g.indicadores)
    .filter((i) => i.meta === null)
  const delNuevo = grupos.filter((g) => g.anio === anioMasNuevo).flatMap((g) => g.indicadores).length

  function alternar(indicador: IndicadorConSuMeta, que: Abierta['que']) {
    const clave = claveDe(indicador)
    setGuardada(null)
    setCambioEntreMedio(null)
    setAbierta(abierta?.clave === clave && abierta.que === que ? null : { clave, que })
  }

  return (
    <section className="tarjeta" aria-labelledby="titulo-metas">
      <h1 className="titulo" id="titulo-metas">
        Metas
        <Ayuda sobre="Qué son las metas">
          Lo que el Servicio de Salud le exige {establecimiento ? `a ${establecimiento.nombre}` : 'al establecimiento'}{' '}
          en cada indicador, con el documento que lo fija. Cuando llega un oficio nuevo, la meta se cambia aquí. La
          anterior no se borra: queda en el historial, con quién la puso y cuándo.
        </Ayuda>
      </h1>

      {metas !== null && delNuevo > 0 && (
        <div className="metas-resumen">
          <span className={faltanDelNuevo.length === 0 ? 'chip en-rango' : 'chip neutro'}>
            <span className="glifo" aria-hidden="true">
              {faltanDelNuevo.length === 0 ? '●' : '—'}
            </span>
            {faltanDelNuevo.length === 0
              ? `Todas las metas de ${anioMasNuevo} están puestas`
              : `Faltan ${faltanDelNuevo.length} de ${delNuevo} metas de ${anioMasNuevo}`}
          </span>
          {faltanDelNuevo.length > 0 && (
            <label className="interruptor">
              <input type="checkbox" checked={soloSinMeta} onChange={(e) => setSoloSinMeta(e.target.checked)} />
              Ver solo las que faltan
            </label>
          )}
        </div>
      )}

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

      {error && (
        <div className="nota nota-rechazo" role="alert">
          No se pudieron traer las metas: {error}
        </div>
      )}

      {guardada && (
        <div className="nota" role="status">
          {guardada}
        </div>
      )}

      {establecimientos !== null && establecimientos.length === 0 && (
        <p className="sin-nada">Todavía no hay ningún establecimiento registrado.</p>
      )}
      {elegido !== null && metas === null && !error && <p className="cargando">Cargando…</p>}

      {grupos.map((grupo) => {
        const visibles = soloSinMeta ? grupo.indicadores.filter((i) => i.meta === null) : grupo.indicadores
        if (visibles.length === 0) return null
        const lista = (
          <ul className="lista-metas">
            {visibles.map((indicador) => {
              const clave = claveDe(indicador)
              const editando = abierta?.clave === clave && abierta.que === 'editar'
              const mirando = abierta?.clave === clave && abierta.que === 'historial'
              const { meta } = indicador
              return (
                <li key={clave} className="meta">
                  <div className="meta-fila">
                    <span className="meta-indicador">
                      <span className="meta-codigo">{indicador.codigo}</span>
                      <span className="meta-enunciado">{indicador.enunciado}</span>
                    </span>
                    <span className="meta-rige">
                      <span className={meta ? 'meta-valor cifra' : 'meta-valor sin-meta'}>
                        {meta ? loQueDice(meta) : 'Sin meta'}
                      </span>
                      <span className="meta-de-donde" title={meta?.fuente ?? undefined}>
                        {meta
                          ? `${DE_DONDE_AL_INICIO[meta.origen] ?? meta.origen} · ${meta.fuente}`
                          : 'Ningún documento la ha fijado todavía.'}
                      </span>
                    </span>
                    <span className="meta-acciones">
                      {indicador.anteriores > 0 && (
                        <button
                          className="boton-chico"
                          aria-expanded={mirando}
                          aria-label={`${mirando ? 'Ocultar' : 'Ver'} el historial de ${indicador.codigo}`}
                          onClick={() => alternar(indicador, 'historial')}
                        >
                          {mirando ? 'Ocultar' : `Historial (${indicador.anteriores + 1})`}
                        </button>
                      )}
                      {puedePoner && (
                        <button
                          className="boton-chico"
                          aria-expanded={editando}
                          aria-label={`${meta ? 'Cambiar' : 'Poner'} la meta de ${indicador.codigo}`}
                          onClick={() => alternar(indicador, 'editar')}
                        >
                          {meta ? 'Cambiar' : 'Poner'}
                        </button>
                      )}
                    </span>
                  </div>

                  {/* El servicio dice que hay que volver a abrirla, pero la pantalla ya la
                      trajo: aqui se dice lo que de verdad paso. */}
                  {editando && cambioEntreMedio === clave && (
                    <div className="nota nota-rechazo meta-aviso" role="alert">
                      No se guardó: alguien cambió esta meta mientras la editabas. Arriba está la que rige
                      ahora; revísala antes de volver a guardar.
                    </div>
                  )}
                  {editando && elegido !== null && (
                    <Formulario
                      // Si la meta cambio por debajo, el formulario parte de nuevo con la
                      // que rige ahora.
                      key={meta?.id ?? 'sin-meta'}
                      indicador={indicador}
                      establecimiento={elegido}
                      alGuardar={() => {
                        setAbierta(null)
                        setCambioEntreMedio(null)
                        setGuardada(`Quedó guardada la meta de ${indicador.codigo}.`)
                        recargar()
                        alCambiarUnaMeta()
                      }}
                      alCambiarEntreMedio={() => {
                        setCambioEntreMedio(clave)
                        recargar()
                      }}
                      alCancelar={() => {
                        setAbierta(null)
                        setCambioEntreMedio(null)
                      }}
                    />
                  )}
                  {mirando && elegido !== null && (
                    <Historial establecimiento={elegido} indicador={indicador} />
                  )}
                </li>
              )
            })}
          </ul>
        )
        return grupo.anio === anioMasNuevo ? (
          <div key={grupo.titulo}>
            <h2 className="titulo-seccion metas-titulo">{grupo.titulo}</h2>
            {lista}
          </div>
        ) : (
          <details key={grupo.titulo} className="metas-anteriores">
            <summary>
              {grupo.titulo} <span className="mas-graficos-cuenta">años anteriores, para consultar</span>
            </summary>
            {lista}
          </details>
        )
      })}
    </section>
  )
}
