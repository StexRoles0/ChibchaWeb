// Interfaces DTO copiadas de docs/api.md (iguales a DC-SRV-01). No agregar campos que no estén en el contrato.

export interface DatosCuenta {
  identificadorExterno: string;
  nombre: string;
  correo: string;
}

export interface DatosPerfil {
  nombre: string;
  correo: string;
  telefono: string;
  lineaResidencia: string;
  ciudadResidencia: string;
  codigoPostalResidencia: string;
  sitio: string;
  plataforma: 'WINDOWS' | 'UNIX';
}

export interface DatosPago {
  lineaFacturacion: string;
  ciudadFacturacion: string;
  codigoPostalFacturacion: string;
  numeroTarjeta: string;
  /** AAAA-MM-01 */
  vencimiento: string;
  codigoSeguridad: string;
  franquicia: 'VISA' | 'MASTERCARD' | 'DINERS';
}

export interface DatosRegistro {
  cuenta: DatosCuenta;
  perfil: DatosPerfil;
  idPaquete: number;
  idPlan: number;
  pago: DatosPago;
  codigoDistribuidor?: string;
}

export interface CambiosPerfil {
  datosPersonales?: DatosPerfil;
  idPaquete?: number;
  idPlan?: number;
  datosPago?: DatosPago;
}

export interface DatosEmpleado {
  nombre: string;
  documento: string;
  correo: string;
  telefono: string;
  idCargo: number;
}

export interface DatosDistribuidor {
  nombre: string;
  documento: string;
  correo: string;
  telefono: string;
}

export interface DatosSolicitudDominio {
  idCliente: number;
  nombre: string;
  extension: '.com' | '.co' | '.net' | '.org';
}

export interface DatosTicket {
  idUsuario: number;
  categoria: 'RENDIMIENTO' | 'CORREO' | 'BASE_DATOS' | 'DOMINIO' | 'OTRA';
  descripcion: string;
}

export interface LiquidacionComision {
  idComision: number;
  idDistribuidor: number;
  montoComision: string;
}

export interface ResultadoConsultaUsuario {
  registrado: boolean;
  idUsuario?: number;
  tipoUsuario?: 'CLIENTE' | 'EMPLEADO';
  rol?: 'Gestión' | 'Soporte' | 'Administrador';
  operaciones: string[];
  datosAutenticados: DatosCuenta;
}

/** Cada error: "campo: mensaje". */
export interface ResultadoValidacion {
  valido: boolean;
  errores: string[];
}

export interface ResultadoVerificacionCodigo {
  valido: boolean;
  idDistribuidor?: number;
  nombreDistribuidor?: string;
}

export interface ResultadoOperacion {
  exito: boolean;
  mensaje: string;
  idGenerado?: number;
  enContingencia: boolean;
}

/** `registros`: una línea por registro (`id|campo|…`). `detalleRegistro`: una línea `clave: valor` por campo. */
export interface ResultadoConsulta {
  exito: boolean;
  mensaje?: string;
  registros: string[];
  detalleRegistro: string[];
}

export interface ResultadoEnvio {
  solicitud: DatosSolicitudDominio;
  exito: boolean;
  causa?: string;
  xmlGenerado: string;
}

export interface ResultadoEmision {
  exito: boolean;
  numeroCheque?: string;
  enContingencia: boolean;
}

export interface ResultadoSimulacion {
  idProceso: number;
  exito: boolean;
  registrosLeidos: number;
}

/** entradas: "NIVEL|tipo|idLegado|mensaje" */
export interface LogSimulacion {
  registrosValidos: number;
  registrosInvalidos: number;
  entradas: string[];
}

export interface ResultadoMigracion {
  exito: boolean;
  estado: 'EJECUTADA' | 'REVERTIDA' | 'CANCELADA';
  registrosMigrados: number;
  causa?: string;
}

export interface ReporteMigracion {
  idProceso: number;
  clientesMigrados: number;
  suscripcionesMigradas: number;
  pagosMigrados: number;
  fechaFin: string;
}
