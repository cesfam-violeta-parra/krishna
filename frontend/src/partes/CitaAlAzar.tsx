// Una cita al azar del Bhagavad Gita, bajo el titulo de la entrada. El nombre del sistema
// sale de ese libro: Krishna conduce el carro para que Arjuna vea el campo completo, y la
// decision sigue siendo de Arjuna (docs/NOMBRE-DEL-SISTEMA.md). Las citas van por ese lado:
// mirar con calma, actuar, y que decida quien dirige.
//
// Se elige una al abrir la pagina y no cambia mientras se escribe. Las traducciones son
// propias, desde el sanscrito, y cada una dice su capitulo y su verso. Todas son de
// Krishna, salvo la de Arjuna, que va con su nombre.

import { useState } from 'react'
import '../estilos/cita.css'

type Cita = { texto: string; verso: string; quien?: string }

const CITAS: Cita[] = [
  { texto: 'Detén mi carro entre los dos ejércitos, para ver a quienes tengo delante.', verso: '1.21–22', quien: 'Arjuna' },
  { texto: 'Te corresponde la acción, nunca sus frutos.', verso: '2.47' },
  { texto: 'Actúa con el mismo ánimo ante el éxito y el fracaso.', verso: '2.48' },
  { texto: 'Haz lo que te corresponde: actuar es mejor que no actuar.', verso: '3.8' },
  { texto: 'Mejor el deber propio, aunque imperfecto, que el ajeno bien cumplido.', verso: '3.35' },
  { texto: 'Sabio es quien ve inacción en la acción, y acción en la inacción.', verso: '4.18' },
  { texto: 'Nada en este mundo purifica como el conocimiento.', verso: '4.38' },
  { texto: 'Que cada uno se eleve por sí mismo, y no se deje caer.', verso: '6.5' },
  { texto: 'Considéralo a fondo, y después haz lo que quieras.', verso: '18.63' },
]

export default function CitaAlAzar() {
  const [cita] = useState(() => CITAS[Math.floor(Math.random() * CITAS.length)])

  return (
    <figure className="sesion-cita">
      <blockquote>«{cita.texto}»</blockquote>
      <figcaption>
        {cita.quien && `${cita.quien}, `}Bhagavad Gita {cita.verso}
      </figcaption>
    </figure>
  )
}
