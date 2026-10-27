// La puerta del sistema: usuario y contraseña.
//
// Si el usuario o la contraseña no coinciden, el servicio dice lo mismo en los dos casos,
// y aqui se muestra tal cual: decir cual de los dos fallo le contaria a cualquiera que
// usuarios existen. Tras cinco intentos seguidos el usuario queda bloqueado quince
// minutos, y eso tambien lo dice el servicio.

import { useState } from 'react'
import type { FormEvent } from 'react'
import '../estilos/sesion.css'
import Ayuda, { Parrafo } from '../partes/Ayuda'

export default function IniciarSesion({ alEntrar }: { alEntrar: (usuario: string, clave: string) => Promise<void> }) {
  const [usuario, setUsuario] = useState('')
  const [clave, setClave] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [rechazo, setRechazo] = useState<string | null>(null)

  const listo = usuario.trim() !== '' && clave !== '' && !enviando

  function entrar(evento: FormEvent) {
    evento.preventDefault()
    if (!listo) return
    setEnviando(true)
    setRechazo(null)
    alEntrar(usuario, clave)
      .catch((e: Error) => {
        setRechazo(e.message)
        // La contraseña se borra; el usuario no, para no tener que escribirlo de nuevo.
        setClave('')
      })
      .finally(() => setEnviando(false))
  }

  return (
    <main className="inicio-sesion">
      <form className="tarjeta-sesion" onSubmit={entrar}>
        <img className="sesion-marca" src="/icono-neon.png" alt="" width={56} height={56} />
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
        <p className="sesion-ayuda">
          ¿Problemas para entrar?
          <Ayuda sobre="Si no puedes entrar">
            <Parrafo>Si olvidaste la contraseña, pídele al administrador del sistema que te asigne una nueva.</Parrafo>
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

// Cuando el servicio no contesta no se sabe si hay sesion: se dice eso, y no se muestra
// el inicio de sesion, que haria creer que el problema es la contraseña.
export function SinServicio({ motivo, alReintentar }: { motivo: string; alReintentar: () => void }) {
  return (
    <main className="inicio-sesion">
      <div className="tarjeta-sesion">
        <img className="sesion-marca" src="/icono-neon.png" alt="" width={56} height={56} />
        <h1 className="sesion-titulo">KRISHNA no responde</h1>
        <p className="sesion-bajada">{motivo}</p>
        <button type="button" className="boton sesion-entrar" onClick={alReintentar}>
          Volver a intentar
        </button>
      </div>
    </main>
  )
}
