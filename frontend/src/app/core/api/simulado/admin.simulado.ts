import { ALGORITMOS } from '../contingencia.api';
import { LogSimulacion, ReporteMigracion, ResultadoMigracion, ResultadoSimulacion } from '../dto';
import { guardar, leer } from './almacen';
import { exigirOperacion, noEncontrado, operacionFallida, operacionOk } from './comun';
import { fallaForzada } from './estado';
import { ManejadorSim } from './tipos';

// ---- Contingencia (RT04) ----

/** Eventos pendientes en el respaldo (la pantalla no los lista: D-18). Hay 3 de ejemplo. */
const pendientes = (): number => leer('respaldo.v2', 3);

/** Una escritura que quedó respaldada (202) suma un evento pendiente. */
export function agregarRespaldo(): void {
  guardar('respaldo.v2', pendientes() + 1);
}

// ---- Migración (CU-MIG-01) ----

type EstadoProceso = 'SIMULADA' | 'EJECUTADA' | 'REVERTIDA' | 'CANCELADA';

interface ProcesoSim {
  id: number;
  estado: EstadoProceso;
  leidos: number;
  validos: number;
  invalidos: number;
  entradas: string[];
  migrados: number;
  fechaFin?: string;
}

/** Log de la simulación sobre los registros legados de ejemplo (clientes, hosting y pagos). */
function entradasSimuladas(): string[] {
  const e: string[] = [];
  for (let i = 1; i <= 8; i++) {
    const id = `CL-${String(i).padStart(4, '0')}`;
    if (i === 4) e.push(`ERROR|CLIENTE|${id}|Dirección: la línea es obligatoria`);
    else if (i === 7) e.push(`ERROR|CLIENTE|${id}|Tarjeta: la tarjeta está vencida`);
    else if (i === 2) e.push(`ADVERTENCIA|CLIENTE|${id}|Sin teléfono registrado`);
    else e.push(`INFO|CLIENTE|${id}|Registro válido`);
  }
  for (let i = 1; i <= 6; i++) {
    const id = `HO-${String(i).padStart(4, '0')}`;
    if (i === 5) e.push(`ERROR|HOSTING|${id}|El plan indicado no existe en el catálogo`);
    else e.push(`INFO|HOSTING|${id}|Paquete, plan y plataforma existen en el catálogo`);
  }
  for (let i = 1; i <= 10; i++) {
    const id = `PG-${String(i).padStart(4, '0')}`;
    if (i === 9) e.push(`ERROR|PAGO|${id}|El monto no es válido`);
    else e.push(`INFO|PAGO|${id}|Pago válido`);
  }
  return e;
}

const procesos = (): ProcesoSim[] => leer('migraciones.v2', []);

function proceso(id: number): ProcesoSim {
  const p = procesos().find((x) => x.id === id);
  if (!p) throw noEncontrado('El proceso de migración');
  return p;
}

function guardarProceso(p: ProcesoSim): void {
  guardar(
    'migraciones.v2',
    procesos().map((x) => (x.id === p.id ? p : x)),
  );
}

export const adminSimulado: ManejadorSim = (p) => {
  const clave = `${p.metodo} ${p.ruta}`;

  if (clave === 'PUT /contingencia/algoritmo') {
    exigirOperacion('GESTIONAR_CONTINGENCIA');
    const nombre = (p.cuerpo as { nombre?: unknown } | null)?.nombre;
    if (!(ALGORITMOS as readonly unknown[]).includes(nombre)) {
      return { estado: 200, cuerpo: operacionFallida('El algoritmo no está admitido.') };
    }
    guardar('algoritmo', nombre);
    return {
      estado: 200,
      cuerpo: operacionOk(
        `Algoritmo aplicado: ${nombre}. Los registros pendientes se volvieron a cifrar.`,
      ),
    };
  }
  if (clave === 'POST /contingencia/sincronizacion') {
    exigirOperacion('GESTIONAR_CONTINGENCIA');
    // RN-37: si la base sigue caída no se sincroniza nada y el respaldo no se vacía.
    if (fallaForzada() === 'contingencia') {
      return {
        estado: 200,
        cuerpo: operacionFallida('La base de datos sigue sin responder; el respaldo se conserva.'),
      };
    }
    const n = pendientes();
    guardar('respaldo.v2', 0);
    return {
      estado: 200,
      cuerpo: operacionOk(
        n === 0
          ? 'No había eventos pendientes en el respaldo.'
          : `Se sincronizaron ${n} ${n === 1 ? 'evento' : 'eventos'}. El respaldo quedó al día.`,
      ),
    };
  }

  if (clave === 'POST /migraciones/simulacion') {
    exigirOperacion('MIGRAR_DATOS');
    const lista = procesos();
    const entradas = entradasSimuladas();
    const invalidos = entradas.filter((x) => x.startsWith('ERROR|')).length;
    const nuevo: ProcesoSim = {
      id: Math.max(0, ...lista.map((x) => x.id)) + 1,
      estado: 'SIMULADA',
      leidos: entradas.length,
      validos: entradas.length - invalidos,
      invalidos,
      entradas,
      migrados: 0,
    };
    guardar('migraciones.v2', [...lista, nuevo]);
    const cuerpo: ResultadoSimulacion = {
      idProceso: nuevo.id,
      exito: true,
      registrosLeidos: nuevo.leidos,
    };
    return { estado: 201, cuerpo };
  }

  const m = /^\/migraciones\/(\d+)\/(log|ejecucion|reporte|cancelacion)$/.exec(p.ruta);
  if (!m) return undefined;
  exigirOperacion('MIGRAR_DATOS');
  const proc = proceso(Number(m[1]));

  if (m[2] === 'log' && p.metodo === 'GET') {
    const cuerpo: LogSimulacion = {
      registrosValidos: proc.validos,
      registrosInvalidos: proc.invalidos,
      entradas: proc.entradas,
    };
    return { estado: 200, cuerpo };
  }

  if (m[2] === 'ejecucion' && p.metodo === 'POST') {
    // Solo se ejecuta una migración simulada (RN-33).
    if (proc.estado !== 'SIMULADA') {
      const cuerpo: ResultadoMigracion = {
        exito: false,
        estado: proc.estado === 'EJECUTADA' ? 'EJECUTADA' : 'CANCELADA',
        registrosMigrados: 0,
        causa: `La migración está ${proc.estado.toLowerCase()} y no se puede ejecutar.`,
      };
      return { estado: 200, cuerpo };
    }
    // RN-34: si alguna escritura falla, todo se revierte.
    if (fallaForzada() === 'migracion') {
      guardarProceso({
        ...proc,
        estado: 'REVERTIDA',
        entradas: [
          ...proc.entradas,
          'ERROR|MIGRACION|-|Un correo ya existe en la base de datos; se revirtió todo.',
        ],
      });
      const cuerpo: ResultadoMigracion = {
        exito: false,
        estado: 'REVERTIDA',
        registrosMigrados: 0,
        causa: 'Un correo ya existe en la base de datos; se revirtió todo.',
      };
      return { estado: 200, cuerpo };
    }
    guardarProceso({
      ...proc,
      estado: 'EJECUTADA',
      migrados: proc.validos,
      fechaFin: new Date().toISOString(),
    });
    const cuerpo: ResultadoMigracion = {
      exito: true,
      estado: 'EJECUTADA',
      registrosMigrados: proc.validos,
    };
    return { estado: 200, cuerpo };
  }

  if (m[2] === 'reporte' && p.metodo === 'GET') {
    if (proc.estado !== 'EJECUTADA') throw noEncontrado('El reporte de la migración');
    const de = (tipo: string) =>
      proc.entradas.filter((e) => e.split('|')[1] === tipo && !e.startsWith('ERROR|')).length;
    const cuerpo: ReporteMigracion = {
      idProceso: proc.id,
      clientesMigrados: de('CLIENTE'),
      suscripcionesMigradas: de('HOSTING'),
      pagosMigrados: de('PAGO'),
      fechaFin: proc.fechaFin ?? new Date().toISOString(),
    };
    return { estado: 200, cuerpo };
  }

  if (m[2] === 'cancelacion' && p.metodo === 'POST') {
    if (proc.estado !== 'SIMULADA') {
      return {
        estado: 200,
        cuerpo: operacionFallida(
          `La migración está ${proc.estado.toLowerCase()} y no se puede cancelar.`,
        ),
      };
    }
    guardarProceso({ ...proc, estado: 'CANCELADA' });
    return {
      estado: 200,
      cuerpo: operacionOk('Migración cancelada; el log se conserva y no se escribió ningún dato.'),
    };
  }
  return undefined;
};
