// Piso 3 del recorrido: un indicador entero.
//
// Arriba las cifras del indicador completo, y debajo los graficos, de lo mas mirado a lo
// mas detallado: la matriz de meses contra años, la evolucion, un año contra otro, el
// movimiento de mes a mes, las consultas del numerador y los meses por corte.
//
// Cada grafico lleva su propio filtro: uno puede quedar mirando un solo mes mientras el
// de al lado mira los cuatro años enteros. Las cifras de arriba no se filtran, porque
// resumen el indicador, no un dibujo.
//
// Todo lo que se muestra sale de mediciones ya publicadas: el mayor, el menor y la
// variacion son restas y comparaciones entre esas cifras, nunca un calculo nuevo.
//
// Lo primero es el corte: la cifra acumulada desde enero y su estado, el mismo
// veredicto del cuadro sintesis y del indice. El ultimo mes va al lado, sin veredicto:
// una tasa al año comparada con un mes siempre quedaria corta.
//
// Los graficos que se usan a diario van a la vista —la matriz, la evolucion y un año
// contra otro—; los de detalle quedan plegados en «Más gráficos». Lo que explica cada
// uno va en su «i». Un indicador que todavia no tiene cifras muestra que le falta.

import { useState } from 'react'
import type { CSSProperties } from 'react'
import type {
  CierreDelCorte,
  IndicadorDelCatalogo,
  IndicadorEnSuCorte,
  Medicion,
  ProyeccionDeIndicador,
  Resumen,
} from '../datos/tipos'
import { api } from '../datos/api'
import { HASTA_QUE_MES, MESES, cifraCon, dosDecimales, entero, familiasDe, fechaCorta } from '../formatos'
import Ayuda, { Parrafo } from '../partes/Ayuda'
import BotonExportar from '../partes/BotonExportar'
import CompromisosDelIndicador from '../partes/CompromisosDelIndicador'
import EstadoEnSuCorte, { ASPECTO_DEL_ESTADO } from '../partes/EstadoEnSuCorte'
import { ProyeccionDelIndicador } from '../partes/Proyeccion'
import LineasEncimadas from '../partes/LineasEncimadas'
import Comparador from '../partes/Comparador'
import EncabezadoDePagina from '../partes/EncabezadoDePagina'
import Evolucion from '../partes/Evolucion'
import FiltroDeGrafico, { anioCorriente, aplicar, useFiltro } from '../partes/Filtros'
import type { Grupo } from '../partes/Filtros'
import Matriz from '../partes/Matriz'
import MiniBarras from '../partes/MiniBarras'
import Variacion, { saltosDe } from '../partes/Variacion'
import { conLuz } from '../partes/luz'

const CORTES = [
  { numero: 1, meses: 'enero a mayo' },
  { numero: 2, meses: 'junio y julio' },
  { numero: 3, meses: 'agosto y septiembre' },
  { numero: 4, meses: 'octubre a diciembre' },
]

function nombreDelMes(m: Resumen) {
  return `${MESES[m.mes - 1]} ${m.anio}`
}

// Los graficos que comparan periodos van del mes mas antiguo al mas nuevo.
function enOrden(meses: Resumen[]) {
  return [...meses].sort((a, b) => a.anio - b.anio || a.mes - b.mes)
}

// Lo que hoy es distinto de lo cerrado, en una frase: primero la cifra, que es lo que se
// informa; si no cambio, la meta; si tampoco, el estado.
function loDeHoy(hoy: NonNullable<IndicadorEnSuCorte['hoy']>, factor: number | null) {
  if (hoy.que_cambio.includes('cifra')) return `hoy los libros dan ${cifraCon(hoy.valor, factor)}`
  if (hoy.que_cambio.includes('meta')) return `hoy la meta es ${cifraCon(hoy.meta, factor)}`
  return `hoy está «${ASPECTO_DEL_ESTADO[hoy.estado].texto}»`
}

export default function Indicador(props: {
  entradas: Resumen[]
  codigo: string
  familia: string | null
  // La medicion mas reciente, cuando ya llego: de ahi sale la advertencia.
  medicion: Medicion | null
  // La fila del catalogo, que existe aunque el indicador no tenga ninguna cifra.
  delCatalogo: IndicadorDelCatalogo | null
  // Su estado en el ultimo corte, y cual es ese corte.
  enSuCorte: IndicadorEnSuCorte | null
  // Hacia donde va el año que corre, o null si no se proyecta.
  proyeccion: ProyeccionDeIndicador | null
  // Con su cierre, si alguien lo cerro: lo que se ve entonces es lo que quedo fijo.
  corte: { numero: number; anio: number; cierre: CierreDelCorte | null } | null
  volver: { texto: string; alIr: () => void } | null
  // El establecimiento que se esta mirando, para exportar su detalle.
  establecimiento: number | null
  alAbrirMes: (id: number) => void
  alVolverAIndicadores: () => void
  alVolverALaFamilia: (familia: string) => void
}) {
  const { entradas, codigo, familia, medicion, delCatalogo, enSuCorte, corte, establecimiento, alAbrirMes } = props
  const { alVolverAIndicadores, alVolverALaFamilia } = props

  // Son todos los años del indicador, aunque en alguno haya tenido otro codigo: el
  // servicio ya los junta. Por eso no se filtra por codigo.
  const todas = entradas
  // Los años en que se llamaba distinto, para decirlo: la orientacion tecnica renumera.
  const otrosCodigos = Array.from(
    new Map(todas.filter((e) => e.codigo !== codigo).map((e) => [e.anio_normativo, e.codigo])),
  ).sort((a, b) => b[0] - a[0])
  const aniosPosibles = Array.from(new Set(todas.map((m) => m.anio))).sort((a, b) => b - a)
  const cortesPosibles = Array.from(new Set(todas.map((m) => m.corte))).sort()

  // La evolucion arranca en el año corriente y no en los cuatro: con todos cargados son
  // casi cincuenta meses apretados en un grafico, y lo que se mira a diario es el año en
  // curso. Los demas quedan a un clic, en el filtro de esa misma tarjeta.
  const soloElCorriente = aniosPosibles.length > 0 ? [anioCorriente(aniosPosibles)] : []

  const deLaMatriz = useFiltro(aniosPosibles, cortesPosibles)
  const deLaEvolucion = useFiltro(aniosPosibles, cortesPosibles, soloElCorriente)
  const delComparador = useFiltro(aniosPosibles, cortesPosibles)
  const deLaVariacion = useFiltro(aniosPosibles, cortesPosibles)
  const delNumerador = useFiltro(aniosPosibles, cortesPosibles)
  // Los cortes son de un año: mezclar el enero de dos años en un mismo corte confundia.
  const deLosCortes = useFiltro(aniosPosibles, cortesPosibles, soloElCorriente)

  function filtro(estado: ReturnType<typeof useFiltro>, grupos: Grupo[]) {
    return (
      <FiltroDeGrafico
        grupos={grupos}
        aniosPosibles={aniosPosibles}
        cortesPosibles={cortesPosibles}
        filtro={estado.filtro}
        alCambiar={estado.cambiar}
      />
    )
  }

  // Al pasar el mouse por un mes en cualquier grafico, el mismo mes se resalta en los
  // demas. Es la manera de comparar sin tener que buscarlo a ojo en cada dibujo.
  const [mesResaltado, setMesResaltado] = useState<number | null>(null)

  // Lo que se abrio desde los encabezados de la matriz: sus columnas dan un mes año tras
  // año y sus filas, un año mes a mes. De un lado se pueden encimar varios —abrir un mes
  // no cierra al mes anterior—, pero los dos lados se excluyen: abrir una fila cierra las
  // columnas y al reves. Tener las dos cosas abiertas dejaba dos paneles uno bajo el otro
  // y no se entendia con cual se estaba trabajando. Lo que el filtro de la matriz deja
  // fuera desaparece solo del panel.
  const [columnasAbiertas, setColumnasAbiertas] = useState<number[]>([])
  const [filasAbiertas, setFilasAbiertas] = useState<number[]>([])
  const mesesDesplegados = columnasAbiertas.filter((mes) => deLaMatriz.filtro.meses.includes(mes))
  const aniosDesplegados = filasAbiertas.filter((anio) => deLaMatriz.filtro.anios.includes(anio))

  // Encender o apagar uno de los abiertos, sin cerrar los demas.
  function alternar(lista: number[], uno: number) {
    return lista.includes(uno) ? lista.filter((otro) => otro !== uno) : [...lista, uno]
  }

  const enLaMatriz = aplicar(todas, deLaMatriz.filtro)
  const enLaEvolucion = enOrden(aplicar(todas, deLaEvolucion.filtro))
  const enElComparador = aplicar(todas, delComparador.filtro)
  const enLaVariacion = enOrden(aplicar(todas, deLaVariacion.filtro))
  const enElNumerador = enOrden(aplicar(todas, delNumerador.filtro))
  const enLosCortes = enOrden(aplicar(todas, deLosCortes.filtro))

  const enunciado = todas[0]?.enunciado ?? delCatalogo?.enunciado ?? ''
  const factor = delCatalogo?.factor ?? medicion?.factor ?? null
  const advertencia = medicion?.codigo === codigo ? medicion.advertencia : null
  const numeradorDicho = medicion?.codigo === codigo ? medicion.numerador_descripcion : null
  const color = familiasDe(entradas.map((e) => e.familia)).find((f) => f.nombre === familia)?.color

  const ultimo = todas[0]
  const anterior = todas[1]
  const calculables = todas.filter((m) => !m.no_calculable && m.valor !== null)

  const mayor = calculables.reduce<Resumen | undefined>((a, b) => (a && a.valor! >= b.valor! ? a : b), undefined)
  const menor = calculables.reduce<Resumen | undefined>((a, b) => (a && a.valor! <= b.valor! ? a : b), undefined)

  // La variacion es una resta entre dos cifras publicadas, no un calculo del indicador.
  const variacion =
    ultimo?.valor != null && anterior?.valor != null ? ultimo.valor - anterior.valor : null
  // Hacia donde fue. Con dos decimales, menos de medio centesimo se ve 0,00: no subio ni bajo.
  const hacia = variacion === null || Math.abs(variacion) < 0.005 ? 0 : Math.sign(variacion)

  const estiloDeFamilia = { '--color-familia': color } as CSSProperties

  return (
    <>
      <EncabezadoDePagina
        migas={[
          { texto: 'Indicadores', alIr: alVolverAIndicadores },
          ...(familia ? [{ texto: familia, alIr: () => alVolverALaFamilia(familia) }] : []),
          { texto: codigo },
        ]}
        titulo={codigo}
        bajada={enunciado}
        volver={props.volver}
        acciones={
          establecimiento !== null && (
            <BotonExportar
              alExportar={(formato) => api.exportarIndicador(codigo, establecimiento, formato)}
              que={`el detalle de ${codigo}`}
            />
          )
        }
        ayuda={
          otrosCodigos.length > 0 || advertencia ? (
            <>
              {otrosCodigos.length > 0 && (
                <Parrafo>
                  {otrosCodigos.map(([anio, otro]) => `En ${anio} este indicador era ${otro}`).join('; ')}: la
                  orientación técnica lo renumeró. Sus meses están aquí, junto a los de hoy.
                </Parrafo>
              )}
              {advertencia && <Parrafo>{advertencia}</Parrafo>}
            </>
          ) : undefined
        }
      />

      {/* Sin ninguna cifra todavia: lo que se sabe del indicador y que le falta. */}
      {todas.length === 0 && (
        <section className="tarjeta sin-cifras" aria-label="Sin cifras todavía">
          <h2 className="titulo-seccion">Todavía no tiene cifras</h2>
          <p className="sin-cifras-por-que">
            {delCatalogo?.no_calculable_porque
              ? `${delCatalogo.no_calculable_porque.charAt(0).toUpperCase()}${delCatalogo.no_calculable_porque.slice(1)}.`
              : delCatalogo?.de_plantilla
                ? 'Se anota por corte en «Plantillas», y todavía no tiene ninguna anotación.'
                : 'Todavía no hay libros cargados con los que calcularlo.'}
          </p>
          {enSuCorte?.meta?.valor != null && (
            <p className="sin-cifras-meta">Su meta del año es {cifraCon(enSuCorte.meta.valor, factor)}.</p>
          )}
        </section>
      )}

      {/* Lo primero es el corte, no el dibujo. Todo en una tarjeta: cinco cajas sueltas
          se veian como cinco huecos. Va sobre el indicador entero, sin filtrar. */}
      {ultimo && (
        <section className="tarjeta resumen" style={estiloDeFamilia} aria-label="Resumen del indicador">
          <div className="resumen-principal">
            <span className="dato-rotulo">
              {corte ? `Al corte de ${HASTA_QUE_MES[corte.numero]} ${corte.anio}` : 'Último corte'}
            </span>
            <span className="cifra-grande cifra">{cifraCon(enSuCorte?.valor, factor)}</span>
            {enSuCorte && corte && (
              <span className="resumen-estado">
                <EstadoEnSuCorte indicador={enSuCorte} corte={corte.numero} />
              </span>
            )}
            <span className="dato-pie">
              {enSuCorte?.esperado != null &&
                `${enSuCorte.sentido === 'hacia_abajo' ? 'máximo' : 'esperado'} ${cifraCon(enSuCorte.esperado, factor)}`}
              {enSuCorte?.esperado != null && (enSuCorte?.meses != null || enSuCorte?.a_la_fecha) && ' · '}
              {enSuCorte?.meses != null && `${enSuCorte.meses} de ${enSuCorte.meses_del_corte} meses`}
              {enSuCorte?.a_la_fecha &&
                (enSuCorte.desde_la_foto
                  ? `a ${MESES[enSuCorte.a_la_fecha - 1]}, desde el libro P de ${MESES[enSuCorte.desde_la_foto.mes - 1]}`
                  : `libro P de ${MESES[enSuCorte.a_la_fecha - 1]}`)}
            </span>
            {/* Un corte cerrado muestra lo que quedo fijo. Si hoy los libros dicen otra
                cosa, se dice al lado: para que cuente hay que cerrarlo de nuevo. */}
            {props.proyeccion && <ProyeccionDelIndicador proyeccion={props.proyeccion} factor={factor} />}
            {corte?.cierre && (
              <span className="dato-pie">
                Cerrado el {fechaCorta.format(new Date(corte.cierre.cerrado_en))}
                {enSuCorte?.hoy && ` · ${loDeHoy(enSuCorte.hoy, factor)}`}
              </span>
            )}
          </div>

          {/* Las cuatro abren el mes del que hablan: no tiene sentido decir «el mas alto
              fue agosto» y obligar a ir a buscarlo. */}
          <div className="resumen-datos">
            <button
              className="resumen-dato ultimo"
              onClick={() => alAbrirMes(ultimo.id)}
              title={`Abrir ${nombreDelMes(ultimo)}`}
              {...conLuz}
            >
              <span className="dato-rotulo">Último mes</span>
              <span className="dato-valor cifra">
                {ultimo.no_calculable ? 'No calculable' : cifraCon(ultimo.valor, factor)}
              </span>
              <span className="dato-pie">
                {nombreDelMes(ultimo)}
                <span className="familia-flecha" aria-hidden="true">→</span>
              </span>
            </button>

            <button
              className="resumen-dato anterior"
              disabled={anterior === undefined}
              onClick={() => anterior && alAbrirMes(anterior.id)}
              title={anterior ? `Abrir ${nombreDelMes(anterior)}` : 'No hay mes anterior'}
              {...conLuz}
            >
              <span className="dato-rotulo">Contra el anterior</span>
              {variacion === null ? (
                <span className="dato-valor">—</span>
              ) : (
                <span className="dato-valor cifra">
                  <span aria-hidden="true">{hacia > 0 ? '↑' : hacia < 0 ? '↓' : '='}</span>
                  <span className="solo-lector">{hacia > 0 ? 'subió' : hacia < 0 ? 'bajó' : 'no cambió'}</span>{' '}
                  {dosDecimales.format(Math.abs(variacion))}
                </span>
              )}
              <span className="dato-pie">
                {anterior ? MESES[anterior.mes - 1] : 'no hay mes anterior'}
                {anterior && <span className="familia-flecha" aria-hidden="true">→</span>}
              </span>
            </button>

            <button
              className="resumen-dato alto"
              disabled={mayor === undefined}
              onClick={() => mayor && alAbrirMes(mayor.id)}
              title={mayor ? `Abrir ${nombreDelMes(mayor)}` : 'Sin meses calculables'}
              {...conLuz}
            >
              <span className="dato-rotulo">El más alto</span>
              <span className="dato-valor cifra">{mayor ? cifraCon(mayor.valor, factor) : '—'}</span>
              <span className="dato-pie">
                {mayor ? nombreDelMes(mayor) : 'sin meses calculables'}
                {mayor && <span className="familia-flecha" aria-hidden="true">→</span>}
              </span>
            </button>

            <button
              className="resumen-dato bajo"
              disabled={menor === undefined}
              onClick={() => menor && alAbrirMes(menor.id)}
              title={menor ? `Abrir ${nombreDelMes(menor)}` : 'Sin meses calculables'}
              {...conLuz}
            >
              <span className="dato-rotulo">El más bajo</span>
              <span className="dato-valor cifra">{menor ? cifraCon(menor.valor, factor) : '—'}</span>
              <span className="dato-pie">
                {menor ? nombreDelMes(menor) : 'sin meses calculables'}
                {menor && <span className="familia-flecha" aria-hidden="true">→</span>}
              </span>
            </button>

          </div>
        </section>
      )}

      {todas.length > 0 && (
      <section className="tarjeta" aria-labelledby="titulo-matriz" style={estiloDeFamilia}>
        <div className="cabecera-tarjeta">
          <h2 className="titulo-seccion" id="titulo-matriz">
            Todos los meses, todos los años
            <Ayuda sobre="Cómo leer la tabla de meses">
              <Parrafo>
                Cada celda es un mes con su cifra. Cuanto más oscura, más alta dentro de lo que se está mirando: el
                color es la intensidad, no si alcanza la meta.
              </Parrafo>
              <Parrafo>Un mes sin cargar queda con un punto, y uno no calculable con ○.</Parrafo>
              <Parrafo>
                Haz clic en el nombre de un mes para verlo año tras año, o en un año para verlo mes a mes. Con otro
                clic se encima sobre el anterior.
              </Parrafo>
            </Ayuda>
          </h2>
          <div className="controles-grafico">
            {filtro(deLaMatriz, ['anios', 'meses', 'cortes', 'sinCifra'])}
          </div>
        </div>
        <Matriz
          meses={enLaMatriz}
          anios={deLaMatriz.filtro.anios}
          mesesVisibles={deLaMatriz.filtro.meses}
          elegida={medicion?.codigo === codigo ? medicion.id : null}
          mesResaltado={mesResaltado}
          mesesDesplegados={mesesDesplegados}
          aniosDesplegados={aniosDesplegados}
          alResaltar={setMesResaltado}
          alDesplegarMes={(mes) => {
            setFilasAbiertas([])
            setColumnasAbiertas((antes) => alternar(antes, mes))
          }}
          alDesplegarAnio={(anio) => {
            setColumnasAbiertas([])
            setFilasAbiertas((antes) => alternar(antes, anio))
          }}
          alAbrirMes={alAbrirMes}
        />

        {mesesDesplegados.length > 0 && (
          <LineasEncimadas
            mirando="columnas"
            elegidos={mesesDesplegados}
            mesesVisibles={deLaMatriz.filtro.meses}
            anios={deLaMatriz.filtro.anios}
            mediciones={enLaMatriz}
            alCambiar={(mes) => {
              setFilasAbiertas([])
              setColumnasAbiertas([mes])
            }}
            alCerrar={(mes) => setColumnasAbiertas((antes) => antes.filter((otro) => otro !== mes))}
            alCerrarTodo={() => setColumnasAbiertas([])}
            alAbrirMes={alAbrirMes}
          />
        )}

        {aniosDesplegados.length > 0 && (
          <LineasEncimadas
            mirando="filas"
            elegidos={aniosDesplegados}
            mesesVisibles={deLaMatriz.filtro.meses}
            anios={deLaMatriz.filtro.anios}
            mediciones={enLaMatriz}
            alCambiar={(anio) => {
              setColumnasAbiertas([])
              setFilasAbiertas([anio])
            }}
            alCerrar={(anio) => setFilasAbiertas((antes) => antes.filter((otro) => otro !== anio))}
            alCerrarTodo={() => setFilasAbiertas([])}
            alAbrirMes={alAbrirMes}
          />
        )}

      </section>
      )}

      {todas.length > 1 && (
        <Evolucion
          codigo={codigo}
          meses={enLaEvolucion}
          elegida={medicion?.codigo === codigo ? medicion.id : null}
          controles={filtro(deLaEvolucion, ['anios', 'meses', 'cortes', 'sinCifra'])}
          alElegir={alAbrirMes}
        />
      )}

      {todas.length > 1 && (
      <section className="tarjeta" aria-labelledby="titulo-comparador" style={estiloDeFamilia}>
        <Comparador
          meses={enElComparador}
          aniosPosibles={aniosPosibles}
          mesResaltado={mesResaltado}
          controles={filtro(delComparador, ['meses', 'cortes'])}
          alResaltar={setMesResaltado}
          alAbrirMes={alAbrirMes}
        />
      </section>
      )}

      {todas.length > 1 && (
      <details className="mas-graficos">
        <summary>
          Más gráficos <span className="mas-graficos-cuenta">de un mes al siguiente, el numerador y los cortes</span>
        </summary>
      <div className="tablero">
        <section className="tarjeta" aria-labelledby="titulo-variacion" style={estiloDeFamilia}>
          <div className="cabecera-tarjeta">
            <h2 className="titulo-seccion" id="titulo-variacion">
              De un mes al siguiente
              <Ayuda sobre="Cómo leer la variación">
                La diferencia con el mes anterior. Subir no es bueno ni malo por sí solo: por eso no hay verde ni rojo.
              </Ayuda>
            </h2>
            <div className="controles-grafico">
              {filtro(deLaVariacion, ['anios', 'meses', 'cortes'])}
            </div>
          </div>
          <Variacion
            saltos={saltosDe(enLaVariacion)}
            mesResaltado={mesResaltado}
            alResaltar={setMesResaltado}
            alAbrirMes={alAbrirMes}
          />
        </section>

        {/* La serie del numerador: se mueve mucho mas que la tasa, asi que aqui se ve lo
            que en la tasa queda aplastado. */}
        <section className="tarjeta" aria-labelledby="titulo-numerador" style={estiloDeFamilia}>
          <div className="cabecera-tarjeta">
            <h2 className="titulo-seccion" id="titulo-numerador">
              El numerador de cada mes
              <Ayuda sobre="Qué es el numerador">
                {numeradorDicho && <Parrafo>{numeradorDicho}.</Parrafo>}
                <Parrafo>
                  Es lo que se cuenta cada mes, antes de dividirlo. Se dibuja aparte porque una tasa se mueve poco y
                  esconde el movimiento de abajo.
                </Parrafo>
              </Ayuda>
            </h2>
            <div className="controles-grafico">
              {filtro(delNumerador, ['anios', 'meses'])}
            </div>
          </div>
          <MiniBarras
            barras={enElNumerador.map((m) => ({
              etiqueta: `${MESES[m.mes - 1].slice(0, 3)} ${String(m.anio).slice(2)}`,
              valor: m.numerador,
              titulo: `${nombreDelMes(m)}: ${m.numerador === null ? 'sin dato' : entero.format(m.numerador)}`,
            }))}
            elegida={enElNumerador.findIndex((m) => m.id === medicion?.id)}
            mesResaltado={mesResaltado}
            meses={enElNumerador.map((m) => m.mes)}
            alResaltar={setMesResaltado}
            alElegir={(posicion) => alAbrirMes(enElNumerador[posicion].id)}
          />
        </section>
      </div>

      {/* Los cortes: se muestran agrupados, no acumulados. */}
      <section className="tarjeta" aria-labelledby="titulo-cortes" style={estiloDeFamilia}>
        <div className="cabecera-tarjeta">
          <h2 className="titulo-seccion" id="titulo-cortes">
            Los meses de cada corte
            <Ayuda sobre="Qué son los cortes">
              IAAPS se evalúa cuatro veces al año. Aquí cada corte muestra sus meses, uno al lado del otro. La cifra
              acumulada del corte, que es la que se evalúa, está arriba en el resumen y en el Índice IAAPS.
            </Ayuda>
          </h2>
          <div className="controles-grafico">
            {filtro(deLosCortes, ['anios'])}
          </div>
        </div>
        <div className="cortes">
          {CORTES.map((corte) => {
            const delCorte = enLosCortes.filter((m) => m.corte === corte.numero)
            return (
              <div className="corte" key={corte.numero}>
                <div className="corte-titulo">
                  Corte {corte.numero}
                  <span className="corte-meses">{corte.meses}</span>
                </div>
                {delCorte.length === 0 ? (
                  <p className="corte-vacio">Sin meses cargados</p>
                ) : (
                  <MiniBarras
                    barras={delCorte.map((m) => ({
                      etiqueta: `${MESES[m.mes - 1].slice(0, 3)} ${String(m.anio).slice(2)}`,
                      valor: m.valor,
                      titulo: `${nombreDelMes(m)}: ${m.no_calculable ? 'no calculable' : dosDecimales.format(m.valor ?? 0)}`,
                    }))}
                    alElegir={(posicion) => alAbrirMes(delCorte[posicion].id)}
                  />
                )}
              </div>
            )
          })}
        </div>
      </section>
      </details>
      )}

      {/* Lo que se acordo hacer con este indicador, y las observaciones sobre su cifra. Va
          aunque no tenga cifras: una observacion puede ser justamente sobre eso. */}
      <CompromisosDelIndicador
        establecimiento={establecimiento}
        codigo={codigo}
        corte={corte ? { numero: corte.numero, anio: corte.anio } : null}
      />
    </>
  )
}
