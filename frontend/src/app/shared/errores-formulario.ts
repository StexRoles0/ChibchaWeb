import { DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { AbstractControl, FormGroup } from '@angular/forms';

/**
 * Errores de `ResultadoValidacion` por campo: guarda el mensaje del servidor bajo el nombre del
 * campo y lo borra cuando el usuario edita ese campo. Se crea dentro de un contexto de inyección.
 */
export class ErroresCampo {
  private readonly _errores = signal<Record<string, string>>({});
  readonly errores = this._errores.asReadonly();

  constructor(
    grupos: FormGroup[],
    private readonly destroyRef = inject(DestroyRef),
  ) {
    for (const g of grupos) {
      for (const [nombre, control] of Object.entries(g.controls)) {
        this.vigilar(nombre, control);
      }
    }
  }

  private vigilar(nombre: string, control: AbstractControl): void {
    control.valueChanges.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      if (this._errores()[nombre]) this.quitar(nombre);
    });
  }

  de(campo: string): string | null {
    return this._errores()[campo] ?? null;
  }

  fijar(campo: string, mensaje: string): void {
    this._errores.update((e) => ({ ...e, [campo]: mensaje }));
  }

  /** Reemplaza todos los errores (campo → mensaje), p. ej. con `erroresPorCampo(r.errores)`. */
  fijarTodos(errores: Record<string, string>): void {
    this._errores.set({ ...errores });
  }

  quitar(campo: string): void {
    this._errores.update((e) => {
      const { [campo]: _quitado, ...resto } = e;
      void _quitado;
      return resto;
    });
  }

  limpiar(): void {
    this._errores.set({});
  }
}
