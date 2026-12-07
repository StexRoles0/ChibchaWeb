import { EXTENSIONES_DOMINIO } from '../dominios.api';
import { DatosSolicitudDominio, ResultadoEnvio } from '../dto';
import { agregarRespaldo } from './admin.simulado';
import { guardar, leer } from './almacen';
import {
  exigirSesionCliente,
  operacionEnContingencia,
  operacionFallida,
  operacionOk,
  validacionDe,
} from './comun';
import { fallaForzada } from './estado';
import { ManejadorSim } from './tipos';

interface SolicitudSim {
  id: number;
  idCliente: number;
  nombre: string;
  extension: string;
  /** Estado que dejó el envío previo (D-27, RN-23); `REGISTRADA` si no hubo envío. */
  estado: 'REGISTRADA' | 'ENVIADA' | 'PENDIENTE_REENVIO';
}

/** Resultado del último envío por cliente y dominio (lo que "recuerda" el servicio, D-27). */
const enviosRecordados = new Map<string, SolicitudSim['estado']>();
const envios = () => enviosRecordados;

const solicitudes = (): SolicitudSim[] => leer('dominios.v2', []);

/** RN-16: 1 a 63 caracteres, letras, dígitos y guiones, sin guion al inicio ni al final. */
export const FORMATO_DOMINIO = /^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$/;

interface Cuerpo {
  nombre?: unknown;
  extension?: unknown;
}

function errores(d: Cuerpo): string[] {
  const nombre = typeof d.nombre === 'string' ? d.nombre.trim().toLowerCase() : '';
  const e: string[] = [];
  if (!nombre) e.push('nombre: El nombre del dominio es obligatorio.');
  else if (!FORMATO_DOMINIO.test(nombre)) {
    e.push(
      'nombre: El nombre admite de 1 a 63 letras, números y guiones, sin guion al inicio ni al final.',
    );
  }
  if (!(EXTENSIONES_DOMINIO as readonly unknown[]).includes(d.extension)) {
    e.push('extension: La extensión no está admitida.');
  }
  return e;
}

export const dominiosSimulado: ManejadorSim = (p) => {
  if (!p.ruta.startsWith('/dominios/solicitudes')) return undefined;
  const sesion = exigirSesionCliente();
  const idCliente = sesion.idUsuario ?? 0;
  const d = (p.cuerpo ?? {}) as Cuerpo;
  const nombre = typeof d.nombre === 'string' ? d.nombre.trim().toLowerCase() : '';
  const extension = String(d.extension ?? '');
  const clave = `${p.metodo} ${p.ruta}`;

  if (clave === 'POST /dominios/solicitudes/validacion') {
    return { estado: 200, cuerpo: validacionDe(errores(d)) };
  }

  if (clave === 'POST /dominios/solicitudes/envio') {
    if (errores(d).length) {
      return { estado: 200, cuerpo: { solicitud: { idCliente, nombre, extension }, exito: false, causa: 'La solicitud de dominio no es válida.', xmlGenerado: '' } };
    }
    // D-06: el registrador simulado rechaza los dominios que contienen "rechazo".
    const rechazado = nombre.includes('rechazo');
    envios().set(`${idCliente}|${nombre}${extension}`, rechazado ? 'PENDIENTE_REENVIO' : 'ENVIADA');
    const solicitud = { idCliente, nombre, extension } as DatosSolicitudDominio;
    const r: ResultadoEnvio = {
      solicitud,
      exito: !rechazado,
      ...(rechazado ? { causa: 'El registrador rechazó la solicitud.' } : {}),
      xmlGenerado: `<?xml version="1.0" encoding="UTF-8"?><solicitudDominio><dominio><nombre>${nombre}</nombre><extension>${extension}</extension></dominio></solicitudDominio>`,
    };
    return { estado: 200, cuerpo: r };
  }

  // D-27: el registro usa el resultado del envío anterior.
  if (clave === 'POST /dominios/solicitudes') {
    if (errores(d).length) {
      return { estado: 201, cuerpo: operacionFallida('La solicitud de dominio no es válida.') };
    }
    if (fallaForzada() === 'contingencia') {
      agregarRespaldo();
      return { estado: 202, cuerpo: operacionEnContingencia() };
    }
    const llave = `${idCliente}|${nombre}${extension}`;
    const lista = solicitudes();
    const nueva: SolicitudSim = {
      id: Math.max(0, ...lista.map((s) => s.id)) + 1,
      idCliente,
      nombre,
      extension,
      estado: envios().get(llave) ?? 'REGISTRADA',
    };
    guardar('dominios.v2', [...lista, nueva]);
    envios().delete(llave);
    return {
      estado: 201,
      cuerpo: operacionOk(`La solicitud de ${nombre}${extension} quedó registrada.`, nueva.id),
    };
  }
  return undefined;
};
