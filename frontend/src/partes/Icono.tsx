// Los iconos de la aplicacion, dibujados a mano en una grilla de 16 por 16 y en el color
// del texto que los rodea. Los usan la barra de arriba y las pantallas, para que cada
// seccion tenga siempre el mismo.

import type { ReactNode } from 'react'

export type NombreIcono =
  | 'indicadores' | 'subir' | 'familia' | 'indicador' | 'anio' | 'mes' | 'buscar' | 'colapsar'
  | 'desplegar' | 'chevron' | 'meta' | 'poblacion' | 'plantilla' | 'indice' | 'sintesis' | 'auditoria' | 'compromiso'
  | 'salir' | 'inicio' | 'mas' | 'llave'

export function Icono({ nombre, color }: { nombre: NombreIcono; color?: string }) {
  const dibujos: Record<NombreIcono, ReactNode> = {
    indicadores: (
      <>
        <rect x="2" y="2" width="5" height="5" rx="1.2" fill="currentColor" />
        <rect x="9" y="2" width="5" height="5" rx="1.2" fill="currentColor" />
        <rect x="2" y="9" width="5" height="5" rx="1.2" fill="currentColor" />
        <rect x="9" y="9" width="5" height="5" rx="1.2" fill="currentColor" />
      </>
    ),
    subir: (
      <>
        <path d="M8 2.5v8" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        <path d="M4.8 5.7L8 2.5l3.2 3.2" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M2.5 11.5v1.2a1 1 0 001 1h9a1 1 0 001-1v-1.2" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      </>
    ),
    familia: <path d="M1.5 4h4.2l1.6 1.6h7.2v7.4h-13z" fill="currentColor" />,
    indicador: (
      <>
        <rect x="2" y="8" width="3" height="6" rx="0.6" fill="currentColor" />
        <rect x="6.5" y="4.5" width="3" height="9.5" rx="0.6" fill="currentColor" />
        <rect x="11" y="2" width="3" height="12" rx="0.6" fill="currentColor" />
      </>
    ),
    anio: (
      <>
        <rect x="2.25" y="3.25" width="11.5" height="10.5" rx="1.6" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <path d="M2.25 6.75h11.5" stroke="currentColor" strokeWidth="1.5" />
        <rect x="4.75" y="9" width="6.5" height="2.75" rx="0.8" fill="currentColor" />
      </>
    ),
    mes: (
      <>
        <rect x="2.25" y="3.25" width="11.5" height="10.5" rx="1.6" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <path d="M2.25 6.75h11.5M5.5 1.75v3M10.5 1.75v3" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </>
    ),
    buscar: (
      <>
        <circle cx="7" cy="7" r="4.4" fill="none" stroke="currentColor" strokeWidth="1.6" />
        <path d="M10.3 10.3l3.3 3.3" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      </>
    ),
    colapsar: (
      <path d="M9.5 3.5L5 8l4.5 4.5M13 3.5L8.5 8l4.5 4.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    ),
    desplegar: (
      <path d="M6.5 3.5L11 8l-4.5 4.5M3 3.5L7.5 8 3 12.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    ),
    meta: (
      <>
        <circle cx="8" cy="8" r="5.7" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="8" cy="8" r="2.4" fill="currentColor" />
      </>
    ),
    poblacion: (
      <>
        <circle cx="5.6" cy="5.2" r="2.3" fill="currentColor" />
        <path d="M1.6 13.2c0-2.4 1.8-4.1 4-4.1s4 1.7 4 4.1z" fill="currentColor" />
        <circle cx="11.2" cy="5.8" r="1.9" fill="currentColor" opacity="0.7" />
        <path d="M9.4 9.5c.5-.3 1.1-.5 1.8-.5 1.9 0 3.2 1.5 3.2 3.6h-3.6" fill="currentColor" opacity="0.7" />
      </>
    ),
    plantilla: (
      <>
        <rect x="3" y="2.5" width="10" height="12" rx="1.6" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <path d="M6 2.5h4v2H6z" fill="currentColor" />
        <path d="M5.6 8.2l1.4 1.4 2.8-2.8" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M5.8 12h4.4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </>
    ),
    indice: (
      <>
        <path d="M2.2 11.8a5.8 5.8 0 0111.6 0" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <path d="M8 11.8l2.9-3.9" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        <circle cx="8" cy="11.8" r="1.4" fill="currentColor" />
      </>
    ),
    // Tres barras apiladas de largo distinto: cuantos hay en cada estado, por familia.
    sintesis: (
      <>
        <rect x="2" y="3" width="12" height="2.4" rx="1.2" fill="currentColor" opacity="0.45" />
        <rect x="2" y="3" width="7" height="2.4" rx="1.2" fill="currentColor" />
        <rect x="2" y="6.8" width="12" height="2.4" rx="1.2" fill="currentColor" opacity="0.45" />
        <rect x="2" y="6.8" width="9.5" height="2.4" rx="1.2" fill="currentColor" />
        <rect x="2" y="10.6" width="12" height="2.4" rx="1.2" fill="currentColor" opacity="0.45" />
        <rect x="2" y="10.6" width="4.5" height="2.4" rx="1.2" fill="currentColor" />
      </>
    ),
    // Una lista con un visto en la primera linea: lo que se prometio y lo que ya se cumplio.
    compromiso: (
      <>
        <path d="M3 4.2l1.3 1.3L6.6 3.2" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M8.5 4.3h5M8.5 8h5M8.5 11.7h5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <circle cx="4.6" cy="8" r="1.4" fill="none" stroke="currentColor" strokeWidth="1.3" />
        <circle cx="4.6" cy="11.7" r="1.4" fill="none" stroke="currentColor" strokeWidth="1.3" />
      </>
    ),
    // Un escudo con un visto: lo que resguarda que nada se cambie sin quedar anotado.
    auditoria: (
      <>
        <path
          d="M8 1.8l5 2v4.1c0 3.1-2.1 5.4-5 6.3-2.9-.9-5-3.2-5-6.3V3.8l5-2z"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinejoin="round"
        />
        <path d="M5.8 8.1l1.5 1.5 3-3" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </>
    ),
    salir: (
      <>
        <path d="M6.5 2.75H3.75a1 1 0 00-1 1v8.5a1 1 0 001 1H6.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <path d="M7 8h6.5M10.75 5.25L13.5 8l-2.75 2.75" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </>
    ),
    inicio: (
      <path d="M2.5 7.3L8 2.7l5.5 4.6v5.9a.8.8 0 01-.8.8H9.7V10H6.3v4H3.3a.8.8 0 01-.8-.8z" fill="currentColor" />
    ),
    mas: (
      <>
        <circle cx="3.5" cy="8" r="1.4" fill="currentColor" />
        <circle cx="8" cy="8" r="1.4" fill="currentColor" />
        <circle cx="12.5" cy="8" r="1.4" fill="currentColor" />
      </>
    ),
    llave: (
      <>
        <circle cx="5.25" cy="10.75" r="2.75" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <path d="M7.2 8.8L13 3M11 5l1.75 1.75M9.4 6.6l1.4 1.4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </>
    ),
    chevron: (
      <path d="M6.25 4L10.25 8l-4 4" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    ),
  }
  return (
    <svg className="icono" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" style={color ? { color } : undefined}>
      {dibujos[nombre]}
    </svg>
  )
}
