import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { DatosTicket } from '../../core/api/dto';
import { SoporteApi } from '../../core/api/soporte.api';
import { SesionStore } from '../../core/auth/sesion.store';
import { ErrorApi } from '../../core/errores';
import { ERROR_GENERAL, erroresPorCampo } from '../../core/resultados';
import { Campo, OpcionCampo } from '../../shared/campo';
import { CATEGORIAS_TICKET } from '../../shared/categoria-ticket';
import { ErroresCampo } from '../../shared/errores-formulario';
import { noVacio } from '../../shared/formularios/validadores';

/**
 * M-10 · Reportar una novedad (CU-SOP-01). Pantalla compartida por todos los roles: categoría y
 * descripción (sin sitio afectado, D-20). `validacion` → `POST /tickets`. Sin tabla de tickets
 * propios (P-01 → D-18).
 */
@Component({
  selector: 'app-reportar-novedad',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ReactiveFormsModule, RouterLink, Campo],
  template: `
    <section class="pagina">
      <div>
        <p class="migas"><a [routerLink]="inicio()">Inicio</a> / Soporte</p>
        <h1>Reportar una novedad</h1>
        <p class="subtitulo">El nivel de servicio inicial lo asigna el sistema.</p>
      </div>

      <div class="columnas">
        <form class="tarjeta" [formGroup]="form" (ngSubmit)="enviar()" novalidate>
          <app-campo
            nombre="categoria"
            etiqueta="Tipo de novedad"
            tipo="select"
            [opciones]="categorias"
            [control]="form.controls.categoria"
            [errorServidor]="errores.de('categoria')"
          />
          <app-campo
            nombre="descripcion"
            etiqueta="Describe el problema"
            tipo="textarea"
            [filas]="5"
            placeholder="El sitio tarda más de 10 segundos en cargar desde esta mañana."
            [control]="form.controls.descripcion"
            [errorServidor]="errores.de('descripcion')"
          />

          @if (creado(); as c) {
            <div
              class="aviso"
              [class.exito]="c.numero !== null"
              [class.contingencia]="c.numero === null"
              role="status"
            >
              @if (c.numero !== null) {
                Ticket <strong>#{{ c.numero }}</strong> registrado. Quedó abierto en el nivel de
                soporte inicial.
              } @else {
                {{ c.mensaje }}
              }
            </div>
          }
          @if (errorGeneral(); as e) {
            <div class="aviso error" role="alert"><span aria-hidden="true">⚠ </span>{{ e }}</div>
          }

          <button type="submit" class="boton ancho" [disabled]="enviando()">
            {{ enviando() ? 'Enviando…' : 'Enviar ticket' }}
          </button>
        </form>
      </div>
    </section>
  `,
  styles: `
    .columnas {
      max-width: 640px;
    }
    form.tarjeta {
      display: flex;
      flex-direction: column;
      gap: 18px;
      padding: 28px 32px;
    }
    .ancho {
      width: 100%;
    }
  `,
})
export class ReportarNovedad {
  private readonly soporte = inject(SoporteApi);
  private readonly sesion = inject(SesionStore);

  protected readonly esCliente = this.sesion.esCliente;
  protected readonly inicio = computed(() =>
    this.esCliente() ? '/cliente' : this.sesion.rutaInicio(),
  );

  protected readonly categorias: OpcionCampo[] = CATEGORIAS_TICKET;
  protected readonly form = new FormGroup({
    categoria: new FormControl(CATEGORIAS_TICKET[0].valor, {
      nonNullable: true,
      validators: Validators.required,
    }),
    descripcion: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, noVacio],
    }),
  });
  protected readonly errores = new ErroresCampo([this.form]);

  protected readonly enviando = signal(false);
  protected readonly errorGeneral = signal<string | null>(null);
  /** `numero` es `null` si la escritura quedó en contingencia (202). */
  protected readonly creado = signal<{ numero: number | null; mensaje: string } | null>(null);

  constructor() {
    this.form.valueChanges.subscribe(() => this.creado.set(null));
  }

  protected async enviar(): Promise<void> {
    this.errorGeneral.set(null);
    this.errores.limpiar();
    this.creado.set(null);
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.enviando.set(true);
    try {
      const v = this.form.getRawValue();
      const datos = {
        categoria: v.categoria as DatosTicket['categoria'],
        descripcion: v.descripcion.trim(),
      };
      const validacion = await firstValueFrom(this.soporte.validarTicket(datos));
      if (!validacion.valido) {
        const e = erroresPorCampo(validacion.errores);
        this.errores.fijarTodos(e);
        this.errorGeneral.set(e[ERROR_GENERAL] ?? null);
        return;
      }
      const r = await firstValueFrom(this.soporte.registrarTicket(datos));
      if (!r.exito) {
        this.errorGeneral.set(r.mensaje);
        return;
      }
      this.form.reset({ categoria: v.categoria, descripcion: '' });
      this.creado.set({
        numero: r.enContingencia ? null : (r.idGenerado ?? null),
        mensaje: r.mensaje,
      });
    } catch (e) {
      this.errorGeneral.set((e as ErrorApi).mensaje);
    } finally {
      this.enviando.set(false);
    }
  }
}
