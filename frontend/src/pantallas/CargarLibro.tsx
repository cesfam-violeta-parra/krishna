// Los libros REM: subir varios de una vez, ver que paso con cada uno, y archivar los que
// sobran.
//
// Subir un libro solo lo guarda. El servicio lo procesa despues, de a uno, y esta
// pantalla muestra en que va cada uno. Se puede cerrar o cambiar de pantalla: lo que ya
// se guardo se procesa igual.
//
// Archivar saca un libro de la lista sin borrar nada: no se procesa y sus cifras dejan
// de contar, y se puede devolver. Eliminar si borra, y solo desde los archivados y
// despues de confirmar: son dos pasos a proposito, para que nadie borre un mes de un
// clic.
//
// Los estados de un libro no son cumplimiento, y por eso no llevan verde ni rojo: esos
// dos colores el sistema los reserva para decir si una medicion alcanza su meta, y si
// «rechazado» fuera rojo, el rojo dejaria de significar una sola cosa. Aqui se
// distinguen por el glifo y la palabra, sobre azul o gris. Por lo mismo, eliminar no es
// un boton rojo sino uno oscuro, y lo que lo hace serio es que pide confirmacion.

import { useEffect, useRef, useState } from 'react'

import { api } from '../datos/api'
import type { DetalleDeLibro, EstadoDeLibro, LibroGuardado } from '../datos/tipos'
import type { Subida } from '../datos/useLibros'
import { MESES } from '../formatos'
import '../estilos/carga.css'

const entero = new Intl.NumberFormat('es-CL')
const dosDecimales = new Intl.NumberFormat('es-CL', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const fechaCorta = new Intl.DateTimeFormat('es-CL', {
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
})

const COMO_SE_VE: Record<EstadoDeLibro, { clase: string; glifo: string; texto: string }> = {
  recibida: { clase: 'neutro', glifo: '◷', texto: 'En espera' },
  procesando: { clase: 'neutro procesando', glifo: '◌', texto: 'Procesando' },
  validada: { clase: 'neutro', glifo: '✓', texto: 'Listo' },
  en_cuarentena: { clase: 'sin-dato', glifo: '!', texto: 'En cuarentena' },
  rechazada: { clase: 'sin-dato', glifo: '✕', texto: 'Rechazado' },
  sin_validar: { clase: 'sin-dato', glifo: '–', texto: 'Sin validar' },
}

function Chip({ estado }: { estado: EstadoDeLibro }) {
  const aspecto = COMO_SE_VE[estado] ?? COMO_SE_VE.recibida
  return (
    <span className={`chip ${aspecto.clase}`}>
      <span className="glifo" aria-hidden="true">{aspecto.glifo}</span>
      {aspecto.texto}
    </span>
  )
}

// El dibujo de un libro Excel, al lado de su nombre. Es decorativo: el nombre ya dice
// que libro es.
function IconoDeLibro({ tamano = 28 }: { tamano?: number }) {
  return <img className="icono-libro" src="/icono-excel.png" alt="" width={tamano} height={tamano} />
}

function cuantas(n: number, una: string, varias: string) {
  return `${entero.format(n)} ${n === 1 ? una : varias}`
}

// Lo que se dice de un libro debajo de su nombre, segun en que va.
function resumen(libro: LibroGuardado) {
  if (libro.estado === 'recibida') return 'Guardado, esperando su turno.'
  if (libro.estado === 'procesando') return 'Leyendo sus casillas y calculando.'
  if (libro.estado === 'rechazada') return libro.motivo_rechazo
  if (libro.estado === 'sin_validar') {
    return `${cuantas(libro.casillas, 'casilla', 'casillas')} · se cargó antes de que existiera la validación`
  }
  const partes = [cuantas(libro.casillas, 'casilla', 'casillas')]
  if (libro.bloqueantes) partes.push(cuantas(libro.bloqueantes, 'bloqueante', 'bloqueantes'))
  if (libro.advertencias) partes.push(cuantas(libro.advertencias, 'advertencia', 'advertencias'))
  return partes.join(' · ')
}

function nombreDelMes(libro: LibroGuardado) {
  return `${MESES[libro.mes - 1]} ${libro.anio}`
}

// El detalle se pide recien al abrirlo: el informe y las mediciones de un libro solo
// interesan cuando alguien los quiere mirar.
function Detalle({ id }: { id: number }) {
  const [detalle, setDetalle] = useState<DetalleDeLibro | null>(null)
  const [falla, setFalla] = useState<string | null>(null)

  useEffect(() => {
    let vigente = true
    api
      .libro(id)
      .then((d) => vigente && setDetalle(d))
      .catch((e: Error) => vigente && setFalla(e.message))
    return () => {
      vigente = false
    }
  }, [id])

  if (falla) return <p className="libro-detalle">No se pudo ver el detalle: {falla}</p>
  if (!detalle) return <p className="libro-detalle">Cargando el detalle…</p>

  return (
    <div className="libro-detalle">
      <ul className="lineas-informe">
        {detalle.informe.map((linea) => (
          <li key={linea}>{linea}</li>
        ))}
      </ul>
      {detalle.mediciones.length > 0 && (
        <ul className="lineas-informe">
          {detalle.mediciones.map((m) => (
            <li key={m.id}>
              {m.codigo}: {m.valor === null ? 'no calculable' : dosDecimales.format(m.valor)}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

// Lo que pide confirmacion antes de hacerse. Cancelar es lo que queda a mano: si se
// apreto Enter sin leer, no pasa nada.
type Pregunta = {
  clave: string
  texto: string
  si: string
  definitivo: boolean
  alConfirmar: () => void
}

function Confirmar({ pregunta, alCancelar }: { pregunta: Pregunta; alCancelar: () => void }) {
  return (
    <div className="confirmar" role="alertdialog" aria-label={pregunta.si}>
      <p>{pregunta.texto}</p>
      <div className="panel-botones">
        <button className="boton-suave" onClick={alCancelar} autoFocus>
          Cancelar
        </button>
        <button
          className={pregunta.definitivo ? 'boton boton-definitivo' : 'boton'}
          onClick={() => {
            alCancelar()
            pregunta.alConfirmar()
          }}
        >
          {pregunta.si}
        </button>
      </div>
    </div>
  )
}

type Pestana = 'guardados' | 'archivados'

export default function CargarLibro(props: {
  libros: LibroGuardado[]
  yaLlegaron: boolean
  subidas: Subida[]
  error: string | null
  alSubir: (archivos: File[]) => void
  alDescartar: (clave: string) => void
  alReintentar: (id: number) => void
  alArchivar: (id: number) => void
  alArchivarTodos: () => void
  alSacarDelArchivo: (id: number) => void
  alEliminar: (id: number) => void
  alEliminarArchivados: () => void
}) {
  const { libros, subidas, error, alSubir, alDescartar, alReintentar } = props
  const [encima, setEncima] = useState(false)
  const [abierto, setAbierto] = useState<number | null>(null)
  const [pestana, setPestana] = useState<Pestana>('guardados')
  const [pregunta, setPregunta] = useState<Pregunta | null>(null)
  const selector = useRef<HTMLInputElement>(null)

  const guardados = libros.filter((l) => l.archivada_en === null)
  const archivados = libros.filter((l) => l.archivada_en !== null)
  const enPantalla = pestana === 'guardados' ? guardados : archivados
  // Los que se estan procesando no se archivan: el servicio los deja donde estan.
  const archivables = guardados.filter((l) => l.estado !== 'procesando').length

  function cambiarDePestana(nueva: Pestana) {
    setPestana(nueva)
    setAbierto(null)
    setPregunta(null)
  }

  function preguntarPorTodos() {
    setPregunta(
      pestana === 'guardados'
        ? {
            clave: 'todos',
            texto:
              `Se archivan ${cuantas(archivables, 'libro', 'libros')}. No se borra nada, pero sus cifras dejan de ` +
              'contar hasta que los devuelvas a la lista.',
            si: 'Archivar todos',
            definitivo: false,
            alConfirmar: props.alArchivarTodos,
          }
        : {
            clave: 'todos',
            texto:
              `Se eliminan definitivamente ${cuantas(archivados.length, 'libro archivado', 'libros archivados')}: ` +
              'sus casillas, sus cifras y sus archivos. No se puede deshacer.',
            si: 'Eliminar todos definitivamente',
            definitivo: true,
            alConfirmar: props.alEliminarArchivados,
          },
    )
  }

  return (
    <section className="tarjeta" aria-labelledby="titulo-libros">
      <h1 className="titulo" id="titulo-libros">Libros REM</h1>
      <p className="subtitulo">
        Subir un libro lo guarda tal como viene. Después el sistema lo procesa solo —revisa sus casillas y
        calcula los indicadores del mes—, de a uno, aunque cierres esta pantalla.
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
          const archivos = Array.from(evento.dataTransfer.files)
          if (archivos.length > 0) alSubir(archivos)
        }}
      >
        <IconoDeLibro tamano={52} />
        <p className="zona-texto">Arrastra aquí uno o varios libros, o</p>
        <button className="boton" onClick={() => selector.current?.click()}>
          Elegir los archivos
        </button>
        <input
          ref={selector}
          className="solo-lector"
          type="file"
          multiple
          accept=".xlsm,.xlsx"
          aria-label="Libros REM"
          onChange={(evento) => {
            const archivos = Array.from(evento.target.files ?? [])
            if (archivos.length > 0) alSubir(archivos)
            // Asi se puede volver a elegir el mismo archivo si hizo falta corregirlo.
            evento.target.value = ''
          }}
        />
        <p className="pie">Libros de la serie A, en formato .xlsm o .xlsx, de hasta 25 MB cada uno.</p>
      </div>

      {error && (
        <div className="nota nota-rechazo" role="alert">
          {error}
        </div>
      )}

      {/* Lo que todavia no llega al servicio, y lo que el servicio no quiso guardar.
          Esos ultimos no dejaron nada, asi que no aparecen en la lista de abajo. */}
      {subidas.length > 0 && (
        <ul className="lista-libros subidas" aria-live="polite">
          {subidas.map((s) => (
            <li key={s.clave} className="libro">
              <div className="libro-fila">
                <IconoDeLibro />
                <span className="libro-nombre">{s.nombre}</span>
                <span className="libro-resumen">
                  {s.estado === 'rechazada'
                    ? `No se guardó: ${s.motivo}`
                    : s.estado === 'subiendo'
                      ? 'Enviando…'
                      : 'Esperando para enviarse.'}
                </span>
                <span className="libro-estado">
                  {s.estado !== 'rechazada' && (
                    <span className="chip neutro">
                      <span className="glifo" aria-hidden="true">↑</span>
                      {s.estado === 'subiendo' ? 'Enviando' : 'Por enviar'}
                    </span>
                  )}
                </span>
                <span className="libro-acciones">
                  {s.estado === 'rechazada' && (
                    <button className="boton-chico" onClick={() => alDescartar(s.clave)}>
                      Quitar
                    </button>
                  )}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}

      <div className="pestanas" role="tablist" aria-label="Libros">
        <button
          role="tab"
          className="pestana"
          aria-selected={pestana === 'guardados'}
          onClick={() => cambiarDePestana('guardados')}
        >
          Guardados <span className="pestana-cuenta">{entero.format(guardados.length)}</span>
        </button>
        <button
          role="tab"
          className="pestana"
          aria-selected={pestana === 'archivados'}
          onClick={() => cambiarDePestana('archivados')}
        >
          Archivados <span className="pestana-cuenta">{entero.format(archivados.length)}</span>
        </button>
      </div>

      <div role="tabpanel" aria-label={pestana === 'guardados' ? 'Guardados' : 'Archivados'}>
        <div className="libros-barra">
          <p className="libros-explica">
            {pestana === 'guardados'
              ? 'Los libros cuyas cifras cuentan. Archivar uno lo saca de aquí sin borrar nada.'
              : 'No se procesan y sus cifras no cuentan. Se pueden devolver a la lista o eliminar definitivamente.'}
          </p>
          {(pestana === 'guardados' ? archivables > 0 : archivados.length > 0) && (
            <button className="boton-chico" onClick={preguntarPorTodos}>
              {pestana === 'guardados' ? 'Archivar todos' : 'Eliminar todos'}
            </button>
          )}
        </div>

        {pregunta?.clave === 'todos' && <Confirmar pregunta={pregunta} alCancelar={() => setPregunta(null)} />}

        {!props.yaLlegaron ? (
          <p className="cargando">Cargando…</p>
        ) : enPantalla.length === 0 ? (
          <p className="sin-nada">
            {pestana === 'guardados'
              ? 'Todavía no se ha subido ningún libro, o están todos archivados.'
              : 'No hay libros archivados.'}
          </p>
        ) : (
          <ul className="lista-libros" aria-live="polite">
            {enPantalla.map((libro) => {
              const procesado =
                libro.estado === 'validada' || libro.estado === 'en_cuarentena' || libro.estado === 'sin_validar'
              const clave = `libro-${libro.id}`
              return (
                <li key={libro.id} className={libro.archivada_en ? 'libro archivado' : 'libro'}>
                  <div className="libro-fila">
                    <IconoDeLibro />
                    <span className="libro-nombre">
                      {nombreDelMes(libro)}
                      <span className="libro-archivo">{libro.nombre_archivo ?? `carga ${libro.id}`}</span>
                    </span>
                    <span className="libro-resumen">
                      {resumen(libro)}
                      <span className="libro-cuando">
                        {libro.archivada_en
                          ? `archivado el ${fechaCorta.format(new Date(libro.archivada_en))}`
                          : `subido el ${fechaCorta.format(new Date(libro.cargado_en))}`}
                      </span>
                    </span>
                    <span className="libro-estado">
                      <Chip estado={libro.estado} />
                    </span>
                    <span className="libro-acciones">
                      {libro.archivada_en === null ? (
                        <>
                          {libro.estado === 'rechazada' && (
                            <button className="boton-chico" onClick={() => alReintentar(libro.id)}>
                              Reintentar
                            </button>
                          )}
                          {procesado && (
                            <button
                              className="boton-chico"
                              aria-expanded={abierto === libro.id}
                              onClick={() => setAbierto(abierto === libro.id ? null : libro.id)}
                            >
                              {abierto === libro.id ? 'Ocultar' : 'Ver detalle'}
                            </button>
                          )}
                          {libro.estado !== 'procesando' && (
                            <button className="boton-chico" onClick={() => props.alArchivar(libro.id)}>
                              Archivar
                            </button>
                          )}
                        </>
                      ) : (
                        <>
                          <button className="boton-chico" onClick={() => props.alSacarDelArchivo(libro.id)}>
                            Devolver
                          </button>
                          <button
                            className="boton-chico"
                            onClick={() =>
                              setPregunta({
                                clave,
                                texto:
                                  `Se elimina definitivamente el libro de ${nombreDelMes(libro)}: sus casillas, ` +
                                  'sus cifras y su archivo. No se puede deshacer.',
                                si: 'Eliminar definitivamente',
                                definitivo: true,
                                alConfirmar: () => props.alEliminar(libro.id),
                              })
                            }
                          >
                            Eliminar
                          </button>
                        </>
                      )}
                    </span>
                  </div>
                  {pregunta?.clave === clave && (
                    <Confirmar pregunta={pregunta} alCancelar={() => setPregunta(null)} />
                  )}
                  {abierto === libro.id && <Detalle id={libro.id} />}
                </li>
              )
            })}
          </ul>
        )}
      </div>
    </section>
  )
}
