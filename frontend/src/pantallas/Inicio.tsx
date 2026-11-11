// Inicio: lo primero que se ve al entrar. Un saludo con el corte que se mira; cuatro
// indicadores con su ultima cifra, como se movio y su año en una linea; el mes a mes del
// que se elija; lo que pide atencion; cuanto falta para el proximo corte; como esta IAAPS
// en el corte, y hasta donde llegan los datos.
//
// Como en el cuadro sintesis, no hay una nota del establecimiento: cada cifra es de un
// indicador, con su mes, y el estado es el de su corte. La cifra de un mes va sin
// veredicto. Las barras parten en cero; la linea chica de cada cifra se ajusta a sus datos,
// porque lo que dice es la forma del año, no cuanto vale.
//
// Los cuatro indicadores son primero los que quedaron bajo lo esperado, y despues los que
// alcanzan, por codigo: lo que pide atencion va adelante.

import { useEffect, useId, useMemo, useState } from 'react'
import type { CSSProperties } from 'react'
import { usePuede, useSesionActual } from '../datos/sesion'
import type { EstadoDelCorte, EstadoEnLaSintesis, IndicadorDelCatalogo, IndicadorEnSuCorte, Resumen } from '../datos/tipos'
import { HASTA_QUE_MES, MESES, cifraCon, dosDecimales, porCodigo, unidadDe } from '../formatos'
import type { Vista } from '../navegacion/rutas'
import Ayuda from '../partes/Ayuda'
import '../estilos/sintesis.css'
import '../estilos/inicio.css'

const ESTADOS: { estado: EstadoEnLaSintesis; texto: string; glifo: string; chip: string }[] = [
  { estado: 'alcanza', texto: 'Alcanza', glifo: '●', chip: 'en-rango' },
  { estado: 'bajo', texto: 'Bajo lo esperado', glifo: '▼', chip: 'bajo' },
  { estado: 'a_medio_cargar', texto: 'A medio cargar', glifo: '◐', chip: 'sin-dato' },
  { estado: 'sin_dato', texto: 'Sin dato', glifo: '○', chip: 'sin-dato' },
  { estado: 'sin_meta', texto: 'Sin meta', glifo: '—', chip: 'neutro' },
  { estado: 'no_se_evalua', texto: 'No se evalúa', glifo: '·', chip: 'sin-dato' },
]
const DEL_ESTADO = new Map(ESTADOS.map((e) => [e.estado, e]))
const PRIORIDAD: Partial<Record<EstadoEnLaSintesis, number>> = { bajo: 0, alcanza: 1 }

// El ultimo dia de cada corte: mayo, julio, septiembre y diciembre.
const FIN_DEL_CORTE: [number, number][] = [
  [5, 31],
  [7, 31],
  [9, 30],
  [12, 31],
]
const UN_DIA = 24 * 60 * 60 * 1000

function proximoCorte(hoy: Date) {
  const dia = new Date(hoy.getFullYear(), hoy.getMonth(), hoy.getDate())
  const anio = dia.getFullYear()
  for (let n = 0; n < FIN_DEL_CORTE.length; n++) {
    const [mes, ultimo] = FIN_DEL_CORTE[n]
    const fin = new Date(anio, mes - 1, ultimo)
    if (fin < dia) continue
    const inicio = n === 0 ? new Date(anio, 0, 1) : new Date(anio, FIN_DEL_CORTE[n - 1][0], 1)
    const total = Math.round((fin.getTime() - inicio.getTime()) / UN_DIA) + 1
    const faltan = Math.round((fin.getTime() - dia.getTime()) / UN_DIA)
    return { corte: n + 1, dia: ultimo, mes, faltan, avance: Math.min(1, Math.max(0, 1 - faltan / total)) }
  }
  return null
}

function saludo(hora: number) {
  return hora < 12 ? 'Buenos días' : hora < 20 ? 'Buenas tardes' : 'Buenas noches'
}

const mesCorto = (mes: number) => MESES[mes - 1].slice(0, 3)

// Los meses de un indicador vienen del mas nuevo al mas viejo; aqui se ordenan al reves.
function enOrden(meses: Resumen[] | undefined) {
  return (meses ?? []).slice().sort((a, b) => a.anio - b.anio || a.mes - b.mes)
}

export default function Inicio(props: {
  catalogo: IndicadorDelCatalogo[]
  estadoDelCorte: EstadoDelCorte | null
  mesesDe: (codigo: string) => Resumen[] | undefined
  alPedirMeses: (codigo: string) => void
  alAbrirIndicador: (codigo: string) => void
  alAbrirMes: (id: number) => void
  alIrA: (vista: Vista) => void
}) {
  const { catalogo, estadoDelCorte, mesesDe, alPedirMeses, alAbrirIndicador, alAbrirMes, alIrA } = props
  const { sesion } = useSesionActual()
  const anotaPlantillas = usePuede('anotar_plantillas')
  const poneMetas = usePuede('poner_metas')
  const veSintesis = usePuede('ver_sintesis')

  const delCorte = useMemo(() => estadoDelCorte?.indicadores ?? [], [estadoDelCorte])
  const enSuCorte = useMemo(() => new Map(delCorte.map((i) => [i.codigo, i])), [delCorte])

  const destacados = useMemo(() => {
    const prioridad = (codigo: string) => PRIORIDAD[enSuCorte.get(codigo)?.estado ?? 'sin_dato'] ?? 2
    return catalogo
      .filter((i) => i.medicion !== null && i.valor !== null)
      .sort((a, b) => prioridad(a.codigo) - prioridad(b.codigo) || porCodigo(a, b))
      .slice(0, 4)
  }, [catalogo, enSuCorte])

  useEffect(() => {
    for (const indicador of destacados) alPedirMeses(indicador.codigo)
  }, [destacados, alPedirMeses])

  const [elegido, setElegido] = useState<string | null>(null)
  const elIndicador = destacados.find((i) => i.codigo === elegido) ?? destacados[0] ?? null

  const corte = estadoDelCorte?.corte ?? null
  const proximo = proximoCorte(new Date())
  const nombre = sesion.nombre.split(' ')[0]

  // Lo que pide atencion, como en la portada de Indicadores.
  const bajo = delCorte.filter((i) => i.estado === 'bajo').sort(porCodigo)
  const plantillasPorAnotar = delCorte.filter(
    (i) => i.de_plantilla && i.valor === null && i.estado !== 'no_se_evalua' && i.no_calculable_porque === null,
  )
  const sinMeta = delCorte.filter((i) => i.meta === null)

  // Hasta donde llegan los datos: el mes mas nuevo con alguna cifra.
  const conCifra = catalogo.filter((i) => i.medicion !== null)
  const masNuevo = conCifra.reduce<IndicadorDelCatalogo | null>(
    (mejor, i) =>
      mejor === null || i.anio! > mejor.anio! || (i.anio === mejor.anio && i.mes! > mejor.mes!) ? i : mejor,
    null,
  )

  return (
    <>
      <header className="inicio-saludo">
        <div>
          <h1 className="inicio-hola">
            {saludo(new Date().getHours())}, {nombre}
          </h1>
          <p className="inicio-contexto">
            {estadoDelCorte
              ? `IAAPS ${estadoDelCorte.anio} · corte ${estadoDelCorte.corte}, de enero a ${HASTA_QUE_MES[estadoDelCorte.corte]}`
              : 'Cargando el corte…'}
          </p>
        </div>
        {proximo && (
          <p className="inicio-faltan">
            <span className="inicio-punto" aria-hidden="true" />
            Corte {proximo.corte}: faltan {proximo.faltan} {proximo.faltan === 1 ? 'día' : 'días'}
          </p>
        )}
      </header>

      <section className="inicio-cifras" aria-label="Cuatro indicadores">
        {destacados.map((indicador) => (
          <CifraDeIndicador
            key={indicador.codigo}
            indicador={indicador}
            enSuCorte={enSuCorte.get(indicador.codigo) ?? null}
            meses={mesesDe(indicador.codigo)}
            elegido={elIndicador?.codigo === indicador.codigo}
            alElegir={() => setElegido(indicador.codigo)}
          />
        ))}
      </section>

      <div className="inicio-medio">
        {elIndicador ? (
          <MesAMes
            key={elIndicador.codigo}
            indicador={elIndicador}
            meses={mesesDe(elIndicador.codigo)}
            alAbrirMes={alAbrirMes}
            alAbrirIndicador={alAbrirIndicador}
          />
        ) : (
          <section className="tarjeta">
            <p className="inicio-nada">Todavía no hay indicadores con cifras.</p>
          </section>
        )}

        <section className="tarjeta inicio-atencion">
          <h2 className="titulo-seccion">Lo que pide atención</h2>
          <ul>
            {bajo.map((i) => (
              <li key={i.codigo}>
                <button type="button" onClick={() => alAbrirIndicador(i.codigo)}>
                  <span className="inicio-atencion-icono bajo" aria-hidden="true">
                    ▼
                  </span>
                  <span className="inicio-atencion-texto">
                    <b>
                      <strong>{i.codigo}</strong> bajo lo esperado
                    </b>
                    <span>{i.enunciado}</span>
                  </span>
                </button>
              </li>
            ))}
            {anotaPlantillas && plantillasPorAnotar.length > 0 && (
              <li>
                <button type="button" onClick={() => alIrA('plantillas')}>
                  <span className="inicio-atencion-icono" aria-hidden="true">
                    ✎
                  </span>
                  <span className="inicio-atencion-texto">
                    <b>
                      <strong>{plantillasPorAnotar.length}</strong>{' '}
                      {plantillasPorAnotar.length === 1 ? 'plantilla por anotar' : 'plantillas por anotar'}
                    </b>
                    <span>{plantillasPorAnotar.map((i) => i.codigo).join(', ')}</span>
                  </span>
                </button>
              </li>
            )}
            {poneMetas && sinMeta.length > 0 && (
              <li>
                <button type="button" onClick={() => alIrA('metas')}>
                  <span className="inicio-atencion-icono" aria-hidden="true">
                    —
                  </span>
                  <span className="inicio-atencion-texto">
                    <b>
                      <strong>{sinMeta.length}</strong> {sinMeta.length === 1 ? 'indicador sin meta' : 'indicadores sin meta'}
                    </b>
                    <span>Faltan las metas del año</span>
                  </span>
                </button>
              </li>
            )}
            {bajo.length === 0 &&
              (!anotaPlantillas || plantillasPorAnotar.length === 0) &&
              (!poneMetas || sinMeta.length === 0) && (
                <li className="inicio-nada">{corte ? `Nada pendiente en el corte ${corte}.` : 'Nada pendiente.'}</li>
              )}
          </ul>
        </section>
      </div>

      <div className="inicio-abajo">
        {proximo && (
          <section className="tarjeta inicio-corte">
            <h2 className="titulo-seccion">Próximo corte</h2>
            <div className="inicio-anillo" style={{ '--avance': proximo.avance } as CSSProperties}>
              <svg viewBox="0 0 120 120" aria-hidden="true">
                <circle cx="60" cy="60" r="50" className="inicio-anillo-fondo" />
                <circle cx="60" cy="60" r="50" className="inicio-anillo-avance" pathLength={1} />
              </svg>
              <div className="inicio-anillo-cifra">
                <strong>{proximo.faltan}</strong>
                <span>{proximo.faltan === 1 ? 'día' : 'días'}</span>
              </div>
            </div>
            <p className="inicio-detalle">
              Corte {proximo.corte} · cierra el {proximo.dia} de {MESES[proximo.mes - 1]}
            </p>
          </section>
        )}

        <EnElCorte delCorte={delCorte} corte={corte} />

        <section className="tarjeta inicio-datos">
          <h2 className="titulo-seccion">Datos cargados</h2>
          <p className="inicio-datos-cifra">
            {masNuevo ? `${MESES[masNuevo.mes! - 1]} ${masNuevo.anio}` : 'Sin datos todavía'}
          </p>
          <p className="inicio-detalle">
            {conCifra.length} de {catalogo.length} indicadores con cifra
          </p>
          <button type="button" className="boton" onClick={() => alIrA(veSintesis ? 'sintesis' : 'indicadores')}>
            {veSintesis ? 'Ver el cuadro síntesis' : 'Ver los indicadores'}
          </button>
        </section>
      </div>
    </>
  )
}

// Una de las cuatro cifras de arriba. Es un boton: elige el indicador que muestra el mes a
// mes de abajo.
function CifraDeIndicador(props: {
  indicador: IndicadorDelCatalogo
  enSuCorte: IndicadorEnSuCorte | null
  meses: Resumen[] | undefined
  elegido: boolean
  alElegir: () => void
}) {
  const { indicador, enSuCorte, meses, elegido, alElegir } = props
  const serie = enOrden(meses)
  const ultimo = serie.at(-1) ?? null
  const anterior = serie.at(-2) ?? null
  const cambio = ultimo?.valor != null && anterior?.valor != null ? ultimo.valor - anterior.valor : null
  const estado = enSuCorte ? DEL_ESTADO.get(enSuCorte.estado) : undefined
  const unidad = unidadDe(indicador.factor) === ' %' ? ' pts' : ''

  let movimiento = null
  if (cambio !== null && anterior) {
    const frente = `frente a ${mesCorto(anterior.mes)}`
    if (Math.abs(cambio) < 0.005) movimiento = <span className="inicio-igual">= menos de 0,01 {frente}</span>
    else
      movimiento = (
        <span className={cambio > 0 ? 'inicio-sube' : 'inicio-baja'}>
          {cambio > 0 ? '▲' : '▼'} {dosDecimales.format(Math.abs(cambio))}
          {unidad} {frente}
        </span>
      )
  }

  return (
    <button type="button" className={elegido ? 'tarjeta inicio-cifra elegida' : 'tarjeta inicio-cifra'} aria-pressed={elegido} onClick={alElegir}>
      <span className="inicio-cifra-cabeza">
        <span className="inicio-codigo">{indicador.codigo}</span>
        {estado && (
          <span className={`chip ${estado.chip}`}>
            <span className="glifo">{estado.glifo}</span>
            {estado.texto}
          </span>
        )}
      </span>
      <span className="inicio-enunciado">{indicador.enunciado}</span>
      <span className="inicio-valor cifra">{cifraCon(indicador.valor, indicador.factor)}</span>
      <span className="inicio-cifra-pie">
        {indicador.mes && indicador.anio ? `${MESES[indicador.mes - 1]} ${indicador.anio}` : ''}
        {movimiento && <> · {movimiento}</>}
      </span>
      <Chispa serie={serie.slice(-12)} />
    </button>
  )
}

// La linea chica de una cifra: sus ultimos doce meses. Un mes sin cifra corta la linea.
function Chispa({ serie }: { serie: Resumen[] }) {
  const id = useId()
  const valores = serie.map((m) => m.valor)
  const con = valores.filter((v): v is number => v !== null)
  if (con.length < 2) return <span className="inicio-chispa vacia" aria-hidden="true" />

  const ancho = 240
  const alto = 40
  const min = Math.min(...con)
  const max = Math.max(...con)
  const rango = max - min || 1
  const x = (i: number) => (serie.length === 1 ? ancho / 2 : (i / (serie.length - 1)) * ancho)
  const y = (v: number) => alto - 3 - ((v - min) / rango) * (alto - 8)

  // Tramos sin cortes, para no unir dos meses con uno sin cifra entre medio.
  const tramos: [number, number][][] = []
  valores.forEach((v, i) => {
    if (v === null) {
      tramos.push([])
      return
    }
    if (tramos.length === 0) tramos.push([])
    tramos[tramos.length - 1].push([x(i), y(v)])
  })
  const conPuntos = tramos.filter((t) => t.length > 0)
  const ultimo = conPuntos.at(-1)?.at(-1)

  return (
    <svg className="inicio-chispa" viewBox={`0 0 ${ancho} ${alto}`} aria-hidden="true">
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="var(--azul)" stopOpacity="0.35" />
          <stop offset="1" stopColor="var(--azul)" stopOpacity="0" />
        </linearGradient>
      </defs>
      {conPuntos.map((tramo, n) =>
        tramo.length > 1 ? (
          <g key={n}>
            <path
              d={`M${tramo[0][0]},${alto} ${tramo.map(([px, py]) => `L${px},${py}`).join(' ')} L${tramo.at(-1)![0]},${alto}Z`}
              fill={`url(#${id})`}
            />
            <polyline points={tramo.map(([px, py]) => `${px},${py}`).join(' ')} className="inicio-chispa-linea" />
          </g>
        ) : null,
      )}
      {ultimo && <circle cx={ultimo[0]} cy={ultimo[1]} r="2.6" className="inicio-chispa-punto" />}
    </svg>
  )
}

// El mes a mes del indicador elegido: una barra por mes del año, desde cero, y el mes mas
// nuevo encendido. Cada barra abre su mes.
function MesAMes(props: {
  indicador: IndicadorDelCatalogo
  meses: Resumen[] | undefined
  alAbrirMes: (id: number) => void
  alAbrirIndicador: (codigo: string) => void
}) {
  const { indicador, meses, alAbrirMes, alAbrirIndicador } = props
  const serie = enOrden(meses)
  const anios = [...new Set(serie.map((m) => m.anio))].sort((a, b) => b - a).slice(0, 3)
  const [anio, setAnio] = useState<number | null>(null)
  const elAnio = anio !== null && anios.includes(anio) ? anio : anios[0]

  const delAnio = Array.from({ length: 12 }, (_, i) => serie.find((m) => m.anio === elAnio && m.mes === i + 1) ?? null)
  const valores = delAnio.map((m) => m?.valor ?? null)
  const max = Math.max(0, ...valores.filter((v): v is number => v !== null))
  let encendido = -1
  valores.forEach((v, i) => {
    if (v !== null) encendido = i
  })

  return (
    <section className="tarjeta inicio-meses">
      <div className="inicio-meses-cabeza">
        <div>
          <h2 className="titulo-seccion">
            {indicador.codigo} · mes a mes
            <Ayuda sobre="Cómo leer el mes a mes">
              Cada barra es la cifra de un mes, sin veredicto: el estado del indicador es el de su corte. Las barras
              parten en cero. Un clic en una barra abre ese mes.
            </Ayuda>
          </h2>
          <p className="inicio-enunciado">{indicador.enunciado}</p>
        </div>
        <div className="inicio-meses-acciones">
          {anios.length > 1 && (
            <div className="inicio-segmentos" role="group" aria-label="Año">
              {anios.map((a) => (
                <button key={a} type="button" aria-pressed={a === elAnio} onClick={() => setAnio(a)}>
                  {a}
                </button>
              ))}
            </div>
          )}
          <button type="button" className="boton-texto" onClick={() => alAbrirIndicador(indicador.codigo)}>
            Ver el indicador →
          </button>
        </div>
      </div>

      {meses === undefined ? (
        <p className="inicio-nada">Cargando los meses…</p>
      ) : (
        <div className="inicio-barras">
          {delAnio.map((m, i) => (
            <div className="inicio-barra-columna" key={i}>
              <div
                className="inicio-barra-lugar"
                style={
                  m && m.valor !== null
                    ? ({ '--alto': `${max > 0 ? Math.max(2, (m.valor / max) * 100) : 2}%` } as CSSProperties)
                    : undefined
                }
              >
                {m && m.valor !== null ? (
                  <>
                    {/* La cifra va arriba de la barra, sobre el vidrio, y no adentro: asi se
                        lee igual sobre una barra baja que sobre una alta. */}
                    <span className={i === encendido ? 'inicio-barra-cifra encendida' : 'inicio-barra-cifra'} aria-hidden="true">
                      {dosDecimales.format(m.valor)}
                    </span>
                    <button
                      type="button"
                      className={i === encendido ? 'inicio-barra encendida' : 'inicio-barra'}
                      onClick={() => alAbrirMes(m.id)}
                      aria-label={`${MESES[i]} ${elAnio}: ${cifraCon(m.valor, indicador.factor)}`}
                      title={`${MESES[i]} ${elAnio}: ${cifraCon(m.valor, indicador.factor)} (${m.numerador ?? '—'} / ${m.denominador ?? '—'})`}
                    />
                  </>
                ) : m?.no_calculable ? (
                  <span className="inicio-barra-hueco" title={`${MESES[i]} ${elAnio}: no calculable`}>
                    ○
                  </span>
                ) : null}
              </div>
              <span className={i === encendido ? 'inicio-barra-mes encendido' : 'inicio-barra-mes'}>{mesCorto(i + 1)}</span>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}

// Como esta IAAPS en el corte: la misma barra del cuadro sintesis, con cuantos
// indicadores hay en cada estado. No es una nota: son conteos, con su nombre al lado.
function EnElCorte({ delCorte, corte }: { delCorte: IndicadorEnSuCorte[]; corte: number | null }) {
  const iaaps = delCorte.filter((i) => i.familia === 'IAAPS')
  const cuenta = (estado: EstadoEnLaSintesis) => iaaps.filter((i) => i.estado === estado).length
  const presentes = ESTADOS.filter((e) => cuenta(e.estado) > 0)
  const descripcion = presentes.map((e) => `${e.texto}: ${cuenta(e.estado)}`).join(', ')

  return (
    <section className="tarjeta inicio-en-el-corte">
      <h2 className="titulo-seccion">IAAPS en el corte{corte ? ` ${corte}` : ''}</h2>
      <p className="inicio-datos-cifra">
        {iaaps.length} <span>indicadores</span>
      </p>
      <div className="sintesis-barra" role="img" aria-label={`IAAPS. ${descripcion}`}>
        {presentes.map((e) => (
          <span
            key={e.estado}
            className={`sintesis-tramo ${e.estado}`}
            style={{ flexGrow: cuenta(e.estado) }}
            title={`${e.texto}: ${cuenta(e.estado)}`}
          />
        ))}
      </div>
      <ul className="sintesis-leyenda" aria-hidden="true">
        {presentes.map((e) => (
          <li key={e.estado}>
            <span className={`sintesis-muestra ${e.estado}`} />
            {e.texto} <strong>{cuenta(e.estado)}</strong>
          </li>
        ))}
      </ul>
    </section>
  )
}
