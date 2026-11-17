import { spawn } from 'node:child_process'
import { appendFileSync, mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { basename, join } from 'node:path'
import { setTimeout as pausa } from 'node:timers/promises'

const { chromium } = await import(process.env.KRISHNA_PLAYWRIGHT ?? 'playwright')
const [url, api, usuario, salida] = process.argv.slice(2)
const niveles = (process.env.KRISHNA_NIVELES ?? '20,30,40,50').split(',').map(Number)
const segundos = Number(process.env.KRISHNA_SEGUNDOS ?? 24)
const libros = JSON.parse(process.env.KRISHNA_LIBROS_PANTALLA ?? '[]')
const clave = process.env.KRISHNA_CLAVE_ENSAYO
const anio = Number(process.env.KRISHNA_ANIO ?? new Date().getFullYear())
if (!url || !api || !usuario || !salida || !clave) {
  throw new Error('Indica URL de pantalla, URL de API, usuario, salida JSONL y KRISHNA_CLAVE_ENSAYO.')
}
const navegador = await chromium.launch({
  executablePath: process.env.KRISHNA_CHROMIUM,
  headless: true,
})
const directorio = mkdtempSync(join(tmpdir(), 'krishna-api-pantalla-'))
const pagina = await navegador.newPage({ viewport: { width: 1280, height: 900 } })
const menu = (nombre) => pagina.getByLabel('Secciones').getByRole('button', { name: nombre, exact: true })
const comparar = pagina.getByLabel('Comparar con')

async function medir(evento, control, datos, activar, texto = null, maximo = 15000) {
  await control.evaluate((elemento, { evento, datos, texto, maximo }) => {
    elemento.addEventListener(evento, () => {
      const inicio = performance.now()
      window.inicioMedicionKrishna = inicio
      window.finMedicionKrishna = new Promise((resolver, rechazar) => {
        const observar = () => {
          const visible = [...document.querySelectorAll(datos)].find((candidato) =>
            candidato.getClientRects().length > 0 &&
            (texto === null || candidato.querySelector('.libro-cuando')?.textContent === texto))
          if (visible) requestAnimationFrame(() => resolver(performance.now() - inicio))
          else if (performance.now() - inicio >= maximo) rechazar(new Error(`No aparecieron los datos: ${datos}`))
          else requestAnimationFrame(observar)
        }
        requestAnimationFrame(observar)
      })
    }, { capture: true, once: true })
  }, { evento, datos, texto, maximo })
  await activar()
  return pagina.evaluate(() => window.finMedicionKrishna)
}

function cargar(clientes, nombre) {
  const hijo = spawn('.venv/bin/python', [
    'herramientas/prueba_esfuerzo.py', 'usuarios', '--niveles', String(clientes),
    '--segundos', String(segundos), '--segundos-recuperacion', '1', '--pausa', '0.1', '--anio', String(anio),
    '--usuario', usuario, '--url', api, '--salida', join(directorio, `${nombre}.csv`),
  ], { stdio: ['pipe', 'inherit', 'inherit'] })
  const fin = new Promise((resolver) => hijo.once('close', resolver))
  hijo.stdin.end(`${clave}\n`)
  return fin
}

async function recorrer(clientes, nombre, guardar) {
  await menu('Inicio').click()
  await pagina.locator('.sintesis-cuerpo').waitFor({ state: 'hidden' })
  const fin = clientes > 0 ? cargar(clientes, nombre) : null
  const inicio = performance.now()
  try {
    if (fin) await pausa(2200)
    for (let vuelta = 1; vuelta <= 3; vuelta++) {
      const pruebas = [
        ['sintesis', 'click', menu('Síntesis'), '.sintesis-cuerpo', () => menu('Síntesis').click()],
        ['indice', 'click', menu('Índice'), '.indice-resumen', () => menu('Índice').click()],
        ['comparacion', 'change', comparar, '.indice-comparacion', () => comparar.selectOption(String(anio - 1))],
      ]
      for (const [accion, evento, control, datos, activar] of pruebas) {
        if (fin && performance.now() - inicio >= segundos * 1000) break
        let resultado = 'visible'
        let ms = null
        try {
          ms = await medir(evento, control, datos, activar)
          if (!Number.isFinite(ms)) throw new Error(`No se registró el inicio de ${accion}`)
          if (fin && performance.now() - inicio >= segundos * 1000) resultado = 'fuera_de_ventana'
        } catch (error) {
          resultado = String(error).includes('No aparecieron los datos') ? 'sin_datos_en_15s' : 'error_de_accion'
          console.warn(`${nombre}, ${vuelta}, ${accion}: ${String(error).split('\n')[0]}`)
        }
        if (guardar) {
          appendFileSync(salida, JSON.stringify({ etapa: nombre, clientes, vuelta, accion, ms, resultado }) + '\n')
        }
      }
    }
    console.log(`Navegador: ${nombre} completado`)
  } finally {
    if (fin && await fin !== 0) throw new Error(`Falló el generador en ${nombre}`)
  }
}

async function subirLibro(clientes, archivo) {
  await menu('Libros REM').click()
  const entrada = pagina.locator('input[type=file]')
  const fila = `.libro-fila:has(.libro-cuando:text-is(${JSON.stringify(basename(archivo))}))`
  if (await pagina.locator(fila).count() > 0) {
    throw new Error(`Ya hay una fila con el nombre ${basename(archivo)}`)
  }
  const etapa = `libro-${clientes}`
  const fin = clientes > 0 ? cargar(clientes, etapa) : null
  const registrar = (accion, ms) => {
    appendFileSync(salida, JSON.stringify({ etapa, clientes, vuelta: 1, accion, ms }) + '\n')
  }
  try {
    if (fin) await pausa(2200)
    const confirmacion = pagina.waitForResponse(
      (respuesta) => new URL(respuesta.url()).pathname === '/api/libros' &&
        respuesta.request().method() === 'POST',
      { timeout: 60000 },
    ).then(async (respuesta) => {
      if (respuesta.status() !== 201) throw new Error(`Subida: HTTP ${respuesta.status()}`)
      const ms = await pagina.evaluate(() => performance.now() - window.inicioMedicionKrishna)
      registrar('http_201', ms)
    })
    const [visible] = await Promise.all([
      medir('change', entrada, '.libro-fila', () => entrada.setInputFiles(archivo), basename(archivo), 60000),
      confirmacion,
    ])
    registrar('libro_visible', visible)
    await pagina.locator(fila).locator('.libro-estado .chip').filter({ hasText: /Listo/ }).waitFor({ timeout: 120000 })
    const ms = await pagina.evaluate(() => performance.now() - window.inicioMedicionKrishna)
    registrar('validacion', ms)
  } finally {
    if (fin && await fin !== 0) throw new Error(`Falló el generador en ${etapa}`)
  }
}

try {
  const respuesta = await pagina.request.post(new URL('/api/sesion', url).href, {
    data: { usuario, clave },
  })
  if (!respuesta.ok()) throw new Error(`Inicio de sesión: HTTP ${respuesta.status()}`)
  await pagina.goto(url)
  await menu('Inicio').waitFor()
  if (libros.length > 0) {
    if (libros.length !== niveles.length + 1) throw new Error('Usa un libro para la base y uno por escalón.')
    await subirLibro(0, libros[0])
    for (const [indice, clientes] of niveles.entries()) await subirLibro(clientes, libros[indice + 1])
  } else {
    await recorrer(0, 'calentamiento', false)
    await recorrer(0, 'base', true)
    for (const clientes of niveles) {
      await recorrer(clientes, String(clientes), true)
      await recorrer(0, `despues-${clientes}`, true)
    }
  }
} finally {
  await navegador.close()
}
