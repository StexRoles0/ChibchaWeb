import { computed, inject, Injectable, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { MigracionApi } from '../../core/api/migracion.api';
import { ReporteMigracion } from '../../core/api/dto';
import { ErrorApi } from '../../core/errores';

export interface EntradaLog {
  /** `INFO`, `ADVERTENCIA` o `ERROR`. */
  nivel: string;
  tipo: string;
  idLegado: string;
  mensaje: string;
}

export type EstadoProceso = 'SIMULADA' | 'EJECUTADA' | 'REVERTIDA' | 'CANCELADA';

export interface Proceso {
  id: number;
  /** `SIMULADA` hasta ejecutar o cancelar (RN-33). */
  estado: EstadoProceso;
  validos: number;
  invalidos: number;
  entradas: EntradaLog[];
}

export interface ResumenTipo {
  tipo: string;
  titulo: string;
  validos: number;
  leidos: number;
}

/** Cómo terminó la última acción, para mostrarlo arriba del log. */
export type ResultadoFinal =
  | { estado: 'EJECUTADA'; migrados: number; reporte: ReporteMigracion | null }
  | { estado: 'REVERTIDA'; causa: string }
  | { estado: 'CANCELADA'; mensaje: string };

const TIPOS: { tipo: string; titulo: string }[] = [
  { tipo: 'CLIENTE', titulo: 'Clientes' },
  { tipo: 'HOSTING', titulo: 'Registros de hosting' },
  { tipo: 'PAGO', titulo: 'Historial de pagos' },
];

/** `"NIVEL|tipo|idLegado|mensaje"` → entrada del log (el mensaje puede contener `|`). */
export function aEntrada(texto: string): EntradaLog {
  const [nivel = '', tipo = '', idLegado = '', ...resto] = texto.split('|');
  return {
    nivel: nivel.toUpperCase(),
    tipo: tipo.toUpperCase(),
    idLegado,
    mensaje: resto.join('|'),
  };
}

/**
 * Estado de la migración en curso (CU-MIG-01), en dos fases: `simularMigracion` →
 * `generarLogSimulacion` → (revisión manual) → `ejecutarMigracion` → `generarReporteFinal`.
 * Vive mientras dure el área de administración: el contrato no tiene un `GET` del proceso, así
 * que solo se conoce el que se simuló aquí.
 */
@Injectable()
export class MigracionStore {
  private readonly api = inject(MigracionApi);

  private readonly _proceso = signal<Proceso | null>(null);
  readonly proceso = this._proceso.asReadonly();
  readonly ocupado = signal<'simulando' | 'ejecutando' | 'cancelando' | null>(null);
  readonly error = signal<string | null>(null);
  /** Resultado de la última ejecución o cancelación, para mostrarlo. */
  readonly resultado = signal<ResultadoFinal | null>(null);

  /** Cada tarjeta se deriva del log: una entrada por registro leído. */
  readonly resumen = computed<ResumenTipo[]>(() => {
    const p = this._proceso();
    if (!p) return [];
    return TIPOS.map(({ tipo, titulo }) => {
      const propias = p.entradas.filter((e) => e.tipo === tipo);
      return {
        tipo,
        titulo,
        leidos: propias.length,
        validos: propias.filter((e) => e.nivel !== 'ERROR').length,
      };
    });
  });

  /** *Ejecutar migración real* solo se habilita con un proceso `SIMULADA`. */
  readonly puedeEjecutar = computed(
    () => this._proceso()?.estado === 'SIMULADA' && this.ocupado() === null,
  );

  private async leerLog(id: number): Promise<Pick<Proceso, 'validos' | 'invalidos' | 'entradas'>> {
    const log = await firstValueFrom(this.api.generarLogSimulacion(id));
    return {
      validos: log.registrosValidos,
      invalidos: log.registrosInvalidos,
      entradas: log.entradas.map(aEntrada),
    };
  }

  /** Fase 1: `simularMigracion` y `generarLogSimulacion`. */
  async simular(): Promise<void> {
    this.ocupado.set('simulando');
    this.error.set(null);
    this.resultado.set(null);
    try {
      const r = await firstValueFrom(this.api.simularMigracion());
      if (!r.exito) {
        this.error.set('No se pudo leer el sistema legado; la simulación no se realizó.');
        return;
      }
      this._proceso.set({
        id: r.idProceso,
        estado: 'SIMULADA',
        ...(await this.leerLog(r.idProceso)),
      });
    } catch (e) {
      this.error.set((e as ErrorApi).mensaje);
    } finally {
      this.ocupado.set(null);
    }
  }

  /** Fase 2: `ejecutarMigracion` y, si salió bien, `generarReporteFinal`; si se revirtió, el log de errores. */
  async ejecutar(): Promise<void> {
    const p = this._proceso();
    if (!p) return;
    this.ocupado.set('ejecutando');
    this.error.set(null);
    try {
      const r = await firstValueFrom(this.api.ejecutarMigracion(p.id));
      if (r.exito && r.estado === 'EJECUTADA') {
        const reporte = await firstValueFrom(this.api.generarReporteFinal(p.id));
        this._proceso.set({ ...p, estado: 'EJECUTADA' });
        this.resultado.set({ estado: 'EJECUTADA', migrados: r.registrosMigrados, reporte });
        return;
      }
      if (r.estado === 'REVERTIDA') {
        // El log conserva el motivo de la reversión.
        const log = await this.leerLog(p.id).catch(() => null);
        this._proceso.set({ ...p, ...(log ?? {}), estado: 'REVERTIDA' });
        this.resultado.set({
          estado: 'REVERTIDA',
          causa: r.causa ?? 'Una escritura falló y no se aplicó ningún cambio.',
        });
        return;
      }
      this.error.set(r.causa ?? 'La migración no se pudo ejecutar.');
    } catch (e) {
      this.error.set((e as ErrorApi).mensaje);
    } finally {
      this.ocupado.set(null);
    }
  }

  /** `cancelarMigracion`: el proceso queda `CANCELADA` y conserva el log. */
  async cancelar(): Promise<void> {
    const p = this._proceso();
    if (!p) return;
    this.ocupado.set('cancelando');
    this.error.set(null);
    try {
      const r = await firstValueFrom(this.api.cancelarMigracion(p.id));
      if (!r.exito) {
        this.error.set(r.mensaje);
        return;
      }
      this._proceso.set({ ...p, estado: 'CANCELADA' });
      this.resultado.set({ estado: 'CANCELADA', mensaje: r.mensaje });
    } catch (e) {
      this.error.set((e as ErrorApi).mensaje);
    } finally {
      this.ocupado.set(null);
    }
  }
}
