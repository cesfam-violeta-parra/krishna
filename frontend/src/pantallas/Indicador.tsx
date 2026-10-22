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
// variacion son restas y comparaciones entre esas cifras, nunca un calculo nuevo. La
// acumulacion por corte, que si es un calculo, no esta: llega en el incremento 2.

import { useState } from 'react'
import type { CSSProperties } from 'react'
import type { Medicion, Resumen } from '../datos/tipos'
import { MESES, dosDecimales, entero, familiasDe } from '../formatos'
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
import EstadoDeLaMeta from '../partes/EstadoDeLaMeta'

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

export default function Indicador(props: {
  entradas: Resumen[]
  codigo: string
  familia: string | null
  // La medicion mas reciente, cuando ya llego: de ahi sale la advertencia.
  medicion: Medicion | null
  alAbrirMes: (id: number) => void
  alVolverAIndicadores: () => void
  alVolverALaFamilia: (familia: string) => void
}) {
  const { entradas, codigo, familia, medicion, alAbrirMes } = props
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
  const deLosCortes = useFiltro(aniosPosibles, cortesPosibles)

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

  const enunciado = todas[0]?.enunciado ?? ''
  const color = familiasDe(entradas.map((e) => e.familia)).find((f) => f.nombre === familia)?.color

  const ultimo = todas[0]
  const anterior = todas[1]
  const calculables = todas.filter((m) => !m.no_calculable && m.valor !== null)
  const sinCalcular = todas.length - calculables.length

  const mayor = calculables.reduce<Resumen | undefined>((a, b) => (a && a.valor! >= b.valor! ? a : b), undefined)
  const menor = calculables.reduce<Resumen | undefined>((a, b) => (a && a.valor! <= b.valor! ? a : b), undefined)

  // La variacion es una resta entre dos cifras publicadas, no un calculo del indicador.
  const variacion =
    ultimo?.valor != null && anterior?.valor != null ? ultimo.valor - anterior.valor : null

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
      />

      {otrosCodigos.length > 0 && (
        <div className="nota">
          {otrosCodigos.map(([anio, otro]) => `En ${anio} este indicador era ${otro}`).join('; ')}: la orientación
          técnica lo renumeró. Sus meses están aquí, junto a los de hoy.
        </div>
      )}

      {medicion?.codigo === codigo && medicion.advertencia && (
        <div className="nota">{medicion.advertencia}</div>
      )}

      {/* Lo primero es el dato, no el dibujo. Todo en una tarjeta: cinco cajas sueltas
          se veian como cinco huecos. Va sobre el indicador entero, sin filtrar. */}
      {ultimo && (
        <section className="tarjeta resumen" style={estiloDeFamilia} aria-label="Resumen del indicador">
          <button
            className="resumen-principal"
            onClick={() => alAbrirMes(ultimo.id)}
            title={`Abrir ${nombreDelMes(ultimo)}`}
            {...conLuz}
          >
            <span className="dato-rotulo">Último mes</span>
            {ultimo.no_calculable ? (
              <span className="chip sin-dato">
                <span className="glifo" aria-hidden="true">○</span>
                No calculable
              </span>
            ) : (
              <span className="cifra-grande cifra">{dosDecimales.format(ultimo.valor ?? 0)}</span>
            )}
            {/* El estado va pegado a la cifra: el numero sin su meta no dice si
                alcanza, y separarlos obliga a buscar la referencia en otra parte. */}
            <span className="resumen-estado">
              <EstadoDeLaMeta estado={ultimo.estado} meta={ultimo.meta} conDetalle />
            </span>
            <span className="dato-pie">
              {nombreDelMes(ultimo)} · corte {ultimo.corte}
              <span className="familia-flecha" aria-hidden="true">→</span>
            </span>
          </button>

          {/* Las tres primeras abren el mes del que hablan: no tiene sentido decir «el
              mas alto fue agosto» y obligar a ir a buscarlo. La cuarta no abre nada,
              porque no habla de un mes sino de cuantos hay. */}
          <div className="resumen-datos">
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
                  <span aria-hidden="true">{variacion >= 0 ? '↑' : '↓'}</span>{' '}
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
              <span className="dato-valor cifra">{mayor ? dosDecimales.format(mayor.valor ?? 0) : '—'}</span>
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
              <span className="dato-valor cifra">{menor ? dosDecimales.format(menor.valor ?? 0) : '—'}</span>
              <span className="dato-pie">
                {menor ? nombreDelMes(menor) : 'sin meses calculables'}
                {menor && <span className="familia-flecha" aria-hidden="true">→</span>}
              </span>
            </button>

            <div className="resumen-dato quieto">
              <span className="dato-rotulo">Meses cargados</span>
              <span className="dato-valor cifra">{todas.length}</span>
              <span className="dato-pie">
                {sinCalcular === 0
                  ? 'todos calculables'
                  : sinCalcular === 1
                    ? '1 no calculable'
                    : `${sinCalcular} no calculables`}
              </span>
            </div>
          </div>
        </section>
      )}

      <section className="tarjeta" aria-labelledby="titulo-matriz" style={estiloDeFamilia}>
        <div className="cabecera-tarjeta">
          <h2 className="titulo-seccion" id="titulo-matriz">Todos los meses, todos los años</h2>
          <div className="controles-grafico">
            <span className="cabecera-nota">el color es la intensidad, no el estado</span>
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

        <p className="pie">
          Cada celda es un mes con su cifra. Cuanto más oscura, más alta dentro de lo que se
          está mirando. Un mes sin cargar queda con un punto y uno no calculable con su ○.
          Haz clic en el nombre de un mes para verlo año tras año, o en un año para verlo mes a
          mes; en otro más y se encima sobre el anterior.
        </p>
      </section>

      {todas.length > 1 && (
        <Evolucion
          codigo={codigo}
          meses={enLaEvolucion}
          elegida={medicion?.codigo === codigo ? medicion.id : null}
          controles={filtro(deLaEvolucion, ['anios', 'meses', 'cortes', 'sinCifra'])}
          alElegir={alAbrirMes}
        />
      )}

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

      <div className="tablero">
        <section className="tarjeta" aria-labelledby="titulo-variacion" style={estiloDeFamilia}>
          <div className="cabecera-tarjeta">
            <h2 className="titulo-seccion" id="titulo-variacion">De un mes al siguiente</h2>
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
          <p className="pie">
            La diferencia con el mes anterior. Subir no es bueno ni malo mientras no haya una
            meta con que compararlo: por eso no hay verde ni rojo.
          </p>
        </section>

        {/* La serie de las consultas: el numerador se mueve mucho mas que la tasa, asi
            que aqui se ve lo que en la tasa queda aplastado. */}
        <section className="tarjeta" aria-labelledby="titulo-numerador" style={estiloDeFamilia}>
          <div className="cabecera-tarjeta">
            <h2 className="titulo-seccion" id="titulo-numerador">Las consultas de cada mes</h2>
            <div className="controles-grafico">
              <span className="cabecera-nota">el numerador, sin dividir</span>
              {filtro(delNumerador, ['anios', 'meses'])}
            </div>
          </div>
          <MiniBarras
            barras={enElNumerador.map((m) => ({
              etiqueta: `${MESES[m.mes - 1].slice(0, 3)} ${String(m.anio).slice(2)}`,
              valor: m.numerador,
              titulo: `${nombreDelMes(m)}: ${m.numerador === null ? 'sin dato' : `${entero.format(m.numerador)} consultas`}`,
            }))}
            elegida={enElNumerador.findIndex((m) => m.id === medicion?.id)}
            mesResaltado={mesResaltado}
            meses={enElNumerador.map((m) => m.mes)}
            alResaltar={setMesResaltado}
            alElegir={(posicion) => alAbrirMes(enElNumerador[posicion].id)}
          />
          <p className="pie">
            Es la misma cifra que divide la población inscrita para dar el valor del mes. Se dibuja
            aparte porque una tasa por habitante se mueve poco y esconde el movimiento de abajo.
          </p>
        </section>
      </div>

      {/* Los cortes: se muestran agrupados, no acumulados. */}
      <section className="tarjeta" aria-labelledby="titulo-cortes" style={estiloDeFamilia}>
        <div className="cabecera-tarjeta">
          <h2 className="titulo-seccion" id="titulo-cortes">Los cortes del año</h2>
          <div className="controles-grafico">
            <span className="cabecera-nota">IAAPS evalúa cuatro veces</span>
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
        <p className="pie">
          Cada corte se muestra con los meses que le tocan, uno al lado del otro. La cifra
          acumulada del corte —que es la que evalúa IAAPS— todavía no se calcula.
        </p>
      </section>
    </>
  )
}
