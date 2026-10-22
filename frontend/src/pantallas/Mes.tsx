// Piso 4 del recorrido: todo lo de un mes. La cifra con su numerador y denominador, de
// donde sale hasta la casilla, el libro del que salio con su validacion, y el historial
// de reemplazos.
//
// Va en dos columnas. A la izquierda el recorrido de trazabilidad, que es largo y se
// explora; a la derecha la identidad del mes —la cifra y su historial—, que se queda
// fija mientras la izquierda hace scroll. Asi la cifra acompana al recorrer las 485
// casillas sin que haga falta repetirla en una barra arriba.
//
// La evolucion no esta aqui: compara meses, asi que es del indicador.

import type { ReactNode } from 'react'
import type { Carga, Casilla, Linaje, Medicion, Version } from '../datos/tipos'
import { MESES, dosDecimales, entero, fechaYHora } from '../formatos'
import EncabezadoDePagina from '../partes/EncabezadoDePagina'
import '../estilos/mes.css'
import EstadoDeLaMeta from '../partes/EstadoDeLaMeta'
import OrigenDePlantilla from '../partes/OrigenDePlantilla'

// Lo que significa el estado de una carga, dicho para quien mira la ficha.
const ESTADOS_DE_CARGA: Record<Carga['estado'], string> = {
  validada: 'Validada: el libro pasó la revisión sin observaciones bloqueantes',
  en_cuarentena: 'En cuarentena: el libro tiene observaciones bloqueantes',
  sin_validar: 'Sin validar: se cargó antes de que existiera la revisión',
}

// El encabezado de la columna de una casilla, en el orden del formato. Se omite el
// grupo cuando se llama asi, porque repite lo mismo en toda la seccion.
function columnaDe(casilla: Casilla) {
  return casilla.niveles
    .filter((nivel) => nivel !== 'grupo')
    .map((nivel) => casilla.encabezado[nivel])
    .filter(Boolean)
    .join(' · ')
}

export default function Mes(props: {
  medicion: Medicion
  familia: string | undefined
  linaje: Linaje | null
  carga: Carga | null
  historial: Version[]
  alVerCasillas: () => void
  alElegirVersion: (id: number) => void
  alVolverAIndicadores: () => void
  alVolverALaFamilia: (familia: string) => void
  alVolverAlIndicador: (codigo: string) => void
  acciones: ReactNode
}) {
  const { medicion, familia, linaje, carga, historial, alVerCasillas, alElegirVersion, acciones } = props
  const { alVolverAIndicadores, alVolverALaFamilia, alVolverAlIndicador } = props
  const sumaCasillas = linaje?.casillas.reduce((suma, c) => suma + (c.valor ?? 0), 0) ?? 0

  return (
    <>
      <EncabezadoDePagina
        migas={[
          { texto: 'Indicadores', alIr: alVolverAIndicadores },
          ...(familia ? [{ texto: familia, alIr: () => alVolverALaFamilia(familia) }] : []),
          // El indicador se abre por su codigo de hoy, que en otro año pudo ser otro; si
          // hoy ya no existe, no hay adonde volver.
          medicion.codigo_actual === null
            ? { texto: medicion.codigo }
            : { texto: medicion.codigo_actual, alIr: () => alVolverAlIndicador(medicion.codigo_actual!) },
          { texto: `${MESES[medicion.mes - 1]} ${medicion.anio}` },
        ]}
        titulo={`${MESES[medicion.mes - 1]} ${medicion.anio}`}
        bajada={`${medicion.codigo} · ${medicion.enunciado}`}
        acciones={acciones}
      />

      {medicion.codigo_actual !== null && medicion.codigo_actual !== medicion.codigo && (
        <div className="nota">
          En {medicion.anio_normativo} este indicador era {medicion.codigo}; hoy es {medicion.codigo_actual}.
        </div>
      )}

      {medicion.reemplazada_por !== null && (
        <div className="nota">
          Estás viendo una versión anterior de esta medición. La vigente está marcada en el historial.
        </div>
      )}

      <div className="dos-columnas">
      <aside className="columna-contexto">
      <section className="tarjeta" aria-labelledby="titulo-medicion">
        <h2 className="titulo-seccion" id="titulo-medicion">La cifra</h2>

        {medicion.no_calculable ? (
          <div className="valor-fila">
            <span className="chip sin-dato">
              <span className="glifo" aria-hidden="true">○</span>
              No calculable
            </span>
            <p className="causa">{medicion.causa_no_calculable}</p>
          </div>
        ) : (
          <div className="valor-fila">
            <span className="valor cifra">{dosDecimales.format(medicion.valor ?? 0)}</span>
            <span className="fraccion cifra">
              {entero.format(medicion.numerador ?? 0)}
              <span className="barra-div">/</span>
              {entero.format(medicion.denominador ?? 0)}
            </span>
            <span className="chip neutro">Valor del mes</span>
            <EstadoDeLaMeta estado={medicion.estado} meta={medicion.meta} conDetalle />
          </div>
        )}

        <dl className="procedencia">
          <div>
            <dt>Numerador</dt>
            <dd>{medicion.numerador_descripcion} · <span className="cifra">{entero.format(medicion.numerador ?? 0)}</span></dd>
          </div>
          {!medicion.no_calculable && (
            <div>
              <dt>Denominador</dt>
              {/* Dice de donde salio el numero, porque no siempre es la poblacion: en
                  IAAPS-4 el denominador son consultas del mismo libro. */}
              <dd>
                {medicion.denominador_descripcion}
                {medicion.anio_poblacion !== null && ` ${medicion.anio_poblacion}`} ·{' '}
                <span className="cifra">{entero.format(medicion.denominador ?? 0)}</span>
                {medicion.denominador_fuente === 'rem'
                  ? ' · del mismo libro REM'
                  : medicion.fuente_denominador && ` · ${medicion.fuente_denominador}`}
              </dd>
            </div>
          )}
        </dl>

        {medicion.advertencia && <div className="nota">{medicion.advertencia}</div>}
        <p className="pie">
          {medicion.establecimiento} · corte {medicion.corte} · definición versión{' '}
          {medicion.version_definicion}
          <br />
          {/* Sin punto final: la hora en español ya termina en «p. m.», y con el de la
              frase quedaban dos. */}
          Calculada el {fechaYHora.format(new Date(medicion.calculado_en))}
        </p>
      </section>

      {/* El IAAPS no se evalúa mes a mes. La cifra que el Servicio de Salud recibe es
          la del corte, acumulada desde enero, y por eso va al lado de la del mes y no
          escondida: son dos cosas distintas y las dos se miran. */}
      {medicion.acumulado && (
        <section className="tarjeta" aria-labelledby="titulo-corte">
          <h2 className="titulo-seccion" id="titulo-corte">
            El corte {medicion.acumulado.corte}
          </h2>

          <div className="valor-fila">
            <span className="valor cifra">
              {medicion.acumulado.valor === null
                ? '—'
                : dosDecimales.format(medicion.acumulado.valor)}
            </span>
            <span className="fraccion cifra">
              {entero.format(medicion.acumulado.numerador)}
              <span className="barra-div">/</span>
              {entero.format(medicion.acumulado.denominador ?? 0)}
            </span>
            <span className="chip neutro">Acumulado desde enero</span>
            {!medicion.acumulado.completo && (
              <span className="chip sin-dato">
                <span className="glifo" aria-hidden="true">○</span>
                Corte incompleto
              </span>
            )}
          </div>

          <p className="pie">
            {medicion.acumulado.completo
              ? `El corte está completo: entran sus ${medicion.acumulado.meses_del_corte} meses.`
              : `Van ${medicion.acumulado.meses} de los ${medicion.acumulado.meses_del_corte} meses del corte. ` +
                'Los meses que faltan y los que no se pudieron calcular no entran: no se suma un cero por un mes del que no se sabe.'}
            {' '}Esta es la cifra que se informa al Servicio de Salud; la de arriba es la marcha del mes.
          </p>
        </section>
      )}

      {/* Una plantilla se anota una vez por corte: su cifra ya es la del corte. */}
      {medicion.de_plantilla && (
        <section className="tarjeta" aria-labelledby="titulo-corte">
          <h2 className="titulo-seccion" id="titulo-corte">
            El corte {medicion.corte}
          </h2>
          <p className="pie">
            Este indicador se anota una vez por corte, de un documento, así que la cifra de arriba ya es la del
            corte {medicion.corte}. No se acumula desde enero: cada corte vale por sí mismo.
          </p>
        </section>
      )}

      {historial.length > 1 && (
        <section className="tarjeta" aria-labelledby="titulo-historial">
          <h2 className="titulo-seccion" id="titulo-historial">Historial</h2>
          <div className="tabla-envoltura">
            <table className="tabla">
              <thead>
                <tr>
                  <th>Versión</th>
                  <th>Calculada</th>
                  <th className="numero">Valor</th>
                  <th>Motivo del cambio</th>
                </tr>
              </thead>
              <tbody>
                {historial.map((v) => (
                  <tr key={v.id}>
                    <td>
                      <button
                        className="boton-texto"
                        onClick={() => alElegirVersion(v.id)}
                        disabled={v.id === medicion.id}
                      >
                        {v.id}{v.vigente ? ' · vigente' : ''}
                      </button>
                    </td>
                    <td>{fechaYHora.format(new Date(v.calculado_en))}</td>
                    <td className="numero">{v.no_calculable ? 'no calculable' : dosDecimales.format(v.valor ?? 0)}</td>
                    <td>{v.motivo_reemplazo ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
      </aside>

      <div className="columna-principal">
      <section className="tarjeta" aria-labelledby="titulo-recorrido">
        <h2 className="titulo-seccion" id="titulo-recorrido">De donde sale</h2>
        <div className="recorrido">
          <div className="bloque">
            <div className="bloque-rotulo">Cifra publicada</div>
            <div className="bloque-cifra cifra">
              {medicion.no_calculable ? 'No calculable' : dosDecimales.format(medicion.valor ?? 0)}
            </div>
          </div>
          <div className="flecha" aria-hidden="true">↓</div>
          <div className="bloque">
            <div className="bloque-rotulo">Fórmula</div>
            <div className="formula">
              {medicion.numerador_descripcion} ÷ {medicion.denominador_descripcion}
            </div>
          </div>
          <div className="flecha" aria-hidden="true">↓</div>
          {medicion.de_plantilla ? (
            <OrigenDePlantilla medicion={medicion.id} />
          ) : (
          <div className="bloque">
            <div className="bloque-rotulo">Casillas de origen del numerador</div>
            {linaje === null ? (
              <button className="boton" onClick={alVerCasillas}>Ver las casillas</button>
            ) : (
              <>
                <p className="casillas-resumen">
                  <span className="cifra">{entero.format(linaje.total)}</span> casillas, que suman{' '}
                  <span className="cifra">{entero.format(sumaCasillas)}</span>
                </p>
                <div className="tabla-envoltura">
                  <table className="tabla">
                    <thead>
                      <tr>
                        <th>Celda</th>
                        <th>Hoja y sección</th>
                        <th>Fila</th>
                        <th>Columna</th>
                        <th className="numero">Valor</th>
                      </tr>
                    </thead>
                    <tbody>
                      {linaje.casillas.map((casilla) => (
                        <tr key={`${casilla.hoja}-${casilla.celda}`}>
                          <td>{casilla.celda}</td>
                          <td>{casilla.hoja} · {casilla.seccion}</td>
                          <td>{casilla.etiqueta_fila}</td>
                          <td>{columnaDe(casilla)}</td>
                          <td className="numero">{casilla.valor}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
          )}
          {carga && (
            <>
              <div className="flecha" aria-hidden="true">↓</div>
              <div className="bloque" id="libro-de-origen">
                <div className="bloque-rotulo">Libro de origen</div>
                <p className="casillas-resumen">
                  Carga {carga.id} · {MESES[carga.mes - 1]} {carga.anio} ·
                  cargada el {fechaYHora.format(new Date(carga.cargado_en))} por {carga.cargado_por}
                </p>
                <span className={carga.estado === 'validada' ? 'chip neutro' : 'chip sin-dato'}>
                  {ESTADOS_DE_CARGA[carga.estado] ?? carga.estado}
                </span>
                {/* Se puede llegar aqui por un enlace guardado: la medicion existe, pero
                    sus cifras ya no cuentan en ninguna otra pantalla. */}
                {carga.archivada_en && (
                  <p className="casillas-resumen">
                    Este libro está archivado: sus cifras no cuentan en las pantallas.
                  </p>
                )}
                {carga.observaciones.length > 0 && (
                  <ul>
                    {carga.observaciones.map((o) => (
                      <li key={`${o.hoja}-${o.celda}-${o.mensaje}`}>
                        {o.hoja} · {o.seccion} · {o.celda} ({o.etiqueta_fila}), {o.severidad}: {o.mensaje} Dice «{o.valor_encontrado}».
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </>
          )}
        </div>
      </section>
      </div>
      </div>
    </>
  )
}
