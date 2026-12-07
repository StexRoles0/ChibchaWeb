import { PATRONES } from '../../../shared/formularios/pago';
import { CambiosPerfil, DatosPago, DatosPerfil } from '../dto';
import { PAQUETES_SIM, PLANES_SIM } from './catalogo.simulado';
import {
  ClienteSim,
  clienteActual,
  clientes,
  DOMINIO_BASE,
  fallaForzada,
  guardarCliente,
} from './estado';
import {
  detalleLineas,
  exigirSesionCliente,
  operacionEnContingencia,
  operacionFallida,
  operacionOk,
  servicioNoDisponible,
  validacionDe,
} from './comun';
import { fijarUsuarioSimulado } from './sesiones';
import { ErrorSim, ManejadorSim } from './tipos';

const txt = (v: unknown): string => (typeof v === 'string' ? v.trim() : '');

/** Dirección: cada falla se informa en el campo de la línea, como el backend. */
function erroresDireccion(
  d: Record<string, unknown>,
  linea: string,
  ciudad: string,
  cp: string,
  tipo: string,
): string[] {
  const e: string[] = [];
  if (!txt(d[linea])) e.push(`${linea}: La dirección de ${tipo} es obligatoria.`);
  if (!txt(d[ciudad])) e.push(`${ciudad}: La ciudad de ${tipo} es obligatoria.`);
  if (!/^[A-Za-z0-9]{4,10}$/.test(txt(d[cp]))) {
    e.push(`${cp}: El código postal es alfanumérico, de 4 a 10 caracteres.`);
  }
  return e;
}

/** RN-14 (subdominio único) sobre el sitio del cliente. */
export function sitioOcupado(sitio: string, propio?: string): boolean {
  return (
    ['www', 'admin', 'correo', 'ocupado'].includes(sitio) ||
    Object.values(clientes()).some((c) => c.activo && c.sitio === sitio && c.sitio !== propio)
  );
}

/** `validarDatosPerfil` / parte del `validarRegistro`: lista `"campo: mensaje"`. */
export function erroresPerfil(d: Partial<DatosPerfil>, propio?: string): string[] {
  const e: string[] = [];
  if (!txt(d.nombre)) e.push('nombre: El nombre es obligatorio.');
  const digitos = txt(d.telefono).replace(/\D/g, '').length;
  if (digitos < 7 || digitos > 15) e.push('telefono: El teléfono no es válido.');
  e.push(
    ...erroresDireccion(
      d as Record<string, unknown>,
      'lineaResidencia',
      'ciudadResidencia',
      'codigoPostalResidencia',
      'residencia',
    ),
  );
  if (d.plataforma !== 'WINDOWS' && d.plataforma !== 'UNIX') {
    e.push('plataforma: La plataforma debe ser Windows o Unix.');
  }
  const sitio = txt(d.sitio).toLowerCase();
  if (!sitio) e.push('sitio: El sitio es obligatorio.');
  else if (sitio.length > 63 || !/^[a-z0-9]([a-z0-9-]*[a-z0-9])?$/.test(sitio)) {
    e.push('sitio: El nombre del sitio no es válido.');
  } else if (sitioOcupado(sitio, propio)) {
    e.push(`sitio: El subdominio ${sitio}.${DOMINIO_BASE} ya está en uso.`);
  }
  return e;
}

export function erroresPlan(d: { idPaquete?: unknown; idPlan?: unknown }): string[] {
  const e: string[] = [];
  if (!PAQUETES_SIM.some((p) => p.id === d.idPaquete)) e.push('idPaquete: El paquete no existe.');
  if (!PLANES_SIM.some((p) => p.id === d.idPlan)) e.push('idPlan: El plan no existe.');
  return e;
}

/** RN-10 y RN-11, con el validador simulado (D-06: rechaza tarjetas que terminan en 0002). */
export function erroresPago(d: Partial<DatosPago>, hoy = new Date()): string[] {
  const e = erroresDireccion(
    d as Record<string, unknown>,
    'lineaFacturacion',
    'ciudadFacturacion',
    'codigoPostalFacturacion',
    'facturación',
  );
  const f = d.franquicia;
  if (!f || !(f in PATRONES)) {
    e.push('franquicia: La franquicia no es válida.');
    return e;
  }
  const numero = txt(d.numeroTarjeta);
  if (!numero) e.push('numeroTarjeta: El número de tarjeta es obligatorio.');
  else if (!PATRONES[f].test(numero)) {
    e.push(`numeroTarjeta: El número no corresponde a una tarjeta ${f} válida.`);
  } else if (numero.endsWith('0002')) {
    e.push(
      'numeroTarjeta: La tarjeta fue rechazada por el verificador. Revisa el número y la fecha de vencimiento.',
    );
  }
  const m = /^(\d{4})-(\d{2})-01$/.exec(txt(d.vencimiento));
  if (!m) e.push('vencimiento: El vencimiento debe tener la forma AAAA-MM-01.');
  else {
    const anio = Number(m[1]);
    const mes = Number(m[2]);
    if (anio < hoy.getFullYear() || (anio === hoy.getFullYear() && mes < hoy.getMonth() + 1)) {
      e.push('vencimiento: La tarjeta está vencida.');
    }
  }
  if (!/^\d{3,4}$/.test(txt(d.codigoSeguridad))) {
    e.push('codigoSeguridad: El código de seguridad debe tener 3 o 4 dígitos.');
  }
  return e;
}

export function hoyIso(): string {
  const h = new Date();
  return `${h.getFullYear()}-${String(h.getMonth() + 1).padStart(2, '0')}-${String(h.getDate()).padStart(2, '0')}`;
}

/** Detalle de CLIENTE con las claves fijas de api.md. */
export function detalleCliente(c: ClienteSim): string[] {
  const paquete = PAQUETES_SIM.find((p) => p.id === c.idPaquete);
  const plan = PLANES_SIM.find((p) => p.id === c.idPlan);
  return detalleLineas([
    ['nombre', c.nombre],
    ['correo', c.correo],
    ['telefono', c.telefono],
    ['residencia', `${c.lineaResidencia}, ${c.ciudadResidencia}`],
    ['facturacion', `${c.lineaFacturacion}, ${c.ciudadFacturacion}`],
    ['tarjeta', `${c.franquicia} •••• ${c.ultimos4}`],
    ['sitio', `${c.sitio}.${DOMINIO_BASE}`],
    ['plataforma', c.plataforma],
    ['paquete', paquete?.nombre ?? ''],
    ['plan', plan?.nombre ?? ''],
    ['estadoSuscripcion', c.estadoSuscripcion ?? (c.activo ? 'ACTIVA' : 'CANCELADA')],
    ['fechaCorte', c.fechaCorte],
    ['distribuidor', c.distribuidor],
    ['activo', c.activo],
  ]);
}

/** `consultarPerfil`: el número de tarjeta va enmascarado y el código de seguridad vacío. */
export function perfilDe(c: ClienteSim): CambiosPerfil {
  return {
    datosPersonales: {
      nombre: c.nombre,
      correo: c.correo,
      telefono: c.telefono,
      lineaResidencia: c.lineaResidencia,
      ciudadResidencia: c.ciudadResidencia,
      codigoPostalResidencia: c.codigoPostalResidencia,
      sitio: c.sitio,
      plataforma: c.plataforma,
    },
    idPaquete: c.idPaquete,
    idPlan: c.idPlan,
    datosPago: {
      lineaFacturacion: c.lineaFacturacion,
      ciudadFacturacion: c.ciudadFacturacion,
      codigoPostalFacturacion: c.codigoPostalFacturacion,
      numeroTarjeta: `•••• ${c.ultimos4}`,
      vencimiento: c.vencimiento,
      codigoSeguridad: '',
      franquicia: c.franquicia,
    },
  };
}

function exigirCliente(): ClienteSim {
  exigirSesionCliente();
  const c = clienteActual();
  if (!c) throw new ErrorSim(401, { codigo: 'NO_AUTENTICADO', mensaje: 'No hay sesión' });
  return c;
}

export const clientesSimulado: ManejadorSim = (p) => {
  const clave = `${p.metodo} ${p.ruta}`;
  if (!p.ruta.startsWith('/clientes/me')) return undefined;
  const c = exigirCliente();

  if (clave === 'GET /clientes/me') {
    if (fallaForzada() === 'caida') throw servicioNoDisponible();
    return { estado: 200, cuerpo: perfilDe(c) };
  }

  if (clave === 'POST /clientes/me/validacion-perfil') {
    return {
      estado: 200,
      cuerpo: validacionDe(erroresPerfil((p.cuerpo ?? {}) as DatosPerfil, c.sitio)),
    };
  }

  if (clave === 'POST /clientes/me/validacion-pago') {
    return { estado: 200, cuerpo: validacionDe(erroresPago((p.cuerpo ?? {}) as DatosPago)) };
  }

  if (clave === 'POST /clientes/me/verificacion-correo') {
    const escrito = txt((p.cuerpo as { correoIngresado?: unknown } | null)?.correoIngresado);
    return {
      estado: 200,
      cuerpo: validacionDe(
        escrito.toLowerCase() === c.correo.toLowerCase()
          ? []
          : ['correoIngresado: El correo no coincide con el registrado.'],
      ),
    };
  }

  if (clave === 'PATCH /clientes/me') {
    const d = (p.cuerpo ?? {}) as CambiosPerfil;
    const partes = [
      d.datosPersonales !== undefined,
      d.idPaquete !== undefined || d.idPlan !== undefined,
      d.datosPago !== undefined,
    ].filter(Boolean).length;
    if (partes !== 1) {
      return {
        estado: 200,
        cuerpo: operacionFallida('Se modifica una sola parte del perfil a la vez.'),
      };
    }
    const nuevo = { ...c };
    if (d.datosPersonales) {
      const e = erroresPerfil(d.datosPersonales, c.sitio);
      if (e.length)
        return { estado: 200, cuerpo: operacionFallida('Los datos personales no son válidos.') };
      const x = d.datosPersonales;
      Object.assign(nuevo, {
        telefono: txt(x.telefono),
        lineaResidencia: txt(x.lineaResidencia),
        ciudadResidencia: txt(x.ciudadResidencia),
        codigoPostalResidencia: txt(x.codigoPostalResidencia),
        sitio: txt(x.sitio).toLowerCase(),
        plataforma: x.plataforma,
      });
    } else if (d.datosPago) {
      if (erroresPago(d.datosPago).length) {
        return { estado: 200, cuerpo: operacionFallida('Los datos de pago no son válidos.') };
      }
      const x = d.datosPago;
      Object.assign(nuevo, {
        lineaFacturacion: txt(x.lineaFacturacion),
        ciudadFacturacion: txt(x.ciudadFacturacion),
        codigoPostalFacturacion: txt(x.codigoPostalFacturacion),
        ultimos4: txt(x.numeroTarjeta).slice(-4),
        franquicia: x.franquicia,
        vencimiento: x.vencimiento,
      });
    } else {
      if (erroresPlan(d).length) {
        return { estado: 200, cuerpo: operacionFallida('El paquete o el plan elegido no existe.') };
      }
      Object.assign(nuevo, { idPaquete: d.idPaquete, idPlan: d.idPlan });
    }
    if (fallaForzada() === 'contingencia') {
      return { estado: 202, cuerpo: operacionEnContingencia() };
    }
    guardarCliente(nuevo);
    return {
      estado: 200,
      cuerpo: operacionOk(
        d.idPaquete !== undefined
          ? 'Listo: el nuevo paquete y plan se aplican desde tu próximo corte.'
          : 'Cambios guardados.',
      ),
    };
  }

  if (clave === 'DELETE /clientes/me') {
    if (fallaForzada() === 'contingencia')
      return { estado: 202, cuerpo: operacionEnContingencia() };
    guardarCliente({ ...c, activo: false, estadoSuscripcion: 'CANCELADA' });
    fijarUsuarioSimulado('anonimo');
    return {
      estado: 200,
      cuerpo: operacionOk('Tu perfil quedó inactivo y tu suscripción se canceló.'),
    };
  }
  return undefined;
};
