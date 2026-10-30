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
// Quien configuro su app de autenticacion entra en dos pasos: con la contraseña bien, la
// tarjeta pide el codigo de seis digitos que muestra la app, y manda los dos juntos.

import { useState } from 'react'
import type { FormEvent } from 'react'
import '../estilos/sesion.css'
import { api } from '../datos/api'
import Ayuda, { Parrafo } from '../partes/Ayuda'

export default function IniciarSesion({
  alEntrar,
}: {
  alEntrar: (usuario: string, clave: string, codigo?: string) => Promise<'adentro' | 'falta_codigo'>
}) {
  const [usuario, setUsuario] = useState('')
  const [clave, setClave] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [rechazo, setRechazo] = useState<string | null>(null)
  const [olvido, setOlvido] = useState(false)
  const [pideCodigo, setPideCodigo] = useState(false)

  const listo = usuario.trim() !== '' && clave !== '' && !enviando

  function entrar(evento: FormEvent) {
    evento.preventDefault()
    if (!listo) return
    setEnviando(true)
    setRechazo(null)
    alEntrar(usuario, clave)
      .then((resultado) => {
        if (resultado === 'falta_codigo') setPideCodigo(true)
      })
      .catch((e: Error) => {
        setRechazo(e.message)
        // La contraseña se borra; el usuario no, para no tener que escribirlo de nuevo.
        setClave('')
      })
      .finally(() => setEnviando(false))
  }

  if (olvido) return <OlvideLaClave escrito={usuario} alVolver={() => setOlvido(false)} />
  if (pideCodigo) {
    return (
      <CodigoDeLaApp
        alMandar={(codigo) => alEntrar(usuario, clave, codigo)}
        alVolver={() => {
          setPideCodigo(false)
          setClave('')
        }}
      />
    )
  }

  return (
    <main className="inicio-sesion">
      <form className="tarjeta-sesion" onSubmit={entrar}>
        <img className="sesion-marca" src="icono-neon.png" alt="" width={56} height={56} />
        <h1 className="sesion-titulo">KRISHNA</h1>
        <p className="sesion-bajada">Plataforma de Gobernanza de Indicadores para la APS</p>

        <div className="campo">
          <label htmlFor="sesion-usuario">Usuario</label>
          <input
            id="sesion-usuario"
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            autoFocus
            value={usuario}
            onChange={(evento) => setUsuario(evento.target.value)}
          />
        </div>
        <div className="campo">
          <label htmlFor="sesion-clave">Contraseña</label>
          <input
            id="sesion-clave"
            type="password"
            autoComplete="current-password"
            value={clave}
            onChange={(evento) => setClave(evento.target.value)}
          />
        </div>

        {rechazo && (
          <div className="nota nota-rechazo" role="alert">
            {rechazo}
          </div>
        )}

        <button type="submit" className="boton sesion-entrar" disabled={!listo}>
          {enviando ? 'Entrando…' : 'Entrar'}
        </button>
        <button type="button" className="boton-texto sesion-olvido" onClick={() => setOlvido(true)}>
          ¿Olvidaste tu contraseña?
        </button>
        <p className="sesion-ayuda">
          ¿Problemas para entrar?
          <Ayuda sobre="Si no puedes entrar">
            <Parrafo>
              Si olvidaste la contraseña, usa «¿Olvidaste tu contraseña?»: te llega a tu correo un enlace para poner
              una nueva. Si no tienes correo registrado, pídele un enlace al administrador del sistema.
            </Parrafo>
            <Parrafo>
              Después de cinco intentos fallidos seguidos, la cuenta se bloquea quince minutos. Pasado ese tiempo se
              puede volver a intentar.
            </Parrafo>
          </Ayuda>
        </p>
      </form>
    </main>
  )
}

// El segundo paso: el codigo de la app. La contraseña ya esta escrita y se manda de nuevo
// con el, asi que volver atras la borra.
function CodigoDeLaApp({
  alMandar,
  alVolver,
}: {
  alMandar: (codigo: string) => Promise<unknown>
  alVolver: () => void
}) {
  const [codigo, setCodigo] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [rechazo, setRechazo] = useState<string | null>(null)

  const listo = codigo.replace(/\s/g, '').length === 6 && !enviando

  function mandar(evento: FormEvent) {
    evento.preventDefault()
    if (!listo) return
    setEnviando(true)
    setRechazo(null)
    alMandar(codigo)
      .catch((e: Error) => {
        setRechazo(e.message)
        setCodigo('')
      })
      .finally(() => setEnviando(false))
  }

  return (
    <main className="inicio-sesion">
      <form className="tarjeta-sesion" onSubmit={mandar}>
        <img className="sesion-marca" src="icono-neon.png" alt="" width={56} height={56} />
        <h1 className="sesion-titulo">Código de la app</h1>
        <p className="sesion-texto">
          Abre tu app de autenticación, como Google Authenticator, y escribe el código de 6 dígitos que muestra para
          KRISHNA.
        </p>
        <div className="campo">
          <label htmlFor="sesion-codigo">Código</label>
          <input
            id="sesion-codigo"
            className="campo-codigo"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={7}
            autoFocus
            value={codigo}
            onChange={(evento) => setCodigo(evento.target.value)}
          />
        </div>
        {rechazo && (
          <div className="nota nota-rechazo" role="alert">
            {rechazo}
          </div>
        )}
        <button type="submit" className="boton sesion-entrar" disabled={!listo}>
          {enviando ? 'Entrando…' : 'Entrar'}
        </button>
        <button type="button" className="boton-texto sesion-olvido" onClick={alVolver}>
          Volver
        </button>
        <p className="sesion-ayuda">
          ¿Perdiste el teléfono?
          <Ayuda sobre="Si perdiste el teléfono">
            <Parrafo>
              Pídele al administrador del sistema un enlace nuevo. Con él pones una contraseña nueva y configuras la app
              en el teléfono que tengas ahora.
            </Parrafo>
          </Ayuda>
        </p>
      </form>
    </main>
  )
}

// Pedir el enlace para poner una contraseña nueva. Parte con lo que ya se habia escrito en
// «Usuario», que suele ser justo lo que hace falta.
function OlvideLaClave({ escrito, alVolver }: { escrito: string; alVolver: () => void }) {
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
    <main className="inicio-sesion">
      <form className="tarjeta-sesion" onSubmit={pedir}>
        <img className="sesion-marca" src="icono-neon.png" alt="" width={56} height={56} />
        <h1 className="sesion-titulo">¿Olvidaste tu contraseña?</h1>

        {pedido ? (
          <div className="nota" role="status">
            Si hay una cuenta con ese usuario o ese correo, en unos minutos le llega un enlace para poner una contraseña
            nueva. Sirve una sola vez y vence en una hora. Si no llega, revisa la carpeta de spam, o pídele un enlace al
            administrador del sistema.
          </div>
        ) : (
          <>
            <p className="sesion-texto">
              Escribe tu usuario o tu correo. Si hay una cuenta, te mandamos un enlace para poner una contraseña nueva.
            </p>
            <div className="campo">
              <label htmlFor="olvido-usuario">Usuario o correo</label>
              <input
                id="olvido-usuario"
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                autoFocus
                value={usuario}
                onChange={(evento) => setUsuario(evento.target.value)}
              />
            </div>
            {rechazo && (
              <div className="nota nota-rechazo" role="alert">
                {rechazo}
              </div>
            )}
            <button type="submit" className="boton sesion-entrar" disabled={usuario.trim() === '' || enviando}>
              {enviando ? 'Mandando…' : 'Mandar el enlace'}
            </button>
          </>
        )}

        <button type="button" className="boton-texto sesion-olvido" onClick={alVolver}>
          Volver a iniciar sesión
        </button>
      </form>
    </main>
  )
}

// Cuando el servicio no contesta no se sabe si hay sesion: se dice eso, y no se muestra
// el inicio de sesion, que haria creer que el problema es la contraseña.
export function SinServicio({ motivo, alReintentar }: { motivo: string; alReintentar: () => void }) {
  return (
    <main className="inicio-sesion">
      <div className="tarjeta-sesion">
        <img className="sesion-marca" src="icono-neon.png" alt="" width={56} height={56} />
        <h1 className="sesion-titulo">KRISHNA no responde</h1>
        <p className="sesion-bajada">{motivo}</p>
        <button type="button" className="boton sesion-entrar" onClick={alReintentar}>
          Volver a intentar
        </button>
      </div>
    </main>
  )
}
