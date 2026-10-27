// La poblacion inscrita validada por sexo y edad, la que FONASA valida cada año.
//
// Varios indicadores no dividen por toda la poblacion sino por una parte: los hombres
// de 20 a 64 años, las personas de 65 y mas, los niños menores de 3. Esa parte sale de
// aqui. La escribe el referente con el documento de FONASA al lado, igual que las metas,
// y cambiarla no borra la anterior.
//
// Un tramo que no viene en el documento se deja vacio. Los indicadores que lo necesiten
// quedan sin calcular y dicen por que; un cero diria que no hay nadie (RN5).
//
// Las mediciones ya calculadas no cambian solas al guardar una poblacion nueva: guardan
// el denominador con que se calcularon. Para que usen la nueva hay que recalcularlas, y
// la pantalla lo dice.

import { useState } from 'react'
import type { ClipboardEvent, FormEvent } from 'react'

import { RechazoDelServicio, api } from '../datos/api'
import { usePuede } from '../datos/sesion'
import type { PoblacionDelAnio, Sexo, TramoDePoblacion } from '../datos/tipos'
import { useEstablecimientos } from '../datos/useEstablecimientos'
import { usePoblacion } from '../datos/usePoblacion'
import { entero, fechaCorta } from '../formatos'
import '../estilos/poblacion.css'
import Ayuda, { Parrafo } from '../partes/Ayuda'

const SEXOS: Sexo[] = ['hombres', 'mujeres']

// Los tramos que se escriben a mano. 0, 1 y 2 van sueltos porque IAAPS-17 divide por
// los menores de 3 años; despues, de cinco en cinco, y el ultimo abierto.
const TRAMOS_DE_SIEMPRE: { desde: number; hasta: number | null }[] = [
  { desde: 0, hasta: 0 },
  { desde: 1, hasta: 1 },
  { desde: 2, hasta: 2 },
  { desde: 3, hasta: 4 },
  ...Array.from({ length: 15 }, (_, i) => ({ desde: 5 + i * 5, hasta: 9 + i * 5 })),
  { desde: 80, hasta: null },
]

function edad(desde: number, hasta: number | null) {
  if (hasta === null) return `${desde} y más`
  if (hasta === 0) return 'Menos de 1 año'
  if (hasta === desde) return desde === 1 ? '1 año' : `${desde} años`
  return `${desde} a ${hasta}`
}

function clave(desde: number, hasta: number | null) {
  return `${desde}-${hasta ?? 'mas'}`
}

// Un numero como se escribe aqui: 1234 o 1.234. Vacio es «no viene en el documento».
function leerCantidad(texto: string): number | null | 'mal' {
  const limpio = texto.trim()
  if (limpio === '') return null
  if (!/^(\d{1,3}(\.\d{3})+|\d+)$/.test(limpio)) return 'mal'
  return Number(limpio.replaceAll('.', ''))
}

// Lo que se pega desde una planilla: una linea por tramo, con las celdas separadas por
// tabulador. De cada linea se toman las celdas que son cantidades —la de la edad, como
// «20 a 24», no lo es—. Con tres, si la tercera es la suma de las dos primeras, es la
// columna del total y se descarta. Con una sola cantidad por linea, se pego una columna.
function leerPegado(texto: string): number[][] {
  return texto
    .split(/\r?\n/)
    .map((linea) => linea.split('\t').map((celda) => leerCantidad(celda)))
    .map((celdas) => celdas.filter((c): c is number => typeof c === 'number'))
    .filter((cantidades) => cantidades.length > 0)
    .map((cantidades) =>
      cantidades.length === 3 && cantidades[0] + cantidades[1] === cantidades[2] ? cantidades.slice(0, 2) : cantidades,
    )
}

function sumar(tramos: TramoDePoblacion[], sexo?: Sexo) {
  return tramos.filter((t) => sexo === undefined || t.sexo === sexo).reduce((n, t) => n + t.cantidad, 0)
}

// Lo que dice la suma de los tramos frente a la poblacion total registrada. No es un
// error que no calcen —puede faltar un tramo que el documento no trae—, pero conviene
// verlo antes de que divida algo.
function comparacion(suma: number, total: number | null, anio: number) {
  if (total === null) return `Suman ${entero.format(suma)}. No hay población total registrada de ${anio} para comparar.`
  if (suma === total) return `Suman ${entero.format(suma)}, igual que la población total registrada de ${anio}.`
  return (
    `Suman ${entero.format(suma)}; la población total registrada de ${anio} es ${entero.format(total)}. ` +
    'Revisa si falta un tramo o sobra un dígito.'
  )
}

function TablaDePoblacion({ tramos }: { tramos: TramoDePoblacion[] }) {
  const filas = Array.from(
    new Map(tramos.map((t) => [clave(t.desde, t.hasta), { desde: t.desde, hasta: t.hasta }])).values(),
  ).sort((a, b) => a.desde - b.desde)
  const de = (sexo: Sexo, desde: number, hasta: number | null) =>
    tramos.find((t) => t.sexo === sexo && t.desde === desde && t.hasta === hasta)

  return (
    <div className="tabla-envoltura tabla-poblacion">
      <table className="tabla">
        <thead>
          <tr>
            <th>Edad</th>
            <th className="numero">Hombres</th>
            <th className="numero">Mujeres</th>
            <th className="numero">Total</th>
          </tr>
        </thead>
        <tbody>
          {filas.map(({ desde, hasta }) => {
            const hombres = de('hombres', desde, hasta)
            const mujeres = de('mujeres', desde, hasta)
            return (
              <tr key={clave(desde, hasta)}>
                <td>{edad(desde, hasta)}</td>
                <td className="numero cifra">{hombres ? entero.format(hombres.cantidad) : '—'}</td>
                <td className="numero cifra">{mujeres ? entero.format(mujeres.cantidad) : '—'}</td>
                <td className="numero cifra">
                  {hombres && mujeres ? entero.format(hombres.cantidad + mujeres.cantidad) : '—'}
                </td>
              </tr>
            )
          })}
        </tbody>
        <tfoot>
          <tr>
            <td>Suma</td>
            <td className="numero cifra">{entero.format(sumar(tramos, 'hombres'))}</td>
            <td className="numero cifra">{entero.format(sumar(tramos, 'mujeres'))}</td>
            <td className="numero cifra">{entero.format(sumar(tramos))}</td>
          </tr>
        </tfoot>
      </table>
    </div>
  )
}

function Formulario(props: {
  establecimiento: number
  poblacion: PoblacionDelAnio
  alGuardar: () => void
  alCambiarEntreMedio: () => void
  alCancelar: () => void
}) {
  const { establecimiento, poblacion, alGuardar, alCambiarEntreMedio, alCancelar } = props
  const vigente = poblacion.vigente

  // Parte con lo que rige, en los tramos que calzan con los de siempre.
  const [cantidades, setCantidades] = useState<Record<string, string>>(() => {
    const iniciales: Record<string, string> = {}
    for (const t of vigente?.tramos ?? []) {
      iniciales[`${t.sexo}:${clave(t.desde, t.hasta)}`] = String(t.cantidad)
    }
    return iniciales
  })
  const [fuente, setFuente] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [rechazo, setRechazo] = useState<string | null>(null)

  const otrosTramos = (vigente?.tramos ?? []).some(
    (t) => !TRAMOS_DE_SIEMPRE.some((s) => s.desde === t.desde && s.hasta === t.hasta),
  )

  const leidas = SEXOS.flatMap((sexo) =>
    TRAMOS_DE_SIEMPRE.map(({ desde, hasta }) => ({
      sexo,
      desde,
      hasta,
      leida: leerCantidad(cantidades[`${sexo}:${clave(desde, hasta)}`] ?? ''),
    })),
  )
  const malEscritas = leidas.filter((l) => l.leida === 'mal').length
  const tramos: TramoDePoblacion[] = leidas.flatMap((l) =>
    typeof l.leida === 'number' ? [{ sexo: l.sexo, desde: l.desde, hasta: l.hasta, cantidad: l.leida }] : [],
  )
  const listo = fuente.trim() !== '' && tramos.length > 0 && malEscritas === 0 && !enviando
  const [pegadas, setPegadas] = useState<number | null>(null)

  // Pegar un bloque copiado de la planilla de FONASA llena los tramos de una vez, desde
  // la casilla donde se pego hacia abajo. Pegar una sola cifra es pegar nomas.
  function pegar(evento: ClipboardEvent<HTMLInputElement>, sexo: Sexo, desdeTramo: number) {
    const filas = leerPegado(evento.clipboardData.getData('text'))
    if (filas.length < 2 && (filas[0]?.length ?? 0) < 2) return
    evento.preventDefault()
    const columna = SEXOS.indexOf(sexo)
    setCantidades((antes) => {
      const despues = { ...antes }
      filas.forEach((cantidades, fila) => {
        const tramo = TRAMOS_DE_SIEMPRE[desdeTramo + fila]
        if (!tramo) return
        // Una sola cifra por linea va a la columna donde se pego; dos, a hombres y mujeres.
        const primera = cantidades.length === 1 ? columna : 0
        cantidades.slice(0, SEXOS.length - primera).forEach((cantidad, salto) => {
          despues[`${SEXOS[primera + salto]}:${clave(tramo.desde, tramo.hasta)}`] = String(cantidad)
        })
      })
      return despues
    })
    setPegadas(Math.min(filas.length, TRAMOS_DE_SIEMPRE.length - desdeTramo))
  }

  function guardar(evento: FormEvent) {
    evento.preventDefault()
    if (!listo) return

    setEnviando(true)
    setRechazo(null)
    api
      .ponerPoblacion(establecimiento, {
        anio: poblacion.anio,
        fuente: fuente.trim(),
        tramos,
        en_lugar_de: vigente?.id ?? null,
      })
      .then(alGuardar)
      .catch((e: Error) => {
        if (e instanceof RechazoDelServicio && e.codigo === 409) alCambiarEntreMedio()
        else setRechazo(e.message)
      })
      .finally(() => setEnviando(false))
  }

  return (
    <form className="formulario-poblacion" onSubmit={guardar}>
      <p className="formulario-guia">
        Escribe o pega las cantidades de cada tramo
        <Ayuda sobre="Cómo llenar la población">
          <Parrafo>
            Escribe cada tramo como viene en el documento de FONASA. Si un tramo no viene, déjalo vacío: los indicadores
            que lo necesiten quedarán sin calcular y dirán por qué. No escribas un cero por un dato que no tienes.
          </Parrafo>
          <Parrafo>
            Para no escribir uno por uno: copia en la planilla las columnas de hombres y mujeres —o una sola—, haz clic
            en la casilla del primer tramo y pega. Se llenan hacia abajo.
          </Parrafo>
        </Ayuda>
      </p>
      {pegadas !== null && (
        <p className="nota" role="status">
          Se pegaron {pegadas === 1 ? '1 tramo' : `${pegadas} tramos`}. Revisa que calcen con el documento antes de
          guardar.
        </p>
      )}
      {otrosTramos && (
        <p className="formulario-nota">
          La población que rige usa otros tramos, que aquí no se pueden mostrar: se escribe de nuevo con
          estos.
        </p>
      )}

      <div className="tabla-envoltura tabla-poblacion">
        <table className="tabla">
          <thead>
            <tr>
              <th>Edad</th>
              <th className="numero">Hombres</th>
              <th className="numero">Mujeres</th>
            </tr>
          </thead>
          <tbody>
            {TRAMOS_DE_SIEMPRE.map(({ desde, hasta }, posicion) => (
              <tr key={clave(desde, hasta)}>
                <td>{edad(desde, hasta)}</td>
                {SEXOS.map((sexo) => {
                  const nombre = `${sexo}:${clave(desde, hasta)}`
                  const texto = cantidades[nombre] ?? ''
                  return (
                    <td key={sexo} className="numero">
                      <input
                        className="cantidad"
                        inputMode="numeric"
                        autoComplete="off"
                        aria-label={`${sexo === 'hombres' ? 'Hombres' : 'Mujeres'} de ${edad(desde, hasta)}`}
                        aria-invalid={leerCantidad(texto) === 'mal'}
                        value={texto}
                        onPaste={(evento) => pegar(evento, sexo, posicion)}
                        onChange={(evento) =>
                          setCantidades((antes) => ({ ...antes, [nombre]: evento.target.value }))
                        }
                      />
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="formulario-nota" aria-live="polite">
        {malEscritas > 0
          ? `Hay ${malEscritas === 1 ? 'una cantidad mal escrita' : `${malEscritas} cantidades mal escritas`}: van como 1234 o 1.234.`
          : comparacion(sumar(tramos), poblacion.total_registrado, poblacion.anio)}
      </p>

      <div className="campo">
        <label htmlFor="fuente-de-la-poblacion">El documento del que sale</label>
        <input
          id="fuente-de-la-poblacion"
          autoComplete="off"
          maxLength={300}
          value={fuente}
          onChange={(evento) => setFuente(evento.target.value)}
          placeholder={`FONASA, población inscrita validada, corte ${poblacion.anio}`}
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
          {enviando ? 'Guardando…' : 'Guardar la población'}
        </button>
      </div>
    </form>
  )
}

export default function Poblacion() {
  const { establecimientos, elegido, elegir, error: errorDeEstablecimientos } = useEstablecimientos()
  const puedePoner = usePuede('poner_poblacion')
  // La validada en el corte de un año rige los indicadores del siguiente: por eso se
  // parte por la del año pasado.
  const anioActual = new Date().getFullYear()
  const [anio, setAnio] = useState(anioActual - 1)
  const { poblacion, error, recargar } = usePoblacion(elegido, anio)
  const [editando, setEditando] = useState(false)
  const [aviso, setAviso] = useState<{ tipo: 'guardada' | 'cambio'; texto: string } | null>(null)

  const establecimiento = establecimientos?.find((e) => e.id === elegido) ?? null
  const falla = errorDeEstablecimientos ?? error

  function cambiarDeAnio(nuevo: number) {
    setAnio(nuevo)
    setEditando(false)
    setAviso(null)
  }

  return (
    <section className="tarjeta" aria-labelledby="titulo-poblacion">
      <h1 className="titulo" id="titulo-poblacion">
        Población por sexo y edad
        <Ayuda sobre="Qué es esta población">
          <Parrafo>
            La población inscrita validada {establecimiento ? `de ${establecimiento.nombre} ` : ''}repartida por sexo y
            edad. Varios indicadores dividen por una parte de ella, como los hombres de 20 a 64 años.
          </Parrafo>
          <Parrafo>
            La validada en el corte de un año rige los indicadores del año siguiente. Cambiarla no borra la anterior:
            queda en el historial.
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
          Año de la población
          <select value={anio} onChange={(evento) => cambiarDeAnio(Number(evento.target.value))}>
            {[anioActual - 2, anioActual - 1, anioActual].map((a) => (
              <option key={a} value={a}>
                {a}, para los indicadores de {a + 1}
              </option>
            ))}
          </select>
        </label>
      </div>

      {falla && (
        <div className="nota nota-rechazo" role="alert">
          No se pudo traer la población: {falla}
        </div>
      )}
      {aviso && (
        <div className={aviso.tipo === 'cambio' ? 'nota nota-rechazo' : 'nota'} role="status">
          {aviso.texto}
        </div>
      )}

      {elegido !== null && poblacion === null && !falla && <p className="cargando">Cargando…</p>}

      {poblacion && !editando && (
        <>
          <div className="encabezado-poblacion">
            <h2 className="titulo-seccion">{poblacion.anio}</h2>
            {puedePoner && (
              <button
                className="boton-chico"
                onClick={() => {
                  setAviso(null)
                  setEditando(true)
                }}
              >
                {poblacion.vigente ? 'Cambiar' : 'Escribir la población'}
              </button>
            )}
          </div>
          {poblacion.vigente ? (
            <>
              <p className="poblacion-de-donde">
                {poblacion.vigente.fuente} · registrada el{' '}
                {fechaCorta.format(new Date(poblacion.vigente.registrado_en))}
              </p>
              <TablaDePoblacion tramos={poblacion.vigente.tramos} />
              <p className="formulario-nota">
                {comparacion(sumar(poblacion.vigente.tramos), poblacion.total_registrado, poblacion.anio)}
              </p>
            </>
          ) : (
            <p className="sin-nada">
              Todavía no hay población por sexo y edad de {poblacion.anio}.
              <Ayuda sobre="Qué pasa si falta">
                Los indicadores que la necesitan no se calculan hasta que se escriba.
              </Ayuda>
            </p>
          )}

          {poblacion.historial.length > 1 && (
            <>
              <h2 className="titulo-seccion metas-titulo">Historial</h2>
              <ol className="meta-historial">
                {poblacion.historial.map((h) => (
                  <li key={h.id} className={h.vigente ? 'rige' : undefined}>
                    <span className="historial-valor cifra">{h.total === null ? '—' : entero.format(h.total)}</span>
                    <span className="historial-fuente">{h.fuente}</span>
                    <span className="historial-cuando">
                      {fechaCorta.format(new Date(h.registrado_en))}
                      {h.vigente && ' · rige'}
                    </span>
                  </li>
                ))}
              </ol>
            </>
          )}
        </>
      )}

      {poblacion && editando && elegido !== null && (
        <Formulario
          // Si cambio por debajo, el formulario parte de nuevo con la que rige ahora.
          key={poblacion.vigente?.id ?? 'sin-poblacion'}
          establecimiento={elegido}
          poblacion={poblacion}
          alGuardar={() => {
            setEditando(false)
            setAviso({
              tipo: 'guardada',
              texto:
                'Quedó guardada. Las mediciones ya calculadas no cambian solas: para que usen esta población ' +
                'hay que recalcular sus libros.',
            })
            recargar()
          }}
          alCambiarEntreMedio={() => {
            setAviso({
              tipo: 'cambio',
              texto:
                'No se guardó: alguien cambió esta población mientras la editabas. El formulario ahora parte ' +
                'de la que rige; revísala antes de volver a guardar.',
            })
            recargar()
          }}
          alCancelar={() => setEditando(false)}
        />
      )}
    </section>
  )
}
