import { computed, Injectable, signal } from '@angular/core';

export const TEXTO_RECIBIDA = 'Solicitud recibida; se confirmará en breve.';
export const TEXTO_NO_DISPONIBLE = 'Servicio no disponible, intenta más tarde.';

type Tipo = 'recibida' | 'no-disponible';

/**
 * Estado del banner global: 202 / `enContingencia=true` (la escritura quedó respaldada) y
 * 503 `SERVICIO_NO_DISPONIBLE` (docs/ui.md).
 */
@Injectable({ providedIn: 'root' })
export class ContingenciaStore {
  private readonly _tipo = signal<Tipo | null>(null);
  readonly activa = computed(() => this._tipo() !== null);
  readonly texto = computed(() =>
    this._tipo() === 'no-disponible' ? TEXTO_NO_DISPONIBLE : TEXTO_RECIBIDA,
  );

  /** La escritura quedó respaldada (202). */
  recibida(): void {
    this._tipo.set('recibida');
  }

  /** 503: lectura sin base de datos o respaldo imposible. */
  noDisponible(): void {
    this._tipo.set('no-disponible');
  }

  descartar(): void {
    this._tipo.set(null);
  }
}
