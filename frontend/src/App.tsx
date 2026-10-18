// El armazon: el panel lateral a la izquierda, y a la derecha la pantalla que diga la
// ruta. Aqui no hay contenido propio ni cromo: cada piso del recorrido vive en
// pantallas/ y trae su propio encabezado.

import { useState } from 'react'
import { MESES } from './formatos'
import { useLibros } from './datos/useLibros'
import { useCatalogo, useFicha, useLista } from './datos/useMediciones'
import { useNavegacion } from './navegacion/useNavegacion'
import AccionesDelMes from './partes/AccionesDelMes'
import PanelLateral from './partes/PanelLateral'
import CargarLibro from './pantallas/CargarLibro'
import Familia from './pantallas/Familia'
import Indicador from './pantallas/Indicador'
import Mes from './pantallas/Mes'
import Portada from './pantallas/Portada'

// El panel parte colapsado; su ancho lo informa el, y aqui solo se guarda para armar
// la columna de la grilla.
const ANCHO_DEL_PANEL_COLAPSADO = 60

export default function App() {
  const [anchoDelPanel, setAnchoDelPanel] = useState(ANCHO_DEL_PANEL_COLAPSADO)
  const { lista, error: errorDeLista, recargar } = useLista()
  const { catalogo, recargar: recargarCatalogo } = useCatalogo()
  // Cuando un libro termina de procesarse, lo que muestran las otras pantallas cambio.
  const libros = useLibros(() => {
    recargar()
    recargarCatalogo()
  })
  const nav = useNavegacion(lista)
  const { medicion, historial, carga, linaje, error: errorDeFicha, verCasillas } = useFicha(nav.elegida)

  const error = errorDeLista ?? errorDeFicha

  // Las casillas, el historial y la carga se muestran solo si son de la medicion que
  // esta en pantalla: la ficha nueva puede llegar antes que ellos.
  const linajeEnPantalla = linaje !== null && linaje.medicion === medicion?.id ? linaje : null
  const historialEnPantalla = historial.some((v) => v.id === medicion?.id) ? historial : []
  const cargaEnPantalla = carga !== null && carga.medicion === medicion?.id ? carga : null
  const familia = medicion ? lista.find((m) => m.codigo === medicion.codigo)?.familia : undefined

  // Los meses de al lado, para saltar sin volver al indicador. La lista viene del mas
  // nuevo al mas viejo, asi que el mes anterior es el que sigue.
  const delIndicador = medicion ? lista.filter((m) => m.codigo === medicion.codigo) : []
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
        entradas={lista}
        elegida={nav.elegida}
        alElegir={nav.irAMes}
        vista={nav.vista}
        alCambiarVista={(cual) => (cual === 'carga' ? nav.irACargar() : nav.irAIndicadores())}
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
            subidas={libros.subidas}
            error={libros.error}
            alSubir={libros.subir}
            alDescartar={libros.descartar}
            alReintentar={libros.reintentar}
          />
        )}

        {nav.vista === 'indicadores' && (
          <Portada entradas={lista} alAbrirFamilia={nav.irAFamilia} />
        )}

        {nav.vista === 'familia' && nav.familiaAbierta && (
          <Familia
            entradas={lista}
            catalogo={catalogo}
            familia={nav.familiaAbierta}
            alAbrirIndicador={nav.irAIndicador}
            alVolverAIndicadores={nav.irAIndicadores}
          />
        )}

        {nav.vista === 'indicador' && nav.codigoAbierto && (
          <Indicador
            entradas={lista}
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
