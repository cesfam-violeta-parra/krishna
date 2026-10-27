// Los libros REM: subir varios de una vez, ver que paso con cada uno, y archivar los que
// sobran.
//
// Subir un libro solo lo guarda. El servicio lo procesa despues, de a uno, y esta
// pantalla muestra en que va cada uno. Se puede cerrar o cambiar de pantalla: lo que ya
// se guardo se procesa igual.
//
// La lista va por año y por mes, un renglon por mes: lo que importa es que mes esta y
// cual falta, no en que orden se subieron. Si un mes se subio mas de una vez, cuenta el
// ultimo libro procesado —sus cifras reemplazan a las del anterior— y los demas quedan
// plegados debajo. Un mes que ya deberia estar y no tiene libro se muestra como falta.
//
// Los libros van en pestañas, para no tener una lista de años hacia abajo: primero la
// serie —la A, que se informa cada mes, o la P, a junio y a diciembre—, despues el año, y
// abajo solo los meses de ese año. El libro P de junio no reemplaza al libro A de junio:
// son dos libros distintos del mismo mes.
//
// Archivar saca un libro de la lista sin borrar nada: no se procesa y sus cifras dejan
// de contar, y se puede devolver. Archivar uno no pregunta; archivar todos si, porque
// deja al sistema sin cifras. Eliminar borra, y solo desde los archivados y despues de
// confirmar: son dos pasos a proposito, para que nadie borre un mes de un clic.
//
// Los estados de un libro no son cumplimiento, y por eso no llevan verde ni rojo: esos
// dos colores el sistema los reserva para decir si una medicion alcanza su meta, y si
// «rechazado» fuera rojo, el rojo dejaria de significar una sola cosa. Aqui se
// distinguen por el glifo y la palabra, sobre azul o gris. Por lo mismo, eliminar no es
// un boton rojo sino uno oscuro, y lo que lo hace serio es que pide confirmacion.

import { useEffect, useRef, useState } from 'react'

import { api } from '../datos/api'
import type { DetalleDeLibro, EstadoDeLibro, IndicadorDelCatalogo, LibroGuardado } from '../datos/tipos'
import type { Subida } from '../datos/useLibros'
import { MESES, cifraCon, diaYHora, entero, porCodigo } from '../formatos'
import Ayuda, { Parrafo } from '../partes/Ayuda'
import '../estilos/carga.css'

const COMO_SE_VE: Record<EstadoDeLibro, { clase: string; glifo: string; texto: string }> = {
  recibida: { clase: 'neutro', glifo: '◷', texto: 'En espera' },
  procesando: { clase: 'neutro procesando', glifo: '◌', texto: 'Procesando' },
  validada: { clase: 'neutro', glifo: '✓', texto: 'Listo' },
  en_cuarentena: { clase: 'sin-dato', glifo: '!', texto: 'Con problemas' },
  rechazada: { clase: 'sin-dato', glifo: '✕', texto: 'Rechazado' },
  sin_validar: { clase: 'sin-dato', glifo: '–', texto: 'Sin validar' },
}

const PROCESADOS: EstadoDeLibro[] = ['validada', 'en_cuarentena', 'sin_validar']

function Chip({ estado, reemplazado = false }: { estado: EstadoDeLibro; reemplazado?: boolean }) {
  if (reemplazado) {
    return (
      <span className="chip sin-dato">
        <span className="glifo" aria-hidden="true">↺</span>
        Reemplazado
      </span>
    )
  }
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

// Lo que se dice de un libro debajo de su nombre, segun en que va. Cuantas casillas
// tiene no le sirve a nadie aqui: esta en el detalle.
function resumen(libro: LibroGuardado, reemplazado: boolean) {
  if (libro.estado === 'recibida') return 'Guardado, esperando su turno.'
  if (libro.estado === 'procesando') return 'Leyendo sus casillas y calculando.'
  if (libro.estado === 'rechazada') return libro.motivo_rechazo
  if (reemplazado) return 'Un libro más nuevo de este mes lo reemplazó.'
  if (libro.estado === 'sin_validar') return 'Se cargó antes de que existiera la revisión de casillas.'
  const partes = []
  if (libro.bloqueantes) partes.push(cuantas(libro.bloqueantes, 'problema que bloquea', 'problemas que bloquean'))
  if (libro.advertencias) partes.push(cuantas(libro.advertencias, 'advertencia', 'advertencias'))
  return partes.length > 0 ? partes.join(' · ') : 'Sin observaciones.'
}

function nombreDelMes(anio: number, mes: number) {
  const nombre = MESES[mes - 1]
  return `${nombre[0].toUpperCase()}${nombre.slice(1)} ${anio}`
}

// Como se nombra un libro: por su mes, y por su serie si no es la A.
function nombreDelLibro(libro: { anio: number; mes: number; serie: string }) {
  const mes = nombreDelMes(libro.anio, libro.mes)
  return libro.serie === 'A' ? mes : `${mes} · serie ${libro.serie}`
}

function enPalabras(meses: number[]) {
  const nombres = meses.map((mes) => MESES[mes - 1])
  return nombres.length > 1 ? `${nombres.slice(0, -1).join(', ')} y ${nombres[nombres.length - 1]}` : nombres[0]
}

// El detalle se pide recien al abrirlo: el informe y las mediciones de un libro solo
// interesan cuando alguien los quiere mirar.
function Detalle({
  id,
  catalogo,
  alAbrirMedicion,
}: {
  id: number
  catalogo: IndicadorDelCatalogo[]
  alAbrirMedicion: (id: number) => void
}) {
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

  // El catalogo es el de hoy. Un libro de otro año puede usar un codigo que hoy es de otro
  // indicador —la orientacion tecnica renumera—, y ahi el nombre de hoy seria otro: solo
  // se pone si el año calza.
  const delCatalogo = (codigo: string) =>
    catalogo.find((i) => i.codigo === codigo && i.anio_normativo === detalle?.anio)
  return (
    <div className="libro-detalle">
      <ul className="lineas-informe">
        {detalle.informe.map((linea) => (
          <li key={linea}>{linea}</li>
        ))}
      </ul>
      {detalle.mediciones.length > 0 && (
        <>
          <p className="libro-detalle-titulo">Lo que se calculó con este libro</p>
          <ul className="libro-mediciones">
            {[...detalle.mediciones].sort(porCodigo).map((m) => (
              <li key={m.id}>
                <button className="libro-medicion" onClick={() => alAbrirMedicion(m.id)}>
                  <span className="meta-codigo">{m.codigo}</span>
                  <span className="libro-medicion-nombre">{delCatalogo(m.codigo)?.enunciado ?? ''}</span>
                  <span className="cifra">
                    {m.valor === null ? 'no calculable' : cifraCon(m.valor, delCatalogo(m.codigo)?.factor)}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </>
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

// Un mes del año: su libro que rige, los anteriores, o nada si todavia falta.
type MesDelAnio = { anio: number; mes: number; libros: LibroGuardado[]; rige: LibroGuardado | null }

const TODO_EL_ANIO = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]

// Los meses de una serie en un año, del mas nuevo al mas viejo. Un año que ya termino
// deberia tener todos los meses en que se informa la serie —los doce de la A, junio y
// diciembre de la P—; el que corre, hasta el mes pasado, porque el REM de un mes se
// entrega al mes siguiente.
function mesesDeLaSerie(anio: number, serie: string, libros: LibroGuardado[], hoy: Date) {
  const informa = libros[0]?.meses_de_la_serie ?? TODO_EL_ANIO
  const pasados = anio < hoy.getFullYear() ? 12 : anio === hoy.getFullYear() ? hoy.getMonth() : 0
  const ultimo = Math.max(pasados, ...libros.map((l) => l.mes))
  const meses: MesDelAnio[] = informa
    .filter((mes) => mes <= ultimo)
    .sort((a, b) => b - a)
    .map((mes) => {
      // Del mas nuevo al mas viejo. Rige el ultimo procesado: sus cifras reemplazaron a
      // las de los anteriores.
      const delMes = libros.filter((l) => l.mes === mes).sort((a, b) => b.id - a.id)
      return { anio, mes, libros: delMes, rige: delMes.find((l) => PROCESADOS.includes(l.estado)) ?? null }
    })
  return { serie, informa, meses, conLibro: meses.filter((m) => m.rige !== null).length, esperados: meses.length }
}

// Las series con algun libro, la A primero, y en cada una sus años, del mas nuevo al mas
// viejo.
function porSerieYAnio(libros: LibroGuardado[], hoy: Date) {
  const series = Array.from(new Set(libros.map((l) => l.serie))).sort()
  return series.map((serie) => {
    const deLaSerie = libros.filter((l) => l.serie === serie)
    const anios = Array.from(new Set(deLaSerie.map((l) => l.anio))).sort((a, b) => b - a)
    return {
      serie,
      informa: deLaSerie[0].meses_de_la_serie ?? TODO_EL_ANIO,
      anios: anios.map((anio) => ({
        anio,
        ...mesesDeLaSerie(anio, serie, deLaSerie.filter((l) => l.anio === anio), hoy),
      })),
    }
  })
}

// Como se dice cada cuanto se informa una serie.
function cadaCuanto(informa: number[]) {
  return informa.length === 12 ? 'se informa cada mes' : `se informa en ${enPalabras(informa)}`
}

// La serie A se cuenta en meses; la P, que son dos al año, en libros.
function cuantosFaltan(conLibro: number, esperados: number, una = 'mes', varias = 'meses') {
  return conLibro === esperados
    ? `${cuantas(conLibro, una, varias)}, ninguno falta`
    : `${conLibro} de ${cuantas(esperados, una, varias)} · ${cuantas(esperados - conLibro, 'falta', 'faltan')}`
}

export default function CargarLibro(props: {
  libros: LibroGuardado[]
  yaLlegaron: boolean
  subidas: Subida[]
  error: string | null
  catalogo: IndicadorDelCatalogo[]
  alSubir: (archivos: File[]) => void
  alDescartar: (clave: string) => void
  alReintentar: (id: number) => void
  alArchivar: (id: number) => void
  alArchivarTodos: () => void
  alSacarDelArchivo: (id: number) => void
  alDevolverTodos: (ids: number[]) => void
  alEliminar: (id: number) => void
  alEliminarArchivados: () => void
  alAbrirMedicion: (id: number) => void
}) {
  const { libros, subidas, error, alSubir, alDescartar, alReintentar } = props
  const [encima, setEncima] = useState(false)
  const [abierto, setAbierto] = useState<number | null>(null)
  const [conAnteriores, setConAnteriores] = useState<Set<string>>(new Set())
  const [pestana, setPestana] = useState<'guardados' | 'archivados'>('guardados')
  // La serie y el año que se estan mirando. Sin elegir, la A y su año mas nuevo; cada
  // serie recuerda el año que se eligio en ella.
  const [serieElegida, setSerieElegida] = useState<string | null>(null)
  const [anioElegido, setAnioElegido] = useState<Record<string, number>>({})
  const [pregunta, setPregunta] = useState<Pregunta | null>(null)
  const selector = useRef<HTMLInputElement>(null)

  const guardados = libros.filter((l) => l.archivada_en === null)
  const archivados = libros.filter((l) => l.archivada_en !== null).sort((a, b) => b.anio - a.anio || b.mes - a.mes)
  // Los que se estan procesando no se archivan: el servicio los deja donde estan.
  const archivables = guardados.filter((l) => l.estado !== 'procesando').length
  const series = porSerieYAnio(guardados, new Date())
  const serieVista = series.find((s) => s.serie === serieElegida) ?? series[0] ?? null
  const anioVisto = serieVista
    ? (serieVista.anios.find((a) => a.anio === anioElegido[serieVista.serie]) ?? serieVista.anios[0])
    : null

  function cambiarDePestana(nueva: 'guardados' | 'archivados') {
    setPestana(nueva)
    setAbierto(null)
    setPregunta(null)
  }

  function alternarAnteriores(clave: string) {
    setConAnteriores((antes) => {
      const nuevas = new Set(antes)
      if (nuevas.has(clave)) nuevas.delete(clave)
      else nuevas.add(clave)
      return nuevas
    })
  }

  function alApretarTodos() {
    if (pestana === 'guardados') {
      setPregunta({
        clave: 'todos',
        texto:
          `Se archivan ${cuantas(archivables, 'libro', 'libros')}. Sus cifras dejan de contar en todo el sistema ` +
          'hasta que los devuelvas desde «Archivados».',
        si: 'Archivar todos',
        definitivo: false,
        alConfirmar: props.alArchivarTodos,
      })
      return
    }
    setPregunta({
      clave: 'todos',
      texto:
        `Se eliminan definitivamente ${cuantas(archivados.length, 'libro archivado', 'libros archivados')}: ` +
        'sus casillas, sus cifras y sus archivos. No se puede deshacer.',
      si: 'Eliminar todos definitivamente',
      definitivo: true,
      alConfirmar: props.alEliminarArchivados,
    })
  }

  // Un renglon de libro. Es una funcion y no un componente: si fuera un componente
  // definido aqui adentro, cada vuelta de la pantalla lo veria como otro y lo armaria de cero.
  function fila(libro: LibroGuardado, reemplazado = false) {
    const procesado = PROCESADOS.includes(libro.estado)
    const clave = `libro-${libro.id}`
    const mes = nombreDelLibro(libro)
    return (
      <>
        <div className="libro-fila">
          <IconoDeLibro />
          <span className="libro-nombre">
            {mes}
            <span className="libro-archivo">
              {libro.archivada_en
                ? `archivado el ${diaYHora.format(new Date(libro.archivada_en))}`
                : `subido el ${diaYHora.format(new Date(libro.cargado_en))}`}
            </span>
          </span>
          <span className="libro-resumen">
            {resumen(libro, reemplazado)}
            {libro.nombre_archivo && <span className="libro-cuando">{libro.nombre_archivo}</span>}
          </span>
          <span className="libro-estado">
            <Chip estado={libro.estado} reemplazado={reemplazado} />
          </span>
          <span className="libro-acciones">
            {libro.archivada_en === null ? (
              <>
                {libro.estado === 'rechazada' && (
                  <button
                    className="boton-chico"
                    onClick={() => alReintentar(libro.id)}
                    aria-label={`Reintentar el libro de ${mes}`}
                  >
                    Reintentar
                  </button>
                )}
                {procesado && (
                  <button
                    className="boton-chico"
                    aria-expanded={abierto === libro.id}
                    aria-label={`${abierto === libro.id ? 'Ocultar' : 'Ver'} el detalle del libro de ${mes}`}
                    onClick={() => setAbierto(abierto === libro.id ? null : libro.id)}
                  >
                    {abierto === libro.id ? 'Ocultar' : 'Ver detalle'}
                  </button>
                )}
                {libro.estado !== 'procesando' && (
                  <button
                    className="boton-chico"
                    onClick={() => props.alArchivar(libro.id)}
                    aria-label={`Archivar el libro de ${mes}`}
                  >
                    Archivar
                  </button>
                )}
              </>
            ) : (
              <>
                <button
                  className="boton-chico"
                  onClick={() => props.alSacarDelArchivo(libro.id)}
                  aria-label={`Devolver el libro de ${mes}`}
                >
                  Devolver
                </button>
                <button
                  className="boton-chico"
                  aria-label={`Eliminar el libro de ${mes}`}
                  onClick={() =>
                    setPregunta({
                      clave,
                      texto:
                        `Se elimina definitivamente el libro de ${mes}: sus casillas, sus cifras y su archivo. ` +
                        'No se puede deshacer.',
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
        {pregunta?.clave === clave && <Confirmar pregunta={pregunta} alCancelar={() => setPregunta(null)} />}
        {abierto === libro.id && (
          <Detalle id={libro.id} catalogo={props.catalogo} alAbrirMedicion={props.alAbrirMedicion} />
        )}
      </>
    )
  }

  return (
    <section className="tarjeta" aria-labelledby="titulo-libros">
      <h1 className="titulo" id="titulo-libros">
        Libros REM
        <Ayuda sobre="Cómo funciona la carga de libros">
          <Parrafo>
            Subir un libro lo guarda tal como viene. Después el sistema lo procesa solo: revisa sus casillas y calcula
            los indicadores del mes, de a uno, aunque cierres esta pantalla.
          </Parrafo>
          <Parrafo>
            Si subes de nuevo un mes, cuenta el libro más nuevo y el anterior queda como «Reemplazado», sin borrarse.
          </Parrafo>
        </Ayuda>
      </h1>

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
        <p className="zona-texto">
          Arrastra aquí uno o varios libros, o
          <Ayuda sobre="Qué libros se pueden subir">
            <Parrafo>
              Libros REM de la serie A, de cada mes, y de la serie P, de junio y diciembre, en formato .xlsm o .xlsx,
              de hasta 25 MB cada uno. Se pueden subir varios de una vez.
            </Parrafo>
            <Parrafo>KRISHNA reconoce solo de qué serie es cada libro: no hay que elegirla.</Parrafo>
          </Ayuda>
        </p>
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
        <Ayuda sobre="Qué es archivar">
          <Parrafo>
            <strong>Guardados</strong> son los libros cuyas cifras cuentan. Archivar uno lo saca de aquí sin borrar
            nada.
          </Parrafo>
          <Parrafo>
            <strong>Archivados</strong> no se procesan y sus cifras no cuentan. Se pueden devolver a la lista o
            eliminar definitivamente.
          </Parrafo>
        </Ayuda>
      </div>

      <div role="tabpanel" aria-label={pestana === 'guardados' ? 'Guardados' : 'Archivados'}>
        <div className="libros-barra">
          {(pestana === 'guardados' ? archivables > 0 : archivados.length > 0) && (
            <>
              {pestana === 'archivados' && (
                <button className="boton-chico" onClick={() => props.alDevolverTodos(archivados.map((l) => l.id))}>
                  Devolver todos
                </button>
              )}
              <button className="boton-chico" onClick={alApretarTodos}>
                {pestana === 'guardados' ? 'Archivar todos' : 'Eliminar todos'}
              </button>
            </>
          )}
        </div>

        {pregunta?.clave === 'todos' && <Confirmar pregunta={pregunta} alCancelar={() => setPregunta(null)} />}

        {!props.yaLlegaron ? (
          <p className="cargando">Cargando…</p>
        ) : pestana === 'archivados' ? (
          archivados.length === 0 ? (
            <p className="sin-nada">No hay libros archivados.</p>
          ) : (
            <ul className="lista-libros" aria-live="polite">
              {archivados.map((libro) => (
                <li key={libro.id} className="libro archivado">
                  {fila(libro)}
                </li>
              ))}
            </ul>
          )
        ) : guardados.length === 0 ? (
          <p className="sin-nada">Todavía no hay libros. Sube el primero arrastrándolo al recuadro de arriba.</p>
        ) : (
          serieVista &&
          anioVisto && (
            <>
              <div className="pestanas pestanas-libros" role="tablist" aria-label="Series del REM">
                {series.map((s) => {
                  const faltan = s.anios.reduce((n, a) => n + a.esperados - a.conLibro, 0)
                  return (
                    <button
                      key={s.serie}
                      role="tab"
                      className="pestana"
                      aria-selected={s.serie === serieVista.serie}
                      onClick={() => setSerieElegida(s.serie)}
                    >
                      Serie {s.serie}
                      {faltan > 0 && <span className="pestana-cuenta falta">faltan {faltan}</span>}
                    </button>
                  )
                })}
              </div>
              <div
                className="pestanas pestanas-libros pestanas-anios"
                role="tablist"
                aria-label={`Años de la serie ${serieVista.serie}`}
              >
                {serieVista.anios.map((a) => (
                  <button
                    key={a.anio}
                    role="tab"
                    className="pestana"
                    aria-selected={a.anio === anioVisto.anio}
                    onClick={() => setAnioElegido((antes) => ({ ...antes, [serieVista.serie]: a.anio }))}
                  >
                    {a.anio}
                    {a.esperados > a.conLibro && (
                      <span className="pestana-cuenta falta">faltan {a.esperados - a.conLibro}</span>
                    )}
                  </button>
                ))}
              </div>

              <div role="tabpanel" aria-label={`Serie ${serieVista.serie}, ${anioVisto.anio}`}>
                <p className="libros-anio-cuenta">
                  Serie {serieVista.serie}, {cadaCuanto(serieVista.informa)} ·{' '}
                  {anioVisto.esperados === 0
                    ? 'todavía no corresponde ninguno'
                    : serieVista.serie === 'A'
                      ? cuantosFaltan(anioVisto.conLibro, anioVisto.esperados)
                      : cuantosFaltan(anioVisto.conLibro, anioVisto.esperados, 'libro', 'libros')}
                </p>
                <ul className="lista-libros" aria-live="polite">
                  {anioVisto.meses.map((m) => {
                    const serie = serieVista.serie
                    const clave = `${serie}-${m.anio}-${m.mes}`
                    const principal = m.rige ?? m.libros[0]
                    if (!principal) {
                      return (
                        <li key={clave} className="libro falta">
                          <div className="libro-fila">
                            <IconoDeLibro />
                            <span className="libro-nombre">{nombreDelLibro({ anio: m.anio, mes: m.mes, serie })}</span>
                            <span className="libro-resumen">
                              {serie === 'A'
                                ? 'Todavía no se sube el libro de este mes.'
                                : `Todavía no se sube el libro ${serie} de este mes.`}
                            </span>
                            <span className="libro-estado">
                              <span className="chip sin-dato">
                                <span className="glifo" aria-hidden="true">○</span>
                                Falta
                              </span>
                            </span>
                            <span className="libro-acciones" />
                          </div>
                        </li>
                      )
                    }
                    const otros = m.libros.filter((l) => l.id !== principal.id)
                    const abiertos = conAnteriores.has(clave)
                    return (
                      <li key={clave} className="libro">
                        {fila(principal)}
                        {otros.length > 0 && (
                          <button
                            className="libro-anteriores-boton"
                            aria-expanded={abiertos}
                            onClick={() => alternarAnteriores(clave)}
                          >
                            {abiertos ? '▾' : '▸'}{' '}
                            {cuantas(otros.length, 'libro anterior de este mes', 'libros anteriores de este mes')}
                          </button>
                        )}
                        {abiertos && (
                          <ul className="libro-anteriores">
                            {otros.map((l) => (
                              <li key={l.id} className="libro archivado">
                                {fila(l, m.rige !== null && PROCESADOS.includes(l.estado))}
                              </li>
                            ))}
                          </ul>
                        )}
                      </li>
                    )
                  })}
                </ul>
              </div>
            </>
          )
        )}
      </div>
    </section>
  )
}
