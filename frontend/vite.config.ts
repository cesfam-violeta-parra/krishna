import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // Los archivos de la pagina se piden desde donde ella esta, y no desde la raiz. Asi
  // KRISHNA funciona igual en parra.chillan.ubiobio.cl:8006/ que en
  // https://parra.chillan.ubiobio.cl/cvp/, por donde la universidad la publica con HTTPS
  // y le pasa a parra lo que va despues de /cvp. Por lo mismo, las direcciones de la
  // pantalla no empiezan con «/» (datos/api.ts).
  base: './',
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
