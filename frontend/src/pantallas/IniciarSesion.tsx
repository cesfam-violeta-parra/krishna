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

import { useState } from 'react'
import type { FormEvent } from 'react'
import '../estilos/sesion.css'
import { api } from '../datos/api'
import Ayuda, { Parrafo } from '../partes/Ayuda'
import VerificacionDelCodigo, { Esquirla } from '../partes/VerificacionDelCodigo'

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
        alMandar={(codigo, celebrar) => alEntrar(usuario, clave, codigo, celebrar)}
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
        <Esquirla lado="arriba" />
        <Esquirla lado="abajo" />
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
        <Esquirla lado="arriba" />
        <Esquirla lado="abajo" />
        <img className="sesion-marca" src="icono-neon.png" alt="" width={56} height={56} />
        <h1 className="sesion-titulo">¿Olvidaste tu contraseña?</h1>

        {pedido ? (
          <div className="nota" role="status">
            Si la cuenta existe, te llegará un enlace al correo. Vence en una hora.
          </div>
        ) : (
          <>
            <p className="sesion-texto">Escribe tu usuario o tu correo.</p>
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
              {enviando ? 'Mandando…' : 'Mandar enlace'}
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
        <Esquirla lado="arriba" />
        <Esquirla lado="abajo" />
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
