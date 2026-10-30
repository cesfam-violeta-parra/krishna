// El indice IAAPS: la nota de cada corte y lo que aporto cada indicador.
//
// La nota la calcula el servicio con la regla de la orientacion tecnica; aqui solo se
// muestra. Cuando a un indicador le falta la cifra, la meta o meses del corte, sus
// puntos no se saben y la nota no es un numero sino un rango. La barra lo dibuja asi: lo
// que ya se sabe, lleno; lo que falta saber, rayado. El tramo de la rebaja se dice solo
// cuando el rango entero cae en uno.
//
// Verde y rojo dicen aqui lo mismo que en el resto del sistema: si la cifra alcanza lo
// esperado del corte. La barra de la nota es azul: un tramo no es una meta.
//
// Con «Comparar con», cada indicador dice tambien su cifra del mismo corte del otro año,
// cuanto cambio y los compromisos que tuvo entremedio (RF16, HU-07): para ver si lo que se
// decidio tuvo efecto. El cambio va sin color, como en la ficha: subir no es bueno ni malo
// por si solo.

import { useState } from 'react'

import type { ComoEra, CorteComparado, IndicadorComparado, IndicadorEnElIndice, NotaDeCorte } from '../datos/tipos'
import { useComparacion } from '../datos/useComparacion'
import { useEstablecimientos } from '../datos/useEstablecimientos'
import { useIndice } from '../datos/useIndice'
import { CORTES, HASTA_QUE_MES, MESES, ultimoCorteTerminado, dosDecimales, porCodigo } from '../formatos'
import Ayuda, { Parrafo } from '../partes/Ayuda'
import CierreDelCorte from '../partes/CierreDelCorte'
import '../estilos/indice.css'

// Hasta un decimal y hacia abajo: un 99,96 % no se muestra como 100 %, que diria que
// alcanza.
const unDecimal = new Intl.NumberFormat('es-CL', { maximumFractionDigits: 1 })
function cuantoCumple(parte: number) {
  return `${unDecimal.format(Math.floor(parte * 1000) / 10)} %`
}

const AVANCE: Record<number, string> = { 1: '30 %', 2: '50 %', 3: '70 %', 4: '100 %' }

// Los bordes de los tramos, en la escala de la barra.
const BORDES = [70, 80, 90]

function chipDe(indicador: IndicadorEnElIndice) {
  switch (indicador.estado) {
    case 'con_dato':
      return (indicador.cumplido ?? 0) >= 1
        ? { clase: 'en-rango', glifo: '●', texto: 'Alcanza' }
        : { clase: 'bajo', glifo: '▼', texto: `Bajo lo esperado · ${cuantoCumple(indicador.cumplido ?? 0)}` }
    case 'cero_de_cero':
      return { clase: 'en-rango', glifo: '●', texto: 'Alcanza · sin casos' }
    case 'incompleto':
      return { clase: 'sin-dato', glifo: '○', texto: 'A medio cargar' }
    case 'sin_meta':
      return { clase: 'neutro', glifo: '—', texto: 'Sin meta' }
    default:
      return { clase: 'sin-dato', glifo: '○', texto: 'Sin dato' }
  }
}

// Lo que se espera en el corte, dicho como se lee: «esperado 0,39 · 30 % de 1,30».
function loEsperado(indicador: IndicadorEnElIndice, corte: number) {
  if (indicador.esperado === null) return null
  const esperado = dosDecimales.format(indicador.esperado)
  if (indicador.sentido === 'hacia_abajo') return `máximo ${esperado}`
  if (indicador.cumplimiento === 'progresivo' && indicador.meta?.valor != null) {
    return `esperado ${esperado} · ${AVANCE[corte]} de ${dosDecimales.format(indicador.meta.valor)}`
  }
  return `meta ${esperado}`
}

// Por que no hay cifra del corte: el indicador todavia no se calcula, o falta el dato.
function porQueNoHayCifra(indicador: IndicadorEnElIndice) {
  if (indicador.no_calculable_porque) return indicador.no_calculable_porque
  if (indicador.a_la_fecha && indicador.desde_la_foto) {
    return `Falta el libro de ${MESES[indicador.a_la_fecha - 1]}, o alguno de los que llevan la cifra desde el libro P de ${MESES[indicador.desde_la_foto.mes - 1]}.`
  }
  if (indicador.a_la_fecha) return `Falta subir el libro P de ${MESES[indicador.a_la_fecha - 1]}.`
  return indicador.de_plantilla ? 'Falta anotar este corte en «Plantillas».' : 'No hay meses cargados de este corte.'
}

// Por que un indicador no tiene puntos todavia. Sin meta y sin cifra se dicen las dos
// cosas: decir solo la meta dejaba creer que con ponerla bastaba.
function queLeFalta(indicador: IndicadorEnElIndice, corte: number) {
  switch (indicador.estado) {
    case 'incompleto':
      return `Lleva ${indicador.meses} de ${indicador.meses_del_corte} meses: la cifra a ${HASTA_QUE_MES[corte]} todavía no se sabe.`
    case 'sin_meta':
      return indicador.valor === null
        ? `Falta su meta del año y tampoco tiene cifra. ${porQueNoHayCifra(indicador)}`
        : 'Falta su meta del año: se pone en «Metas».'
    case 'sin_dato':
      return porQueNoHayCifra(indicador)
    case 'cero_de_cero':
      return 'No hubo casos en el corte: la orientación técnica lo cuenta como cumplido.'
    default:
      return null
  }
}

// Lo que hay que saber del otro año antes de comparar las dos cifras.
const COMO_ERA: Record<ComoEra, string | null> = {
  misma_receta: null,
  otra_receta: 'con otra receta',
  no_se_calculaba: 'no se calculaba',
  no_existia: 'no existía',
}

function puntos(minima: number, maxima: number) {
  return minima === maxima ? dosDecimales.format(minima) : `${dosDecimales.format(minima)} a ${dosDecimales.format(maxima)}`
}

// Una linea bajo el indicador: su cifra del otro año, cuanto cambio y lo que se decidio.
function LineaDeComparacion({ comparado, con }: { comparado: IndicadorComparado; con: number }) {
  const partes: string[] = []
  const era = comparado.como_era ? COMO_ERA[comparado.como_era] : null
  const nombre = comparado.codigo_entonces && comparado.codigo_entonces !== comparado.codigo
    ? ` (era ${comparado.codigo_entonces})`
    : ''
  if (comparado.como_era === 'no_existia' || comparado.como_era === 'no_se_calculaba') {
    partes.push(`${con}: ${era}${nombre}`)
  } else {
    partes.push(
      `${con}${nombre}: ${comparado.valor_entonces === null ? 'sin cifra' : dosDecimales.format(comparado.valor_entonces)}` +
        (era ? `, ${era}` : ''),
    )
    if (comparado.valor !== null && comparado.valor_entonces !== null) {
      const cambio = comparado.valor - comparado.valor_entonces
      partes.push(
        Math.abs(cambio) < 0.005 ? 'igual' : `${cambio > 0 ? 'sube' : 'baja'} ${dosDecimales.format(Math.abs(cambio))}`,
      )
    }
  }
  const { total, cumplidos, no_cumplidos, pendientes } = comparado.compromisos
  if (total > 0) {
    const estados = [
      cumplidos && `${cumplidos} ${cumplidos === 1 ? 'cumplido' : 'cumplidos'}`,
      no_cumplidos && `${no_cumplidos} sin cumplir`,
      pendientes && `${pendientes} ${pendientes === 1 ? 'pendiente' : 'pendientes'}`,
    ].filter(Boolean)
    partes.push(`${total === 1 ? '1 compromiso' : `${total} compromisos`}: ${estados.join(', ')}`)
  }
  return <span className="indice-comparacion">{partes.join(' · ')}</span>
}

function Barra({ nota }: { nota: NotaDeCorte }) {
  const porSaber = nota.maxima - nota.minima
  const descripcion =
    porSaber > 0
      ? `Entre ${dosDecimales.format(nota.minima)} y ${dosDecimales.format(nota.maxima)} puntos de 100`
      : `${dosDecimales.format(nota.minima)} puntos de 100`
  return (
    <div className="barra-indice">
      <div className="barra-nota" role="img" aria-label={descripcion}>
        <div className="barra-sabida" style={{ width: `${nota.minima}%` }} />
        {porSaber > 0 && (
          <div className="barra-por-saber" style={{ left: `${nota.minima}%`, width: `${porSaber}%` }} />
        )}
        {BORDES.map((borde) => (
          <span key={borde} className="barra-borde" style={{ left: `${borde}%` }} />
        ))}
      </div>
      {/* Solo se rotulan los bordes de los tramos: los extremos son 0 y 100, y en un
          telefono el 100 se montaba sobre el 90. */}
      <div className="barra-escala" aria-hidden="true">
        {BORDES.map((marca) => (
          <span key={marca} style={{ left: `${marca}%` }}>
            {marca}
          </span>
        ))}
      </div>
    </div>
  )
}

function Resumen({ nota, comparado, con }: { nota: NotaDeCorte; comparado: CorteComparado | null; con: number | null }) {
  const entran = nota.indicadores.filter((i) => i.estado !== 'no_se_evalua')
  const sinSaber = entran.filter((i) => i.puntos === null)
  const porSaber = nota.maxima - nota.minima

  let tramo: string
  if (entran.length === 0) tramo = 'Este corte no tiene indicadores que evaluar.'
  else if (nota.tramo === null) {
    tramo =
      `Todavía no se puede decir el tramo: ${sinSaber.length === 1 ? 'un indicador' : `${sinSaber.length} indicadores`}` +
      ` sin cifra, sin meta o a medio cargar ${sinSaber.length === 1 ? 'pesa' : 'pesan'}` +
      ` ${dosDecimales.format(porSaber)} puntos.`
  } else if (!nota.con_rebaja) tramo = `Tramo ${nota.tramo}. En el cuarto corte no se aplica rebaja.`
  else if (nota.rebaja === 0) tramo = `Tramo ${nota.tramo}: sin rebaja.`
  else tramo = `Tramo ${nota.tramo}: rebaja de ${nota.rebaja} % del aporte estatal.`

  return (
    <div className="indice-resumen">
      <div className="indice-nota">
        <span className="indice-cifra cifra">
          {porSaber > 0
            ? `${dosDecimales.format(nota.minima)} a ${dosDecimales.format(nota.maxima)}`
            : dosDecimales.format(nota.minima)}
        </span>
        <span className="indice-unidad">puntos de 100</span>
      </div>
      {/* Si del otro año no se sabe ningun punto, «0,00 a 100,00 puntos» es cierto pero no
          dice nada: pasa cuando a ese año le faltan sus metas. */}
      {comparado && con !== null && (
        <p className="indice-tramo">
          {comparado.maxima_entonces - comparado.minima_entonces >= 100
            ? `En el mismo corte de ${con} no se puede decir la nota: a sus indicadores les faltan cifras o metas.`
            : `En el mismo corte de ${con}: ${puntos(comparado.minima_entonces, comparado.maxima_entonces)} puntos${
                comparado.cerrado_entonces ? ', como quedó al cerrarlo.' : '.'
              }`}
        </p>
      )}
      <p className="indice-tramo">{tramo}</p>
      <Barra nota={nota} />
      <p className="indice-leyenda">
        <span className="leyenda-item">
          <span className="leyenda-sabida" aria-hidden="true" /> Puntos que ya se saben
        </span>
        <span className="leyenda-item">
          <span className="leyenda-por-saber" aria-hidden="true" /> Puntos que faltan por saber
        </span>
        <Ayuda sobre="Los tramos de rebaja">
          <Parrafo>Más de 90 puntos: sin rebaja. De 80 a 90: 4 %. De 70 a 80: 8 %. Bajo 70: 12 %.</Parrafo>
          <Parrafo>En un borde se baja de tramo: 90 justo es el tramo 2.</Parrafo>
        </Ayuda>
      </p>
    </div>
  )
}

function Fila({
  indicador,
  corte,
  alAbrir,
  comparado,
  con,
}: {
  indicador: IndicadorEnElIndice
  corte: number
  alAbrir: (codigo: string) => void
  comparado: IndicadorComparado | null
  con: number | null
}) {
  const chip = chipDe(indicador)
  const esperado = loEsperado(indicador, corte)
  const falta = queLeFalta(indicador, corte)
  return (
    <li className="fila-indice">
      <span className="indice-indicador">
        <button
          className="meta-codigo indice-abrir"
          onClick={() => alAbrir(indicador.codigo)}
          aria-label={`Abrir ${indicador.codigo}`}
        >
          {indicador.codigo}
        </button>
        <span className="meta-enunciado">{indicador.enunciado}</span>
      </span>
      <span className="indice-resultado">
        <span className="indice-valor cifra">
          {indicador.valor === null ? '—' : dosDecimales.format(indicador.valor)}
        </span>
        {esperado && <span className="indice-esperado">{esperado}</span>}
      </span>
      <span className="indice-estado">
        <span className={`chip ${chip.clase}`}>
          <span className="glifo" aria-hidden="true">
            {chip.glifo}
          </span>
          {chip.texto}
        </span>
      </span>
      <span className="indice-puntos cifra" title="Puntos que aporta, de los que pesa en este corte">
        {indicador.puntos === null ? '—' : dosDecimales.format(indicador.puntos)}
        <span className="indice-de"> de {dosDecimales.format(indicador.peso_del_corte ?? 0)}</span>
      </span>
      {falta && <span className="indice-falta">{falta}</span>}
      {comparado && con !== null && <LineaDeComparacion comparado={comparado} con={con} />}
    </li>
  )
}

// alCerrarUnCorte avisa que el estado de cada indicador en su corte cambio: la ficha de un
// indicador y el panel dicen cuando se cerro, y sin el aviso seguian con el cierre anterior.
export default function Indice({
  alAbrirIndicador,
  alCerrarUnCorte,
}: {
  alAbrirIndicador: (codigo: string) => void
  alCerrarUnCorte: () => void
}) {
  const { establecimientos, elegido, elegir, error: errorDeEstablecimientos } = useEstablecimientos()
  const anioActual = new Date().getFullYear()
  const [anio, setAnio] = useState(anioActual)
  const [corte, setCorte] = useState(ultimoCorteTerminado)
  const { indice, error, recargar } = useIndice(elegido, anio)
  const [con, setCon] = useState<number | null>(null)
  // Comparar un año consigo mismo no dice nada: si se elige el año que se compara, se deja.
  const otro = con === anio ? null : con
  const { comparacion, error: errorDeLaComparacion } = useComparacion(elegido, anio, otro)
  const comparadoDelCorte = comparacion?.cortes.find((c) => c.corte === corte) ?? null
  const comparadoDe = (codigo: string) => comparadoDelCorte?.indicadores.find((i) => i.codigo === codigo) ?? null

  const falla = errorDeEstablecimientos ?? error ?? errorDeLaComparacion
  const nota = indice?.cortes.find((c) => c.corte === corte) ?? null
  const entran = (nota?.indicadores ?? []).filter((i) => i.estado !== 'no_se_evalua').sort(porCodigo)
  const fuera = (nota?.indicadores ?? []).filter((i) => i.estado === 'no_se_evalua').sort(porCodigo)

  return (
    <section className="tarjeta" aria-labelledby="titulo-indice">
      <h1 className="titulo" id="titulo-indice">
        Índice IAAPS
        <Ayuda sobre="Qué es el índice">
          <Parrafo>
            La nota de cada corte: cada indicador aporta lo que cumple de lo esperado, por lo que pesa. De esa nota
            depende la rebaja del aporte estatal a la comuna.
          </Parrafo>
          <Parrafo>IAAPS-10, las garantías GES, se evalúa aparte.</Parrafo>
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
          <select value={anio} onChange={(evento) => setAnio(Number(evento.target.value))}>
            {[anioActual - 1, anioActual].map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
        </label>
        <label className="elegir-establecimiento">
          Comparar con
          <select
            value={otro ?? ''}
            onChange={(evento) => setCon(evento.target.value ? Number(evento.target.value) : null)}
          >
            <option value="">Ningún año</option>
            {[anioActual - 1, anioActual]
              .filter((a) => a !== anio)
              .map((a) => (
                <option key={a} value={a}>
                  El mismo corte de {a}
                </option>
              ))}
          </select>
        </label>
      </div>

      <div className="pestanas" role="tablist" aria-label="Cortes">
        {CORTES.map((c) => (
          <button key={c} role="tab" className="pestana" aria-selected={corte === c} onClick={() => setCorte(c)}>
            Corte {c} <span className="pestana-cuenta">a {HASTA_QUE_MES[c]}</span>
          </button>
        ))}
      </div>

      {falla && (
        <div className="nota nota-rechazo" role="alert">
          No se pudo traer el índice: {falla}
        </div>
      )}
      {elegido !== null && indice === null && !falla && <p className="cargando">Cargando…</p>}

      {nota && (
        <div role="tabpanel" aria-label={`Corte ${corte}`}>
          {elegido !== null && (
            <CierreDelCorte
              establecimiento={elegido}
              anio={anio}
              nota={nota}
              alCerrar={() => {
                recargar()
                alCerrarUnCorte()
              }}
            />
          )}
          <Resumen nota={nota} comparado={comparadoDelCorte} con={otro} />

          {entran.length > 0 && (
            <>
              <div className="cabecera-indice" aria-hidden="true">
                <span>Indicador</span>
                <span>Cifra del corte</span>
                <span>Estado</span>
                <span className="cabecera-puntos">Puntos</span>
              </div>
              <ul className="lista-indice">
                {entran.map((indicador) => (
                  <Fila
                    key={indicador.codigo}
                    indicador={indicador}
                    corte={corte}
                    alAbrir={alAbrirIndicador}
                    comparado={comparadoDe(indicador.codigo)}
                    con={otro}
                  />
                ))}
              </ul>
            </>
          )}

          {fuera.length > 0 && (
            <details className="indice-fuera">
              <summary>
                {fuera.length === 1 ? 'Un indicador no entra' : `${fuera.length} indicadores no entran`} en este corte
              </summary>
              <ul>
                {fuera.map((indicador) => (
                  <li key={indicador.codigo}>
                    <span className="meta-codigo">{indicador.codigo}</span>{' '}
                    <span className="indice-esperado">{indicador.por_que_no_se_evalua}</span>
                  </li>
                ))}
              </ul>
            </details>
          )}

          <p className="pie-lista">
            Cómo se calcula
            <Ayuda sobre="Cómo se calcula el índice">
              <Parrafo>
                Los pesos de los indicadores que entran al corte se reparten para que sumen 100. Un indicador progresivo
                espera el 30 % de su meta a mayo, el 50 % a julio, el 70 % a septiembre y el 100 % a diciembre; los
                demás, la meta entera en cada corte. Pasarse no suma más de lo que pesa.
              </Parrafo>
              <Parrafo>
                IAAPS-4 se cumple hacia abajo: quedarse en la meta o bajo ella es cumplir, y pasarse se lee como la meta
                dividida por el resultado. Esto último falta confirmarlo con el referente IAAPS.
              </Parrafo>
            </Ayuda>
          </p>
        </div>
      )}
    </section>
  )
}
