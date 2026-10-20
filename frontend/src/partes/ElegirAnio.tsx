// El año del catalogo que se esta mirando, en Indicadores, en la familia y en el
// indicador.
//
// Es un año a la vez porque la orientacion tecnica renumera de un año al otro: IAAPS-16
// es la caries en 2025 y la utilizacion de servicios en 2026. Mirar los dos años juntos
// por codigo mezclaria indicadores distintos bajo un mismo nombre.

export default function ElegirAnio(props: { anios: number[]; anio: number; alElegir: (anio: number) => void }) {
  const { anios, anio, alElegir } = props
  // Con un solo año no hay nada que elegir.
  if (anios.length < 2) return null
  return (
    <label className="elegir-anio">
      Año
      <select value={anio} onChange={(evento) => alElegir(Number(evento.target.value))}>
        {anios.map((a) => (
          <option key={a} value={a}>
            {a}
          </option>
        ))}
      </select>
    </label>
  )
}
