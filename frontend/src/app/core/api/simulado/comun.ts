import { ResultadoConsulta, ResultadoOperacion, ResultadoValidacion } from '../dto';
import { sesionActual } from './estado';
import { ErrorSim } from './tipos';

/** Utilidades compartidas por los manejadores simulados. */

export const noEncontrado = (que: string): ErrorSim =>
  new ErrorSim(404, { codigo: 'NO_ENCONTRADO', mensaje: `${que} no existe.` });

/** `ResultadoConsulta` con exito=false: lectura de consulta con la BD caída (D-24, no es 503). */
export const lecturaFallida = (mensaje = 'La consulta no pudo realizarse.'): ResultadoConsulta => ({
  exito: false,
  mensaje,
  registros: [],
  detalleRegistro: [],
});

/** 503: lectura (que no es ResultadoConsulta) con la base de datos caída. */
export const servicioNoDisponible = (): ErrorSim =>
  new ErrorSim(503, {
    codigo: 'SERVICIO_NO_DISPONIBLE',
    mensaje: 'Servicio no disponible, intenta más tarde.',
  });

/** 401 sin sesión, 403 si falta la operación. Devuelve la sesión. */
export function exigirOperacion(operacion: string) {
  const s = sesionActual();
  if (!s || !s.registrado) {
    throw new ErrorSim(401, { codigo: 'NO_AUTENTICADO', mensaje: 'No hay sesión.' });
  }
  if (!s.operaciones.includes(operacion)) {
    throw new ErrorSim(403, { codigo: 'SIN_PERMISO', mensaje: 'No tienes permiso.' });
  }
  return s;
}

/** 401 sin sesión, 403 si no es cliente. */
export function exigirSesionCliente() {
  const s = sesionActual();
  if (!s || !s.registrado) {
    throw new ErrorSim(401, { codigo: 'NO_AUTENTICADO', mensaje: 'No hay sesión.' });
  }
  if (s.tipoUsuario !== 'CLIENTE') {
    throw new ErrorSim(403, { codigo: 'SIN_PERMISO', mensaje: 'No tienes permiso.' });
  }
  return s;
}

export function exigirAutenticado() {
  const s = sesionActual();
  if (!s || !s.registrado) {
    throw new ErrorSim(401, { codigo: 'NO_AUTENTICADO', mensaje: 'No hay sesión.' });
  }
  return s;
}

export const dosDigitos = (n: number): string => String(n).padStart(2, '0');

/** Fecha local `AAAA-MM-DD` de un instante ISO. */
export function fechaLocalDe(iso: string): string {
  const d = new Date(iso);
  return `${d.getFullYear()}-${dosDigitos(d.getMonth() + 1)}-${dosDigitos(d.getDate())}`;
}

/** `AAAA-MM-DD HH:MM` local, formato de `movimiento`. */
export function fechaHoraLocal(d = new Date()): string {
  return `${fechaLocalDe(d.toISOString())} ${dosDigitos(d.getHours())}:${dosDigitos(d.getMinutes())}`;
}

// ---- Constructores de DTO ----

export const validacionDe = (errores: string[]): ResultadoValidacion => ({
  valido: errores.length === 0,
  errores,
});

export const operacionOk = (mensaje: string, idGenerado?: number): ResultadoOperacion => ({
  exito: true,
  mensaje,
  ...(idGenerado !== undefined ? { idGenerado } : {}),
  enContingencia: false,
});

/** Una regla de negocio incumplida: 200 con `exito=false` (no es un error HTTP). */
export const operacionFallida = (mensaje: string): ResultadoOperacion => ({
  exito: false,
  mensaje,
  enContingencia: false,
});

export const TEXTO_CONTINGENCIA = 'Solicitud recibida; se confirmará en breve.';

export const operacionEnContingencia = (): ResultadoOperacion => ({
  exito: true,
  mensaje: TEXTO_CONTINGENCIA,
  enContingencia: true,
});

export const consultaDe = (
  registros: string[],
  detalleRegistro: string[] = [],
): ResultadoConsulta => ({
  exito: true,
  registros,
  detalleRegistro,
});

export const detalleLineas = (pares: [string, string | number | boolean][]): string[] =>
  pares.map(([k, v]) => `${k}: ${v}`);
