// Un campo de la entrada: la etiqueta arriba y, en la caja, un icono que dice que va ahi.
// Si es una contraseña, al final de la caja va un ojo para verla mientras se escribe.
//
// Todo lo demas —id, valor, autocompletado, foco— pasa tal cual al <input>.

import { useState } from 'react'
import type { ComponentProps, Ref } from 'react'

type NombreIcono = 'persona' | 'candado' | 'sobre'

export default function CampoDeVidrio({
  etiqueta,
  icono,
  type = 'text',
  ...entrada
}: ComponentProps<'input'> & { id: string; etiqueta: string; icono: NombreIcono }) {
  const [visible, setVisible] = useState(false)
  const esClave = type === 'password'

  return (
    <div className="campo-vidrio">
      <label htmlFor={entrada.id}>{etiqueta}</label>
      <div className="campo-vidrio-caja">
        <IconoDelCampo nombre={icono} />
        <input type={esClave && visible ? 'text' : type} {...entrada} />
        {esClave && (
          <button
            type="button"
            className="campo-vidrio-ojo"
            aria-label="Mostrar contraseña"
            aria-pressed={visible}
            onClick={() => setVisible((antes) => !antes)}
          >
            <IconoOjo tachado={visible} />
          </button>
        )}
      </div>
    </div>
  )
}

const TRAZO = {
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.7,
  strokeLinecap: 'round',
  strokeLinejoin: 'round',
} as const

function IconoDelCampo({ nombre }: { nombre: NombreIcono }) {
  return (
    <svg className="campo-vidrio-icono" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" {...TRAZO}>
      {nombre === 'persona' && (
        <>
          <circle cx="12" cy="8.2" r="3.7" />
          <path d="M4.8 20c.9-3.7 3.7-5.8 7.2-5.8s6.3 2.1 7.2 5.8" />
        </>
      )}
      {nombre === 'candado' && (
        <>
          <rect x="5" y="10.5" width="14" height="10" rx="2.6" />
          <path d="M8.3 10.5V8a3.7 3.7 0 017.4 0v2.5" />
        </>
      )}
      {nombre === 'sobre' && (
        <>
          <rect x="3.5" y="5.5" width="17" height="13" rx="2.6" />
          <path d="M4.6 7.2l7.4 5.8 7.4-5.8" />
        </>
      )}
    </svg>
  )
}

function IconoOjo({ tachado }: { tachado: boolean }) {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" {...TRAZO}>
      <path d="M2.8 12s3.4-6.2 9.2-6.2 9.2 6.2 9.2 6.2-3.4 6.2-9.2 6.2S2.8 12 2.8 12z" />
      <circle cx="12" cy="12" r="2.8" />
      {tachado && <path d="M4.5 4.5l15 15" />}
    </svg>
  )
}

// La flecha de los botones principales de la entrada: «Entrar →».
export function IconoFlecha() {
  return (
    <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true" {...TRAZO} strokeWidth={2.1}>
      <path d="M5 12h13M13 6.5l5.5 5.5-5.5 5.5" />
    </svg>
  )
}

// El titulo de cada tarjeta de la entrada, con una palabra en el azul de la luz. Puede
// recibir el foco: al cambiar de cara va ahi, y no a un campo, que se encenderia.
export function TituloDeVidrio({
  id,
  ref,
  antes,
  destacado,
  despues,
}: {
  id?: string
  ref?: Ref<HTMLHeadingElement>
  antes?: string
  destacado: string
  despues?: string
}) {
  return (
    <h1 className="sesion-titulo" id={id} ref={ref} tabIndex={-1}>
      {antes && `${antes} `}
      <span className="sesion-destacado">{destacado}</span>
      {despues}
    </h1>
  )
}
