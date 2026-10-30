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
//
// La cifra del mes no lleva veredicto: una tasa al año comparada con un mes siempre
// quedaria corta. El veredicto es del corte, y se muestra en el bloque del corte cuando
// ese corte es el ultimo cerrado. Lo que explica cada bloque va en su «i».

import type { ReactNode } from 'react'
import type { Carga, Casilla, CierreDelCorte, IndicadorEnSuCorte, Linaje, Medicion, Version } from '../datos/tipos'
import { HASTA_QUE_MES, MESES, cifraCon, dosDecimales, entero, fechaYHora } from '../formatos'
import Ayuda, { Parrafo } from '../partes/Ayuda'
import EncabezadoDePagina from '../partes/EncabezadoDePagina'
import EstadoEnSuCorte from '../partes/EstadoEnSuCorte'
import '../estilos/mes.css'
import OrigenDePlantilla from '../partes/OrigenDePlantilla'

// Lo que significa el estado de una carga, dicho para quien mira la ficha.
const ESTADOS_DE_CARGA: Record<Carga['estado'], string> = {
  validada: 'Validada: el libro pasó la revisión sin observaciones bloqueantes',
  en_cuarentena: 'En cuarentena: el libro tiene observaciones bloqueantes',
  sin_validar: 'Sin validar: se cargó antes de que existiera la revisión',
}

// El encabezado de la columna de una casilla, en el orden del formato. Se omite el
// grupo cuando repite lo mismo en toda la seccion —«RANGO ETARIO Y SEXO»—; si cambia de
// una columna a otra, como las edades de los ingresos de salud mental, es lo que la
// distingue y se deja.
function columnaDe(casilla: Casilla, grupoQueSeRepite: boolean) {
  return casilla.niveles
    .filter((nivel) => nivel !== 'grupo' || !grupoQueSeRepite)
    .map((nivel) => casilla.encabezado[nivel])
    .filter(Boolean)
    .join(' · ')
}

// De que secciones el grupo es el mismo en todas sus casillas.
function seccionesConUnSoloGrupo(casillas: Casilla[]) {
  const grupos = new Map<string, Set<string>>()
  for (const c of casillas) {
    const clave = `${c.hoja}·${c.seccion}`
    grupos.set(clave, (grupos.get(clave) ?? new Set()).add(c.encabezado.grupo ?? ''))
  }
  return new Set([...grupos].filter(([, distintos]) => distintos.size === 1).map(([clave]) => clave))
}

// Un libro dicho corto: «A de julio 2026», «P de junio 2026».
function elLibro(libro: { serie: string; anio: number; mes: number }) {
  return `${libro.serie} de ${MESES[libro.mes - 1]} ${libro.anio}`
}

// Las casillas de un lado de la division, con lo que suman. El numerador y el
// denominador van en tablas aparte: juntas sumaban una cifra que no era ninguna de las
// dos. Si la medicion sale de mas de un libro, cada casilla dice de cual; y las que
// restan —los egresos que se le quitan a la poblacion en control— van con su signo.
function Casillas({ titulo, casillas, variosLibros }: { titulo: string; casillas: Casilla[]; variosLibros: boolean }) {
  const suma = casillas.reduce((total, c) => total + (c.signo ?? 1) * (c.valor ?? 0), 0)
  const restan = casillas.some((c) => c.signo === -1)
  const conUnSoloGrupo = seccionesConUnSoloGrupo(casillas)
  return (
    <div className="casillas-de-un-lado">
      <p className="casillas-resumen">
        <strong>{titulo}</strong> · <span className="cifra">{entero.format(casillas.length)}</span>{' '}
        {casillas.length === 1 ? 'casilla, que da' : restan ? 'casillas, que suman y restan' : 'casillas, que suman'}{' '}
        <span className="cifra">{entero.format(suma)}</span>
      </p>
      <div className="tabla-envoltura">
        <table className="tabla">
          <thead>
            <tr>
              {variosLibros && <th>Libro</th>}
              <th>Celda</th>
              <th>Hoja y sección</th>
              <th>Fila</th>
              <th>Columna</th>
              <th className="numero">Valor</th>
            </tr>
          </thead>
          <tbody>
            {casillas.map((casilla) => (
              <tr key={`${casilla.carga}-${casilla.hoja}-${casilla.celda}`}>
                {variosLibros && <td>{elLibro(casilla)}</td>}
                <td>{casilla.celda}</td>
                <td>
                  {casilla.hoja} · {casilla.seccion}
                </td>
                <td>{casilla.nombre_de_la_fila}</td>
                <td>{columnaDe(casilla, conUnSoloGrupo.has(`${casilla.hoja}·${casilla.seccion}`)) || '—'}</td>
                <td className="numero">
                  {casilla.signo === -1 && casilla.valor !== null ? `− ${casilla.valor}` : casilla.valor}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export default function Mes(props: {
  medicion: Medicion
  familia: string | undefined
  linaje: Linaje | null
  carga: Carga | null
  historial: Version[]
  // El estado del ultimo corte terminado: si este mes es de ese corte, se muestra.
  enSuCorte: IndicadorEnSuCorte | null
  corte: { numero: number; anio: number; cierre: CierreDelCorte | null } | null
  volver: { texto: string; alIr: () => void } | null
  alVerCasillas: () => void
  alElegirVersion: (id: number) => void
  alVolverAIndicadores: () => void
  alVolverALaFamilia: (familia: string) => void
  alVolverAlIndicador: (codigo: string) => void
  acciones: ReactNode
}) {
  const { medicion, familia, linaje, carga, historial, alVerCasillas, alElegirVersion, acciones } = props
  const { alVolverAIndicadores, alVolverALaFamilia, alVolverAlIndicador } = props
  const delNumerador = linaje?.casillas.filter((c) => c.rol !== 'denominador') ?? []
  const delDenominador = linaje?.casillas.filter((c) => c.rol === 'denominador') ?? []
  const variosLibros = new Set(linaje?.casillas.map((c) => c.carga)).size > 1
  const esDelUltimoCorte =
    props.corte !== null && medicion.anio === props.corte.anio && medicion.corte === props.corte.numero
  const renumerado = medicion.codigo_actual !== null && medicion.codigo_actual !== medicion.codigo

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
        volver={props.volver}
        ayuda={
          renumerado ? (
            <>
              En {medicion.anio_normativo} este indicador era {medicion.codigo}; hoy es {medicion.codigo_actual}.
            </>
          ) : undefined
        }
        acciones={acciones}
      />

      {medicion.reemplazada_por !== null && (
        <div className="nota">
          Estás viendo una versión anterior de esta medición. La vigente está marcada en el historial.
        </div>
      )}

      <div className="dos-columnas">
      <aside className="columna-contexto">
      <section className="tarjeta" aria-labelledby="titulo-medicion">
        <h2 className="titulo-seccion" id="titulo-medicion">
          La cifra del mes
          <Ayuda sobre="Qué es la cifra del mes">
            <Parrafo>
              Lo que dio este mes solo, sin acumular. Sirve para seguir la marcha; lo que se evalúa es la cifra del corte,
              más abajo.
            </Parrafo>
            {medicion.advertencia && <Parrafo>{medicion.advertencia}</Parrafo>}
          </Ayuda>
        </h2>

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
            <span className="valor cifra">{cifraCon(medicion.valor, medicion.factor)}</span>
            <span className="fraccion cifra">
              {entero.format(medicion.numerador ?? 0)}
              <span className="barra-div">/</span>
              {entero.format(medicion.denominador ?? 0)}
            </span>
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
                {/* Los casos esperados segun prevalencia no son un numero entero de personas. */}
                <span className="cifra">
                  {Number.isInteger(medicion.denominador ?? 0)
                    ? entero.format(medicion.denominador ?? 0)
                    : dosDecimales.format(medicion.denominador ?? 0)}
                </span>
                {medicion.denominador_fuente === 'rem'
                  ? medicion.denominador_a_una_fecha
                    ? ' · de la foto de la serie P'
                    : ' · del mismo libro REM'
                  : medicion.fuente_denominador && ` · ${medicion.fuente_denominador}`}
              </dd>
            </div>
          )}
        </dl>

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
            El corte de {HASTA_QUE_MES[medicion.acumulado.corte]}
            <Ayuda sobre="Qué es la cifra del corte">
              <Parrafo>
                Lo acumulado desde enero hasta {HASTA_QUE_MES[medicion.acumulado.corte]}. Es la cifra que se informa al
                Servicio de Salud y la que se evalúa.
              </Parrafo>
              <Parrafo>
                {medicion.acumulado.completo
                  ? `El corte está completo: entran sus ${medicion.acumulado.meses_del_corte} meses.`
                  : `Van ${medicion.acumulado.meses} de los ${medicion.acumulado.meses_del_corte} meses del corte. ` +
                    'Los meses que faltan, y los que no dicen cuánto se hizo, no entran: no se suma un cero por un mes del que no se sabe.'}
              </Parrafo>
            </Ayuda>
          </h2>

          <div className="valor-fila">
            <span className="valor cifra">
              {cifraCon(medicion.acumulado.valor, medicion.factor)}
            </span>
            {/* Sin denominador no hay fraccion: «3.020 / 0» diria que se dividio por cero, y
                lo que pasa es que falta. */}
            {medicion.acumulado.denominador !== null && (
              <span className="fraccion cifra">
                {entero.format(medicion.acumulado.numerador)}
                <span className="barra-div">/</span>
                {entero.format(medicion.acumulado.denominador)}
              </span>
            )}
            {esDelUltimoCorte && props.enSuCorte ? (
              <EstadoEnSuCorte indicador={props.enSuCorte} corte={medicion.acumulado.corte} />
            ) : (
              !medicion.acumulado.completo && (
                <span className="chip sin-dato">
                  <span className="glifo" aria-hidden="true">◐</span>
                  {medicion.acumulado.meses} de {medicion.acumulado.meses_del_corte} meses
                </span>
              )
            )}
            {medicion.acumulado.denominador === null && (
              <p className="causa">Falta el denominador, así que la cifra del corte todavía no se puede calcular.</p>
            )}
          </div>

        </section>
      )}

      {/* Una plantilla se anota una vez por corte: su cifra ya es la del corte. */}
      {medicion.de_plantilla && (
        <section className="tarjeta" aria-labelledby="titulo-corte">
          <h2 className="titulo-seccion" id="titulo-corte">
            El corte de {HASTA_QUE_MES[medicion.corte]}
            <Ayuda sobre="Por qué la cifra ya es la del corte">
              Este indicador se anota una vez por corte, de un documento, así que la cifra de arriba ya es la del corte.
              No se acumula desde enero: cada corte vale por sí mismo.
            </Ayuda>
          </h2>
          {esDelUltimoCorte && props.enSuCorte && (
            <EstadoEnSuCorte indicador={props.enSuCorte} corte={medicion.corte} />
          )}
        </section>
      )}

      {/* Lo de la serie P es una foto: cuantas personas habia en control a esa fecha. No
          se acumula, asi que la cifra de arriba ya es la del corte. */}
      {medicion.a_una_fecha && (
        <section className="tarjeta" aria-labelledby="titulo-corte">
          <h2 className="titulo-seccion" id="titulo-corte">
            El corte de {HASTA_QUE_MES[medicion.corte]}
            {medicion.desde_la_foto ? (
              <Ayuda sobre="Por qué la cifra no se suma">
                <Parrafo>
                  Este indicador cuenta cuántas personas hay en control a una fecha. Parte de la foto del libro P de{' '}
                  {MESES[medicion.desde_la_foto.mes - 1]} {medicion.desde_la_foto.anio}, y le suma los
                  que ingresaron y le resta los que egresaron en cada libro que vino después, hasta este mes.
                </Parrafo>
                <Parrafo>
                  No se suma de un mes a otro, porque contaría dos veces a las mismas personas. La cifra del corte es
                  la de su último mes: la de {HASTA_QUE_MES[medicion.corte]}.
                </Parrafo>
              </Ayuda>
            ) : (
              <Ayuda sobre="Por qué la cifra ya es la del corte">
                <Parrafo>
                  Este indicador sale de la serie P, que dice cuántas personas hay en control a una fecha. Se informa a
                  junio y a diciembre.
                </Parrafo>
                <Parrafo>
                  No se suma de un libro a otro: sumar junio y diciembre contaría dos veces a las mismas personas. La
                  cifra de arriba ya es la del corte: el de julio y el de septiembre miran el libro de junio, y el de
                  diciembre, el de diciembre.
                </Parrafo>
              </Ayuda>
            )}
          </h2>
          {esDelUltimoCorte && props.enSuCorte && (
            <EstadoEnSuCorte indicador={props.enSuCorte} corte={medicion.corte} />
          )}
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
              {medicion.no_calculable ? 'No calculable' : cifraCon(medicion.valor, medicion.factor)}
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
            <div className="bloque-rotulo">Casillas de origen</div>
            {linaje === null ? (
              <button className="boton" onClick={alVerCasillas}>Ver las casillas</button>
            ) : (
              <>
                <Casillas titulo="Del numerador" casillas={delNumerador} variosLibros={variosLibros} />
                {delDenominador.length > 0 && (
                  <Casillas titulo="Del denominador" casillas={delDenominador} variosLibros={variosLibros} />
                )}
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
                  Libro {carga.serie === 'A' ? '' : `${carga.serie} `}de {MESES[carga.mes - 1]} {carga.anio} · subido el{' '}
                  {fechaYHora.format(new Date(carga.cargado_en))} por {carga.cargado_por}
                </p>
                {/* Una medicion que junta la serie A con la P sale tambien de otros libros:
                    la foto, y los meses entre la foto y este. */}
                {carga.otros_libros?.length > 0 && (
                  <p className="casillas-resumen">
                    También sale de: {carga.otros_libros.map((libro) => `libro ${elLibro(libro)}`).join(' · ')}
                  </p>
                )}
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
