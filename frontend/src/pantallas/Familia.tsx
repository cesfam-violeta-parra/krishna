// Piso 2 del recorrido: los indicadores de una familia.
//
// Cada fila muestra la cifra del ultimo corte y su estado, el mismo veredicto del cuadro
// sintesis y del indice: lo acumulado desde enero contra lo que se esperaba a esa fecha.
// La cifra del ultimo mes va al lado, sin veredicto, para saber hasta donde hay datos.
//
// La lista sale del catalogo y no de las mediciones. Partir de lo calculado dejaba fuera
// a los indicadores que todavia no se pueden calcular, y un cuadro que muestra uno de
// catorce deja creyendo que la familia tiene uno. Todos se pueden abrir: los que no
// tienen cifra muestran su definicion y que les falta.

import type { EstadoDelCorte, IndicadorDelCatalogo, ProyeccionDelAnio } from '../datos/tipos'
import { HASTA_QUE_MES, MESES, POR_QUE_TRABAJO_FUTURO, cifraCon, esTrabajoFuturo, familiasDe, porCodigo } from '../formatos'
import Ayuda, { Parrafo } from '../partes/Ayuda'
import EncabezadoDePagina from '../partes/EncabezadoDePagina'
import EstadoEnSuCorte from '../partes/EstadoEnSuCorte'
import { ProyeccionCorta } from '../partes/Proyeccion'

export default function Familia(props: {
  entradas: { familia: string }[]
  catalogo: IndicadorDelCatalogo[]
  estadoDelCorte: EstadoDelCorte | null
  // Hacia donde va el año, debajo del estado y mas chico: es una estimacion.
  proyeccion: ProyeccionDelAnio | null
  familia: string
  alAbrirIndicador: (codigo: string) => void
  alVolverAIndicadores: () => void
}) {
  const { entradas, catalogo, estadoDelCorte, familia, alAbrirIndicador, alVolverAIndicadores } = props
  const deLaFamilia = familiasDe(entradas.map((e) => e.familia)).find((f) => f.nombre === familia)
  const indicadores = catalogo.filter((i) => i.familia === familia).sort(porCodigo)
  const corte = estadoDelCorte?.corte ?? null
  const enSuCorte = new Map((estadoDelCorte?.indicadores ?? []).map((i) => [i.codigo, i]))
  const proyectado = new Map((props.proyeccion?.indicadores ?? []).map((i) => [i.codigo, i]))

  return (
    <>
      <EncabezadoDePagina
        migas={[{ texto: 'Indicadores', alIr: alVolverAIndicadores }, { texto: familia }]}
        titulo={familia}
        ayuda={deLaFamilia?.descripcion || undefined}
      />

      {indicadores.length === 0 ? (
        <p className="sin-nada">
          {esTrabajoFuturo(familia) ? 'Esta familia queda como trabajo futuro.' : 'Todavía no hay indicadores de esta familia.'}
          {esTrabajoFuturo(familia) && <Ayuda sobre="Por qué no hay indicadores">{POR_QUE_TRABAJO_FUTURO}</Ayuda>}
        </p>
      ) : (
        <>
          <div className="cabecera-lista" aria-hidden="true">
            <span>Indicador</span>
            <span className="cabecera-cifra">
              {corte === null ? 'Cifra' : `A ${HASTA_QUE_MES[corte]}`}
            </span>
            <span>Estado</span>
            <span>Último mes</span>
          </div>
          <ul className="lista-indicadores">
            {indicadores.map((indicador) => {
              const suyo = enSuCorte.get(indicador.codigo)
              const suProyeccion = proyectado.get(indicador.codigo)
              return (
                <li key={indicador.codigo}>
                  {/* La fila entera abre el indicador: el boton del codigo se estira por
                      encima de toda ella. No es un boton que envuelve la fila porque
                      adentro va la «i» del estado, y un boton no puede llevar otro. */}
                  <div className="fila-indicador">
                    <button
                      className="fila-codigo fila-abrir"
                      onClick={() => alAbrirIndicador(indicador.codigo)}
                      aria-label={`Abrir ${indicador.codigo}, ${indicador.enunciado}`}
                    >
                      {indicador.codigo}
                    </button>
                    <span className="fila-enunciado" title={indicador.enunciado}>
                      {indicador.enunciado}
                    </span>
                    <span className="fila-cifra cifra">{cifraCon(suyo?.valor, indicador.factor)}</span>
                    <span className="fila-estado">
                      {suyo && corte !== null && <EstadoEnSuCorte indicador={suyo} corte={corte} />}
                      {suProyeccion && <ProyeccionCorta proyeccion={suProyeccion} factor={indicador.factor} />}
                    </span>
                    <span className="fila-periodo">
                      {indicador.medicion === null ? (
                        <span className="fila-falta">Sin cifras todavía</span>
                      ) : (
                        <>
                          {/* Una plantilla no se carga por mes: se anota por corte. */}
                          <span>
                            {MESES[(indicador.mes ?? 1) - 1]} {indicador.anio}
                          </span>
                          {!indicador.de_plantilla && (
                            <span className="fila-meses">{cifraCon(indicador.valor, indicador.factor)}</span>
                          )}
                        </>
                      )}
                    </span>
                    <span className="fila-flecha" aria-hidden="true">
                      →
                    </span>
                  </div>
                </li>
              )
            })}
          </ul>
          {corte !== null && (
            <p className="pie-lista">
              Estado al corte de {HASTA_QUE_MES[corte]} {estadoDelCorte?.anio}
              <Ayuda sobre="Cómo se lee esta lista">
                <Parrafo>
                  La cifra y el estado son los del último corte: lo acumulado desde enero hasta {HASTA_QUE_MES[corte]},
                  contra lo que se esperaba a esa fecha. Es como lo mide la orientación técnica y lo que muestran el
                  cuadro síntesis y el índice.
                </Parrafo>
                <Parrafo>«Último mes» es la cifra más reciente que hay, sin veredicto: sirve para seguir la marcha.</Parrafo>
                <Parrafo>
                  «A dic.» es una estimación de dónde cierra el año si cada indicador sigue al ritmo que lleva. No es una
                  cifra medida: su «i» está en la ficha de cada indicador.
                </Parrafo>
              </Ayuda>
            </p>
          )}
        </>
      )}
    </>
  )
}
