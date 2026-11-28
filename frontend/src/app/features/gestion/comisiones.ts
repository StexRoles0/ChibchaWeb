import {
  ChangeDetectionStrategy,
  Component,
  computed,
  DestroyRef,
  inject,
  OnInit,
  signal,
} from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ComisionesApi } from '../../core/api/comisiones.api';
import { ComisionBD } from '../../core/api/dto';
import { SesionStore } from '../../core/auth/sesion.store';
import { ErrorApi } from '../../core/errores';
import { Campo } from '../../shared/campo';
import { DialogoConfirmacion } from '../../shared/dialogo-confirmacion';
import { campoDelError, ErroresCampo } from '../../shared/errores-formulario';
import { hoyIso, mesLegible } from '../../shared/formato';
import { noVacio } from '../../shared/formularios/validadores';
import { TablaComisiones } from '../../shared/tabla-comisiones';

const FORMATO_MES = /^\d{4}-(0[1-9]|1[0-2])$/;

/** Mes anterior al de `hoy`, en `AAAA-MM`. */
export function mesAnterior(hoy = new Date()): string {
  const d = new Date(hoy.getFullYear(), hoy.getMonth() - 1, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

/**
 * Gestión · Comisiones (RF-09 y RF-10). Selector de mes, "Calcular comisiones" (CALCULAR_COMISIONES),
 * tabla de `ComisionBD` y "Registrar cheque" en las pendientes (REGISTRAR_CHEQUES).
 */
@Component({
  selector: 'app-comisiones',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ReactiveFormsModule, RouterLink, Campo, DialogoConfirmacion, TablaComisiones],
  template: `
    <section class="pagina">
      <div>
        <p class="migas"><a routerLink="/gestion/comisiones">Gestión</a> / Comisiones</p>
        <h1>Comisiones</h1>
        <p class="subtitulo">Liquidación mensual de distribuidores y registro de cheques.</p>
      </div>

      <div class="tarjeta barra">
        <div class="campo selector">
          <label for="mes">Mes</label>
          <input
            id="mes"
            type="month"
            placeholder="AAAA-MM"
            [formControl]="mes"
            [attr.aria-invalid]="errorMes() ? 'true' : null"
            [attr.aria-describedby]="errorMes() ? 'mes-error' : null"
          />
          @if (errorMes(); as e) {
            <p class="error" id="mes-error" role="alert">{{ e }}</p>
          }
        </div>
        @if (puedeCalcular) {
          <button
            type="button"
            class="boton"
            [disabled]="calculando() || !mesValido()"
            (click)="calcular()"
          >
            {{ calculando() ? 'Calculando…' : 'Calcular comisiones' }}
          </button>
        }
      </div>

      @if (exito(); as m) {
        <p class="aviso exito" role="status">{{ m }}</p>
      }
      @if (errorGeneral(); as m) {
        <p class="aviso error" role="alert">{{ m }}</p>
      }

      @if (errorLista(); as e) {
        <div class="aviso error" role="alert">
          <p>{{ e }}</p>
          <button type="button" class="boton secundario" (click)="cargar()">Reintentar</button>
        </div>
      } @else if (cargando() && filas().length === 0) {
        <p role="status">Cargando comisiones…</p>
      } @else {
        <div class="tarjeta sin-relleno">
          <app-tabla-comisiones
            [filas]="filas()"
            [conDistribuidor]="true"
            [conAccion]="puedeCheque"
            descripcion="Comisiones de distribuidores"
            [textoVacio]="
              mesValido()
                ? 'No hay comisiones liquidadas en ' + mesTexto() + '.'
                : 'Aún no hay comisiones liquidadas.'
            "
            (registrar)="abrirCheque($event)"
          />
        </div>
      }

      @if (comision(); as c) {
        <app-dialogo-confirmacion
          titulo="Registrar cheque"
          textoConfirmar="Registrar cheque"
          [ocupado]="registrando()"
          (confirmar)="registrarCheque()"
          (cancelar)="cerrarCheque()"
        >
          <p>
            Comisión de <strong>{{ c.distribuidor }}</strong> · {{ mesLegible(c.mes) }} · monto
            <strong>US$ {{ c.monto }}</strong
            >. El beneficiario es el distribuidor.
          </p>
          @if (errorCheque(); as e) {
            <p class="aviso error" role="alert">{{ e }}</p>
          }
          <form [formGroup]="formCheque" novalidate (ngSubmit)="registrarCheque()">
            <app-campo
              nombre="numero"
              etiqueta="Número de cheque"
              [control]="formCheque.controls.numero"
              [maxlength]="30"
              [errorServidor]="erroresCheque.de('numero')"
            />
            <app-campo
              nombre="fechaEmision"
              etiqueta="Fecha de emisión"
              tipo="date"
              [control]="formCheque.controls.fechaEmision"
              [ayuda]="'No puede ser anterior al ' + c.fechaFin + '.'"
              [errorServidor]="erroresCheque.de('fechaEmision')"
            />
          </form>
        </app-dialogo-confirmacion>
      }
    </section>
  `,
  styles: `
    .barra {
      display: flex;
      align-items: flex-end;
      gap: 20px;
      flex-wrap: wrap;
    }
    .selector {
      min-width: 220px;
    }
    form {
      display: flex;
      flex-direction: column;
      gap: 14px;
      margin-top: 14px;
    }
  `,
})
export class Comisiones implements OnInit {
  private readonly api = inject(ComisionesApi);
  private readonly sesion = inject(SesionStore);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly puedeCalcular = this.sesion.tieneOperacion('CALCULAR_COMISIONES');
  protected readonly puedeCheque = this.sesion.tieneOperacion('REGISTRAR_CHEQUES');

  protected readonly mes = new FormControl(mesAnterior(), { nonNullable: true });
  private readonly mesElegido = toSignal(this.mes.valueChanges, { initialValue: this.mes.value });
  protected readonly mesValido = computed(() => FORMATO_MES.test(this.mesElegido()));
  protected readonly mesTexto = computed(() => mesLegible(this.mesElegido()));
  protected readonly mesLegible = mesLegible;

  protected readonly filas = signal<ComisionBD[]>([]);
  protected readonly cargando = signal(true);
  protected readonly errorLista = signal<string | null>(null);

  protected readonly calculando = signal(false);
  protected readonly exito = signal<string | null>(null);
  protected readonly errorGeneral = signal<string | null>(null);
  protected readonly errorMes = signal<string | null>(null);

  protected readonly comision = signal<ComisionBD | null>(null);
  protected readonly formCheque = new FormGroup({
    numero: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, noVacio, Validators.maxLength(30)],
    }),
    fechaEmision: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
  });
  protected readonly erroresCheque = new ErroresCampo([this.formCheque]);
  protected readonly registrando = signal(false);
  protected readonly errorCheque = signal<string | null>(null);

  ngOnInit(): void {
    this.mes.valueChanges.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      this.exito.set(null);
      this.errorGeneral.set(null);
      this.errorMes.set(null);
      void this.cargar();
    });
    void this.cargar();
  }

  /** `GET /comisiones?mes=`; con el mes vacío trae todas. */
  protected async cargar(): Promise<void> {
    this.cargando.set(true);
    this.errorLista.set(null);
    try {
      const mes = this.mes.value;
      this.filas.set(await firstValueFrom(this.api.listar(FORMATO_MES.test(mes) ? mes : '')));
    } catch (e) {
      this.errorLista.set((e as ErrorApi).mensaje ?? 'No se pudieron cargar las comisiones.');
    } finally {
      this.cargando.set(false);
    }
  }

  /** `POST /comisiones/calculo`: el 422 REGLA_NEGOCIO se muestra tal como viene de la BD. */
  protected async calcular(): Promise<void> {
    this.exito.set(null);
    this.errorGeneral.set(null);
    this.errorMes.set(null);
    const mes = this.mes.value;
    this.calculando.set(true);
    try {
      const r = await firstValueFrom(this.api.calcular(mes));
      this.exito.set(
        `Comisiones de ${mesLegible(r.mes)} calculadas: ${r.liquidadas} ${
          r.liquidadas === 1 ? 'liquidada' : 'liquidadas'
        }.`,
      );
      await this.cargar();
    } catch (e) {
      const err = e as ErrorApi;
      if (err.campo === 'mes') this.errorMes.set(err.mensaje);
      else if (err.codigo !== 'CONTINGENCIA') this.errorGeneral.set(err.mensaje);
    } finally {
      this.calculando.set(false);
    }
  }

  protected abrirCheque(c: ComisionBD): void {
    this.formCheque.reset({ numero: '', fechaEmision: hoyIso() });
    this.erroresCheque.limpiar();
    this.errorCheque.set(null);
    this.exito.set(null);
    this.comision.set(c);
  }

  protected cerrarCheque(): void {
    this.comision.set(null);
  }

  /** `POST /comisiones/{id}/cheque`. */
  protected async registrarCheque(): Promise<void> {
    const c = this.comision();
    if (!c || this.registrando()) return;
    this.errorCheque.set(null);
    this.erroresCheque.limpiar();
    if (this.formCheque.invalid) {
      this.formCheque.markAllAsTouched();
      return;
    }
    const v = this.formCheque.getRawValue();
    this.registrando.set(true);
    try {
      await firstValueFrom(
        this.api.registrarCheque(c.id, { numero: v.numero.trim(), fechaEmision: v.fechaEmision }),
      );
      this.comision.set(null);
      this.exito.set(`Cheque ${v.numero.trim()} registrado para ${c.distribuidor}.`);
      await this.cargar();
    } catch (e) {
      const err = e as ErrorApi;
      const campo = campoDelError(err);
      if (campo && campo in this.formCheque.controls) this.erroresCheque.fijar(campo, err.mensaje);
      else if (err.codigo !== 'CONTINGENCIA') this.errorCheque.set(err.mensaje);
    } finally {
      this.registrando.set(false);
    }
  }
}
