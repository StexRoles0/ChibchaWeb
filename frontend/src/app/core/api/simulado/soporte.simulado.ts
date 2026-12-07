import { guardar, leer } from './almacen';
import {
  consultaDe,
  detalleLineas,
  dosDigitos,
  exigirAutenticado,
  exigirOperacion,
  fechaHoraLocal,
  fechaLocalDe,
  noEncontrado,
  operacionEnContingencia,
  operacionFallida,
  operacionOk,
  validacionDe,
} from './comun';
import { agregarRespaldo } from './admin.simulado';
import { fallaForzada } from './estado';
import { ManejadorSim, PeticionSim } from './tipos';

/** Niveles de servicio: Soporte (1) → Gestión (2) → Desarrollo (3, último). */
export const NIVELES_SIM = ['Soporte', 'Gestión', 'Desarrollo'];

interface TicketSim {
  id: number;
  categoria: string;
  estado: 'ABIERTO' | 'ESCALADO' | 'RESUELTO';
  nivel: 1 | 2 | 3;
  reportante: string;
  correo: string;
  /** ISO 8601 con zona. */
  fechaCreacion: string;
  descripcion: string;
  movimientos: string[];
}

function hace(dias: number, hora: number, minuto: number): string {
  const d = new Date();
  d.setDate(d.getDate() - dias);
  d.setHours(hora, minuto, 0, 0);
  return d.toISOString();
}

/** Tickets sembrados (relativos a hoy) con los datos de los mockups M-10 y M-17. */
function semilla(): TicketSim[] {
  const base = {
    movimientos: [] as string[],
    nivel: 1 as const,
    estado: 'ABIERTO' as const,
  };
  const steven = { reportante: 'Steven Navarro (cliente)', correo: 'steven@correo.co' };
  return [
    {
      ...base,
      ...steven,
      id: 1042,
      categoria: 'RENDIMIENTO',
      fechaCreacion: hace(0, 9, 14),
      descripcion: 'El sitio tarda más de 10 segundos en cargar desde esta mañana.',
    },
    {
      ...base,
      id: 1041,
      categoria: 'CORREO',
      reportante: 'Paula Ríos (cliente)',
      correo: 'paula.rios@correo.com',
      fechaCreacion: hace(0, 8, 40),
      descripcion: 'No puedo enviar correos desde mi cuenta del dominio.',
    },
    {
      ...base,
      ...steven,
      id: 1038,
      categoria: 'CORREO',
      estado: 'ESCALADO',
      nivel: 2,
      fechaCreacion: hace(1, 16, 5),
      descripcion: 'Los correos del dominio llegan a spam.',
      movimientos: [
        `${fechaHoraLocal(new Date(hace(1, 16, 50)))}|Sergio Soporte|ESCALADO|Gestión|Requiere revisión de la configuración del dominio.`,
      ],
    },
    {
      ...base,
      id: 1035,
      categoria: 'DOMINIO',
      reportante: 'Hostal Iza (cliente)',
      correo: 'reservas@hostaliza.co',
      fechaCreacion: hace(2, 11, 20),
      descripcion: 'Pedí un dominio hace días y no veo respuesta.',
    },
    {
      ...base,
      id: 1029,
      categoria: 'OTRA',
      estado: 'ESCALADO',
      nivel: 3,
      reportante: 'Gabriela Gestión (empleado)',
      correo: 'gestion@chibchaweb.co',
      fechaCreacion: hace(4, 14, 0),
      descripcion: 'El reporte mensual de comisiones tarda demasiado en abrir.',
      movimientos: [
        `${fechaHoraLocal(new Date(hace(4, 14, 30)))}|Sergio Soporte|ESCALADO|Gestión|Se revisó el reporte sin hallazgos.`,
        `${fechaHoraLocal(new Date(hace(3, 9, 10)))}|Gabriela Gestión|ESCALADO|Desarrollo|Caché saturada; se requiere revisión de desarrollo.`,
      ],
    },
    {
      ...base,
      id: 1020,
      categoria: 'BASE_DATOS',
      estado: 'RESUELTO',
      reportante: 'Diego Camargo (cliente)',
      correo: 'dcamargo@correo.com',
      fechaCreacion: hace(6, 10, 0),
      descripcion: 'No puedo conectarme a la base de datos del sitio.',
      movimientos: [
        `${fechaHoraLocal(new Date(hace(6, 12, 0)))}|Sergio Soporte|RESUELTO|Soporte|Se restableció la conexión.`,
      ],
    },
    {
      ...base,
      ...steven,
      id: 991,
      categoria: 'DOMINIO',
      estado: 'RESUELTO',
      fechaCreacion: hace(9, 15, 0),
      descripcion: 'El dominio no resuelve.',
      movimientos: [
        `${fechaHoraLocal(new Date(hace(9, 16, 0)))}|Sergio Soporte|RESUELTO|Soporte|Se corrigió el registro DNS.`,
      ],
    },
  ];
}

const tickets = (): TicketSim[] => {
  const guardados = leer<TicketSim[] | null>('tickets.v2', null);
  if (guardados) return guardados;
  const inicial = semilla();
  guardar('tickets.v2', inicial);
  return inicial;
};

const nombreNivel = (n: number): string => NIVELES_SIM[n - 1] ?? '';

/** `consultarTicketsDiario`: `id|categoria|nivel|estado|fechaCreacion`. */
const linea = (t: TicketSim): string =>
  `${t.id}|${t.categoria}|${nombreNivel(t.nivel)}|${t.estado}|${t.fechaCreacion}`;

/** `consultarDetalle(TICKET, id)`; `movimiento` se repite. */
const detalle = (t: TicketSim): string[] => [
  ...detalleLineas([
    ['categoria', t.categoria],
    ['estado', t.estado],
    ['nivel', nombreNivel(t.nivel)],
    ['reportante', t.reportante],
    ['fechaCreacion', t.fechaCreacion],
    ['descripcion', t.descripcion],
  ]),
  ...t.movimientos.map((m) => `movimiento: ${m}`),
];

const porId = (id: number): TicketSim => {
  const t = tickets().find((x) => x.id === id);
  if (!t) throw noEncontrado('El ticket');
  return t;
};

const masReciente = (a: TicketSim, b: TicketSim): number =>
  b.fechaCreacion.localeCompare(a.fechaCreacion) || b.id - a.id;

/** RN-31: creados ese día más todos los que siguen abiertos, sin repetir, del más reciente al más antiguo. */
function diarios(fecha: string): TicketSim[] {
  return tickets()
    .filter((t) => fechaLocalDe(t.fechaCreacion) === fecha || t.estado !== 'RESUELTO')
    .sort(masReciente);
}

function guardarTicket(t: TicketSim): void {
  guardar(
    'tickets.v2',
    tickets().map((x) => (x.id === t.id ? t : x)),
  );
}

const CATEGORIAS = ['RENDIMIENTO', 'CORREO', 'BASE_DATOS', 'DOMINIO', 'OTRA'];

function erroresTicket(cuerpo: unknown): string[] {
  const d = (cuerpo ?? {}) as { categoria?: unknown; descripcion?: unknown };
  const e: string[] = [];
  if (typeof d.categoria !== 'string' || !CATEGORIAS.includes(d.categoria.trim().toUpperCase())) {
    e.push('categoria: El tipo de novedad es obligatorio.');
  }
  if (typeof d.descripcion !== 'string' || !d.descripcion.trim()) {
    e.push('descripcion: La descripción es obligatoria.');
  }
  return e;
}

function crear(cuerpo: unknown) {
  const s = exigirAutenticado();
  if (erroresTicket(cuerpo).length) return operacionFallida('El reporte no es válido.');
  if (fallaForzada() === 'contingencia') {
    agregarRespaldo();
    return operacionEnContingencia();
  }
  const d = cuerpo as { categoria: string; descripcion: string };
  const lista = tickets();
  const nuevo: TicketSim = {
    id: Math.max(0, ...lista.map((x) => x.id)) + 1,
    categoria: d.categoria.trim().toUpperCase(),
    estado: 'ABIERTO',
    nivel: 1,
    reportante: `${s.datosAutenticados.nombre} (${s.tipoUsuario === 'CLIENTE' ? 'cliente' : 'empleado'})`,
    correo: s.datosAutenticados.correo,
    fechaCreacion: new Date().toISOString(),
    descripcion: d.descripcion.trim(),
    movimientos: [],
  };
  guardar('tickets.v2', [...lista, nuevo]);
  return operacionOk(`Ticket #${nuevo.id} registrado.`, nuevo.id);
}

/** RN-30: escalar o resolver con observación obligatoria; cada cambio deja un movimiento. */
function cambiar(id: number, cuerpo: unknown, escalar: boolean) {
  const s = exigirOperacion('ATENDER_TICKETS');
  const t = porId(id);
  const d = (cuerpo ?? {}) as { observacion?: unknown };
  const observacion = typeof d.observacion === 'string' ? d.observacion.trim() : '';
  if (!observacion) return operacionFallida('La observación es obligatoria.');
  if (t.estado === 'RESUELTO') return operacionFallida('El ticket ya está resuelto.');
  let nuevo: TicketSim;
  if (escalar) {
    if (t.nivel === NIVELES_SIM.length) {
      return operacionFallida('El ticket ya está en el último nivel de servicio.');
    }
    nuevo = { ...t, nivel: (t.nivel + 1) as 2 | 3, estado: 'ESCALADO' };
  } else {
    nuevo = { ...t, estado: 'RESUELTO' };
  }
  if (fallaForzada() === 'contingencia') {
    agregarRespaldo();
    return operacionEnContingencia();
  }
  nuevo.movimientos = [
    ...t.movimientos,
    `${fechaHoraLocal()}|${s.datosAutenticados.nombre}|${nuevo.estado}|${nombreNivel(nuevo.nivel)}|${observacion}`,
  ];
  guardarTicket(nuevo);
  return operacionOk(
    escalar
      ? `Ticket #${id} escalado a ${nombreNivel(nuevo.nivel)}.`
      : `Ticket #${id} marcado como resuelto.`,
    id,
  );
}

const FECHA = /^\d{4}-\d{2}-\d{2}$/;
const hoy = (): string => {
  const h = new Date();
  return `${h.getFullYear()}-${dosDigitos(h.getMonth() + 1)}-${dosDigitos(h.getDate())}`;
};

export const soporteSimulado: ManejadorSim = (p: PeticionSim) => {
  const clave = `${p.metodo} ${p.ruta}`;

  if (clave === 'POST /tickets/validacion') {
    exigirAutenticado();
    return { estado: 200, cuerpo: validacionDe(erroresTicket(p.cuerpo)) };
  }
  if (clave === 'POST /tickets') {
    const r = crear(p.cuerpo);
    return { estado: r.enContingencia ? 202 : 201, cuerpo: r };
  }
  if (clave === 'GET /tickets/diarios') {
    exigirOperacion('ATENDER_TICKETS');
    const fecha = p.query.get('fecha') || hoy();
    if (!FECHA.test(fecha) || Number.isNaN(Date.parse(fecha))) {
      return {
        estado: 200,
        cuerpo: {
          exito: false,
          mensaje: 'La fecha debe tener el formato AAAA-MM-DD.',
          registros: [],
          detalleRegistro: [],
        },
      };
    }
    if (fallaForzada() === 'caida') {
      return {
        estado: 200,
        cuerpo: {
          exito: false,
          mensaje: 'Los tickets no pudieron obtenerse.',
          registros: [],
          detalleRegistro: [],
        },
      };
    }
    return { estado: 200, cuerpo: consultaDe(diarios(fecha).map(linea)) };
  }

  const t = /^\/tickets\/(\d+)\/(resolver|escalar)$/.exec(p.ruta);
  if (t && p.metodo === 'POST') {
    const r = cambiar(Number(t[1]), p.cuerpo, t[2] === 'escalar');
    return { estado: r.enContingencia ? 202 : 200, cuerpo: r };
  }

  // GET /consultas/TICKET/{id}: solo detalle, con el permiso ATENDER_TICKETS (CU-CON-02).
  const c = /^\/consultas\/TICKET\/(\d+)$/.exec(p.ruta);
  if (c && p.metodo === 'GET') {
    exigirOperacion('ATENDER_TICKETS');
    return { estado: 200, cuerpo: consultaDe([], detalle(porId(Number(c[1])))) };
  }
  return undefined;
};
