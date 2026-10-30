// Lo que responde el servicio, dicho en tipos. Una forma por ruta, con el nombre de la
// ruta al lado: si el servicio cambia, se corrige aqui y el compilador muestra donde.

// Lo que un documento le exige a este establecimiento en este indicador y este año.
// clase dice de que forma se pronuncio: con un numero, «no aplica» o «linea base».
export type Meta = {
  clase: 'numero' | 'no_aplica' | 'linea_base'
  valor: number | null
  fuente: string | null
}

// Como se lee la medicion frente a su meta. Lo decide el dominio, no la pantalla.
export type EstadoDeMedicion = 'en_rango' | 'bajo_lo_esperado' | 'sin_meta' | 'no_calculable'

// GET /indicadores. Parte del catalogo y no de lo calculado, asi que trae tambien los
// indicadores que todavia no se pueden calcular, con la razon escrita.
export type IndicadorDelCatalogo = {
  codigo: string
  familia: string
  anio_normativo: number
  enunciado: string
  version: number
  // Por cuanto se multiplica la division: 100 es un porcentaje.
  factor: number
  no_calculable_porque: string | null
  // Se anota por corte en una plantilla, no sale del REM.
  de_plantilla: boolean
  meta_nacional: string | null
  // Lo de la ultima medicion, si tiene alguna. Si no tiene, todo esto viene vacio.
  medicion: number | null
  anio: number | null
  mes: number | null
  corte: number | null
  valor: number | null
  no_calculable: boolean | null
  numerador: number | null
  denominador: number | null
  meses: number | null
  meta: Meta | null
  estado: EstadoDeMedicion
}

// GET /mediciones
export type Resumen = {
  id: number
  codigo: string
  familia: string
  // El año de la receta. El codigo solo dice que indicador es dentro de su año.
  anio_normativo: number
  enunciado: string
  establecimiento: string
  anio: number
  mes: number
  corte: number
  valor: number | null
  no_calculable: boolean
  // La pantalla del indicador dibuja tambien la serie de las consultas, no solo la de
  // la tasa: por eso la lista trae las dos cifras de las que sale cada valor.
  numerador: number | null
  denominador: number | null
  meta: Meta | null
  estado: EstadoDeMedicion
}

// Lo que el indicador lleva acumulado en el corte al que pertenece este mes. El IAAPS
// no se evalua mes a mes: en cada corte se miran las acciones de enero al mes del corte.
export type AcumuladoDelCorte = {
  corte: number
  meses: number
  meses_del_corte: number
  completo: boolean
  numerador: number
  denominador: number | null
  valor: number | null
}

// GET /mediciones/{id}. La familia no viene en la ficha: se toma de la lista.
export type Medicion = Omit<Resumen, 'familia'> & {
  // Con que codigo se conoce hoy este indicador, que pudo tener otro ese año —la caries
  // de 2025 era IAAPS-16 y hoy es IAAPS-17—, o null si hoy ya no existe.
  codigo_actual: string | null
  version_definicion: number
  factor: number
  numerador: number | null
  denominador: number | null
  causa_no_calculable: string | null
  calculado_en: string
  advertencia: string | null
  numerador_descripcion: string | null
  denominador_descripcion: string | null
  fuente_denominador: string | null
  anio_poblacion: number | null
  // De donde sale el denominador: la poblacion inscrita, un tramo de ella por sexo y
  // edad, o el mismo libro REM.
  // Si sale de una plantilla de estructura y proceso y no de un libro: su cifra ya es
  // la del corte, y su origen es una anotacion.
  de_plantilla: boolean
  registro_de_plantilla_id: number | null
  // Si sale de la serie P: una foto de cuantas personas habia en control a esa fecha, que
  // no se acumula y ya es la cifra del corte.
  a_una_fecha: boolean
  // Si es una foto llevada mes a mes —la de junio, mas los ingresos y menos los egresos
  // de los meses que siguen—, la foto de la que parte. null en todo lo demas.
  desde_la_foto: DeQueFoto | null
  // Si el denominador del REM cuenta personas a una fecha: los niños en control del libro
  // P de IAAPS-7. No sale del mismo libro del mes.
  denominador_a_una_fecha: boolean
  denominador_fuente:
    | 'poblacion_inscrita_validada_anio_anterior'
    | 'poblacion_por_tramo_anio_anterior'
    | 'rem'
    | null
  acumulado: AcumuladoDelCorte | null
  reemplaza_a: number | null
  motivo_reemplazo: string | null
  reemplazada_por: number | null
}

// GET /mediciones/{id}/historial: una fila por version.
export type Version = {
  id: number
  calculado_en: string
  valor: number | null
  no_calculable: boolean
  motivo_reemplazo: string | null
  vigente: boolean
}

// GET /mediciones/{id}/linaje
// La foto de la serie P de la que parte una cifra llevada mes a mes.
export type DeQueFoto = { anio: number; mes: number }

export type Casilla = {
  // Si la casilla entro al numerador o al denominador de la medicion.
  rol: 'numerador' | 'denominador'
  // 1 si sumo, -1 si resto: los egresos se le quitan a la poblacion en control.
  signo: 1 | -1
  // El libro de donde salio. Una medicion que junta la serie A con la P tiene casillas
  // de varios, y la misma casilla de dos meses distintos.
  carga: number
  serie: string
  anio: number
  mes: number
  hoja: string
  seccion: string
  celda: string
  etiqueta_fila: string
  // La fila entera, cuando la nombran dos columnas: «Estado nutricional · Normal».
  nombre_de_la_fila: string
  encabezado: Record<string, string>
  niveles: string[]
  valor: number | null
}

export type Linaje = {
  medicion: number
  total: number
  casillas: Casilla[]
}

// GET /mediciones/{id}/carga
export type Observacion = {
  hoja: string
  seccion: string
  celda: string
  etiqueta_fila: string
  severidad: 'bloqueante' | 'advertencia'
  mensaje: string
  valor_encontrado: string | null
}

export type Carga = {
  medicion: number
  id: number
  cargado_en: string
  cargado_por: string
  // Una carga con mediciones ya se proceso: o paso la validacion, o quedo en
  // cuarentena, o es de antes de que existiera la validacion.
  estado: 'validada' | 'en_cuarentena' | 'sin_validar'
  archivada_en: string | null
  anio: number
  mes: number
  // La serie del libro: A, P.
  serie: string
  // Los otros libros de los que tambien sale la medicion: la foto de la serie P, o los
  // meses entre la foto y el mes.
  otros_libros: { id: number; serie: string; anio: number; mes: number }[]
  observaciones: Observacion[]
}

// POST /cargas/{id}/recalcular. Una seccion en cuarentena no se recalcula: esa viene
// con medicion en null.
export type Recalculo = {
  carga: number
  motivo: string
  mediciones: { codigo: string; medicion: number | null; resumen: string }[]
}

// GET /libros. Un libro REM subido: se guarda al subirlo y el servicio lo procesa
// despues, de a uno. recibida es guardado y esperando turno; rechazada trae su motivo.
// sin_validar es de antes del 14 de septiembre de 2026: se proceso, pero el sistema
// todavia no revisaba las casillas.
export type EstadoDeLibro =
  | 'recibida'
  | 'procesando'
  | 'validada'
  | 'en_cuarentena'
  | 'rechazada'
  | 'sin_validar'

export type LibroGuardado = {
  id: number
  nombre_archivo: string | null
  estado: EstadoDeLibro
  motivo_rechazo: string | null
  cargado_en: string
  procesada_en: string | null
  cargado_por: string
  // Desde cuando esta archivado, o null si esta en la lista. Archivado no se procesa y
  // sus cifras no cuentan; solo uno archivado se puede eliminar.
  archivada_en: string | null
  establecimiento: string
  anio: number
  mes: number
  // La serie del REM —A, P— y los meses en que se informa: null es todos, como la A; la
  // P se informa a junio y a diciembre.
  serie: string
  meses_de_la_serie: number[] | null
  casillas: number
  bloqueantes: number
  advertencias: number
}

// GET /libros/{id}. El informe y las mediciones existen solo una vez procesado.
export type DetalleDeLibro = LibroGuardado & {
  informe: string[]
  mediciones: { id: number; codigo: string; valor: number | null; no_calculable: boolean }[]
}

// POST /libros: responde apenas el libro queda guardado.
export type LibroRecibido = { carga: number; anio: number; mes: number; estado: 'recibida' }

// GET /establecimientos
export type Establecimiento = {
  id: number
  codigo_deis: string
  nombre: string
}

// Quien escribio una meta: el catalogo, al desplegar, o alguien en la pantalla de metas.
export type OrigenDeMeta = 'catalogo' | 'pantalla'

// La meta que rige hoy, con de donde salio y desde cuando.
export type MetaVigente = Meta & {
  id: number
  origen: OrigenDeMeta
  registrada_en: string
  // El usuario que la puso en la pantalla; null si vino del catalogo, o si se puso antes
  // de que hubiera inicio de sesion.
  registrada_por: string | null
}

// GET /establecimientos/{id}/metas. Parte del catalogo, asi que trae tambien los
// indicadores que todavia no tienen meta: son justo a los que hay que ponersela.
export type IndicadorConSuMeta = {
  codigo: string
  familia: string
  anio_normativo: number
  enunciado: string
  sentido: 'hacia_arriba' | 'hacia_abajo' | null
  meta_nacional: string | null
  // Cuantas metas reemplazo la que rige.
  anteriores: number
  meta: MetaVigente | null
}

// GET /establecimientos/{id}/metas/{codigo}?anio=, de la que rige a la primera.
export type MetaDelHistorial = Meta & {
  id: number
  origen: OrigenDeMeta
  registrado_en: string
  registrado_por: string | null
  reemplaza_a: number | null
  vigente: boolean
}

// POST /establecimientos/{id}/metas/{codigo}. El valor viaja como texto para que llegue
// tal cual se escribio, sin pasar por un numero de coma flotante. en_lugar_de es la meta
// que se veia como vigente al editar: si otro guardo una mientras tanto, el servicio
// responde 409 en vez de pisarla.
export type MetaPedida = {
  anio_normativo: number
  clase: Meta['clase']
  valor: string | null
  fuente: string
  en_lugar_de: number | null
}

// Un tramo de la poblacion inscrita: cuantas personas de un sexo tienen entre desde y
// hasta años. hasta null es «y mas».
export type Sexo = 'hombres' | 'mujeres'

export type TramoDePoblacion = {
  sexo: Sexo
  desde: number
  hasta: number | null
  cantidad: number
}

// GET /establecimientos/{id}/poblacion?anio=. La total va al lado para comparar sumas.
// La poblacion total del año —la que divide a IAAPS-3— con su documento, y las que hubo antes.
export type PoblacionTotal = {
  id: number
  cantidad: number
  fuente: string
  registrado_por: string
  registrado_en: string
}

export type PoblacionDelAnio = {
  anio: number
  total_registrado: number | null
  total: PoblacionTotal | null
  historial_del_total: (PoblacionTotal & { reemplaza_a: number | null; vigente: boolean })[]
  vigente: {
    id: number
    fuente: string
    registrado_por: string
    registrado_en: string
    tramos: TramoDePoblacion[]
  } | null
  historial: {
    id: number
    fuente: string
    registrado_por: string
    registrado_en: string
    reemplaza_a: number | null
    vigente: boolean
    total: number | null
  }[]
}

// POST /establecimientos/{id}/poblacion-total. Igual que los tramos: en_lugar_de es la
// que se veia como vigente, y si otro guardo una mientras tanto el servicio responde 409.
export type PoblacionTotalPedida = {
  anio: number
  cantidad: number
  fuente: string
  en_lugar_de: number | null
}

// POST /establecimientos/{id}/poblacion. en_lugar_de es el documento que se veia como
// vigente al editar: si otro guardo uno mientras tanto, el servicio responde 409.
export type PoblacionPedida = {
  anio: number
  fuente: string
  tramos: TramoDePoblacion[]
  en_lugar_de: number | null
}

// Un punto de una plantilla: se responde con si o no. cuenta dice si entra al indice.
export type PuntoDePlantilla = {
  clave: string
  nombre: string
  grupo: string | null
  cuenta: boolean
}

// Lo anotado en un corte, ya contado con la misma regla que la medicion.
export type AnotacionDeCorte = {
  id: number
  fuente: string
  fecha_del_documento: string
  registrado_en: string
  respuestas: Record<string, boolean>
  anteriores: number
  numerador: number
  denominador: number
  valor: number
}

// GET /establecimientos/{id}/plantillas?anio=. anotaciones va por corte.
export type IndicadorDePlantilla = {
  codigo: string
  enunciado: string
  cortes: number[]
  meta_nacional: string | null
  plantilla: { tipo: 'si_o_no' | 'lista'; pregunta: string; puntos: PuntoDePlantilla[] }
  anotaciones: Record<string, AnotacionDeCorte>
}

// POST /establecimientos/{id}/plantillas/{codigo}.
export type AnotacionPedida = {
  anio: number
  corte: number
  respuestas: Record<string, boolean>
  fuente: string
  fecha_del_documento: string
  en_lugar_de: number | null
}

// GET /mediciones/{id}/plantilla: la anotacion de la que salio una medicion.
export type OrigenDePlantilla = {
  medicion: number
  fuente: string
  fecha_del_documento: string
  registrado_en: string
  pregunta: string
  respuestas: { nombre: string; grupo: string | null; cuenta: boolean; respuesta: boolean }[]
}

// GET /establecimientos/{id}/indice?anio=: la nota IAAPS de cada corte del año.
//
// con_dato y cero_de_cero dan puntos; sin_dato, incompleto y sin_meta dejan sus puntos
// sin saber, y por eso la nota es un rango; no_se_evalua no entra a la nota del corte.
export type EstadoEnElIndice = 'con_dato' | 'cero_de_cero' | 'sin_dato' | 'incompleto' | 'sin_meta' | 'no_se_evalua'

export type IndicadorEnElIndice = {
  codigo: string
  enunciado: string
  cumplimiento: 'total' | 'progresivo'
  sentido: string | null
  peso: number
  de_plantilla: boolean
  meta: { clase: Meta['clase']; valor: number | null } | null
  valor: number | null
  numerador: number | null
  denominador: number | null
  meses: number | null
  meses_del_corte: number
  // De lo que sale de la serie P, el mes de la foto que mira el corte: la cifra del corte
  // de julio es la de junio. null en todo lo demas.
  a_la_fecha: number | null
  // Si la foto se lleva mes a mes, de cual parte: la cifra de septiembre parte de junio.
  desde_la_foto: DeQueFoto | null
  no_calculable_porque: string | null
  estado: EstadoEnElIndice
  por_que_no_se_evalua: string | null
  peso_del_corte: number | null
  esperado: number | null
  cumplido: number | null
  puntos: number | null
}

// Algo que hoy es distinto de como quedo al cerrar el corte.
export type CambioDesdeElCierre = {
  codigo: string
  que: 'cifra' | 'estado' | 'meta' | 'nuevo' | 'quitado'
  al_cerrar: number | string | null
  hoy: number | string | null
}

// Quien cerro un corte y cuando: desde entonces lo que se muestra de el es lo cerrado.
// cierres dice cuantas veces se cerro, y cambios, lo que hoy es distinto.
export type CierreDelCorte = {
  id: number
  cerrado_en: string
  cerrado_por: string
  motivo: string | null
  cierres: number
  cambios: CambioDesdeElCierre[]
}

// GET .../cortes/{corte}/cierres: los cierres de un corte, del vigente al primero.
export type CierreGuardado = {
  id: number
  cerrado_en: string
  cerrado_por: string
  motivo: string | null
  reemplaza_a: number | null
  nota_minima: number
  nota_maxima: number
  tramo: number | null
  rebaja: number | null
  vigente: boolean
  indicadores: number
}

export type NotaDeCorte = {
  corte: number
  hasta_mes: number
  // Si su ultimo mes ya paso: solo un corte terminado se puede cerrar.
  terminado: boolean
  // Su cierre, o null si nadie lo ha cerrado y lo que se ve es lo de hoy.
  cierre: CierreDelCorte | null
  minima: number
  maxima: number
  tramo: number | null
  rebaja: number | null
  con_rebaja: boolean
  indicadores: IndicadorEnElIndice[]
}

export type IndiceDelAnio = { anio: number; cortes: NotaDeCorte[] }

// GET /establecimientos/{id}/indice/{anio}/comparacion?con=. El mismo corte de otro año al
// lado, indicador por indicador. Cada cifra es la de su año, con la receta de su año.
export type ComoEra = 'misma_receta' | 'otra_receta' | 'no_se_calculaba' | 'no_existia'

export type IndicadorComparado = {
  codigo: string
  // Como se llamaba el otro año, o null si no existia.
  codigo_entonces: string | null
  valor: number | null
  valor_entonces: number | null
  estado: EstadoEnElIndice
  estado_entonces: EstadoEnElIndice | null
  como_era: ComoEra | null
  // Los compromisos que tuvo entre los dos años: las decisiones cuyo efecto se mira.
  compromisos: { total: number; cumplidos: number; no_cumplidos: number; pendientes: number }
}

export type CorteComparado = {
  corte: number
  minima: number
  maxima: number
  minima_entonces: number
  maxima_entonces: number
  cerrado: boolean
  cerrado_entonces: boolean
  indicadores: IndicadorComparado[]
}

export type ComparacionDeIndices = { anio: number; con: number; cortes: CorteComparado[] }

// GET /establecimientos/{id}/sintesis: cuantos indicadores de cada familia hay en cada
// estado en el ultimo corte terminado, y las brechas que mas puntos cuestan. A proposito no
// trae ninguna cifra que resuma al establecimiento.
export type EstadoEnLaSintesis = 'alcanza' | 'bajo' | 'a_medio_cargar' | 'sin_dato' | 'sin_meta' | 'no_se_evalua'

export type Brecha = {
  codigo: string
  enunciado: string
  cumplido: number
  puntos_que_faltan: number
  peso_del_corte: number
  valor: number | null
  esperado: number | null
  sentido: string | null
  meta: { clase: Meta['clase']; valor: number | null } | null
}

// GET /establecimientos/{id}/estado-del-corte: el unico veredicto de cada indicador, el
// de su ultimo corte terminado. Lo muestran la familia, la ficha y el cuadro sintesis.
export type IndicadorEnSuCorte = {
  codigo: string
  enunciado: string
  familia: string
  no_calculable_porque: string | null
  de_plantilla: boolean
  factor: number
  estado: EstadoEnLaSintesis
  en_el_indice: boolean
  // La cifra acumulada del corte, para los del indice; la ultima del corte, para el resto.
  valor: number | null
  esperado: number | null
  cumplido: number | null
  sentido: string | null
  meta: { clase: Meta['clase']; valor: number | null } | null
  meses: number | null
  meses_del_corte: number
  // Como en el indice: el mes de la foto de la serie P que mira el corte, o null.
  a_la_fecha: number | null
  desde_la_foto: DeQueFoto | null
  peso_del_corte: number | null
  por_que_no_se_evalua: string | null
  // Si el corte esta cerrado y hoy algo es distinto, lo de hoy y que cambio.
  hoy?: {
    valor: number | null
    estado: EstadoEnLaSintesis
    meta: number | null
    que_cambio: ('cifra' | 'estado' | 'meta')[]
  } | null
}

// GET /establecimientos/{id}/proyeccion: hacia donde va el año que corre. Es una
// estimacion, con el supuesto de que cada indicador sigue al ritmo que lleva; el veredicto
// sigue siendo el del ultimo corte terminado.
export type EstadoDeLaProyeccion = 'cumplido' | 'en_trayectoria' | 'en_riesgo' | 'sin_meta' | 'no_calculable'

export type ProyeccionDeIndicador = {
  codigo: string
  // acumula: crece mes a mes y se lleva a los doce meses; proporcion y foto quedan como estan.
  clase: 'acumula' | 'proporcion' | 'foto'
  valor_hoy: number | null
  meses: number
  ultimo_mes: number | null
  al_cierre: number | null
  meta: number | null
  brecha: number | null
  estado: EstadoDeLaProyeccion
}

export type ProyeccionDelAnio = {
  anio: number
  // Un año terminado no se proyecta: su cierre ya esta medido.
  termino: boolean
  hasta_mes: number | null
  indicadores: ProyeccionDeIndicador[]
}

export type EstadoDelCorte = {
  anio: number
  corte: number
  hasta_mes: number
  terminado: boolean
  cierre: CierreDelCorte | null
  indicadores: IndicadorEnSuCorte[]
}

export type CuadroSintesis = {
  anio: number
  corte: number
  hasta_mes: number
  terminado: boolean
  cierre: CierreDelCorte | null
  proximo_corte: { corte: number; cierra_el: string; faltan_dias: number } | null
  ultimo_calculo: string | null
  familias: { familia: string; estados: Record<EstadoEnLaSintesis, number> }[]
  indicadores: { codigo: string; enunciado: string; familia: string; estado: EstadoEnLaSintesis }[]
  brechas: Brecha[]
}

// GET /auditoria: una pagina de la bitacora, de lo mas nuevo a lo mas viejo (RF15, HU-30).
export type RegistroDeAuditoria = {
  id: number
  posicion: number
  ocurrido_en: string
  usuario: string
  accion: string
  nombre_de_la_accion: string
  objeto: string | null
  detalle: Record<string, unknown>
  resumen: string
}

export type Bitacora = {
  registros: RegistroDeAuditoria[]
  hay_mas: boolean
  usuarios: string[]
  acciones: { accion: string; nombre: string }[]
}

// GET /auditoria/integridad: si la cadena de huellas sigue entera.
export type IntegridadDeLaBitacora = { registros: number; primero_alterado: number | null }

export type FiltrosDeLaBitacora = { accion?: string; usuario?: string; desde?: string; hasta?: string }

// GET /sesion: quien esta adentro. Los permisos los decide el servicio; la pantalla los
// usa solo para no ofrecer lo que despues se rechazaria.
// GET /establecimientos/{id}/compromisos. Lo que se acordo hacer frente a un indicador que
// va mal, o una observacion sobre su cifra. Un compromiso no se cambia: lo que paso despues
// es su seguimiento, y su estado es el del ultimo.
export type TipoDeCompromiso = 'compromiso' | 'observacion'
export type EstadoDelCompromiso = 'pendiente' | 'cumplido' | 'no_cumplido'

export type SeguimientoDeCompromiso = {
  id: number
  estado: EstadoDelCompromiso
  nota: string | null
  anotado_por: string
  anotado_en: string
}

export type Compromiso = {
  id: number
  codigo: string
  // El enunciado del indicador, para la lista de todos.
  enunciado: string | null
  anio: number
  corte: number
  tipo: TipoDeCompromiso
  descripcion: string
  // Una observacion no lleva ni responsable ni plazo ni estado.
  responsable: string | null
  plazo: string | null
  estado: EstadoDelCompromiso | null
  // Pendiente despues de su plazo.
  vencido: boolean
  anotado_por: string
  anotado_en: string
  seguimiento: SeguimientoDeCompromiso[]
}

export type CompromisoPedido = {
  codigo: string
  anio: number
  corte: number
  tipo: TipoDeCompromiso
  descripcion: string
  responsable: string | null
  plazo: string | null
}

export type Permiso =
  | 'ver_indicadores'
  | 'ver_indice'
  | 'ver_sintesis'
  | 'ver_auditoria'
  | 'manejar_libros'
  | 'poner_metas'
  | 'poner_poblacion'
  | 'anotar_plantillas'
  | 'cerrar_cortes'
  | 'ver_compromisos'
  | 'anotar_compromisos'

export type Sesion = {
  usuario: string
  nombre: string
  rol: string
  // La unidad de la estructura interna. Un referente ve solo los indicadores de la suya,
  // y sin unidad no ve ninguno hasta que se la asignen.
  unidad: string | null
  // A donde le llegan los enlaces para cambiar la contraseña. Quienes se crearon antes
  // de que hubiera correo pueden no tener.
  correo: string | null
  ve_solo_su_unidad: boolean
  nombre_del_rol: string
  permisos: Permiso[]
  entra_en: 'sintesis' | 'libros' | 'indicadores'
}

// Un enlace para poner la contraseña, visto desde la pagina que abre: de quien es y para
// que. El de activacion es para quien todavia no tiene contraseña.
export type EnlaceDeClave = {
  usuario: string
  nombre: string
  tipo: 'activacion' | 'recuperacion'
  vence_en: string
  // Con el enlace se configura la app de autenticacion, o se pide el codigo de la que ya
  // esta. Para configurarla llega el codigo QR, y el secreto para escribirlo a mano.
  dos_pasos: 'configurar' | 'pedir_codigo'
  app: { qr: string; secreto: string } | null
}

// Entrar responde la sesion, o que la contraseña coincide y falta el codigo de la app.
export type FaltaCodigo = { falta_codigo: true }
