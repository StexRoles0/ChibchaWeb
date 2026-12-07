import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { ERROR_GENERAL } from '../../core/resultados';
import { Campo } from '../../shared/campo';
import { ErroresCampo } from '../../shared/errores-formulario';
import { CamposPago } from '../../shared/formularios/campos-pago';
import { crearFormPago, formatearNumero, leerPago } from '../../shared/formularios/pago';
import { CabeceraPaso } from './cabecera-paso';
import { PasoRegistro, RegistroStore } from './registro.store';

/** M-04 · Registro, paso 3: dirección de facturación y tarjeta; *Crear cuenta*. */
@Component({
  selector: 'app-registro-pago',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [CabeceraPaso, CamposPago, Campo, ReactiveFormsModule],
  template: `
    <app-cabecera-paso
      [paso]="3"
      titulo="Dirección y medio de pago"
      subtitulo="Validamos la dirección y la tarjeta antes de guardarlas."
    />
    <form class="tarjeta" [formGroup]="form" (ngSubmit)="crear()" novalidate>
      @if (aviso(); as a) {
        <p class="aviso error" role="alert"><span aria-hidden="true">⚠️</span> {{ a }}</p>
      }
      @if (store.recibida(); as r) {
        <p class="aviso contingencia" role="status">{{ r }}</p>
      }
      <app-campos-pago [form]="form" [errores]="errores.errores()" />

      <div class="distribuidor" (focusout)="verificarCodigo()">
        <app-campo
          nombre="codigoDistribuidor"
          etiqueta="Código de distribuidor (opcional)"
          [control]="codigo"
          placeholder="Si alguien te refirió, ingresa su código"
          autocompletar="off"
        />
        @if (store.verificacion(); as v) {
          @if (v.valido) {
            <p class="aviso exito" role="status">
              <span aria-hidden="true">✓ </span>Distribuidor: {{ v.nombreDistribuidor }}
            </p>
          } @else {
            <p class="aviso advertencia" role="status">
              Código no válido, el registro seguirá sin distribuidor.
            </p>
          }
        }
      </div>
      <div class="acciones">
        <button type="button" class="boton secundario" (click)="volver()">Volver</button>
        <button type="submit" class="boton" [disabled]="store.enviando()">
          {{ store.enviando() ? 'Creando cuenta…' : 'Crear cuenta' }}
        </button>
      </div>
    </form>
  `,
  styles: `
    .aviso {
      margin-bottom: 24px;
    }
    .distribuidor {
      margin-top: 24px;
      max-width: 480px;
    }
    .distribuidor .aviso {
      margin: 12px 0 0;
    }
    .acciones {
      display: flex;
      justify-content: flex-end;
      gap: 12px;
      margin-top: 28px;
    }
  `,
})
export class RegistroPago {
  protected readonly store = inject(RegistroStore);
  private readonly router = inject(Router);

  protected readonly form = crearFormPago();
  protected readonly errores = new ErroresCampo([this.form]);
  protected readonly aviso = signal<string | null>(null);
  protected readonly codigo = new FormControl(this.store.codigoDistribuidor(), {
    nonNullable: true,
  });

  constructor() {
    const previo = this.store.pago();
    if (previo) {
      this.form.patchValue({
        ...previo,
        numeroTarjeta: formatearNumero(previo.numeroTarjeta),
        vencimiento: previo.vencimiento
          ? `${previo.vencimiento.slice(5, 7)}/${previo.vencimiento.slice(2, 4)}`
          : '',
      });
    } else {
      // Mismo domicilio que la residencia por defecto (se puede cambiar).
      const d = this.store.datos();
      if (d) {
        this.form.patchValue({
          lineaFacturacion: d.lineaResidencia,
          ciudadFacturacion: d.ciudadResidencia,
          codigoPostalFacturacion: d.codigoPostalResidencia,
        });
      }
    }
    this.aplicarPendiente();
  }

  private aplicarPendiente(): void {
    const e = this.store.tomarErrores('pago');
    if (!e) return;
    this.errores.fijarTodos(e);
    this.aviso.set(e[ERROR_GENERAL] ?? null);
    this.form.markAllAsTouched();
  }

  /** Al salir del campo: `POST /auth/registro/codigo-distribuidor`. */
  protected verificarCodigo(): void {
    const actual = this.codigo.value.trim().toUpperCase();
    if (actual === this.store.codigoDistribuidor() && this.store.verificacion() !== null) return;
    if (!actual) {
      void this.store.verificarCodigo('');
      return;
    }
    void this.store.verificarCodigo(actual);
  }

  protected async crear(): Promise<void> {
    this.aviso.set(null);
    this.form.markAllAsTouched();
    if (this.form.invalid) return;
    this.store.codigoDistribuidor.set(this.codigo.value.trim().toUpperCase());
    const destino: 'ok' | PasoRegistro = await this.store.crear(leerPago(this.form));
    if (destino === 'ok') {
      await this.router.navigateByUrl('/cliente');
    } else if (destino === 'pago') {
      this.aplicarPendiente();
      const general = this.store.errorGeneral();
      if (general) this.aviso.set(general);
    } else {
      await this.router.navigateByUrl(`/registro/${destino}`);
    }
  }

  protected volver(): void {
    const { codigoSeguridad, ...resto } = leerPago(this.form);
    void codigoSeguridad; // el código de seguridad no se conserva
    this.store.pago.set(resto);
    this.store.codigoDistribuidor.set(this.codigo.value.trim().toUpperCase());
    void this.router.navigateByUrl('/registro/plan');
  }
}
