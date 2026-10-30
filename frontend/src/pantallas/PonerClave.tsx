// La pagina que abre el enlace del correo: la persona pone su contraseña sin haber entrado.
//
// Primero se pregunta de quien es el enlace, para saludarla por su nombre y decirle su
// usuario, que con el primer enlace todavia no conoce. Si el enlace ya no sirve —vencio,
// ya se uso, se pidio otro— se dice eso y nada mas: no hay formulario que llenar en vano.
// Si el servicio no contesta, no se sabe, y se ofrece volver a intentar.
//
// La contraseña se escribe dos veces, porque no se ve al escribirla. Las reglas son las del
// servicio: si no se cumplen, el servicio dice por que, y el enlace sigue sirviendo.
//
// En la misma tarjeta va la app de autenticacion. Si toca configurarla, se muestra el
// codigo QR para escanearla; si ya esta, se pide el codigo que muestra. En los dos casos
// la contraseña se guarda solo con un codigo que coincide: asi se sabe que la app quedo
// bien antes de que la persona dependa de ella para entrar.

import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import '../estilos/sesion.css'
import { RechazoDelServicio, api } from '../datos/api'
import type { EnlaceDeClave } from '../datos/tipos'

// La misma regla del servicio, solo para no ofrecer «Guardar» antes de tiempo.
const LARGO_MINIMO = 10

type Estado =
  | { cual: 'revisando' }
  | { cual: 'no_sirve' }
  // El servicio no contesto: no se sabe si el enlace sirve, y decir que no confundiria.
  | { cual: 'sin_respuesta'; motivo: string }
  | { cual: 'pidiendo'; enlace: EnlaceDeClave }
  | { cual: 'lista'; usuario: string }

export default function PonerClave({ token, alTerminar }: { token: string; alTerminar: () => void }) {
  const [estado, setEstado] = useState<Estado>({ cual: 'revisando' })
  const [vuelta, setVuelta] = useState(0)

  useEffect(() => {
    api
      .revisarEnlace(token)
      .then((enlace) => setEstado({ cual: 'pidiendo', enlace }))
      .catch((e: Error) =>
        setEstado(
          e instanceof RechazoDelServicio && e.codigo === 410
            ? { cual: 'no_sirve' }
            : { cual: 'sin_respuesta', motivo: e.message },
        ),
      )
  }, [token, vuelta])

  return (
    <main className="inicio-sesion">
      <div className="tarjeta-sesion">
        <img className="sesion-marca" src="icono-neon.png" alt="" width={56} height={56} />
        {estado.cual === 'revisando' && <p className="sesion-bajada">Revisando el enlace…</p>}

        {estado.cual === 'no_sirve' && (
          <>
            <h1 className="sesion-titulo">Este enlace ya no sirve</h1>
            <p className="sesion-texto">
              Puede que haya vencido, que ya se haya usado, o que se haya pedido uno más nuevo. Pide otro con
              «¿Olvidaste tu contraseña?».
            </p>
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

        {estado.cual === 'pidiendo' && (
          <Formulario
            token={token}
            enlace={estado.enlace}
            alPonerla={(usuario) => setEstado({ cual: 'lista', usuario })}
            alVencer={() => setEstado({ cual: 'no_sirve' })}
          />
        )}

        {estado.cual === 'lista' && (
          <>
            <h1 className="sesion-titulo">Contraseña guardada</h1>
            <p className="sesion-texto">
              Ya puedes entrar con tu usuario <strong>{estado.usuario}</strong>, la contraseña que acabas de poner y el
              código que muestra tu app. El código que acabas de usar ya no sirve: espera el siguiente.
            </p>
            <button type="button" className="boton sesion-entrar" onClick={alTerminar}>
              Ir a iniciar sesión
            </button>
          </>
        )}
      </div>
    </main>
  )
}

function Formulario(props: {
  token: string
  enlace: EnlaceDeClave
  alPonerla: (usuario: string) => void
  alVencer: () => void
}) {
  const { token, enlace, alPonerla, alVencer } = props
  const [clave, setClave] = useState('')
  const [repetida, setRepetida] = useState('')
  const [codigo, setCodigo] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [rechazo, setRechazo] = useState<string | null>(null)

  const distintas = repetida !== '' && repetida !== clave
  const conCodigo = codigo.replace(/\s/g, '').length === 6
  const lista = clave.length >= LARGO_MINIMO && repetida === clave && conCodigo && !enviando

  function guardar(evento: FormEvent) {
    evento.preventDefault()
    if (!lista) return
    setEnviando(true)
    setRechazo(null)
    api
      .ponerClave(token, clave, codigo)
      .then((respuesta) => alPonerla(respuesta.usuario))
      .catch((e: Error) => {
        // Pudo vencer mientras la escribia, alguien pidio otro enlace entre medio, o se
        // equivoco el codigo demasiadas veces.
        if (e instanceof RechazoDelServicio && e.codigo === 410) alVencer()
        else {
          setRechazo(e.message)
          // El codigo de la app cambia cada treinta segundos: el que fallo no sirve de nuevo.
          setCodigo('')
        }
      })
      .finally(() => setEnviando(false))
  }

  return (
    <form className="formulario-clave" onSubmit={guardar}>
      <h1 className="sesion-titulo">
        {enlace.tipo === 'activacion' ? 'Crea tu contraseña' : 'Cambia tu contraseña'}
      </h1>
      <p className="sesion-texto">
        Hola, {enlace.nombre}. Tu usuario es <strong>{enlace.usuario}</strong>.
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
        {distintas ? 'Las dos no coinciden.' : `Al menos ${LARGO_MINIMO} caracteres, y que no contenga tu usuario.`}
      </p>

      <section className="app-autenticacion" aria-labelledby="titulo-app">
        <h2 id="titulo-app" className="app-titulo">
          La app de autenticación
        </h2>
        {enlace.app ? (
          <>
            <p className="sesion-texto">
              Para entrar vas a necesitar, además de la contraseña, el código de una app en tu teléfono, como Google
              Authenticator o Microsoft Authenticator. Ábrela, agrega una cuenta y escanea este código:
            </p>
            <img
              className="codigo-qr"
              src={enlace.app.qr}
              alt="Código QR para configurar la app de autenticación"
              width={200}
              height={200}
            />
            <p className="sesion-regla">
              Si no puedes escanearlo, escribe esta clave en la app: <code className="secreto-app">{enlace.app.secreto}</code>
            </p>
          </>
        ) : (
          <p className="sesion-texto">
            Escribe el código de 6 dígitos que muestra tu app de autenticación para KRISHNA. Si perdiste el teléfono,
            pídele al administrador del sistema un enlace nuevo.
          </p>
        )}
        <div className="campo">
          <label htmlFor="clave-codigo">Código de la app</label>
          <input
            id="clave-codigo"
            className="campo-codigo"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={7}
            value={codigo}
            onChange={(evento) => setCodigo(evento.target.value)}
          />
        </div>
      </section>

      {rechazo && (
        <div className="nota nota-rechazo" role="alert">
          {rechazo}
        </div>
      )}

      <button type="submit" className="boton sesion-entrar" disabled={!lista}>
        {enviando ? 'Guardando…' : 'Guardar la contraseña'}
      </button>
    </form>
  )
}
