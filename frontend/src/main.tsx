import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './estilos/base.css'
import './estilos/pantallas.css'
import './estilos/graficos.css'
import App from './App.tsx'
import FondoEnMovimiento from './partes/FondoEnMovimiento'
// El diseno oscuro va al final, sobre todas las hojas, y se enciende con esta clase. Sin
// ella queda el diseno anterior, de fondo gris y tarjetas blancas (estilos/oscuro.css).
import './estilos/oscuro.css'

document.documentElement.classList.add('oscuro')

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <FondoEnMovimiento />
    <App />
  </StrictMode>,
)
