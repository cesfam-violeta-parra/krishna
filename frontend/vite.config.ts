import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    // Mientras se programa, /api va al servicio local, igual que en parra
    // lo hace nginx. Asi la pantalla pide las mismas direcciones en ambos lados.
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        rewrite: (ruta) => ruta.replace(/^\/api/, ''),
      },
    },
  },
  })
