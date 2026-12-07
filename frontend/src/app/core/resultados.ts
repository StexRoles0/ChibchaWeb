import { ResultadoConsulta, ResultadoValidacion } from './api/dto';

/** Clave de los errores de validación que no traen nombre de campo. */
export const ERROR_GENERAL = '_general';

/**
 * `ResultadoValidacion.errores` ("campo: mensaje") → mensaje por campo. Una línea sin campo
 * reconocible va bajo `_general`. Si un campo trae varios mensajes, quedan unidos.
 */
export function erroresPorCampo(errores: readonly string[]): Record<string, string> {
  const salida: Record<string, string> = {};
  for (const linea of errores) {
    const m = /^([A-Za-z][A-Za-z0-9]*):\s*(.*)$/.exec(linea.trim());
    const campo = m ? m[1] : ERROR_GENERAL;
    const mensaje = m ? m[2] : linea.trim();
    salida[campo] = salida[campo] ? `${salida[campo]} ${mensaje}` : mensaje;
  }
  return salida;
}

export const esValido = (r: ResultadoValidacion): boolean => r.valido === true;

/** `registros`: una línea por registro, campos separados por `|`, con el id primero. */
export function filasDe(r: ResultadoConsulta): string[][] {
  return r.registros.map((linea) => linea.split('|'));
}

/** `detalleRegistro` ("clave: valor") → objeto. Una clave repetida conserva la última. */
export function camposDeDetalle(lineas: readonly string[]): Record<string, string> {
  const salida: Record<string, string> = {};
  for (const linea of lineas) {
    const i = linea.indexOf(':');
    if (i < 0) continue;
    salida[linea.slice(0, i).trim()] = linea.slice(i + 1).trim();
  }
  return salida;
}

/** Las líneas `clave: valor` con la clave dada, en orden (p. ej. `movimiento`). */
export function valoresDe(lineas: readonly string[], clave: string): string[] {
  const salida: string[] = [];
  for (const linea of lineas) {
    const i = linea.indexOf(':');
    if (i >= 0 && linea.slice(0, i).trim() === clave) salida.push(linea.slice(i + 1).trim());
  }
  return salida;
}

/** Mensaje para un `ResultadoConsulta` con `exito=false`. */
export const mensajeConsulta = (r: ResultadoConsulta, defecto: string): string =>
  r.mensaje?.trim() || defecto;
