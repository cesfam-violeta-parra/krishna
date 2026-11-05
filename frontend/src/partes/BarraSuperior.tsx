// La barra de arriba, la unica navegacion de la aplicacion. A la izquierda el logotipo, que
// lleva al inicio; al centro una pastilla con las secciones que el rol puede ver; a la
// derecha el buscador de indicadores y el menu de la persona que entro. Va pegada arriba
// al hacer scroll, para cambiar de seccion desde cualquier parte de una pantalla larga.
//
// Las secciones del dia a dia van a la vista; las que se usan de vez en cuando —metas,
// poblacion, plantillas, auditoria— van en «Más», que muestra el nombre de la que este
// abierta. Antes habia ademas un panel a la izquierda con el arbol de los indicadores:
// con esta barra solo repetia lo mismo, y el recorrido de familias, indicadores y meses
// lo hacen las pantallas de Indicadores, con sus migas.

import { useEffect, useRef, useState } from 'react'
import { api } from '../datos/api'
import { useSesionActual } from '../datos/sesion'
import type { IndicadorDelCatalogo, Permiso } from '../datos/tipos'
import type { Vista } from '../navegacion/rutas'
import { Icono } from './Icono'
import type { NombreIcono } from './Icono'
import '../estilos/barra.css'

type Seccion = { vista: Vista; texto: string; icono: NombreIcono; permiso?: Permiso }

const PRINCIPALES: Seccion[] = [
  { vista: 'inicio', texto: 'Inicio', icono: 'inicio' },
  { vista: 'sintesis', texto: 'Síntesis', icono: 'sintesis', permiso: 'ver_sintesis' },
  { vista: 'indicadores', texto: 'Indicadores', icono: 'indicadores' },
  { vista: 'indice', texto: 'Índice', icono: 'indice', permiso: 'ver_indice' },
  { vista: 'carga', texto: 'Libros REM', icono: 'subir', permiso: 'manejar_libros' },
  { vista: 'compromisos', texto: 'Compromisos', icono: 'compromiso', permiso: 'ver_compromisos' },
]

const OTRAS: Seccion[] = [
  { vista: 'metas', texto: 'Metas', icono: 'meta' },
  { vista: 'poblacion', texto: 'Población', icono: 'poblacion' },
  { vista: 'plantillas', texto: 'Plantillas', icono: 'plantilla' },
  { vista: 'auditoria', texto: 'Auditoría', icono: 'auditoria', permiso: 'ver_auditoria' },
]

// Los pisos del recorrido de un indicador son parte de «Indicadores».
const DE_INDICADORES: Vista[] = ['indicadores', 'familia', 'indicador', 'mes']

// Un menu que se cierra con Escape o con un clic en cualquier otra parte.
function useSeCierraAfuera(abierto: boolean, poner: (abierto: boolean) => void) {
  const caja = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!abierto) return
    function fuera(evento: PointerEvent) {
      if (!caja.current?.contains(evento.target as Node)) poner(false)
    }
    function tecla(evento: KeyboardEvent) {
      if (evento.key === 'Escape') poner(false)
    }
    window.addEventListener('pointerdown', fuera)
    window.addEventListener('keydown', tecla)
    return () => {
      window.removeEventListener('pointerdown', fuera)
      window.removeEventListener('keydown', tecla)
    }
  }, [abierto, poner])
  return caja
}

export default function BarraSuperior({
  vista,
  alIr,
  librosPorProcesar,
  catalogo,
  alAbrirIndicador,
}: {
  vista: Vista
  alIr: (vista: Vista) => void
  librosPorProcesar: number
  catalogo: IndicadorDelCatalogo[]
  alAbrirIndicador: (codigo: string) => void
}) {
  const { sesion } = useSesionActual()
  const puede = (s: Seccion) => s.permiso === undefined || sesion.permisos.includes(s.permiso)
  const principales = PRINCIPALES.filter(puede)
  const otras = OTRAS.filter(puede)
  const actual = DE_INDICADORES.includes(vista) ? 'indicadores' : vista
  const otraAbierta = otras.find((s) => s.vista === actual)

  const [menu, setMenu] = useState(false)
  const caja = useSeCierraAfuera(menu, setMenu)

  // Cambiar de seccion parte arriba de la pantalla nueva: si no, se abriria a la altura
  // donde iba la anterior.
  function ir(destino: Vista) {
    setMenu(false)
    window.scrollTo({ top: 0 })
    alIr(destino)
  }

  return (
    <div className="barra">
      <button type="button" className="barra-marca" onClick={() => ir('inicio')} title="Ir al inicio">
        <img className="barra-logo" src="logo-neon.png" alt="KRISHNA" width={104} height={36} />
        <img className="barra-icono" src="icono-neon.png" alt="KRISHNA" width={34} height={34} />
      </button>

      <nav className="barra-pastilla" aria-label="Secciones">
        {principales.map((s) => (
          <button
            key={s.vista}
            type="button"
            className="barra-seccion"
            aria-current={actual === s.vista ? 'page' : undefined}
            onClick={() => ir(s.vista)}
          >
            <Icono nombre={s.icono} />
            <span>{s.texto}</span>
            {s.vista === 'carga' && librosPorProcesar > 0 && (
              <span className="barra-cuenta" title={`${librosPorProcesar} por procesar`}>
                {librosPorProcesar}
              </span>
            )}
          </button>
        ))}

        {otras.length > 0 && (
          <div className="barra-mas" ref={caja}>
            <button
              type="button"
              className="barra-seccion"
              aria-current={otraAbierta ? 'page' : undefined}
              aria-expanded={menu}
              aria-haspopup="menu"
              onClick={() => setMenu((abierto) => !abierto)}
            >
              <Icono nombre={otraAbierta?.icono ?? 'mas'} />
              <span>{otraAbierta?.texto ?? 'Más'}</span>
              <span className="barra-flecha" aria-hidden="true">
                ▾
              </span>
            </button>
            {menu && (
              <div className="barra-menu" role="menu">
                {otras.map((s) => (
                  <button
                    key={s.vista}
                    type="button"
                    role="menuitem"
                    aria-current={actual === s.vista ? 'page' : undefined}
                    onClick={() => ir(s.vista)}
                  >
                    <Icono nombre={s.icono} />
                    {s.texto}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </nav>

      <div className="barra-acciones">
        <Buscador
          catalogo={catalogo}
          alAbrir={(codigo) => {
            window.scrollTo({ top: 0 })
            alAbrirIndicador(codigo)
          }}
        />
        <MenuDeUsuario />
      </div>
    </div>
  )
}

// Para buscar sin que importen las mayusculas ni las tildes.
function normalizar(texto: string) {
  return texto.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
}

// El buscador de indicadores, por codigo o por nombre. La tecla «/» lo abre desde
// cualquier parte, salvo mientras se escribe en otro campo; las flechas recorren lo
// encontrado y Enter abre el marcado.
function Buscador({ catalogo, alAbrir }: { catalogo: IndicadorDelCatalogo[]; alAbrir: (codigo: string) => void }) {
  const [abierto, setAbierto] = useState(false)
  const [texto, setTexto] = useState('')
  const [marcado, setMarcado] = useState(0)
  const campo = useRef<HTMLInputElement>(null)
  const caja = useSeCierraAfuera(abierto, setAbierto)

  useEffect(() => {
    function tecla(evento: KeyboardEvent) {
      const donde = evento.target as HTMLElement | null
      if (evento.key !== '/' || donde?.closest('input, textarea, select, [contenteditable="true"]')) return
      evento.preventDefault()
      setAbierto(true)
    }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  }, [])

  useEffect(() => {
    if (abierto) campo.current?.focus()
  }, [abierto])

  const buscado = normalizar(texto.trim())
  const encontrados = (
    buscado === '' ? catalogo : catalogo.filter((i) => normalizar(`${i.codigo} ${i.enunciado}`).includes(buscado))
  ).slice(0, 8)

  function abrir(codigo: string) {
    setAbierto(false)
    setTexto('')
    setMarcado(0)
    alAbrir(codigo)
  }

  return (
    <div className="barra-buscador" ref={caja}>
      <button
        type="button"
        className="barra-boton"
        aria-expanded={abierto}
        aria-haspopup="dialog"
        onClick={() => setAbierto((antes) => !antes)}
        title="Buscar indicador (tecla /)"
      >
        <Icono nombre="buscar" />
        <span className="barra-boton-texto">Buscar</span>
        <kbd aria-hidden="true">/</kbd>
      </button>
      {abierto && (
        <div className="barra-busqueda" role="dialog" aria-label="Buscar indicador">
          <input
            ref={campo}
            type="search"
            placeholder="Código o nombre del indicador"
            aria-label="Buscar indicador"
            aria-controls="barra-resultados"
            value={texto}
            onChange={(evento) => {
              setTexto(evento.target.value)
              setMarcado(0)
            }}
            onKeyDown={(evento) => {
              if (evento.key === 'ArrowDown') {
                evento.preventDefault()
                setMarcado((n) => Math.min(n + 1, encontrados.length - 1))
              } else if (evento.key === 'ArrowUp') {
                evento.preventDefault()
                setMarcado((n) => Math.max(n - 1, 0))
              } else if (evento.key === 'Enter' && encontrados[marcado]) {
                evento.preventDefault()
                abrir(encontrados[marcado].codigo)
              }
            }}
          />
          <ul id="barra-resultados" role="listbox" aria-label="Indicadores encontrados">
            {encontrados.map((i, n) => (
              <li key={i.codigo} role="option" aria-selected={n === marcado}>
                <button type="button" onClick={() => abrir(i.codigo)} onMouseEnter={() => setMarcado(n)}>
                  <strong>{i.codigo}</strong>
                  <span>{i.enunciado}</span>
                </button>
              </li>
            ))}
            {encontrados.length === 0 && <li className="barra-sin">Ningún indicador calza con eso.</li>}
          </ul>
        </div>
      )}
    </div>
  )
}

function iniciales(nombre: string) {
  return nombre
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((parte) => parte[0].toUpperCase())
    .join('')
}

type Clave = { cual: 'cerrada' } | { cual: 'preguntando' } | { cual: 'mandando' } | { cual: 'mandada'; correo: string } | { cual: 'rechazada'; motivo: string }

// El menu de la persona que entro: quien es y con que rol, cambiar su contraseña y salir.
// La contraseña no se cambia aqui mismo: se pide un enlace, que llega al correo, y la
// nueva se pone ahi. Tener la sesion abierta no basta, porque puede ser un computador que
// otro dejo abierto.
function MenuDeUsuario() {
  const { sesion, salir } = useSesionActual()
  const [abierto, setAbierto] = useState(false)
  const [clave, setClave] = useState<Clave>({ cual: 'cerrada' })
  const caja = useSeCierraAfuera(abierto, setAbierto)
  // Quien ve solo lo de su unidad la lleva al lado del rol: dice por que ve lo que ve.
  const rol = sesion.unidad ? `${sesion.nombre_del_rol} · ${sesion.unidad}` : sesion.nombre_del_rol

  function mandar() {
    setClave({ cual: 'mandando' })
    api
      .cambiarMiClave()
      .then((respuesta) => setClave({ cual: 'mandada', correo: respuesta.correo }))
      .catch((e: Error) => setClave({ cual: 'rechazada', motivo: e.message }))
  }

  return (
    <div className="barra-usuario" ref={caja}>
      <button
        type="button"
        className="barra-avatar"
        aria-expanded={abierto}
        aria-haspopup="menu"
        aria-label={`${sesion.nombre} · ${rol}`}
        title={`${sesion.nombre} · ${rol}`}
        onClick={() => {
          setAbierto((antes) => !antes)
          if (clave.cual !== 'mandada') setClave({ cual: 'cerrada' })
        }}
      >
        {iniciales(sesion.nombre)}
      </button>
      {abierto && (
        <div className="barra-menu barra-menu-usuario" role="menu">
          <div className="barra-quien">
            <strong>{sesion.nombre}</strong>
            <span>{rol}</span>
          </div>

          {clave.cual === 'cerrada' ? (
            <button type="button" role="menuitem" onClick={() => setClave({ cual: 'preguntando' })}>
              <Icono nombre="llave" />
              Cambiar mi contraseña
            </button>
          ) : (
            <div className="barra-clave">
              {sesion.correo === null ? (
                <p>No tienes correo registrado. Pídeselo al administrador.</p>
              ) : clave.cual === 'mandada' ? (
                <p>
                  Listo. Revisa <strong>{clave.correo}</strong>.
                </p>
              ) : (
                <>
                  <p>
                    Te mandaremos un enlace a <strong>{sesion.correo}</strong>.
                  </p>
                  {clave.cual === 'rechazada' && <p className="barra-error">{clave.motivo}</p>}
                  <div className="barra-clave-botones">
                    <button type="button" className="boton-suave" onClick={() => setClave({ cual: 'cerrada' })}>
                      Cancelar
                    </button>
                    <button type="button" className="boton" disabled={clave.cual === 'mandando'} onClick={mandar}>
                      {clave.cual === 'mandando' ? 'Mandando…' : 'Mandar enlace'}
                    </button>
                  </div>
                </>
              )}
            </div>
          )}

          <button type="button" role="menuitem" onClick={salir}>
            <Icono nombre="salir" />
            Cerrar sesión
          </button>
        </div>
      )}
    </div>
  )
}
