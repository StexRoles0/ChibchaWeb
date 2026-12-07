import { HttpErrorResponse } from '@angular/common/http';

/** Cuerpo de error de docs/api.md (`{ codigo, mensaje }`) más el estado HTTP. */
export interface ErrorApi {
  codigo: string;
  mensaje: string;
  estado: number;
}

const MENSAJES: Record<string, string> = {
  NO_AUTENTICADO: 'Tu sesión terminó. Ingresa de nuevo.',
  AUTORIZACION_FALLIDA: 'No se pudo completar el acceso. Inténtalo de nuevo.',
  SIN_PERMISO: 'No tienes permiso para realizar esta acción.',
  USUARIO_INACTIVO: 'Tu cuenta está dada de baja.',
  ACCESO_BLOQUEADO:
    'Superaste los tres intentos permitidos. El acceso está bloqueado temporalmente; inténtalo más tarde.',
  NO_ENCONTRADO: 'No encontramos lo que buscas.',
  SERVICIO_NO_DISPONIBLE: 'Servicio no disponible, intenta más tarde.',
  SOLICITUD_INVALIDA: 'La solicitud no es válida.',
};

export function aErrorApi(err: HttpErrorResponse): ErrorApi {
  const cuerpo = (err.error ?? {}) as Partial<ErrorApi>;
  const codigo = cuerpo.codigo ?? (err.status === 0 ? 'SIN_CONEXION' : 'ERROR');
  return {
    codigo,
    estado: err.status,
    mensaje:
      cuerpo.mensaje ??
      MENSAJES[codigo] ??
      (err.status === 0
        ? 'No hay conexión con el servidor.'
        : 'Ocurrió un error inesperado. Inténtalo de nuevo.'),
  };
}

export function mensajeDe(codigo: string): string | undefined {
  return MENSAJES[codigo];
}
