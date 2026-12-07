import { DatosDistribuidor, DatosEmpleado } from '../dto';
import { ClienteSim, clientes, fallaForzada } from './estado';
import { detalleCliente } from './clientes.simulado';
import {
  categoriaDe,
  DistribuidorSim,
  distribuidores,
  EmpleadoSim,
  empleados,
  fechaProximaLiquidacion,
  generarCodigoDistribuidor,
  guardarDistribuidores,
  guardarEmpleados,
  hoyIso,
  referidosDe,
  ROLES_SIM,
} from './gestion.estado';
import {
  consultaDe,
  detalleLineas,
  exigirOperacion,
  noEncontrado,
  operacionEnContingencia,
  operacionFallida,
  operacionOk,
  lecturaFallida,
  validacionDe,
} from './comun';
import { agregarRespaldo } from './admin.simulado';
import { ManejadorSim } from './tipos';

/** Clientes de demostración (solo lectura) para que el listado de M-16 tenga datos. */
const CLIENTES_DEMO: ClienteSim[] = [
  demo(11, 'Paula Ríos', 'paula.rios@correo.com', 'artesaniasraquira', 2, true),
  demo(12, 'Hostal Iza', 'reservas@hostaliza.co', 'hostaliza', 1, true),
  demo(13, 'Diego Camargo', 'dcamargo@correo.com', 'dcfotografia', 2, false),
];

function demo(
  id: number,
  nombre: string,
  correo: string,
  sitio: string,
  idPaquete: number,
  activo: boolean,
): ClienteSim {
  return {
    idUsuario: id,
    nombre,
    correo,
    activo,
    telefono: '3105550000',
    lineaResidencia: 'Carrera 10 # 5-20',
    ciudadResidencia: 'Tunja',
    codigoPostalResidencia: '150001',
    lineaFacturacion: 'Carrera 10 # 5-20',
    ciudadFacturacion: 'Tunja',
    codigoPostalFacturacion: '150001',
    ultimos4: '4242',
    franquicia: 'VISA',
    vencimiento: '2029-05-01',
    idSuscripcion: id,
    sitio,
    plataforma: 'UNIX',
    idPaquete,
    idPlan: 3,
    fechaCorte: '2027-01-15',
    distribuidor: '',
    estadoSuscripcion: activo ? 'ACTIVA' : 'CANCELADA',
  };
}

const cargoDe = (id: number): string => ROLES_SIM.find((r) => r.id === id)?.nombre ?? '';

// ---- Validación (mismas reglas que el servicio: campos vacíos, formato) ----

const txt = (v: unknown): string => (typeof v === 'string' ? v.trim() : '');

function erroresPersona(d: Partial<DatosEmpleado>): string[] {
  const e: string[] = [];
  if (!txt(d.nombre)) e.push('nombre: El nombre es obligatorio.');
  if (!txt(d.documento)) e.push('documento: El documento es obligatorio.');
  else if (!/^[A-Za-z0-9.\- ]{4,20}$/.test(txt(d.documento))) {
    e.push('documento: El documento no es válido.');
  }
  if (!txt(d.correo)) e.push('correo: El correo es obligatorio.');
  else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(txt(d.correo))) {
    e.push('correo: El correo no es válido.');
  }
  const digitos = txt(d.telefono).replace(/\D/g, '').length;
  if (digitos < 7 || digitos > 15) e.push('telefono: El teléfono no es válido.');
  return e;
}

/** RN-05: correo y documento únicos; es una regla de negocio (`exito=false`), no un error de campo. */
function duplicado(
  d: { documento: string; correo: string },
  tipo: 'e' | 'd',
  propio?: number,
): string | null {
  const correo = txt(d.correo).toLowerCase();
  const documento = txt(d.documento).toLowerCase();
  const filas: { id: number; tipo: 'e' | 'd'; correo: string; documento: string }[] = [
    ...empleados().map((e) => ({ ...e, tipo: 'e' as const })),
    ...distribuidores().map((x) => ({ ...x, tipo: 'd' as const })),
  ];
  for (const f of filas) {
    if (f.tipo === tipo && f.id === propio) continue;
    if (f.correo.toLowerCase() === correo) return 'Ya existe un usuario con ese correo.';
    if (f.tipo === tipo && f.documento.toLowerCase() === documento) {
      return 'Ya existe un registro con ese documento.';
    }
  }
  if (
    Object.values(clientes()).some((c) => c.correo.toLowerCase() === correo) ||
    CLIENTES_DEMO.some((c) => c.correo.toLowerCase() === correo)
  ) {
    return 'Ya existe un usuario con ese correo.';
  }
  return null;
}

const limpiar = (d: Partial<DatosDistribuidor>) => ({
  nombre: txt(d.nombre),
  documento: txt(d.documento),
  correo: txt(d.correo),
  telefono: txt(d.telefono),
});

// ---- Listados y detalles (formato de api.md) ----

const todosLosClientes = (): ClienteSim[] => [...CLIENTES_DEMO, ...Object.values(clientes())];

const listarClientes = (): string[] =>
  todosLosClientes().map((c) => `${c.idUsuario}|${c.nombre}|${c.correo}|${c.activo}`);

const listarEmpleados = (): string[] =>
  empleados().map((e) => `${e.id}|${e.nombre}|${e.documento}|${cargoDe(e.idCargo)}|${e.activo}`);

const listarDistribuidores = (): string[] =>
  distribuidores().map(
    (d) => `${d.id}|${d.nombre}|${d.codigo}|${categoriaDe(d)}|${referidosDe(d)}|${d.activo}`,
  );

const detalleEmpleado = (e: EmpleadoSim): string[] =>
  detalleLineas([
    ['nombre', e.nombre],
    ['documento', e.documento],
    ['correo', e.correo],
    ['telefono', e.telefono],
    ['idCargo', e.idCargo],
    ['cargo', cargoDe(e.idCargo)],
    ['activo', e.activo],
    ['fechaRegistro', e.fechaRegistro],
  ]);

const detalleDistribuidor = (d: DistribuidorSim): string[] =>
  detalleLineas([
    ['nombre', d.nombre],
    ['documento', d.documento],
    ['correo', d.correo],
    ['telefono', d.telefono],
    ['codigo', d.codigo],
    ['categoria', categoriaDe(d)],
    ['referidos', referidosDe(d)],
    ['fechaProximaLiquidacion', fechaProximaLiquidacion()],
    ['activo', d.activo],
  ]);

function detalleDe(tipo: string, id: number): string[] {
  if (tipo === 'EMPLEADO') {
    const e = empleados().find((x) => x.id === id);
    if (!e) throw noEncontrado('El empleado');
    return detalleEmpleado(e);
  }
  if (tipo === 'DISTRIBUIDOR') {
    const d = distribuidores().find((x) => x.id === id);
    if (!d) throw noEncontrado('El distribuidor');
    return detalleDistribuidor(d);
  }
  const c = todosLosClientes().find((x) => x.idUsuario === id);
  if (!c) throw noEncontrado('El cliente');
  return detalleCliente(c);
}

const LISTADOS: Record<string, () => string[]> = {
  CLIENTE: listarClientes,
  EMPLEADO: listarEmpleados,
  DISTRIBUIDOR: listarDistribuidores,
};

// ---- Escrituras ----

function crearEmpleado(d: DatosEmpleado) {
  if (fallaForzada() === 'contingencia') {
    agregarRespaldo();
    return operacionEnContingencia();
  }
  const dup = duplicado(limpiar(d), 'e');
  if (dup) return operacionFallida(dup);
  const lista = empleados();
  const nuevo: EmpleadoSim = {
    id: Math.max(0, ...lista.map((e) => e.id)) + 1,
    ...limpiar(d),
    idCargo: d.idCargo,
    activo: true,
    fechaRegistro: hoyIso(),
  };
  guardarEmpleados([...lista, nuevo]);
  return operacionOk('Empleado creado.', nuevo.id);
}

function modificarEmpleado(id: number, d: DatosEmpleado) {
  const actual = empleados().find((e) => e.id === id);
  if (!actual) throw noEncontrado('El empleado');
  if (!actual.activo) return operacionFallida('Un empleado inactivo no se puede modificar.');
  if (fallaForzada() === 'contingencia') {
    agregarRespaldo();
    return operacionEnContingencia();
  }
  const dup = duplicado(limpiar(d), 'e', id);
  if (dup) return operacionFallida(dup);
  guardarEmpleados(
    empleados().map((e) => (e.id === id ? { ...e, ...limpiar(d), idCargo: d.idCargo } : e)),
  );
  return operacionOk('Los cambios del empleado se guardaron.', id);
}

function crearDistribuidor(d: DatosDistribuidor) {
  if (fallaForzada() === 'contingencia') {
    agregarRespaldo();
    return operacionEnContingencia();
  }
  const dup = duplicado(limpiar(d), 'd');
  if (dup) return operacionFallida(dup);
  const lista = distribuidores();
  const nuevo: DistribuidorSim = {
    id: Math.max(0, ...lista.map((x) => x.id)) + 1,
    ...limpiar(d),
    codigo: generarCodigoDistribuidor(),
    referidosBase: 0,
    activo: true,
  };
  guardarDistribuidores([...lista, nuevo]);
  return operacionOk(`Distribuidor creado. Código asignado: ${nuevo.codigo}.`, nuevo.id);
}

function modificarDistribuidor(id: number, d: DatosDistribuidor) {
  const actual = distribuidores().find((x) => x.id === id);
  if (!actual) throw noEncontrado('El distribuidor');
  if (!actual.activo) return operacionFallida('Un distribuidor inactivo no se puede modificar.');
  if (fallaForzada() === 'contingencia') {
    agregarRespaldo();
    return operacionEnContingencia();
  }
  const dup = duplicado(limpiar(d), 'd', id);
  if (dup) return operacionFallida(dup);
  guardarDistribuidores(distribuidores().map((x) => (x.id === id ? { ...x, ...limpiar(d) } : x)));
  return operacionOk('Los cambios del distribuidor se guardaron.', id);
}

export const gestionSimulado: ManejadorSim = (p) => {
  if (p.metodo === 'GET' && p.ruta === '/catalogo/roles') {
    exigirOperacion('GESTIONAR_EMPLEADOS');
    if (fallaForzada() === 'caida') return { estado: 200, cuerpo: lecturaFallida() };
    return { estado: 200, cuerpo: consultaDe(ROLES_SIM.map((r) => `${r.id}|${r.nombre}`)) };
  }

  // GET /consultas/{tipo}[/{id}]: los tres tipos de gestión; TICKET lo atiende soporte.
  const c = /^\/consultas\/(CLIENTE|EMPLEADO|DISTRIBUIDOR)(?:\/(\d+))?$/.exec(p.ruta);
  if (c && p.metodo === 'GET') {
    exigirOperacion('CONSULTAR_REGISTROS');
    // D-24: con la BD caída, las lecturas de ResultadoConsulta responden 200 con exito=false.
    if (fallaForzada() === 'caida') return { estado: 200, cuerpo: lecturaFallida() };
    return {
      estado: 200,
      cuerpo: c[2] ? consultaDe([], detalleDe(c[1], Number(c[2]))) : consultaDe(LISTADOS[c[1]]()),
    };
  }

  const m = /^\/(empleados|distribuidores)(\/validacion|\/(\d+))?$/.exec(p.ruta);
  if (!m) return undefined;
  const esEmpleado = m[1] === 'empleados';
  exigirOperacion(esEmpleado ? 'GESTIONAR_EMPLEADOS' : 'GESTIONAR_DISTRIBUIDORES');
  const id = m[3] ? Number(m[3]) : undefined;

  if (p.metodo === 'POST' && m[2] === '/validacion') {
    const d = (p.cuerpo ?? {}) as DatosEmpleado;
    const errores = erroresPersona(d);
    if (esEmpleado && !ROLES_SIM.some((r) => r.id === d.idCargo)) {
      errores.push('idCargo: El cargo no existe.');
    }
    return { estado: 200, cuerpo: validacionDe(errores) };
  }
  if (p.metodo === 'POST' && !m[2]) {
    const cuerpo = esEmpleado
      ? crearEmpleado((p.cuerpo ?? {}) as DatosEmpleado)
      : crearDistribuidor((p.cuerpo ?? {}) as DatosDistribuidor);
    return { estado: cuerpo.enContingencia ? 202 : 201, cuerpo };
  }
  if (p.metodo === 'PUT' && id !== undefined) {
    const cuerpo = esEmpleado
      ? modificarEmpleado(id, (p.cuerpo ?? {}) as DatosEmpleado)
      : modificarDistribuidor(id, (p.cuerpo ?? {}) as DatosDistribuidor);
    return { estado: cuerpo.enContingencia ? 202 : 200, cuerpo };
  }
  if (p.metodo === 'DELETE' && id !== undefined) {
    if (fallaForzada() === 'contingencia') {
      agregarRespaldo();
      return { estado: 202, cuerpo: operacionEnContingencia() };
    }
    if (esEmpleado) {
      const e = empleados().find((x) => x.id === id);
      if (!e) throw noEncontrado('El empleado');
      guardarEmpleados(empleados().map((x) => (x.id === id ? { ...x, activo: false } : x)));
      return { estado: 200, cuerpo: operacionOk('Se dio de baja al empleado.', id) };
    }
    const d = distribuidores().find((x) => x.id === id);
    if (!d) throw noEncontrado('El distribuidor');
    guardarDistribuidores(distribuidores().map((x) => (x.id === id ? { ...x, activo: false } : x)));
    return { estado: 200, cuerpo: operacionOk('Se dio de baja al distribuidor.', id) };
  }
  return undefined;
};
