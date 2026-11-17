// Si una pantalla se cae al dibujarse, se cae ella sola.
//
// Sin esto, un error en cualquier pantalla dejaria la pagina entera en blanco: sin barra,
// sin mensaje y sin forma de volver salvo recargar. La barrera envuelve solo el contenido,
// asi que la barra de arriba sigue ahi, y se reinicia al cambiar de pantalla: quien llega
// a otra no sigue viendo el error de la anterior.
//
// React solo deja atajar errores de dibujo con un componente de clase.

import { Component } from 'react'
import type { ReactNode } from 'react'

type Props = { children: ReactNode; alVolver: () => void }
type Estado = { error: Error | null }

export default class BarreraDeErrores extends Component<Props, Estado> {
  state: Estado = { error: null }

  static getDerivedStateFromError(error: Error): Estado {
    return { error }
  }

  render() {
    if (this.state.error === null) return this.props.children
    return (
      <section className="tarjeta sin-acceso" role="alert">
        <h1 className="titulo">Esta pantalla no se pudo mostrar</h1>
        <p className="subtitulo">
          Algo falló al dibujarla. Lo demás sigue funcionando: puedes ir a otra sección desde la barra de arriba, o
          volver a Indicadores. Si vuelve a pasar, avísale al administrador con este detalle: {this.state.error.message}
        </p>
        <button className="boton" onClick={this.props.alVolver}>
          Volver a Indicadores
        </button>
      </section>
    )
  }
}
