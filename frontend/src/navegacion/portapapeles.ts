// Copiar al portapapeles, y decir si se pudo. El portapapeles moderno no siempre esta:
// el navegador solo lo entrega en sitios seguros, y parra todavia anda en http. Aunque
// este, puede negarse, por ejemplo si la pestana no tiene el foco. Por eso hay segundo
// intento con el metodo antiguo, que funciona en cualquier parte.
export async function copiarAlPortapapeles(texto: string) {
  try {
    if (navigator.clipboard !== undefined) {
      await navigator.clipboard.writeText(texto)
      return true
    }
  } catch {
    /* Lo nego: se intenta a la antigua. */
  }

  const caja = document.createElement('textarea')
  caja.value = texto
  caja.style.position = 'fixed'
  caja.style.opacity = '0'
  document.body.append(caja)
  caja.select()
  const copiado = document.execCommand('copy')
  caja.remove()
  return copiado
}
