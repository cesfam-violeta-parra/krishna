// La puerta del sistema: usuario y contraseña.
//
// Si el usuario o la contraseña no coinciden, el servicio dice lo mismo en los dos casos,
// y aqui se muestra tal cual: decir cual de los dos fallo le contaria a cualquiera que
// usuarios existen. Tras cinco intentos seguidos el usuario queda bloqueado quince
// minutos, y eso tambien lo dice el servicio.
//
// Quien olvido la contraseña se pide aqui mismo un enlace, que le llega al correo. La
// respuesta es la misma haya o no una cuenta con lo que escribio, por la misma razon.
//
// Quien configuro su app de autenticacion entra en dos pasos: con la contraseña bien, se
// pide el codigo de seis digitos que muestra la app, y se mandan los dos juntos.
//
// Entrar y pedir el enlace son dos caras de la misma tarjeta, apiladas en el mismo lugar:
// la tarjeta toma el alto de la mas larga y no cambia de tamaño al pasar de una a otra.
// El paso entre las dos es el de VidrioCortado: la cara que se va se desenfoca, los
// trozos de las esquinas se juntan al centro y, al separarse, llega la otra.

import { useEffect, useRef, useState } from 'react'
import type { FormEvent, RefObject } from 'react'
import '../estilos/sesion.css'
import { api } from '../datos/api'
import Ayuda from '../partes/Ayuda'
import CampoDeVidrio, { IconoFlecha, TituloDeVidrio } from '../partes/CampoDeVidrio'
import CitaAlAzar from '../partes/CitaAlAzar'
import VerificacionDelCodigo from '../partes/VerificacionDelCodigo'
import VidrioCortado from '../partes/VidrioCortado'
import { useCambioDelVidrio } from '../partes/useCambioDelVidrio'

type Cara = 'entrar' | 'olvido'

export default function IniciarSesion({
  alEntrar,
}: {
  alEntrar: (
    usuario: string,
    clave: string,
    codigo?: string,
    antes?: () => Promise<void>,
  ) => Promise<'adentro' | 'falta_codigo'>
}) {
  const [usuario, setUsuario] = useState('')
  const [clave, setClave] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [rechazo, setRechazo] = useState<string | null>(null)
  const [cara, setCara] = useState<Cara>('entrar')
  // Cada vez que se abre «¿Olvidaste tu contraseña?» la cara parte de nuevo, con lo que ya
  // se habia escrito en «Usuario».
  const [vueltaAlOlvido, setVueltaAlOlvido] = useState(0)
  const [pideCodigo, setPideCodigo] = useState(false)
  // La cara que se esta yendo, mientras dura el cambio: sigue a la vista hasta desaparecer.
  const [saliente, setSaliente] = useState<Cara | null>(null)
  // Al entrar al sitio, la tarjeta se proyecta como un holograma. Ningun campo toma el foco.
  const vidrio = useCambioDelVidrio('aparece')

  const tarjeta = useRef<HTMLDivElement>(null)
  const tituloEntrar = useRef<HTMLHeadingElement>(null)
  const tituloOlvido = useRef<HTMLHeadingElement>(null)

  // Al abrir, ningun campo queda con el foco: la persona elige donde escribir. El codigo no
  // lo pone en ninguno, pero algunos navegadores lo dejan en el primer campo por su cuenta
  // —Safari, al cargar, al recargar o al volver a su ventana—. Hasta que la persona toque o
  // teclee algo en la pagina, ese foco se quita; desde su primer toque, ya no se mira.
  useEffect(() => {
    const soltar = () => {
      const activo = document.activeElement
      if (activo instanceof HTMLInputElement && tarjeta.current?.contains(activo)) activo.blur()
    }
    const dejar = () => {
      window.removeEventListener('pointerdown', dejar, true)
      window.removeEventListener('keydown', dejar, true)
      document.removeEventListener('focusin', soltar, true)
      window.removeEventListener('focus', soltar)
    }
    window.addEventListener('pointerdown', dejar, true)
    window.addEventListener('keydown', dejar, true)
    document.addEventListener('focusin', soltar, true)
    window.addEventListener('focus', soltar)
    soltar()
    return dejar
  }, [])

  // Cuando la otra cara ya se ve, el foco pasa a su titulo: quien usa el teclado sigue
  // desde ahi, y ningun campo se enciende solo. Por lo mismo, al abrir la pagina no hay
  // foco en ningun campo.
  function enfocar(otra: Cara) {
    ;(otra === 'olvido' ? tituloOlvido : tituloEntrar).current?.focus()
  }

  // Lo que hace cada cara en el cambio: la que llega entra, la otra se va. Al irse al
  // codigo de la app, o al cerrarse la tarjeta para cambiar de tema, se va la que esta.
  function rolDe(esta: Cara): 'entra' | 'sale' | undefined {
    if (!vidrio.cambio) return undefined
    if (vidrio.cambio.modo === 'se-va' || vidrio.cambio.modo === 'se-cierra') return esta === cara ? 'sale' : undefined
    if (esta === cara) return 'entra'
    return esta === saliente ? 'sale' : undefined
  }

  const listo = usuario.trim() !== '' && clave !== '' && !enviando

  function entrar(evento: FormEvent) {
    evento.preventDefault()
    if (!listo) return
    setEnviando(true)
    setRechazo(null)
    alEntrar(usuario, clave)
      .then((resultado) => {
        if (resultado === 'falta_codigo') vidrio.irse(() => setPideCodigo(true))
      })
      .catch((e: Error) => {
        setRechazo(e.message)
        // La contraseña se borra; el usuario no, para no tener que escribirlo de nuevo.
        setClave('')
      })
      .finally(() => setEnviando(false))
  }

  function irA(otra: Cara) {
    if (otra === 'olvido') setVueltaAlOlvido((antes) => antes + 1)
    setSaliente(cara)
    setCara(otra)
    vidrio.cambiar({ alAparecer: () => enfocar(otra), alTerminar: () => setSaliente(null) })
  }

  if (pideCodigo) {
    return (
      <CodigoDeLaApp
        alMandar={(codigo, celebrar) => alEntrar(usuario, clave, codigo, celebrar)}
        alVolver={() => {
          setPideCodigo(false)
          setClave('')
          vidrio.llegar({ alAparecer: () => enfocar('entrar') })
        }}
      />
    )
  }

  return (
    <main className="inicio-sesion">
      <div
        ref={tarjeta}
        className="tarjeta-sesion con-vidrio"
        data-cambio={vidrio.cambio?.modo}
        data-en-curso={vidrio.enCurso || undefined}
      >
        <VidrioCortado cambio={vidrio.cambio} />

        <div className="caras">
          <form
            className="cara"
            data-activa={cara === 'entrar'}
            data-rol={rolDe('entrar')}
            inert={cara !== 'entrar'}
            onSubmit={entrar}
            aria-labelledby="titulo-entrar"
          >
            <div className="sesion-cabeza">
              <TituloDeVidrio ref={tituloEntrar} id="titulo-entrar" destacado="KRISHNA" />
              <p className="sesion-bajada">Cuadro de Mando Integral</p>
              <CitaAlAzar />
            </div>

            <div className="sesion-campos">
              <CampoDeVidrio
                id="sesion-usuario"
                etiqueta="Usuario"
                icono="persona"
                placeholder="nombre.apellido"
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                value={usuario}
                onChange={(evento) => setUsuario(evento.target.value)}
              />
              <CampoDeVidrio
                id="sesion-clave"
                etiqueta="Contraseña"
                icono="candado"
                type="password"
                autoComplete="current-password"
                value={clave}
                onChange={(evento) => setClave(evento.target.value)}
              />
              <div className="sesion-fila">
                <button type="button" className="sesion-enlace" onClick={() => irA('olvido')}>
                  ¿Olvidaste tu contraseña?
                </button>
              </div>
            </div>

            {rechazo && (
              <div className="sesion-aviso" role="alert">
                {rechazo}
              </div>
            )}

            <button type="submit" className="sesion-boton" disabled={!listo}>
              {enviando ? (
                'Entrando…'
              ) : (
                <>
                  Entrar <IconoFlecha />
                </>
              )}
            </button>

            <p className="sesion-pie">
              ¿Problemas para entrar?
              {/* Se rearma al cambiar de cara: si quedo abierta, se cierra con la cara. */}
              <Ayuda key={cara} sobre="Si no puedes entrar">
                ¿Sin contraseña? Pide un enlace a tu correo, o al administrador si no tienes correo.
              </Ayuda>
            </p>
          </form>

          <OlvideLaClave
            key={vueltaAlOlvido}
            activa={cara === 'olvido'}
            rol={rolDe('olvido')}
            titulo={tituloOlvido}
            escrito={usuario}
            alVolver={() => irA('entrar')}
          />
        </div>
      </div>
    </main>
  )
}

// El segundo paso: el codigo de la app. La contraseña ya esta escrita y se manda de nuevo
// con el, asi que volver atras la borra. Con el codigo bien, se alcanza a ver el visto
// bueno antes de entrar.
function CodigoDeLaApp({
  alMandar,
  alVolver,
}: {
  alMandar: (codigo: string, celebrar: () => Promise<void>) => Promise<unknown>
  alVolver: () => void
}) {
  return (
    <VerificacionDelCodigo
      llegaJunto
      titulo={{ antes: 'Verifica tu', destacado: 'identidad' }}
      texto="Escribe los 6 dígitos de Google Authenticator."
      nota="Se revisa al escribir el último."
      pie="¿Perdiste el teléfono? Pídele un enlace al administrador."
      exito={{ titulo: { antes: 'Acceso', destacado: 'verificado' }, texto: 'Todo listo. Entrando a KRISHNA…' }}
      alRevisar={alMandar}
      alVolver={alVolver}
    />
  )
}

// La otra cara: pedir el enlace para poner una contraseña nueva. Parte con lo que ya se
// habia escrito en «Usuario», que suele ser justo lo que hace falta.
function OlvideLaClave({
  activa,
  rol,
  titulo,
  escrito,
  alVolver,
}: {
  activa: boolean
  rol: 'entra' | 'sale' | undefined
  titulo: RefObject<HTMLHeadingElement | null>
  escrito: string
  alVolver: () => void
}) {
  const [usuario, setUsuario] = useState(escrito)
  const [enviando, setEnviando] = useState(false)
  const [pedido, setPedido] = useState(false)
  const [rechazo, setRechazo] = useState<string | null>(null)

  function pedir(evento: FormEvent) {
    evento.preventDefault()
    if (usuario.trim() === '' || enviando) return
    setEnviando(true)
    setRechazo(null)
    api
      .pedirEnlace(usuario.trim())
      .then(() => setPedido(true))
      .catch((e: Error) => setRechazo(e.message))
      .finally(() => setEnviando(false))
  }

  return (
    <form
      className="cara"
      data-activa={activa}
      data-rol={rol}
      inert={!activa}
      onSubmit={pedir}
      aria-labelledby="titulo-olvido"
    >
      <div className="sesion-cabeza">
        <TituloDeVidrio ref={titulo} id="titulo-olvido" destacado="¿Olvidaste tu contraseña?" />
        <p className="sesion-bajada">Te llega al correo un enlace para poner otra.</p>
      </div>

      <div className="sesion-campos">
        {pedido ? (
          <div className="sesion-aviso sesion-aviso-hecho" role="status">
            Si la cuenta existe, te llegará un enlace al correo. Vence en una hora. Si no llega, pídeselo al administrador.
          </div>
        ) : (
          <CampoDeVidrio
            id="olvido-usuario"
            etiqueta="Usuario o correo"
            icono="sobre"
            placeholder="nombre.apellido o correo"
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            value={usuario}
            onChange={(evento) => setUsuario(evento.target.value)}
          />
        )}
      </div>

      {rechazo && (
        <div className="sesion-aviso" role="alert">
          {rechazo}
        </div>
      )}

      {pedido ? (
        // Ya pedido, lo que queda es volver: va en el boton principal, y el pie sobra.
        <button type="button" className="sesion-boton" onClick={alVolver}>
          Volver a entrar <IconoFlecha />
        </button>
      ) : (
        <>
          <button type="submit" className="sesion-boton" disabled={usuario.trim() === '' || enviando}>
            {enviando ? (
              'Mandando…'
            ) : (
              <>
                Mandar enlace <IconoFlecha />
              </>
            )}
          </button>
          <p className="sesion-pie">
            ¿La recordaste?{' '}
            <button type="button" className="sesion-enlace sesion-enlace-fuerte" onClick={alVolver}>
              Inicia sesión
            </button>
          </p>
        </>
      )}
    </form>
  )
}

// Cuando el servicio no contesta no se sabe si hay sesion: se dice eso, y no se muestra
// el inicio de sesion, que haria creer que el problema es la contraseña.
export function SinServicio({ motivo, alReintentar }: { motivo: string; alReintentar: () => void }) {
  const vidrio = useCambioDelVidrio('aparece')
  return (
    <main className="inicio-sesion">
      <div className="tarjeta-sesion con-vidrio" data-cambio={vidrio.cambio?.modo} data-en-curso={vidrio.enCurso || undefined}>
        <VidrioCortado cambio={vidrio.cambio} />
        <div className="cara">
          <div className="sesion-cabeza">
            <TituloDeVidrio antes="KRISHNA no" destacado="responde" />
            <p className="sesion-bajada">{motivo}</p>
          </div>
          <button type="button" className="sesion-boton" onClick={alReintentar}>
            Volver a intentar
          </button>
        </div>
      </div>
    </main>
  )
}
