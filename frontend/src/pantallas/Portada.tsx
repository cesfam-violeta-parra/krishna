// Piso 1 del recorrido: lo que pide atencion, y las familias para entrar.
//
// Arriba, lo que hay que hacer, segun lo que el rol puede hacer: los indicadores que
// quedaron bajo lo esperado en el ultimo corte, las plantillas de ese corte que faltan
// anotar y las metas que faltan poner. Si no falta nada, se dice eso.
//
// Debajo, las cuatro familias del producto minimo viable. Las que ya tienen indicadores
// van como cuadros para entrar; las que todavia no, en chico: se ve que existen sin
// que ocupen la pantalla.

import type { CSSProperties } from 'react'
import { usePuede, useSesionActual } from '../datos/sesion'
import type { EstadoDelCorte, IndicadorDelCatalogo } from '../datos/tipos'
import { HASTA_QUE_MES, cifraCon, familiasDe, porCodigo } from '../formatos'
import Ayuda from '../partes/Ayuda'
import EncabezadoDePagina from '../partes/EncabezadoDePagina'
import { cuantoCumple } from '../partes/EstadoEnSuCorte'
import { conLuz } from '../partes/luz'

function cuantos(n: number, uno: string, varios: string) {
  return n === 1 ? `1 ${uno}` : `${n} ${varios}`
}

// Cuenta los indicadores de una familia, y si no todos tienen cifra dice cuantos si.
function contar(indicadores: IndicadorDelCatalogo[]) {
  const total = indicadores.length
  const conCifra = indicadores.filter((i) => i.medicion !== null).length
  const todos = cuantos(total, 'indicador', 'indicadores')
  return conCifra === total ? todos : `${todos} · ${conCifra} con cifra`
}

export default function Portada(props: {
  catalogo: IndicadorDelCatalogo[]
  estadoDelCorte: EstadoDelCorte | null
  alAbrirFamilia: (familia: string) => void
  alAbrirIndicador: (codigo: string) => void
  alIrAPlantillas: () => void
  alIrAMetas: () => void
}) {
  const { catalogo, estadoDelCorte } = props
  const { sesion } = useSesionActual()
  const anotaPlantillas = usePuede('anotar_plantillas')
  const poneMetas = usePuede('poner_metas')
  const familias = familiasDe(catalogo.map((e) => e.familia))
  const conIndicadores = familias.filter((f) => catalogo.some((i) => i.familia === f.nombre))
  const sinIndicadores = familias.filter((f) => !catalogo.some((i) => i.familia === f.nombre))

  const corte = estadoDelCorte?.corte ?? null
  const delCorte = estadoDelCorte?.indicadores ?? []
  const bajo = delCorte.filter((i) => i.estado === 'bajo').sort(porCodigo)
  // Una plantilla que se evalua en el corte y no tiene cifra es una que falta anotar, este
  // como este su estado: si ademas le falta la meta, el estado dice «sin meta».
  const plantillasPorAnotar = delCorte.filter(
    (i) => i.de_plantilla && i.valor === null && i.estado !== 'no_se_evalua' && i.no_calculable_porque === null,
  )
  // Igual que en «Metas»: todos los indicadores del año que no tienen meta, tengan cifra o no.
  const sinMeta = delCorte.filter((i) => i.meta === null)
  const nada = bajo.length === 0 && (!anotaPlantillas || plantillasPorAnotar.length === 0) && (!poneMetas || sinMeta.length === 0)

  return (
    <>
      <EncabezadoDePagina
        migas={[{ texto: 'Indicadores' }]}
        titulo="Indicadores"
        ayuda="Cuatro familias, cada una con sus reglas y su calendario. Entra a una para ver sus indicadores."
      />

      {/* Un referente ve los indicadores de su unidad. Sin unidad no ve ninguno, y la
          pantalla vacia sin explicacion parecia una falla. */}
      {sesion.ve_solo_su_unidad && sesion.unidad === null && (
        <div className="nota" role="status">
          Tu usuario todavía no tiene una unidad asignada, así que no ves ningún indicador. Pídele al administrador
          de KRISHNA que te asigne la tuya.
        </div>
      )}
      {sesion.ve_solo_su_unidad && sesion.unidad !== null && (
        <p className="formulario-nota">Ves los indicadores de la unidad {sesion.unidad}.</p>
      )}

      {corte !== null && (
        <section className="atencion" aria-labelledby="titulo-atencion">
          <h2 className="atencion-titulo" id="titulo-atencion">
            Lo que pide atención · corte de {HASTA_QUE_MES[corte]} {estadoDelCorte?.anio}
            <Ayuda sobre="De dónde sale esta lista">
              Sale del último corte terminado: lo acumulado desde enero hasta {HASTA_QUE_MES[corte]}, contra lo que se
              esperaba a esa fecha.
            </Ayuda>
          </h2>
          {nada ? (
            <p className="atencion-nada">Nada pendiente en este corte.</p>
          ) : (
            <ul className="atencion-lista">
              {bajo.map((i) => (
                <li key={i.codigo}>
                  <button className="atencion-item" onClick={() => props.alAbrirIndicador(i.codigo)}>
                    <span className="chip bajo">
                      <span className="glifo" aria-hidden="true">▼</span>
                      {cuantoCumple(i.cumplido ?? 0)} de lo esperado
                    </span>
                    <span className="meta-codigo">{i.codigo}</span>
                    <span className="atencion-texto">{i.enunciado}</span>
                    <span className="atencion-cifra cifra">{cifraCon(i.valor, i.factor)}</span>
                  </button>
                </li>
              ))}
              {anotaPlantillas && plantillasPorAnotar.length > 0 && (
                <li>
                  <button className="atencion-item sin-codigo" onClick={props.alIrAPlantillas}>
                    <span className="chip sin-dato">
                      <span className="glifo" aria-hidden="true">✎</span>
                      Por anotar
                    </span>
                    <span className="atencion-texto">
                      {cuantos(plantillasPorAnotar.length, 'plantilla', 'plantillas')} del corte de{' '}
                      {HASTA_QUE_MES[corte]}: {plantillasPorAnotar.map((i) => i.codigo).join(', ')}
                    </span>
                    <span className="atencion-accion">Ir a Plantillas →</span>
                  </button>
                </li>
              )}
              {poneMetas && sinMeta.length > 0 && (
                <li>
                  <button className="atencion-item sin-codigo" onClick={props.alIrAMetas}>
                    <span className="chip neutro">
                      <span className="glifo" aria-hidden="true">—</span>
                      Sin meta
                    </span>
                    <span className="atencion-texto">
                      {cuantos(sinMeta.length, 'indicador no tiene', 'indicadores no tienen')} su meta del año
                    </span>
                    <span className="atencion-accion">Ir a Metas →</span>
                  </button>
                </li>
              )}
            </ul>
          )}
        </section>
      )}

      <div className="cuadros">
        {conIndicadores.map((familia) => (
          <button
            className="familia-cuadro"
            key={familia.nombre}
            style={{ '--color-familia': familia.color } as CSSProperties}
            onClick={() => props.alAbrirFamilia(familia.nombre)}
            {...conLuz}
          >
            <span className="familia-nombre">{familia.nombre}</span>
            <span className="familia-descripcion">{familia.descripcion}</span>
            <span className="familia-cuenta">
              {contar(catalogo.filter((e) => e.familia === familia.nombre))}
              <span className="familia-flecha" aria-hidden="true">→</span>
            </span>
          </button>
        ))}
      </div>

      {sinIndicadores.length > 0 && (
        <p className="familias-pendientes">
          Llegan más adelante:{' '}
          {sinIndicadores.map((f, posicion) => (
            <span key={f.nombre}>
              {posicion > 0 && ', '}
              <button className="familia-chica" onClick={() => props.alAbrirFamilia(f.nombre)} title={f.descripcion}>
                {f.nombre}
              </button>
            </span>
          ))}
          <Ayuda sobre="Por qué faltan familias">
            El producto mínimo viable tiene cuatro familias. Por ahora el sistema calcula IAAPS; COMGES, Metas
            Sanitarias y PRAPS se suman en los próximos incrementos.
          </Ayuda>
        </p>
      )}
    </>
  )
}
