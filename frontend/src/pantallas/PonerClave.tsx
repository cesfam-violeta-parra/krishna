// La pagina que abre el enlace del correo: la persona pone su contraseña sin haber entrado.
//
// Va en dos pantallas. Primero la app de autenticacion: si toca configurarla, se escanea el
// codigo QR; si ya esta, se escribe el codigo que muestra. El servicio revisa ese codigo, y
// recien entonces se pasa a la contraseña. Asi el codigo no alcanza a cambiar mientras se
// escribe la contraseña, y nadie la cambia sin tener el telefono.
//
// Si el enlace ya no sirve —vencio, ya se uso, se pidio otro— se dice eso y nada mas. Si el
// servicio no contesta, no se sabe, y se ofrece volver a intentar.

import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import '../estilos/sesion.css'
import { RechazoDelServicio, api } from '../datos/api'
import type { EnlaceDeClave } from '../datos/tipos'
import VerificacionDelCodigo, { Esquirla } from '../partes/VerificacionDelCodigo'

// La misma regla del servicio, solo para no ofrecer «Guardar» antes de tiempo.
const LARGO_MINIMO = 10

type Estado =
  | { cual: 'revisando' }
  | { cual: 'no_sirve' }
  // El servicio no contesto: no se sabe si el enlace sirve, y decir que no confundiria.
  | { cual: 'sin_respuesta'; motivo: string }
  | { cual: 'codigo'; enlace: EnlaceDeClave }
  | { cual: 'clave'; enlace: EnlaceDeClave }
  | { cual: 'lista' }

export default function PonerClave({ token, alTerminar }: { token: string; alTerminar: () => void }) {
  const [estado, setEstado] = useState<Estado>({ cual: 'revisando' })
  const [vuelta, setVuelta] = useState(0)

  useEffect(() => {
    api
      .revisarEnlace(token)
      .then((enlace) => setEstado({ cual: 'codigo', enlace }))
      .catch((e: Error) =>
        setEstado(
          e instanceof RechazoDelServicio && e.codigo === 410
            ? { cual: 'no_sirve' }
            : { cual: 'sin_respuesta', motivo: e.message },
        ),
      )
  }, [token, vuelta])

  // El codigo de la app va en la misma verificacion que se usa al entrar, a pantalla
  // completa. Al configurar la app, arriba de las casillas va el codigo QR.
  if (estado.cual === 'codigo') {
    const enlace = estado.enlace
    return (
      <VerificacionDelCodigo
        titulo={enlace.app ? { antes: 'Configura tu', destacado: 'app' } : { antes: 'Verifica tu', destacado: 'identidad' }}
        texto={
          enlace.app
            ? 'Escanea el código con Google Authenticator y escribe los 6 dígitos.'
            : 'Escribe los 6 dígitos de Google Authenticator.'
        }
        nota="Se revisa al escribir el último."
        extra={
          enlace.app && (
            <div className="verificacion-qr">
              <img src={enlace.app.qr} alt="Código QR para configurar la app de autenticación" width={168} height={168} />
              <p>
                ¿No puedes escanearlo? Clave: <code>{enlace.app.secreto}</code>
              </p>
            </div>
          )
        }
        pie={enlace.app ? undefined : '¿Perdiste el teléfono? Pídele un enlace al administrador.'}
        exito={{ titulo: { antes: 'Código', destacado: 'verificado' }, texto: 'Ahora, tu contraseña.' }}
        alRevisar={(codigo, celebrar) =>
          api
            .confirmarCodigo(token, codigo)
            .then(celebrar)
            .then(
              () => setEstado({ cual: 'clave', enlace }),
              (e: Error) => {
                // Pudo vencer, alguien pidio otro enlace entre medio, o fue el quinto codigo
                // equivocado: ahi el enlace ya no sirve.
                if (e instanceof RechazoDelServicio && e.codigo === 410) setEstado({ cual: 'no_sirve' })
                throw e
              },
            )
        }
      />
    )
  }

  return (
    <main className="inicio-sesion">
      <div className="tarjeta-sesion">
        <Esquirla lado="arriba" />
        <Esquirla lado="abajo" />
        <img className="sesion-marca" src="icono-neon.png" alt="" width={56} height={56} />
        {estado.cual === 'revisando' && <p className="sesion-bajada">Revisando el enlace…</p>}

        {estado.cual === 'no_sirve' && (
          <>
            <h1 className="sesion-titulo">Este enlace ya no sirve</h1>
            <p className="sesion-texto">Pide otro con «¿Olvidaste tu contraseña?».</p>
            <button type="button" className="boton sesion-entrar" onClick={alTerminar}>
              Ir a iniciar sesión
            </button>
          </>
        )}

        {estado.cual === 'sin_respuesta' && (
          <>
            <h1 className="sesion-titulo">No se pudo abrir el enlace</h1>
            <p className="sesion-texto">{estado.motivo}</p>
            <button
              type="button"
              className="boton sesion-entrar"
              onClick={() => {
                setEstado({ cual: 'revisando' })
                setVuelta((antes) => antes + 1)
              }}
            >
              Volver a intentar
            </button>
          </>
        )}

        {estado.cual === 'clave' && (
          <PasoDeLaClave
            token={token}
            enlace={estado.enlace}
            alPonerla={() => setEstado({ cual: 'lista' })}
            alPedirCodigo={() => setEstado({ cual: 'codigo', enlace: estado.enlace })}
            alVencer={() => setEstado({ cual: 'no_sirve' })}
          />
        )}

        {estado.cual === 'lista' && (
          <>
            <h1 className="sesion-titulo">Contraseña guardada</h1>
            <p className="sesion-texto">Ya puedes entrar.</p>
            <button type="button" className="boton sesion-entrar" onClick={alTerminar}>
              Ir a iniciar sesión
            </button>
          </>
        )}
      </div>
    </main>
  )
}

// La segunda pantalla: la contraseña. Se escribe dos veces, porque no se ve al escribirla.
function PasoDeLaClave(props: {
  token: string
  enlace: EnlaceDeClave
  alPonerla: () => void
  alPedirCodigo: () => void
  alVencer: () => void
}) {
  const { token, enlace, alPonerla, alPedirCodigo, alVencer } = props
  const [clave, setClave] = useState('')
  const [repetida, setRepetida] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [rechazo, setRechazo] = useState<string | null>(null)

  const distintas = repetida !== '' && repetida !== clave
  const lista = clave.length >= LARGO_MINIMO && repetida === clave && !enviando

  function guardar(evento: FormEvent) {
    evento.preventDefault()
    if (!lista) return
    setEnviando(true)
    setRechazo(null)
    api
      .ponerClave(token, clave)
      .then(alPonerla)
      .catch((e: Error) => {
        if (e instanceof RechazoDelServicio && e.codigo === 410) alVencer()
        // Pasaron mas de diez minutos desde el codigo: hay que escribir otro.
        else if (e instanceof RechazoDelServicio && e.codigo === 409) alPedirCodigo()
        else setRechazo(e.message)
      })
      .finally(() => setEnviando(false))
  }

  return (
    <form className="formulario-clave" onSubmit={guardar}>
      <h1 className="sesion-titulo">
        {enlace.tipo === 'activacion' ? 'Crea tu contraseña' : 'Cambia tu contraseña'}
      </h1>
      <p className="sesion-texto">
        Usuario: <strong>{enlace.usuario}</strong>
      </p>

      {/* Para que el administrador de contraseñas del navegador la guarde junto al usuario. */}
      <input type="text" autoComplete="username" value={enlace.usuario} readOnly hidden />
      <div className="campo">
        <label htmlFor="clave-nueva">Contraseña nueva</label>
        <input
          id="clave-nueva"
          type="password"
          autoComplete="new-password"
          autoFocus
          value={clave}
          onChange={(evento) => setClave(evento.target.value)}
        />
      </div>
      <div className="campo">
        <label htmlFor="clave-repetida">Repítela</label>
        <input
          id="clave-repetida"
          type="password"
          autoComplete="new-password"
          value={repetida}
          onChange={(evento) => setRepetida(evento.target.value)}
        />
      </div>
      <p className={distintas ? 'sesion-regla sesion-regla-falla' : 'sesion-regla'}>
        {distintas ? 'Las dos no coinciden.' : `Mínimo ${LARGO_MINIMO} caracteres, sin tu usuario.`}
      </p>

      {rechazo && (
        <div className="nota nota-rechazo" role="alert">
          {rechazo}
        </div>
      )}

      <button type="submit" className="boton sesion-entrar" disabled={!lista}>
        {enviando ? 'Guardando…' : 'Guardar'}
      </button>
    </form>
  )
}
