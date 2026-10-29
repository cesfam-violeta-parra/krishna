// Los compromisos de gestion de un indicador, en su ficha (RF12, HU-11, HU-28).
//
// Cuando un indicador va mal, aqui se anota que se va a hacer, quien lo hace y para
// cuando; o una observacion, si alguien cree que la cifra esta mal. Despues se anota si el
// compromiso se cumplio. Nada se corrige: lo que pasa despues queda como seguimiento, y
// el compromiso sigue diciendo lo que se prometio.
//
// Lo ve la unidad del indicador y Dirección; lo anota el referente de la unidad y Gestión
// Estratégica. Quien no puede verlos no ve el bloque.

import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../datos/api'
import { usePuede } from '../datos/sesion'
import type { Compromiso, EstadoDelCompromiso, TipoDeCompromiso } from '../datos/tipos'
import { useCompromisos } from '../datos/useCompromisos'
import { corteDeHoy, fechaCorta, fechaDelDia } from '../formatos'
import Ayuda, { Parrafo } from './Ayuda'
import '../estilos/compromisos.css'

// Lo que dice el estado de un compromiso, con un glifo que no depende del color. Verde y
// rojo quedan para si un indicador alcanza su meta: aqui no se usan.
const ASPECTO_DEL_COMPROMISO: Record<EstadoDelCompromiso | 'vencido', { clase: string; glifo: string; texto: string }> = {
  pendiente: { clase: 'neutro', glifo: '○', texto: 'Pendiente' },
  vencido: { clase: 'vencido', glifo: '!', texto: 'Vencido' },
  cumplido: { clase: 'neutro', glifo: '✓', texto: 'Cumplido' },
  no_cumplido: { clase: 'sin-dato', glifo: '✕', texto: 'No se cumplió' },
}

function hoyComoDia() {
  const hoy = new Date()
  const dos = (n: number) => String(n).padStart(2, '0')
  return `${hoy.getFullYear()}-${dos(hoy.getMonth() + 1)}-${dos(hoy.getDate())}`
}

export function ChipDelCompromiso({ compromiso }: { compromiso: Compromiso }) {
  if (compromiso.tipo === 'observacion' || compromiso.estado === null) {
    return <span className="chip neutro">Observación</span>
  }
  const aspecto = ASPECTO_DEL_COMPROMISO[compromiso.vencido ? 'vencido' : compromiso.estado]
  return (
    <span className={`chip ${aspecto.clase}`}>
      <span className="glifo" aria-hidden="true">
        {aspecto.glifo}
      </span>
      {aspecto.texto}
    </span>
  )
}

const QUE_SE_ANOTA: Record<EstadoDelCompromiso, string> = {
  cumplido: 'Se cumplió',
  no_cumplido: 'No se cumplió',
  pendiente: 'Volver a pendiente',
}

// Lo que se puede anotar de un compromiso: si esta pendiente, que se cumplio o que no; si
// ya se cerro, volverlo a pendiente. Con una nota opcional.
export function Seguimiento({ compromiso, alAnotar }: { compromiso: Compromiso; alAnotar: () => void }) {
  const [eligiendo, setEligiendo] = useState<EstadoDelCompromiso | null>(null)
  const [nota, setNota] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [rechazo, setRechazo] = useState<string | null>(null)

  if (compromiso.tipo !== 'compromiso' || compromiso.estado === null) return null
  const opciones: EstadoDelCompromiso[] =
    compromiso.estado === 'pendiente' ? ['cumplido', 'no_cumplido'] : ['pendiente']

  function guardar(evento: FormEvent) {
    evento.preventDefault()
    if (eligiendo === null) return
    setEnviando(true)
    setRechazo(null)
    api
      .seguirCompromiso(compromiso.id, eligiendo, nota.trim() || null)
      .then(() => {
        setEligiendo(null)
        setNota('')
        alAnotar()
      })
      .catch((e: Error) => setRechazo(e.message))
      .finally(() => setEnviando(false))
  }

  if (eligiendo === null) {
    return (
      <div className="compromiso-acciones">
        {opciones.map((estado) => (
          <button key={estado} className="boton-chico" onClick={() => setEligiendo(estado)}>
            {QUE_SE_ANOTA[estado]}
          </button>
        ))}
      </div>
    )
  }
  return (
    <form className="compromiso-seguimiento" onSubmit={guardar}>
      <div className="campo">
        <label htmlFor={`nota-${compromiso.id}`}>
          {QUE_SE_ANOTA[eligiendo]}. Una nota, si quieres
        </label>
        <input
          id={`nota-${compromiso.id}`}
          autoComplete="off"
          maxLength={1000}
          value={nota}
          onChange={(evento) => setNota(evento.target.value)}
          placeholder="Por ejemplo: se rescataron doce gestantes"
          autoFocus
        />
      </div>
      {rechazo && (
        <div className="nota nota-rechazo" role="alert">
          No se guardó: {rechazo}
        </div>
      )}
      <div className="panel-botones">
        <button type="button" className="boton-suave" onClick={() => setEligiendo(null)}>
          Cancelar
        </button>
        <button type="submit" className="boton" disabled={enviando}>
          {enviando ? 'Guardando…' : 'Guardar'}
        </button>
      </div>
    </form>
  )
}

// Lo que se prometio y lo que paso despues, del primero al ultimo.
export function LoQuePaso({ compromiso }: { compromiso: Compromiso }) {
  if (compromiso.seguimiento.length === 0) return null
  return (
    <ul className="compromiso-historial">
      {compromiso.seguimiento.map((s) => (
        <li key={s.id}>
          {ASPECTO_DEL_COMPROMISO[s.estado].texto} · {fechaCorta.format(new Date(s.anotado_en))} · {s.anotado_por}
          {s.nota && <span className="compromiso-nota">{s.nota}</span>}
        </li>
      ))}
    </ul>
  )
}

function Formulario(props: {
  establecimiento: number
  codigo: string
  corte: { numero: number; anio: number }
  alGuardar: () => void
  alCancelar: () => void
}) {
  const [tipo, setTipo] = useState<TipoDeCompromiso>('compromiso')
  const [descripcion, setDescripcion] = useState('')
  const [responsable, setResponsable] = useState('')
  const [plazo, setPlazo] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [rechazo, setRechazo] = useState<string | null>(null)

  const esCompromiso = tipo === 'compromiso'
  const listo = descripcion.trim() !== '' && (!esCompromiso || (responsable.trim() !== '' && plazo !== '')) && !enviando

  function guardar(evento: FormEvent) {
    evento.preventDefault()
    setEnviando(true)
    setRechazo(null)
    api
      .anotarCompromiso(props.establecimiento, {
        codigo: props.codigo,
        anio: props.corte.anio,
        corte: props.corte.numero,
        tipo,
        descripcion: descripcion.trim(),
        responsable: esCompromiso ? responsable.trim() : null,
        plazo: esCompromiso ? plazo : null,
      })
      .then(props.alGuardar)
      .catch((e: Error) => setRechazo(e.message))
      .finally(() => setEnviando(false))
  }

  return (
    <form className="formulario-compromiso" onSubmit={guardar}>
      <fieldset className="tipos-de-compromiso">
        <legend className="formulario-nota">
          Queda en el corte {props.corte.numero} de {props.corte.anio}.
        </legend>
        <label>
          <input
            type="radio"
            name="tipo-de-compromiso"
            value="compromiso"
            checked={esCompromiso}
            onChange={() => setTipo('compromiso')}
          />
          Un compromiso
        </label>
        <label>
          <input
            type="radio"
            name="tipo-de-compromiso"
            value="observacion"
            checked={!esCompromiso}
            onChange={() => setTipo('observacion')}
          />
          Una observación sobre la cifra
        </label>
      </fieldset>
      <div className="campo">
        <label htmlFor="descripcion-del-compromiso">{esCompromiso ? 'Qué se va a hacer' : 'La observación'}</label>
        <textarea
          id="descripcion-del-compromiso"
          rows={3}
          maxLength={2000}
          value={descripcion}
          onChange={(evento) => setDescripcion(evento.target.value)}
          placeholder={
            esCompromiso
              ? 'Por ejemplo: rescatar a las gestantes que no llegaron a su primer control'
              : 'Por ejemplo: la cifra de julio parece baja; revisar el libro'
          }
          autoFocus
        />
      </div>
      {esCompromiso && (
        <>
          <div className="campo">
            <label htmlFor="responsable-del-compromiso">Quién se hace cargo</label>
            <input
              id="responsable-del-compromiso"
              autoComplete="off"
              maxLength={200}
              value={responsable}
              onChange={(evento) => setResponsable(evento.target.value)}
              placeholder="Por ejemplo: matrona del sector 2"
            />
          </div>
          <div className="campo">
            <label htmlFor="plazo-del-compromiso">Para cuándo</label>
            <input
              id="plazo-del-compromiso"
              type="date"
              min={hoyComoDia()}
              value={plazo}
              onChange={(evento) => setPlazo(evento.target.value)}
            />
          </div>
        </>
      )}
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
          {enviando ? 'Guardando…' : esCompromiso ? 'Anotar el compromiso' : 'Anotar la observación'}
        </button>
      </div>
    </form>
  )
}

export default function CompromisosDelIndicador(props: {
  establecimiento: number | null
  codigo: string
  // El corte al que queda asociado lo que se anota: el ultimo terminado, que es el que se
  // esta mirando. Sin ninguno todavia, el que corre.
  corte: { numero: number; anio: number } | null
}) {
  const puedeVer = usePuede('ver_compromisos')
  const puedeAnotar = usePuede('anotar_compromisos')
  const { compromisos, error, recargar } = useCompromisos(puedeVer ? props.establecimiento : null, props.codigo)
  const [anotando, setAnotando] = useState(false)

  if (!puedeVer || props.establecimiento === null) return null
  const corte = props.corte ?? { numero: corteDeHoy(), anio: new Date().getFullYear() }

  return (
    <section className="tarjeta compromisos" aria-labelledby="titulo-compromisos">
      <div className="cabecera-tarjeta">
        <h2 className="titulo-seccion" id="titulo-compromisos">
          Compromisos
          <Ayuda sobre="Qué son los compromisos">
            <Parrafo>
              Lo que se acuerda hacer cuando el indicador va mal: qué, quién y para cuándo. Después se anota si se
              cumplió.
            </Parrafo>
            <Parrafo>
              También se puede dejar una observación, por ejemplo si alguien cree que la cifra está mal. Nada de esto
              se borra ni se corrige: lo que pasa después queda anotado debajo.
            </Parrafo>
          </Ayuda>
        </h2>
        {puedeAnotar && !anotando && (
          <button className="boton-chico" onClick={() => setAnotando(true)}>
            Anotar un compromiso
          </button>
        )}
      </div>

      {anotando && (
        <Formulario
          establecimiento={props.establecimiento}
          codigo={props.codigo}
          corte={corte}
          alGuardar={() => {
            setAnotando(false)
            recargar()
          }}
          alCancelar={() => setAnotando(false)}
        />
      )}

      {error && <p className="nota nota-rechazo">{error}</p>}
      {compromisos !== null && compromisos.length === 0 && !anotando && (
        <p className="formulario-nota">Todavía no hay compromisos ni observaciones de este indicador.</p>
      )}
      {compromisos !== null && compromisos.length > 0 && (
        <ul className="compromisos-lista">
          {compromisos.map((c) => (
            <li key={c.id} className="compromiso">
              <div className="compromiso-cabeza">
                <ChipDelCompromiso compromiso={c} />
                <span className="compromiso-cuando">
                  Corte {c.corte} de {c.anio} · {c.anotado_por}, {fechaCorta.format(new Date(c.anotado_en))}
                </span>
              </div>
              <p className="compromiso-que">{c.descripcion}</p>
              {c.tipo === 'compromiso' && c.plazo && (
                <p className="compromiso-quien">
                  {c.responsable} · para el {fechaDelDia(c.plazo)}
                </p>
              )}
              <LoQuePaso compromiso={c} />
              {puedeAnotar && <Seguimiento compromiso={c} alAnotar={recargar} />}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
