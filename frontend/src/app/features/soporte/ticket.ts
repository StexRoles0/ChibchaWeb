import { ResultadoConsulta } from '../../core/api/dto';
import { valoresDe, camposDeDetalle } from '../../core/resultados';

/** Niveles de servicio (reglas-negocio.md): Soporte (1) → Gestión (2) → Desarrollo (3, último). */
export const NIVELES = ['Soporte', 'Gestión', 'Desarrollo'];

export interface Movimiento {
  fecha: string;
  responsable: string;
  estado: string;
  nivel: string;
  observacion: string;
}

/** Fila de `consultarTicketsDiario`: `id|categoria|nivel|estado|fechaCreacion`. */
export interface FilaTicket {
  id: number;
  categoria: string;
  nivel: string;
  estado: string;
  fechaCreacion: string;
}

export interface Ticket {
  id: number;
  categoria: string;
  estado: string;
  nivel: string;
  reportante: string;
  fechaCreacion: string;
  descripcion: string;
  movimientos: Movimiento[];
}

/** Nombre del nivel siguiente, o `null` si ya es el último (o no se reconoce). */
export function nivelSiguiente(nivel: string): string | null {
  const i = NIVELES.indexOf(nivel);
  return i >= 0 && i < NIVELES.length - 1 ? NIVELES[i + 1] : null;
}

export function aFilaTicket(campos: string[]): FilaTicket {
  const [id, categoria = '', nivel = '', estado = '', ...fecha] = campos;
  return {
    id: Number(id),
    categoria,
    nivel,
    estado: estado.toUpperCase(),
    fechaCreacion: fecha.join('|'),
  };
}

/**
 * `ResultadoConsulta.detalleRegistro` de un ticket → objeto. `movimiento` se repite:
 * `"2026-11-16 10:30|Ana Ruiz|ESCALADO|Gestión|observación"`.
 */
export function aTicket(id: number, r: ResultadoConsulta): Ticket {
  const simples = camposDeDetalle(r.detalleRegistro);
  const movimientos: Movimiento[] = valoresDe(r.detalleRegistro, 'movimiento').map((valor) => {
    const [fecha = '', responsable = '', estado = '', nivel = '', ...resto] = valor.split('|');
    return { fecha, responsable, estado, nivel, observacion: resto.join('|') };
  });
  return {
    id,
    categoria: simples['categoria'] ?? '',
    estado: (simples['estado'] ?? '').toUpperCase(),
    nivel: simples['nivel'] ?? '',
    reportante: simples['reportante'] ?? '',
    fechaCreacion: simples['fechaCreacion'] ?? '',
    descripcion: simples['descripcion'] ?? '',
    movimientos,
  };
}
