// El armazon: el panel lateral a la izquierda, y a la derecha la pantalla que diga la
// ruta. Aqui no hay contenido propio ni cromo: cada piso del recorrido vive en
// pantallas/ y trae su propio encabezado.

import { useCallback, useEffect, useState } from 'react'
import { MESES } from './formatos'
import { useLibros } from './datos/useLibros'
import { useCatalogo, useFicha, useMeses } from './datos/useMediciones'
import { useNavegacion } from './navegacion/useNavegacion'
import AccionesDelMes from './partes/AccionesDelMes'
import PanelLateral from './partes/PanelLateral'
import CargarLibro from './pantallas/CargarLibro'
import Familia from './pantallas/Familia'
import Indicador from './pantallas/Indicador'
import Indice from './pantallas/Indice'
import Mes from './pantallas/Mes'
import Metas from './pantallas/Metas'
import Plantillas from './pantallas/Plantillas'
import Poblacion from './pantallas/Poblacion'
import Portada from './pantallas/Portada'

// El panel parte colapsado; su ancho lo informa el, y aqui solo se guarda para armar
// la columna de la grilla.
const ANCHO_DEL_PANEL_COLAPSADO = 60

export default function App() {
  const [anchoDelPanel, setAnchoDelPanel] = useState(ANCHO_DEL_PANEL_COLAPSADO)
  // Al abrir se pide solo el catalogo. Los meses de un indicador se piden cuando se abre
  // ese indicador, en el panel o en su pantalla, y quedan guardados.
  const { catalogo, error: errorDelCatalogo, recargar: recargarCatalogo } = useCatalogo()
  const { guardados: meses, pedir: pedirMeses, vaciar: vaciarMeses } = useMeses()

  // Cuando algo cambia en el servicio —un libro termino de procesarse, una medicion se
  // recalculo— el catalogo y los meses guardados quedan viejos.
  const recargar = useCallback(() => {
    recargarCatalogo()
    vaciarMeses()
  }, [recargarCatalogo, vaciarMeses])

  const libros = useLibros(recargar)
  const nav = useNavegacion(catalogo)
  const { medicion, historial, carga, linaje, error: errorDeFicha, verCasillas } = useFicha(nav.elegida)

  const error = errorDelCatalogo ?? errorDeFicha

  // El arbol muestra los indicadores que tienen alguna cifra. Los que todavia no se
  // pueden calcular se ven en la pantalla de su familia, que dice que les falta; en el
  // arbol no habria adonde entrar.
  const conCifra = catalogo.filter((i) => i.medicion !== null)

  // Los meses que hacen falta en pantalla: los del indicador abierto, o los del
  // indicador del mes abierto, para las flechas de mes anterior y siguiente. Depende de
  // los guardados para volver a pedirlos cuando se vacian.
  const codigoEnPantalla =
    nav.vista === 'indicador' ? nav.codigoAbierto : nav.vista === 'mes' ? (medicion?.codigo ?? null) : null
  useEffect(() => {
    if (codigoEnPantalla !== null) pedirMeses(codigoEnPantalla)
  }, [codigoEnPantalla, pedirMeses, meses])
  const mesesDelIndicador = nav.codigoAbierto ? meses.get(nav.codigoAbierto) : undefined

  // Las casillas, el historial y la carga se muestran solo si son de la medicion que
  // esta en pantalla: la ficha nueva puede llegar antes que ellos.
  const linajeEnPantalla = linaje !== null && linaje.medicion === medicion?.id ? linaje : null
  const historialEnPantalla = historial.some((v) => v.id === medicion?.id) ? historial : []
  const cargaEnPantalla = carga !== null && carga.medicion === medicion?.id ? carga : null
  const familia = medicion ? catalogo.find((i) => i.codigo === medicion.codigo)?.familia : undefined

  // Los meses de al lado, para saltar sin volver al indicador. Vienen del mas nuevo al
  // mas viejo, asi que el mes anterior es el que sigue. Mientras llegan, las flechas
  // quedan apagadas.
  const delIndicador = medicion ? (meses.get(medicion.codigo) ?? []) : []
  const posicion = delIndicador.findIndex((m) => m.id === nav.elegida)
  const mesAnterior = posicion !== -1 && posicion < delIndicador.length - 1 ? delIndicador[posicion + 1] : null
  const mesSiguiente = posicion > 0 ? delIndicador[posicion - 1] : null

  function nombreDelMes(m: { mes: number; anio: number }) {
    return `${MESES[m.mes - 1]} ${m.anio}`
  }

  return (
    // La columna del panel se escribe aqui, en la propia hoja de estilos del elemento,
    // y no a traves de una variable: el navegador no dispara la transicion de una
    // propiedad cuando lo que cambio fue una variable de la que depende. Esta medido.
    <div className="app" style={{ gridTemplateColumns: `${anchoDelPanel}px minmax(0, 1fr)` }}>
      <PanelLateral
        alCambiarAncho={setAnchoDelPanel}
        indicadores={conCifra}
        mesesDe={(codigo) => meses.get(codigo)}
        alPedirMeses={pedirMeses}
        elegida={nav.elegida}
        alElegir={nav.irAMes}
        vista={nav.vista}
        alCambiarVista={(cual) => {
          if (cual === 'carga') nav.irACargar()
          else if (cual === 'metas') nav.irAMetas()
          else if (cual === 'poblacion') nav.irAPoblacion()
          else if (cual === 'plantillas') nav.irAPlantillas()
          else if (cual === 'indice') nav.irAIndice()
          else nav.irAIndicadores()
        }}
        familiaAbierta={nav.familiaAbierta}
        alAbrirFamilia={nav.irAFamilia}
        codigoAbierto={nav.codigoAbierto}
        alAbrirIndicador={nav.irAIndicador}
        librosPorProcesar={libros.porProcesar}
      />

      <main className="contenido">
        {error && <div className="tarjeta error">No se pudo cargar: {error}</div>}

        {nav.vista === 'carga' && (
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
            alEliminar={libros.eliminar}
            alEliminarArchivados={libros.eliminarArchivados}
          />
        )}

        {/* Una meta nueva cambia el estado de las mediciones de su indicador, y esas
            vienen en el catalogo y en los meses guardados. */}
        {nav.vista === 'metas' && <Metas alCambiarUnaMeta={recargar} />}

        {nav.vista === 'poblacion' && <Poblacion />}

        {/* Anotar un corte crea su medicion: el catalogo y los meses quedan viejos. */}
        {nav.vista === 'plantillas' && <Plantillas alAnotar={recargar} />}

        {nav.vista === 'indice' && <Indice />}

        {nav.vista === 'indicadores' && (
          <Portada entradas={catalogo} alAbrirFamilia={nav.irAFamilia} />
        )}

        {nav.vista === 'familia' && nav.familiaAbierta && (
          <Familia
            entradas={catalogo}
            catalogo={catalogo}
            familia={nav.familiaAbierta}
            alAbrirIndicador={nav.irAIndicador}
            alVolverAIndicadores={nav.irAIndicadores}
          />
        )}

        {nav.vista === 'indicador' && nav.codigoAbierto && mesesDelIndicador === undefined && !error && (
          <p className="cargando">Cargando...</p>
        )}

        {nav.vista === 'indicador' && nav.codigoAbierto && mesesDelIndicador !== undefined && (
          <Indicador
            entradas={mesesDelIndicador}
            codigo={nav.codigoAbierto}
            familia={nav.familiaAbierta}
            medicion={medicion}
            alAbrirMes={nav.irAMes}
            alVolverAIndicadores={nav.irAIndicadores}
            alVolverALaFamilia={nav.irAFamilia}
          />
        )}

        {nav.vista === 'mes' && !error && medicion === null && <p className="cargando">Cargando...</p>}

        {nav.vista === 'mes' && medicion && (
          <Mes
            medicion={medicion}
            familia={familia}
            linaje={linajeEnPantalla}
            carga={cargaEnPantalla}
            historial={historialEnPantalla}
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
      </main>
    </div>
  )
}
