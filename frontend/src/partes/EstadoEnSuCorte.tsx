// El estado de un indicador en su ultimo corte: el unico veredicto del sistema.
//
// Verde y rojo dicen si la cifra del corte alcanza lo que se esperaba a esa fecha, que
// es como lo mide la orientacion tecnica. La cifra de un mes no lleva veredicto: una tasa
// al año comparada con un mes siempre quedaria corta. Lo que no se sabe va en gris, y la
// «i» dice por que.

import type { EstadoEnLaSintesis, IndicadorEnSuCorte } from '../datos/tipos'
import { HASTA_QUE_MES, MESES, cifraCon } from '../formatos'
import Ayuda, { Parrafo } from './Ayuda'

export const ASPECTO_DEL_ESTADO: Record<EstadoEnLaSintesis, { clase: string; glifo: string; texto: string }> = {
  alcanza: { clase: 'en-rango', glifo: '●', texto: 'Alcanza' },
  bajo: { clase: 'bajo', glifo: '▼', texto: 'Bajo lo esperado' },
  a_medio_cargar: { clase: 'sin-dato', glifo: '◐', texto: 'A medio cargar' },
  sin_dato: { clase: 'sin-dato', glifo: '○', texto: 'Sin dato' },
  sin_meta: { clase: 'neutro', glifo: '—', texto: 'Sin meta' },
  no_se_evalua: { clase: 'sin-dato', glifo: '·', texto: 'No se evalúa' },
}

// Hasta un decimal y hacia abajo: un 99,96 % no se muestra como 100 %, que diria que
// alcanza.
const unDecimal = new Intl.NumberFormat('es-CL', { maximumFractionDigits: 1 })
export function cuantoCumple(parte: number) {
  return `${unDecimal.format(Math.floor(parte * 1000) / 10)} %`
}

function conMayuscula(texto: string) {
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

// Lo que explica el estado, en palabras. Es lo que abre la «i».
export function porQue(indicador: IndicadorEnSuCorte, corte: number) {
  // Lo de la serie P es una foto: no «lleva» nada acumulado, tiene lo que habia a junio.
  const foto = indicador.a_la_fecha
  const aFecha = foto ? `a ${MESES[foto - 1]}` : `a ${HASTA_QUE_MES[corte]}`
  const lleva = foto ? 'Tiene' : 'Lleva'
  const cifra = cifraCon(indicador.valor, indicador.factor)
  const esperado = cifraCon(indicador.esperado, indicador.factor)
  const techo = indicador.sentido === 'hacia_abajo'
  if (indicador.no_calculable_porque && indicador.valor === null) {
    return `Todavía no se puede calcular: ${indicador.no_calculable_porque}.`
  }
  switch (indicador.estado) {
    case 'alcanza':
      if (indicador.esperado === null) return `Su última cifra ${aFecha} es ${cifra} y alcanza su meta.`
      return techo
        ? `${lleva} ${cifra} ${aFecha}, y no debía pasar de ${esperado}.`
        : `${lleva} ${cifra} ${aFecha}, y se esperaba ${esperado}.`
    case 'bajo':
      if (indicador.esperado === null) return `Su última cifra ${aFecha} es ${cifra} y no alcanza su meta.`
      return techo
        ? `${lleva} ${cifra} ${aFecha}, y no debía pasar de ${esperado}. Cumple el ${cuantoCumple(indicador.cumplido ?? 0)} de lo esperado.`
        : `${lleva} ${cifra} ${aFecha}, y se esperaba ${esperado}. Cumple el ${cuantoCumple(indicador.cumplido ?? 0)} de lo esperado.`
    case 'a_medio_cargar':
      return `Tiene ${indicador.meses ?? 0} de los ${indicador.meses_del_corte} meses del corte ${aFecha}: la cifra del corte todavía no se sabe.`
    case 'sin_meta':
      if (indicador.valor === null) {
        return indicador.de_plantilla
          ? `Le falta su meta del año, que se pone en «Metas», y anotar el corte ${aFecha} en «Plantillas».`
          : 'Le falta su meta del año, que se pone en «Metas», y tampoco tiene cifra del corte.'
      }
      return 'Le falta su meta del año. Se pone en «Metas».'
    case 'no_se_evalua':
      return indicador.por_que_no_se_evalua ?? 'No se evalúa en este corte.'
    default:
      if (foto && indicador.desde_la_foto) {
        return `Falta el libro de ${MESES[foto - 1]}, o alguno de los que llevan la cifra desde el libro P de ${MESES[indicador.desde_la_foto.mes - 1]}.`
      }
      if (foto) return `Falta subir el libro P de ${MESES[foto - 1]}.`
      return indicador.de_plantilla
        ? `Falta anotar el corte ${aFecha} en «Plantillas».`
        : `No hay meses cargados del corte ${aFecha}.`
  }
}

export default function EstadoEnSuCorte({ indicador, corte }: { indicador: IndicadorEnSuCorte; corte: number }) {
  const noCalculable = indicador.no_calculable_porque !== null && indicador.valor === null
  const aspecto = noCalculable
    ? { clase: 'sin-dato', glifo: '○', texto: 'No calculable' }
    : ASPECTO_DEL_ESTADO[indicador.estado]
  return (
    <span className="estado-en-su-corte">
      <span className={`chip ${aspecto.clase}`}>
        <span className="glifo" aria-hidden="true">
          {aspecto.glifo}
        </span>
        {aspecto.texto}
      </span>
      <Ayuda sobre={`Por qué ${indicador.codigo} está así`}>
        <Parrafo>{conMayuscula(porQue(indicador, corte))}</Parrafo>
        {!noCalculable &&
          (indicador.a_la_fecha && indicador.desde_la_foto ? (
            <Parrafo>
              Cuenta personas a {MESES[indicador.a_la_fecha - 1]}: las del libro P de{' '}
              {MESES[indicador.desde_la_foto.mes - 1]}, más las que ingresaron y menos las que egresaron en los meses
              que siguen. No se suma de un mes a otro.
            </Parrafo>
          ) : indicador.a_la_fecha ? (
            <Parrafo>
              Se mide con el libro P de {MESES[indicador.a_la_fecha - 1]}: cuántas personas había en control a esa
              fecha, contra lo que se esperaba. No se suma de un libro a otro.
            </Parrafo>
          ) : (
            <Parrafo>
              Se mide con el corte {`a ${HASTA_QUE_MES[corte]}`}: lo acumulado desde enero contra lo que se esperaba a
              esa fecha.
            </Parrafo>
          ))}
      </Ayuda>
    </span>
  )
}
