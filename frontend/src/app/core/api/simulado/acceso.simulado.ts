import { DatosPago, DatosPerfil, DatosRegistro, ResultadoVerificacionCodigo } from '../dto';
import { guardar, leer, borrar } from './almacen';
import {
  ClienteSim,
  abrirSesionCliente,
  abrirSesionPendiente,
  clientes,
  fallaForzada,
  guardarCliente,
  identidadPendiente,
  sesionActual,
  sesionDeCliente,
} from './estado';
import { distribuidorActivoPorCodigo } from './gestion.estado';
import { erroresPago, erroresPerfil, erroresPlan, hoyIso } from './clientes.simulado';
import { agregarRespaldo } from './admin.simulado';
import { operacionEnContingencia, operacionOk, validacionDe } from './comun';
import { fijarUsuarioSimulado, USUARIOS_SIMULADOS, UsuarioSimulado } from './sesiones';
import { ErrorSim, ManejadorSim } from './tipos';

const EMPLEADOS: Record<string, UsuarioSimulado> = {
  'gestion@chibchaweb.co': 'gestion',
  'soporte@chibchaweb.co': 'soporte',
  'admin@chibchaweb.co': 'admin',
};

/** Tres intentos fallidos bloquean el acceso (RN-04); el bloqueo simulado dura 5 minutos. */
const MAX_INTENTOS = 3;
const MS_BLOQUEO = 5 * 60 * 1000;

const noAutenticado = () =>
  new ErrorSim(401, { codigo: 'NO_AUTENTICADO', mensaje: 'No hay sesión' });

const bloqueado = () =>
  new ErrorSim(403, {
    codigo: 'ACCESO_BLOQUEADO',
    mensaje: 'Superaste los tres intentos permitidos. El acceso está bloqueado temporalmente.',
  });

/** Cuenta un intento fallido; al tercero bloquea. Devuelve el error que corresponde. */
function intentoFallido(): ErrorSim {
  const n = leer<number>('intentos', 0) + 1;
  if (n >= MAX_INTENTOS) {
    guardar('intentos', 0);
    guardar('bloqueoHasta', Date.now() + MS_BLOQUEO);
    return bloqueado();
  }
  guardar('intentos', n);
  return new ErrorSim(401, {
    codigo: 'AUTORIZACION_FALLIDA',
    mensaje: 'No se pudo completar el acceso. Inténtalo de nuevo.',
  });
}

/** "laura.gomez@correo.co" → "Laura Gomez" */
export function nombreDeCorreo(correo: string): string {
  return correo
    .split('@')[0]
    .split(/[._-]+/)
    .filter(Boolean)
    .map((p) => p.charAt(0).toUpperCase() + p.slice(1))
    .join(' ');
}

type CuerpoRegistro = Partial<Omit<DatosRegistro, 'cuenta'>>;

/** `registrarse`: valida como el servicio y crea el cliente (RN-04: corte = hoy). */
function registrarSim(d: CuerpoRegistro, nombre: string, correo: string): ClienteSim {
  const perfil = d.perfil as DatosPerfil;
  const pago = d.pago as DatosPago;
  let distribuidor = '';
  if (d.codigoDistribuidor) {
    const dist = distribuidorActivoPorCodigo(d.codigoDistribuidor);
    if (dist) distribuidor = `${dist.nombre} (${dist.codigo})`;
  }
  const n = Object.keys(clientes()).length;
  const cliente: ClienteSim = {
    idUsuario: 100 + n,
    nombre: nombre.trim(),
    correo,
    activo: true,
    telefono: perfil.telefono.trim(),
    lineaResidencia: perfil.lineaResidencia.trim(),
    ciudadResidencia: perfil.ciudadResidencia.trim(),
    codigoPostalResidencia: perfil.codigoPostalResidencia.trim(),
    lineaFacturacion: pago.lineaFacturacion.trim(),
    ciudadFacturacion: pago.ciudadFacturacion.trim(),
    codigoPostalFacturacion: pago.codigoPostalFacturacion.trim(),
    ultimos4: pago.numeroTarjeta.slice(-4),
    franquicia: pago.franquicia,
    vencimiento: pago.vencimiento,
    idSuscripcion: 100 + n,
    sitio: perfil.sitio.trim().toLowerCase(),
    plataforma: perfil.plataforma,
    idPaquete: d.idPaquete as number,
    idPlan: d.idPlan as number,
    fechaCorte: hoyIso(),
    distribuidor,
    estadoSuscripcion: 'ACTIVA',
  };
  guardarCliente(cliente);
  return cliente;
}

export const accesoSimulado: ManejadorSim = (p) => {
  const clave = `${p.metodo} ${p.ruta}`;

  if (clave === 'GET /auth/sesion') {
    const s = sesionActual();
    if (!s) throw noAutenticado();
    return { estado: 200, cuerpo: s };
  }

  if (clave === 'GET /auth/oauth/inicio') {
    const correo = p.query.get('correo')?.trim();
    if (!correo) {
      throw new ErrorSim(400, {
        codigo: 'SOLICITUD_INVALIDA',
        mensaje: 'Con el proveedor simulado, el correo es obligatorio.',
      });
    }
    const estado = Math.random().toString(36).slice(2, 10);
    guardar('estado', estado);
    return {
      estado: 200,
      cuerpo: { url: `/auth/callback?code=dev:${encodeURIComponent(correo)}&state=${estado}` },
    };
  }

  if (clave === 'POST /auth/oauth/callback') {
    if (leer<number>('bloqueoHasta', 0) > Date.now()) throw bloqueado();
    const { codigo, estado } = (p.cuerpo ?? {}) as { codigo?: string; estado?: string };
    const esperado = leer<string>('estado', '');
    borrar('estado');
    // `dev:falla` simula un fallo de autenticación del proveedor.
    if (!codigo?.startsWith('dev:') || codigo === 'dev:falla' || !estado || estado !== esperado) {
      throw intentoFallido();
    }
    guardar('intentos', 0);
    const correo = decodeURIComponent(codigo.slice(4)).trim().toLowerCase();
    if (correo === 'inactivo@correo.co' || fallaForzada() === 'inactivo') {
      throw new ErrorSim(403, {
        codigo: 'USUARIO_INACTIVO',
        mensaje: 'Tu cuenta está dada de baja.',
      });
    }
    const empleado = EMPLEADOS[correo];
    if (empleado) {
      fijarUsuarioSimulado(empleado);
      return { estado: 200, cuerpo: USUARIOS_SIMULADOS[empleado] };
    }
    const cliente = clientes()[correo];
    if (cliente) {
      if (!cliente.activo) {
        throw new ErrorSim(403, {
          codigo: 'USUARIO_INACTIVO',
          mensaje: 'Tu cuenta está dada de baja.',
        });
      }
      abrirSesionCliente(correo);
      return { estado: 200, cuerpo: sesionDeCliente(cliente) };
    }
    abrirSesionPendiente(nombreDeCorreo(correo), correo);
    return { estado: 200, cuerpo: sesionActual() };
  }

  if (clave === 'POST /auth/logout') {
    fijarUsuarioSimulado('anonimo');
    return { estado: 204 };
  }

  if (!p.ruta.startsWith('/auth/registro')) return undefined;
  const identidad = identidadPendiente();
  if (sesionActual()?.registrado !== false || !identidad) throw noAutenticado();
  const d = (p.cuerpo ?? {}) as CuerpoRegistro;

  if (clave === 'POST /auth/registro/validacion') {
    const errores = erroresPerfil({ ...d.perfil, nombre: d.perfil?.nombre ?? identidad.nombre });
    if (d.idPaquete !== undefined || d.idPlan !== undefined) errores.push(...erroresPlan(d));
    return { estado: 200, cuerpo: validacionDe(errores) };
  }

  if (clave === 'POST /auth/registro/validacion-pago') {
    return { estado: 200, cuerpo: validacionDe(erroresPago(d.pago ?? {})) };
  }

  if (clave === 'POST /auth/registro/codigo-distribuidor') {
    const codigo = (p.cuerpo as { codigoDistribuidor?: string } | null)?.codigoDistribuidor ?? '';
    const dist = distribuidorActivoPorCodigo(codigo);
    const r: ResultadoVerificacionCodigo = dist
      ? { valido: true, idDistribuidor: dist.id, nombreDistribuidor: dist.nombre }
      : { valido: false };
    return { estado: 200, cuerpo: r };
  }

  if (clave === 'POST /auth/registro') {
    const errores = [
      ...erroresPerfil({ ...d.perfil, nombre: identidad.nombre }),
      ...erroresPlan(d),
      ...erroresPago(d.pago ?? {}),
    ];
    if (errores.length) {
      return {
        estado: 201,
        cuerpo: {
          exito: false,
          mensaje: 'Los datos del registro no son válidos.',
          enContingencia: false,
        },
      };
    }
    if (fallaForzada() === 'contingencia') {
      agregarRespaldo();
      return { estado: 202, cuerpo: operacionEnContingencia() };
    }
    const cliente = registrarSim(d, identidad.nombre, identidad.correo);
    abrirSesionCliente(cliente.correo);
    return { estado: 201, cuerpo: operacionOk('Tu cuenta quedó creada.', cliente.idUsuario) };
  }
  return undefined;
};
