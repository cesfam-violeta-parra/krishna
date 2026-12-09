// El cuadro sintesis: como esta cada familia de indicadores en su ultimo corte.
//
// La mira sobre todo Dirección. Arriba, el contexto: que corte se mira, cuanto falta para el
// proximo y cuando se calculo lo ultimo. Debajo, una barra por familia con cuantos
// indicadores hay en cada estado, y al costado las brechas que mas pesan.
//
// No hay una nota del establecimiento, y es a proposito: una cifra que lo resume todo
// esconde donde esta el problema. La nota del indice existe, y esta en su pantalla.
//
// Verde y rojo dicen aqui lo mismo que en el resto del sistema: si alcanza lo esperado
// del corte. Lo que no se sabe va en gris, y no se pinta de ningun color de cumplimiento.

import { api } from '../datos/api'
import type { CuadroSintesis, EstadoEnLaSintesis, IndicadorDelCatalogo } from '../datos/tipos'
import { useEstablecimientos } from '../datos/useEstablecimientos'
import { useSintesis } from '../datos/useSintesis'
import { HASTA_QUE_MES, MESES, dosDecimales, esTrabajoFuturo, familiasDe, fechaYHora, porCodigo } from '../formatos'
import Ayuda, { Parrafo } from '../partes/Ayuda'
import BotonExportar from '../partes/BotonExportar'
import '../estilos/sintesis.css'

// Hasta un decimal y hacia abajo, como en el indice: un 99,96 % no se muestra como 100 %.
const unDecimal = new Intl.NumberFormat('es-CL', { maximumFractionDigits: 1 })
function cuantoCumple(parte: number) {
  return `${unDecimal.format(Math.floor(parte * 1000) / 10)} %`
}

// En el orden en que se leen: lo que alcanza, lo que no, y despues lo que no se sabe.
const ESTADOS: { estado: EstadoEnLaSintesis; texto: string; glifo: string }[] = [
  { estado: 'alcanza', texto: 'Alcanza', glifo: '●' },
  { estado: 'bajo', texto: 'Bajo lo esperado', glifo: '▼' },
  { estado: 'a_medio_cargar', texto: 'A medio cargar', glifo: '◐' },
  { estado: 'sin_dato', texto: 'Sin dato', glifo: '○' },
  { estado: 'sin_meta', texto: 'Sin meta', glifo: '—' },
  { estado: 'no_se_evalua', texto: 'No se evalúa en este corte', glifo: '·' },
]

function plural(n: number, uno: string, varios: string) {
  return n === 1 ? `1 ${uno}` : `${n} ${varios}`
}

// La fecha del corte viene como «2026-12-31». Se arma a mano: con new Date se leeria
// como medianoche en UTC, y en Chile seria el dia anterior.
function diaDelCorte(fecha: string) {
  const [, mes, dia] = fecha.split('-').map(Number)
  return `${dia} de ${MESES[mes - 1]}`
}

// Si el corte que se mira esta cerrado, o terminado y sin cerrar, o todavia en curso.
// Cerrado quiere decir que lo que se ve es lo que quedo fijo al cerrarlo.
function comoEstaElCorte(cuadro: CuadroSintesis) {
  const cierre = cuadro.cierre
  if (cierre) {
    const cambios = cierre.cambios.length
    return (
      `cerrado el ${fechaYHora.format(new Date(cierre.cerrado_en))} por ${cierre.cerrado_por}` +
      (cambios === 0 ? '' : ` · ${plural(cambios, 'dato cambió', 'datos cambiaron')} después: se ven en el Índice IAAPS`)
    )
  }
  return cuadro.terminado ? 'terminado, sin cerrar: son las cifras de hoy' : 'en curso: todavía no termina'
}

function Contexto({ cuadro }: { cuadro: CuadroSintesis }) {
  const proximo = cuadro.proximo_corte
  return (
    <dl className="sintesis-contexto">
      <div>
        <dt>Período</dt>
        <dd>
          {cuadro.anio} · corte {cuadro.corte}, de enero a {HASTA_QUE_MES[cuadro.corte]}
          <span className="sintesis-detalle">{comoEstaElCorte(cuadro)}</span>
        </dd>
      </div>
      <div>
        <dt>Próximo corte</dt>
        <dd>
          {proximo === null ? (
            'El año ya terminó'
          ) : (
            <>
              {diaDelCorte(proximo.cierra_el)}
              <span className="sintesis-detalle">
                {proximo.faltan_dias === 0 ? 'termina hoy' : `faltan ${plural(proximo.faltan_dias, 'día', 'días')}`}
              </span>
            </>
          )}
        </dd>
      </div>
      <div>
        <dt>Último cálculo</dt>
        <dd>
          {cuadro.ultimo_calculo === null ? 'Todavía no hay cifras' : fechaYHora.format(new Date(cuadro.ultimo_calculo))}
        </dd>
      </div>
    </dl>
  )
}

type Props = {
  catalogo: IndicadorDelCatalogo[]
  alAbrirIndicador: (codigo: string) => void
}

function Familia({ nombre, cuadro, ...props }: Props & { nombre: string; cuadro: CuadroSintesis }) {
  const deLaFamilia = cuadro.familias.find((f) => f.familia === nombre)
  const indicadores = cuadro.indicadores.filter((i) => i.familia === nombre).sort(porCodigo)
  const total = indicadores.length

  if (deLaFamilia === undefined || total === 0) {
    return (
      <li className="sintesis-familia">
        <div className="sintesis-familia-titulo">
          <h2>{nombre}</h2>
        </div>
        <p className="sintesis-vacia">
          {esTrabajoFuturo(nombre) ? 'Queda como trabajo futuro.' : 'Todavía no tiene indicadores en el catálogo.'}
        </p>
      </li>
    )
  }

  const presentes = ESTADOS.filter((e) => deLaFamilia.estados[e.estado] > 0)
  const descripcion = presentes.map((e) => `${e.texto}: ${deLaFamilia.estados[e.estado]}`).join(', ')
  // Solo se puede abrir un indicador que tiene alguna cifra: el resto no tiene meses que mostrar.
  const conCifra = new Set(props.catalogo.filter((i) => i.medicion !== null).map((i) => i.codigo))

  return (
    <li className="sintesis-familia">
      <div className="sintesis-familia-titulo">
        <h2>{nombre}</h2>
        <span className="sintesis-detalle">{plural(total, 'indicador', 'indicadores')}</span>
      </div>
      <div className="sintesis-barra" role="img" aria-label={`${nombre}. ${descripcion}`}>
        {presentes.map((e) => (
          <span
            key={e.estado}
            className={`sintesis-tramo ${e.estado}`}
            style={{ flexGrow: deLaFamilia.estados[e.estado] }}
            title={`${e.texto}: ${deLaFamilia.estados[e.estado]}`}
          />
        ))}
      </div>
      <ul className="sintesis-leyenda" aria-hidden="true">
        {presentes.map((e) => (
          <li key={e.estado}>
            <span className={`sintesis-muestra ${e.estado}`} />
            {e.texto} <strong className="cifra">{deLaFamilia.estados[e.estado]}</strong>
          </li>
        ))}
      </ul>
      <details className="sintesis-cuales">
        <summary>Ver cuáles son</summary>
        {presentes.map((e) => (
          <div key={e.estado} className="sintesis-grupo">
            <h3>
              <span className="glifo" aria-hidden="true">
                {e.glifo}
              </span>{' '}
              {e.texto}
            </h3>
            <ul>
              {indicadores
                .filter((i) => i.estado === e.estado)
                .map((i) => (
                  <li key={i.codigo}>
                    <button
                      className="sintesis-indicador"
                      onClick={() => props.alAbrirIndicador(i.codigo)}
                      disabled={!conCifra.has(i.codigo)}
                      title={conCifra.has(i.codigo) ? `Abrir ${i.codigo}` : 'Todavía no tiene mediciones'}
                    >
                      <span className="meta-codigo">{i.codigo}</span>
                      <span className="meta-enunciado">{i.enunciado}</span>
                    </button>
                  </li>
                ))}
            </ul>
          </div>
        ))}
      </details>
    </li>
  )
}

function Brechas({ cuadro, ...props }: Props & { cuadro: CuadroSintesis }) {
  const conCifra = cuadro.indicadores.some((i) => i.estado === 'alcanza' || i.estado === 'bajo')
  return (
    <aside className="sintesis-brechas" aria-labelledby="titulo-brechas">
      <h2 id="titulo-brechas">
        Brechas mayores
        <Ayuda sobre="Qué son las brechas mayores">
          Los indicadores del índice que no alcanzan lo esperado al corte, de los que más puntos cuestan a los que
          menos. Un 80 % de algo que pesa 6 puntos importa más que un 50 % de algo que pesa 2.
        </Ayuda>
      </h2>
      {cuadro.brechas.length === 0 ? (
        <p className="sintesis-vacia">
          {conCifra
            ? 'Ningún indicador con cifra queda bajo lo esperado en este corte.'
            : 'Todavía no hay indicadores con cifra en este corte.'}
        </p>
      ) : (
        <ol className="sintesis-lista-brechas">
          {cuadro.brechas.map((b) => (
            <li key={b.codigo}>
              <button className="sintesis-brecha" onClick={() => props.alAbrirIndicador(b.codigo)}>
                <span className="sintesis-brecha-titulo">
                  <span className="meta-codigo">{b.codigo}</span>
                  <span className="chip bajo">
                    <span className="glifo" aria-hidden="true">
                      ▼
                    </span>
                    {cuantoCumple(b.cumplido)} de lo esperado
                  </span>
                </span>
                <span className="meta-enunciado">{b.enunciado}</span>
                <span className="sintesis-detalle">
                  {b.valor === null ? 'Sin cifra' : `Cifra ${dosDecimales.format(b.valor)}`}
                  {/* Hacia abajo, lo esperado es un techo: IAAPS-4 cumple si no pasa de su meta. */}
                  {b.esperado !== null &&
                    ` · ${b.sentido === 'hacia_abajo' ? 'máximo' : 'esperado'} ${dosDecimales.format(b.esperado)}`}
                  {` · pesa ${dosDecimales.format(b.peso_del_corte)} puntos y le faltan ${dosDecimales.format(b.puntos_que_faltan)}`}
                </span>
              </button>
            </li>
          ))}
        </ol>
      )}
    </aside>
  )
}

export default function Sintesis(props: Props) {
  const { establecimientos, elegido, elegir, error: errorDeEstablecimientos } = useEstablecimientos()
  const { cuadro, error } = useSintesis(elegido)
  const falla = errorDeEstablecimientos ?? error

  return (
    <section className="tarjeta" aria-labelledby="titulo-sintesis">
      <h1 className="titulo" id="titulo-sintesis">
        Cuadro síntesis
        <Ayuda sobre="Qué es el cuadro síntesis">
          <Parrafo>
            Cómo está cada familia de indicadores en el último corte terminado: lo acumulado desde enero contra lo que se
            esperaba a esa fecha.
          </Parrafo>
          <Parrafo>
            No hay una nota del establecimiento: cada familia se mira por separado, y las brechas que más pesan van en
            su propia lista. La nota del índice está en «Índice IAAPS».
          </Parrafo>
        </Ayuda>
      </h1>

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

      {elegido !== null && (
        <div className="sintesis-acciones">
          <BotonExportar alExportar={(formato) => api.exportarSintesis(elegido, formato)} que="el cuadro síntesis" />
        </div>
      )}

      {falla && (
        <div className="nota nota-rechazo" role="alert">
          No se pudo traer el cuadro síntesis: {falla}
        </div>
      )}
      {elegido !== null && cuadro === null && !falla && <p className="cargando">Cargando…</p>}

      {cuadro && (
        <>
          <Contexto cuadro={cuadro} />
          <div className="sintesis-cuerpo">
            <ul className="sintesis-familias">
              {/* Las cuatro familias, tengan o no indicadores: las que quedan como trabajo futuro lo dicen. */}
              {familiasDe(cuadro.familias.map((f) => f.familia)).map((f) => (
                <Familia key={f.nombre} nombre={f.nombre} cuadro={cuadro} {...props} />
              ))}
            </ul>
            <Brechas cuadro={cuadro} {...props} />
          </div>
        </>
      )}
    </section>
  )
}
