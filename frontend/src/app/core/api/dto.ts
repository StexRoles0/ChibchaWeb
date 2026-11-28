// Interfaces DTO copiadas de docs/api.md (iguales a DC-SRV-01). No agregar campos que no estén en el contrato.

export interface ResultadoAccesoDTO {
  registrado: boolean;
  idUsuario?: number;
  nombre: string;
  correo: string;
  tipoUsuario: 'CLIENTE' | 'EMPLEADO' | 'DISTRIBUIDOR' | '';
  rol?: 'Gestión' | 'Soporte' | 'Administrador' | 'Facturación' | 'Comercial';
  operaciones: string[];
}

export interface DatosClienteDTO {
  telefono: string;
  lineaResidencia: string;
  ciudadResidencia: string;
  codigoPostalResidencia: string;
  sitio: string;
  plataforma: 'WINDOWS' | 'UNIX';
  idPaquete: number;
  idPlan: number;
  lineaFacturacion: string;
  ciudadFacturacion: string;
  codigoPostalFacturacion: string;
  numeroTarjeta: string;
  /** AAAA-MM-01 */
  vencimiento: string;
  codigoSeguridad: string;
  franquicia: 'VISA' | 'MASTERCARD' | 'DINERS';
  codigoDistribuidor?: string;
  idSuscripcion?: number;
  /** Solo PATCH PERSONAL y registro */
  nombre?: string;
  /** Solo PATCH PERSONAL (RF-03): el correo es editable; 409 DUPLICADO campo `correo`. */
  correo?: string;
}

export interface EmpleadoDTO {
  nombre: string;
  documento: string;
  correo: string;
  telefono: string;
  idRol: number;
}

export interface DistribuidorDTO {
  nombre: string;
  documento: string;
  correo: string;
  telefono: string;
}

export interface ResumenDTO {
  id: number;
  titulo: string;
  subtitulo: string;
  estado: string;
}

/** Cada campo: "clave: valor". */
export interface DetalleDTO {
  id: number;
  titulo: string;
  campos: string[];
}

/** Comisión de un distribuidor en un mes (docs/bd/adaptacion-bd.md §3.2). Los montos son string decimal. */
export interface ComisionBD {
  id: number;
  idDistribuidor: number;
  distribuidor: string;
  codigo: string;
  /** "2026-10" */
  mes: string;
  fechaInicio: string;
  fechaFin: string;
  clientesReferidos: number;
  categoria: 'BASICO' | 'PREMIUM';
  /** "0.10" */
  porcentaje: string;
  base: string;
  monto: string;
  pagada: boolean;
  cheque: { numero: string; fechaEmision: string; monto: string } | null;
}
