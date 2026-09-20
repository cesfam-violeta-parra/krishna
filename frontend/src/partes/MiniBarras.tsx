// Un grafico de barras chico, sin ejes ni controles, para acompanar una cifra.
//
// No reemplaza al grafico de evolucion: ese compara periodos y se puede configurar.
// Este es para mirar una serie de reojo, dentro de una tarjeta.
//
// Las barras parten en cero, como todas las del sistema, y un mes sin cifra queda con
// su hueco marcado: nunca se dibuja como cero.

export type Barra = {
  etiqueta: string
  valor: number | null
  titulo: string
}

export default function MiniBarras(props: {
  barras: Barra[]
  alElegir?: (posicion: number) => void
  // Cual esta elegida, para marcarla.
  elegida?: number
  // El mes de cada barra, para resaltarla cuando se resalta en otro grafico.
  meses?: number[]
  mesResaltado?: number | null
  alResaltar?: (mes: number | null) => void
}) {
  const { barras, alElegir, elegida, meses, mesResaltado, alResaltar } = props

  // El alto de cada barra se mide contra la mayor de la serie.
  const mayor = Math.max(...barras.map((b) => b.valor ?? 0), 0)

  return (
    <div className="mini-barras">
      {barras.map((barra, posicion) => {
        const alto = mayor > 0 && barra.valor !== null ? Math.max(3, (barra.valor / mayor) * 100) : 0
        const contenido = (
          <>
            <span className="mini-columna">
              {barra.valor === null ? (
                <span className="mini-sin-dato" aria-hidden="true">○</span>
              ) : (
                <span
                  className="mini-barra"
                  style={{ height: `${alto}%`, animationDelay: `${posicion * 30}ms` }}
                />
              )}
            </span>
            <span className="mini-etiqueta">{barra.etiqueta}</span>
          </>
        )

        const suMes = meses?.[posicion]
        const clases = ['mini-celda']
        if (posicion === elegida) clases.push('elegida')
        if (suMes !== undefined && suMes === mesResaltado) clases.push('resaltado')

        if (alElegir === undefined) {
          return (
            <div className={clases.join(' ')} key={barra.etiqueta} title={barra.titulo}>
              {contenido}
            </div>
          )
        }

        return (
          <button
            className={clases.join(' ')}
            key={barra.etiqueta}
            title={barra.titulo}
            aria-label={barra.titulo}
            onPointerEnter={() => alResaltar?.(suMes ?? null)}
            onPointerLeave={() => alResaltar?.(null)}
            onClick={() => alElegir(posicion)}
          >
            {contenido}
          </button>
        )
      })}
    </div>
  )
}
