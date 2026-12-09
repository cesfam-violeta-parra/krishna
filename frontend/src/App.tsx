// El armazon. Primero la puerta: sin sesion se muestra el inicio de sesion, y nada mas
// se pide al servicio. Adentro, arriba la barra con las secciones, el buscador y la
// persona, y debajo la pantalla que diga la ruta, a todo el ancho. Cada piso del
// recorrido vive en pantallas/ y trae su propio encabezado.

import { useCallback, useEffect, useState } from 'react'
import { MESES } from './formatos'
import { SesionActual } from './datos/sesion'
import type { Permiso, Sesion } from './datos/tipos'
import { useEstablecimientos } from './datos/useEstablecimientos'
import { useEstadoDelCorte } from './datos/useEstadoDelCorte'
import { useProyeccion } from './datos/useProyeccion'
import { useLibros } from './datos/useLibros'
import { useCatalogo, useFicha, useMeses } from './datos/useMediciones'
import { tokenDeClave } from './navegacion/rutas'
import type { Vista } from './navegacion/rutas'
import { useNavegacion } from './navegacion/useNavegacion'
import { useSesion } from './datos/useSesion'
import AccionesDelMes from './partes/AccionesDelMes'
import BarraSuperior from './partes/BarraSuperior'
import BarreraDeErrores from './partes/BarreraDeErrores'
import ElegirTema from './partes/ElegirTema'
import CargarLibro from './pantallas/CargarLibro'
import Inicio from './pantallas/Inicio'
import Familia from './pantallas/Familia'
import Indicador from './pantallas/Indicador'
import Indice from './pantallas/Indice'
import IniciarSesion, { SinServicio } from './pantallas/IniciarSesion'
import Mes from './pantallas/Mes'
import Metas from './pantallas/Metas'
import Plantillas from './pantallas/Plantillas'
import Poblacion from './pantallas/Poblacion'
import PonerClave from './pantallas/PonerClave'
import Portada from './pantallas/Portada'
import Sintesis from './pantallas/Sintesis'
import Auditoria from './pantallas/Auditoria'
import Compromisos from './pantallas/Compromisos'

// Donde entra cada rol, en las vistas de la pantalla. Casi todos entran al Inicio, que
// junta lo de cada uno; la Unidad de Información para la Gestión entra a Libros REM,
// donde trabaja.
const VISTA_DE_ENTRADA: Record<Sesion['entra_en'], Vista> = {
  sintesis: 'inicio',
  libros: 'carga',
  indicadores: 'inicio',
}

// Como se llama cada seccion desde la que se puede llegar a un indicador, para el boton
// de volver.
const NOMBRE_DE_LA_SECCION: Partial<Record<Vista, string>> = {
  inicio: 'Volver al inicio',
  sintesis: 'Volver al cuadro síntesis',
  indice: 'Volver al índice IAAPS',
  carga: 'Volver a Libros REM',
  metas: 'Volver a Metas',
  plantillas: 'Volver a Plantillas',
}

// Las vistas que no son de todos. Las demas las ve cualquiera que este adentro; lo que
// en ellas se puede cambiar lo decide cada pantalla.
const PERMISO_DE_LA_VISTA: Partial<Record<Vista, Permiso>> = {
  indice: 'ver_indice',
  sintesis: 'ver_sintesis',
  auditoria: 'ver_auditoria',
  carga: 'manejar_libros',
  compromisos: 'ver_compromisos',
}

export default function App() {
  const { estado, entrar, salir, revisar } = useSesion()
  // El enlace del correo abre la pagina para poner la contraseña antes que la puerta: lo
  // usa justo quien no puede entrar. Tambien si se pega en una pestaña ya abierta.
  const [token, setToken] = useState(tokenDeClave)
  useEffect(() => {
    const alCambiar = () => setToken(tokenDeClave())
    window.addEventListener('hashchange', alCambiar)
    return () => window.removeEventListener('hashchange', alCambiar)
  }, [])

  // En las pantallas de la entrada, el boton de los temas va en la esquina de abajo.
  if (token !== null) {
    return (
      <>
        <PonerClave
          key={token}
          token={token}
          alTerminar={() => {
            // El enlace ya no sirve: se saca de la direccion, y la puerta pregunta de nuevo
            // si hay sesion, porque poner la contraseña cerro las que habia.
            window.history.replaceState(null, '', window.location.pathname + window.location.search)
            setToken(null)
            revisar()
          }}
        />
        <ElegirTema />
      </>
    )
  }

  if (estado.cual === 'revisando') return <p className="cargando">Cargando…</p>
  if (estado.cual === 'sin_servicio') {
    return (
      <>
        <SinServicio motivo={estado.motivo} alReintentar={revisar} />
        <ElegirTema />
      </>
    )
  }
  if (estado.cual === 'afuera') {
    return (
      <>
        <IniciarSesion alEntrar={entrar} />
        <ElegirTema />
      </>
    )
  }

  // Con otro usuario todo parte de cero: nada de lo que se pidio para el anterior sirve.
  return (
    <SesionActual.Provider value={{ sesion: estado.sesion, salir }}>
      <Sistema key={estado.sesion.usuario} sesion={estado.sesion} />
    </SesionActual.Provider>
  )
}

function Sistema({ sesion }: { sesion: Sesion }) {
  // De las mediciones, al abrir se pide solo el catalogo. Los meses de un indicador se
  // piden cuando se abre ese indicador, o cuando el Inicio lo muestra, y quedan guardados.
  const { catalogo, cargado: catalogoCargado, error: errorDelCatalogo, recargar: recargarCatalogo } = useCatalogo()
  const { guardados: meses, pedir: pedirMeses, vaciar: vaciarMeses } = useMeses()

  // Cuando algo cambia en el servicio —un libro termino de procesarse, una medicion se
  // recalculo— el catalogo y los meses guardados quedan viejos.
  // El estado de cada indicador en su corte cambia con lo mismo: se vuelve a pedir.
  const [vuelta, setVuelta] = useState(0)
  const recargar = useCallback(() => {
    recargarCatalogo()
    vaciarMeses()
    setVuelta((antes) => antes + 1)
  }, [recargarCatalogo, vaciarMeses])
  const { elegido: establecimiento } = useEstablecimientos()
  const estadoDelCorte = useEstadoDelCorte(establecimiento, vuelta)
  // Hacia donde va el año: una estimacion, aparte del veredicto del corte.
  const proyeccion = useProyeccion(establecimiento, vuelta)
  const corte = estadoDelCorte
    ? { numero: estadoDelCorte.corte, anio: estadoDelCorte.anio, cierre: estadoDelCorte.cierre }
    : null
  const enSuCorte = (codigo: string | null) =>
    estadoDelCorte?.indicadores.find((i) => i.codigo === codigo) ?? null

  // Los libros los pide solo quien puede manejarlos: para los demas el servicio diria 403.
  const libros = useLibros(recargar, sesion.permisos.includes('manejar_libros'))
  const puedeVer = useCallback(
    (vista: Vista) => {
      const permiso = PERMISO_DE_LA_VISTA[vista]
      return permiso === undefined || sesion.permisos.includes(permiso)
    },
    [sesion.permisos],
  )
  const nav = useNavegacion(catalogo, VISTA_DE_ENTRADA[sesion.entra_en], puedeVer)
  const volver =
    nav.vieneDe && NOMBRE_DE_LA_SECCION[nav.vieneDe]
      ? { texto: NOMBRE_DE_LA_SECCION[nav.vieneDe]!, alIr: () => window.history.back() }
      : null
  // La ficha se pide, y su error se muestra, solo donde se usa: en el mes, y en el
  // indicador si la elegida es su ultima medicion, la que trae el catalogo y la que eligio
  // la navegacion al abrirlo. No se compara con la ficha que ya llego: si falla la primera
  // que se pide de ese indicador, todavia no hay ninguna suya.
  // En las demas secciones la elegida sigue igual, pero no se usa. Al ir a una, lo que
  // estaba en camino se descarta y su error se olvida; al volver a un mes que fallo, se
  // pide de nuevo, y mientras llega se sigue viendo lo que habia.
  const fichaEnPantalla =
    nav.vista === 'mes' ||
    (nav.vista === 'indicador' &&
      nav.elegida !== null &&
      catalogo.find((i) => i.codigo === nav.codigoAbierto)?.medicion === nav.elegida)
  const { medicion, historial, carga, linaje, error: errorDeFicha, errorDeCasillas, verCasillas } = useFicha(
    fichaEnPantalla ? nav.elegida : null,
    // Al salir del mes, lo que estaba en camino de sus casillas se descarta aunque la
    // elegida siga igual, como al subir a su indicador.
    nav.vista === 'mes',
  )
  // Las casillas solo se piden y se ven en el mes: en el indicador su fallo no se avisa.
  const error = errorDelCatalogo ?? errorDeFicha ?? (nav.vista === 'mes' ? errorDeCasillas : null)

  // Los meses que hacen falta en pantalla: los del indicador abierto, o los del
  // indicador del mes abierto, para las flechas de mes anterior y siguiente. Depende de
  // los guardados para volver a pedirlos cuando se vacian.
  const codigoEnPantalla =
    nav.vista === 'indicador' ? nav.codigoAbierto : nav.vista === 'mes' ? (medicion?.codigo_actual ?? null) : null
  useEffect(() => {
    if (codigoEnPantalla !== null) pedirMeses(codigoEnPantalla)
  }, [codigoEnPantalla, pedirMeses, meses])
  const mesesDelIndicador = nav.codigoAbierto ? meses.get(nav.codigoAbierto) : undefined

  // Las casillas, el historial y la carga se muestran solo si son de la medicion que
  // esta en pantalla: la ficha nueva puede llegar antes que ellos.
  const linajeEnPantalla = linaje !== null && linaje.medicion === medicion?.id ? linaje : null
  const historialEnPantalla = historial.some((v) => v.id === medicion?.id) ? historial : []
  const cargaEnPantalla = carga !== null && carga.medicion === medicion?.id ? carga : null
  // Un mes de un año en que el indicador tenia otro codigo se busca por el de hoy.
  const familia = medicion ? catalogo.find((i) => i.codigo === medicion.codigo_actual)?.familia : undefined

  // Los meses de al lado, para saltar sin volver al indicador. Vienen del mas nuevo al
  // mas viejo, asi que el mes anterior es el que sigue. Mientras llegan, las flechas
  // quedan apagadas.
  const delIndicador = medicion?.codigo_actual ? (meses.get(medicion.codigo_actual) ?? []) : []
  const posicion = delIndicador.findIndex((m) => m.id === nav.elegida)
  const mesAnterior = posicion !== -1 && posicion < delIndicador.length - 1 ? delIndicador[posicion + 1] : null
  const mesSiguiente = posicion > 0 ? delIndicador[posicion - 1] : null

  function nombreDelMes(m: { mes: number; anio: number }) {
    return `${MESES[m.mes - 1]} ${m.anio}`
  }

  function cambiarVista(cual: Vista) {
    if (cual === 'inicio') nav.irAInicio()
    else if (cual === 'carga') nav.irACargar()
    else if (cual === 'metas') nav.irAMetas()
    else if (cual === 'poblacion') nav.irAPoblacion()
    else if (cual === 'plantillas') nav.irAPlantillas()
    else if (cual === 'indice') nav.irAIndice()
    else if (cual === 'sintesis') nav.irASintesis()
    else if (cual === 'auditoria') nav.irAAuditoria()
    else if (cual === 'compromisos') nav.irACompromisos()
    else nav.irAIndicadores()
  }

  // Se puede llegar a una vista que el rol no incluye con un enlace de otra persona. En
  // vez de una pantalla que falla pedido tras pedido, se dice eso y se ofrece volver.
  const permisoDeLaVista = PERMISO_DE_LA_VISTA[nav.vista]
  const vedada = permisoDeLaVista !== undefined && !sesion.permisos.includes(permisoDeLaVista)

  // Un indicador que no esta en el catalogo que llego, y del que tampoco llego ningun mes:
  // no existe, o es de otra unidad. Su ficha diria que todavia no tiene cifras, y no seria
  // cierto.
  const noSeVe =
    catalogoCargado &&
    mesesDelIndicador?.length === 0 &&
    !catalogo.some((i) => i.codigo === nav.codigoAbierto)

  return (
    <div className="app sin-panel">
      <main className="contenido">
        <BarraSuperior
          vista={nav.vista}
          alIr={cambiarVista}
          librosPorProcesar={libros.porProcesar}
          catalogo={catalogo}
          alAbrirIndicador={nav.irAIndicador}
        />

        {/* La clave cambia con la pantalla: al ir a otra, la barrera parte de nuevo. */}
        <BarreraDeErrores
          key={`${nav.vista}:${nav.familiaAbierta}:${nav.codigoAbierto}:${nav.elegida}`}
          alVolver={nav.irAIndicadores}
        >
          {error && (
            <div className="tarjeta error" role="alert">
              No se pudo cargar: {error}
            </div>
          )}

          {vedada && (
            <section className="tarjeta sin-acceso">
              <h1 className="titulo">Esta sección no es de tu rol</h1>
              <p className="subtitulo">
                Entraste como {sesion.nombre_del_rol}, y ese rol no incluye esta sección. Si la necesitas, pídeselo al
                administrador del sistema.
              </p>
              <button className="boton" onClick={() => cambiarVista(VISTA_DE_ENTRADA[sesion.entra_en])}>
                Ir a mi inicio
              </button>
            </section>
          )}

          {nav.vista === 'inicio' && (
            <Inicio
              catalogo={catalogo}
              estadoDelCorte={estadoDelCorte}
              mesesDe={(codigo) => meses.get(codigo)}
              alPedirMeses={pedirMeses}
              alAbrirIndicador={nav.irAIndicador}
              alAbrirMes={nav.irAMes}
              alIrA={cambiarVista}
            />
          )}

          {nav.vista === 'carga' && !vedada && (
            <CargarLibro
              libros={libros.libros}
              yaLlegaron={libros.yaLlegaron}
              subidas={libros.subidas}
              error={libros.error}
              alSubir={libros.subir}
              alDescartar={libros.descartar}
              alReintentar={libros.reintentar}
              alArchivar={libros.archivar}
              alArchivarTodos={libros.archivarTodos}
              alSacarDelArchivo={libros.sacarDelArchivo}
              alDevolverTodos={libros.devolverTodos}
              alEliminar={libros.eliminar}
              alEliminarArchivados={libros.eliminarArchivados}
              catalogo={catalogo}
              alAbrirMedicion={nav.irAMes}
            />
          )}

          {/* Una meta nueva cambia el estado de las mediciones de su indicador, y esas
              vienen en el catalogo y en los meses guardados. */}
          {nav.vista === 'metas' && <Metas alCambiarUnaMeta={recargar} />}

          {nav.vista === 'poblacion' && <Poblacion />}

          {/* Anotar un corte crea su medicion: el catalogo y los meses quedan viejos. */}
          {nav.vista === 'plantillas' && <Plantillas alAnotar={recargar} />}

          {nav.vista === 'indice' && !vedada && <Indice alAbrirIndicador={nav.irAIndicador} alCerrarUnCorte={recargar} />}

          {nav.vista === 'sintesis' && !vedada && <Sintesis catalogo={catalogo} alAbrirIndicador={nav.irAIndicador} />}

          {nav.vista === 'auditoria' && !vedada && <Auditoria />}

          {nav.vista === 'compromisos' && !vedada && <Compromisos alAbrirIndicador={nav.irAIndicador} />}

          {nav.vista === 'indicadores' && (
            <Portada
              catalogo={catalogo}
              estadoDelCorte={estadoDelCorte}
              alAbrirFamilia={nav.irAFamilia}
              alAbrirIndicador={nav.irAIndicador}
              alIrAPlantillas={nav.irAPlantillas}
              alIrAMetas={nav.irAMetas}
            />
          )}

          {nav.vista === 'familia' && nav.familiaAbierta && (
            <Familia
              catalogo={catalogo}
              estadoDelCorte={estadoDelCorte}
              proyeccion={proyeccion}
              familia={nav.familiaAbierta}
              alAbrirIndicador={nav.irAIndicador}
              alVolverAIndicadores={nav.irAIndicadores}
            />
          )}

          {nav.vista === 'indicador' && nav.codigoAbierto && (mesesDelIndicador === undefined || !catalogoCargado) && !error && (
            <p className="cargando">Cargando…</p>
          )}

          {nav.vista === 'indicador' && nav.codigoAbierto && noSeVe && (
            <IndicadorQueNoSeVe codigo={nav.codigoAbierto} sesion={sesion} alVolver={nav.irAIndicadores} />
          )}

          {nav.vista === 'indicador' && nav.codigoAbierto && catalogoCargado && mesesDelIndicador !== undefined && !noSeVe && (
            <Indicador
              entradas={mesesDelIndicador}
              codigo={nav.codigoAbierto}
              familia={nav.familiaAbierta}
              medicion={medicion}
              delCatalogo={catalogo.find((i) => i.codigo === nav.codigoAbierto) ?? null}
              enSuCorte={enSuCorte(nav.codigoAbierto)}
              proyeccion={proyeccion?.indicadores.find((i) => i.codigo === nav.codigoAbierto) ?? null}
              corte={corte}
              volver={volver}
              establecimiento={establecimiento}
              alAbrirMes={nav.irAMes}
              alVolverAIndicadores={nav.irAIndicadores}
              alVolverALaFamilia={nav.irAFamilia}
            />
          )}

          {nav.vista === 'mes' && !error && medicion === null && <p className="cargando">Cargando…</p>}

          {nav.vista === 'mes' && medicion && (
            <Mes
              medicion={medicion}
              familia={familia}
              linaje={linajeEnPantalla}
              carga={cargaEnPantalla}
              historial={historialEnPantalla}
              enSuCorte={enSuCorte(medicion.codigo_actual)}
              corte={corte}
              volver={volver}
              alVerCasillas={verCasillas}
              alElegirVersion={nav.irAMes}
              alVolverAIndicadores={nav.irAIndicadores}
              alVolverALaFamilia={nav.irAFamilia}
              alVolverAlIndicador={nav.irAIndicador}
              acciones={
                <>
                  <div className="salto-mes">
                    <button
                      className="boton-icono"
                      onClick={() => mesAnterior && nav.irAMes(mesAnterior.id)}
                      disabled={mesAnterior === null}
                      title={mesAnterior === null ? 'No hay un mes anterior' : `Ir a ${nombreDelMes(mesAnterior)}`}
                      aria-label={mesAnterior === null ? 'No hay un mes anterior' : `Ir a ${nombreDelMes(mesAnterior)}`}
                    >
                      ‹
                    </button>
                    <button
                      className="boton-icono"
                      onClick={() => mesSiguiente && nav.irAMes(mesSiguiente.id)}
                      disabled={mesSiguiente === null}
                      title={mesSiguiente === null ? 'No hay un mes siguiente' : `Ir a ${nombreDelMes(mesSiguiente)}`}
                      aria-label={mesSiguiente === null ? 'No hay un mes siguiente' : `Ir a ${nombreDelMes(mesSiguiente)}`}
                    >
                      ›
                    </button>
                  </div>

                  <AccionesDelMes
                    carga={cargaEnPantalla}
                    codigo={medicion.codigo}
                    alRecalcular={(nueva) => {
                      recargar()
                      if (nueva !== null) nav.irAMes(nueva)
                    }}
                  />
                </>
              }
            />
          )}
        </BarreraDeErrores>
      </main>
    </div>
  )
}

// Lo que se ve en vez de la ficha cuando el indicador no esta entre los de esa persona.
// Para un referente no se distingue si es de otra unidad o si no existe: el catalogo que
// le llega trae solo los de la suya.
function IndicadorQueNoSeVe({ codigo, sesion, alVolver }: { codigo: string; sesion: Sesion; alVolver: () => void }) {
  return (
    <section className="tarjeta sin-acceso">
      <h1 className="titulo">
        {sesion.ve_solo_su_unidad ? `${codigo} no está entre tus indicadores` : `${codigo} no está en el catálogo`}
      </h1>
      <p className="subtitulo">
        {!sesion.ve_solo_su_unidad
          ? 'El catálogo de hoy no tiene un indicador con ese código. Puede que el enlace esté mal escrito.'
          : sesion.unidad === null
            ? 'Tu usuario todavía no tiene una unidad asignada, así que no ves ningún indicador. Pídele al administrador de KRISHNA que te asigne la tuya.'
            : `Ves los indicadores de la unidad ${sesion.unidad}, y ${codigo} no es uno de ellos: es de otra unidad, o no existe.`}
      </p>
      <button className="boton" onClick={alVolver}>
        Ver los indicadores
      </button>
    </section>
  )
}
