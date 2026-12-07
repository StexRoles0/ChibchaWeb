import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { SesionStore } from '../../core/auth/sesion.store';
import { ERROR_GENERAL } from '../../core/resultados';
import { ErroresCampo } from '../../shared/errores-formulario';
import { CamposPersonales } from '../../shared/formularios/campos-personales';
import { crearFormPersonal, leerPersonal } from '../../shared/formularios/personal';
import { CabeceraPaso } from './cabecera-paso';
import { RegistroStore } from './registro.store';

/** M-02 · Registro, paso 1: datos (CU-AUTH-03). */
@Component({
  selector: 'app-registro-datos',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [CabeceraPaso, CamposPersonales, ReactiveFormsModule],
  template: `
    <app-cabecera-paso
      [paso]="1"
      titulo="Crea tu cuenta"
      subtitulo="Tu nombre y correo llegan verificados del proveedor externo. Completa el resto para continuar."
    />
    <form class="tarjeta" [formGroup]="form" (ngSubmit)="continuar()" novalidate>
      @if (aviso(); as a) {
        <p class="aviso error" role="alert"><span aria-hidden="true">⚠️</span> {{ a }}</p>
      }
      <app-campos-personales [form]="form" [correo]="correo" [errores]="errores.errores()" />
      <div class="acciones">
        <button type="button" class="boton secundario" (click)="volver()">Volver</button>
        <button type="submit" class="boton" [disabled]="store.validando()">
          {{ store.validando() ? 'Validando…' : 'Continuar' }}
        </button>
      </div>
    </form>
  `,
  styles: `
    .aviso {
      margin-bottom: 24px;
    }
    .acciones {
      display: flex;
      justify-content: flex-end;
      gap: 12px;
      margin-top: 28px;
    }
  `,
})
export class RegistroDatos {
  protected readonly store = inject(RegistroStore);
  private readonly sesion = inject(SesionStore);
  private readonly router = inject(Router);

  protected readonly form = crearFormPersonal();
  protected readonly errores = new ErroresCampo([this.form]);
  protected readonly aviso = signal<string | null>(null);
  /** Nombre y correo salen de la identidad (`datosAutenticados`) y no se editan. */
  protected readonly correo = this.sesion.correo();

  constructor() {
    const previo = this.store.datos();
    this.form.patchValue(previo ?? { nombre: this.sesion.nombre() });
    const pendientes = this.store.tomarErrores('datos');
    if (pendientes) this.mostrar(pendientes);
  }

  private mostrar(errores: Record<string, string>): void {
    this.errores.fijarTodos(errores);
    this.aviso.set(errores[ERROR_GENERAL] ?? null);
    this.form.markAllAsTouched();
  }

  /** `POST /auth/registro/validacion`; con errores se quedan bajo su campo. */
  protected async continuar(): Promise<void> {
    this.aviso.set(null);
    this.form.markAllAsTouched();
    if (this.form.invalid) return;
    const errores = await this.store.validarDatos(leerPersonal(this.form, this.correo));
    if (Object.keys(errores).length > 0) {
      this.mostrar(errores);
      return;
    }
    void this.router.navigateByUrl('/registro/plan');
  }

  /** En el primer paso, *Volver* cancela el registro y regresa a M-01. */
  protected volver(): void {
    void this.store.cancelar();
  }
}
