import {
  ChangeDetectionStrategy,
  Component,
  computed,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom, startWith } from 'rxjs';
import { DominiosApi, EXTENSIONES_DOMINIO, ExtensionDominio } from '../../core/api/dominios.api';
import { ErrorApi } from '../../core/errores';
import { ERROR_GENERAL, erroresPorCampo } from '../../core/resultados';
import { Campo } from '../../shared/campo';
import { ErroresCampo } from '../../shared/errores-formulario';
import { EtiquetaEstado } from '../../shared/etiqueta-estado';
import { nombreDominio, noVacio } from '../../shared/formularios/validadores';

interface ResultadoSolicitud {
  dominio: string;
  /** `ENVIADA` o `PENDIENTE_REENVIO` (RN-23); `RECIBIDA` si quedó en contingencia. */
  estado: 'ENVIADA' | 'PENDIENTE_REENVIO' | 'RECIBIDA';
  mensaje: string;
  causa?: string;
}

/**
 * M-09 · Dominios (CU-DOM-01 y CU-DOM-02). `validacion` → `POST /dominios/solicitudes/envio`
 * (`ENVIADA` o `PENDIENTE_REENVIO`) → `POST /dominios/solicitudes` (registra con ese estado; 201 o
 * 202 en contingencia, D-27).
 * Sin tabla de solicitudes enviadas (P-01 → D-18).
 */
@Component({
  selector: 'app-dominios',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ReactiveFormsModule, RouterLink, Campo, EtiquetaEstado],
  template: `
    <section class="pagina">
      <div>
        <p class="migas"><a routerLink="/cliente">Inicio</a> / Dominios</p>
        <h1>Solicitar un dominio</h1>
        <p class="subtitulo">Enviamos tu solicitud a un registrador de dominios externo.</p>
      </div>

      <div class="columnas">
        <form class="tarjeta" [formGroup]="form" (ngSubmit)="enviar()" novalidate>
          <h2>Nueva solicitud</h2>

          <div class="fila-dominio">
            <app-campo
              nombre="nombre"
              etiqueta="Nombre del dominio"
              [control]="form.controls.nombre"
              autocompletar="off"
              [maxlength]="80"
              [errorServidor]="errores.de('nombre')"
            />
            <app-campo
              nombre="extension"
              etiqueta="Extensión"
              tipo="select"
              [opciones]="extensiones"
              [control]="form.controls.extension"
              [errorServidor]="errores.de('extension')"
            />
          </div>
          <p class="ayuda" id="ayuda-formato">
            Letras, números y guiones; sin guion al inicio o al final; máximo 63 caracteres.
          </p>

          @if (formatoValido()) {
            <div class="aviso exito" role="status">
              <span aria-hidden="true">✓ </span>{{ dominioCompleto() }} tiene un formato válido.
            </div>
          }

          @if (resultado(); as r) {
            @if (r.estado === 'PENDIENTE_REENVIO') {
              <div class="aviso advertencia" role="status">
                <app-etiqueta-estado estado="PENDIENTE_REENVIO" etiqueta="Pendiente de reenvío" />
                <p>
                  <strong>{{ r.dominio }}</strong> quedó registrada y se reenviará al registrador.
                  @if (r.causa) {
                    <br /><small>{{ r.causa }}</small>
                  }
                </p>
              </div>
            } @else if (r.estado === 'RECIBIDA') {
              <div class="aviso contingencia" role="status">{{ r.mensaje }}</div>
            } @else {
              <div class="aviso exito" role="status">
                <app-etiqueta-estado estado="ENVIADA" etiqueta="Enviada al registrador" />
                <p>
                  Solicitud de <strong>{{ r.dominio }}</strong> registrada y enviada.
                </p>
              </div>
            }
          }
          @if (errorGeneral(); as e) {
            <div class="aviso error" role="alert"><span aria-hidden="true">⚠ </span>{{ e }}</div>
          }

          <button type="submit" class="boton ancho" [disabled]="enviando()">
            {{ enviando() ? 'Enviando…' : 'Enviar solicitud' }}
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
      gap: 16px;
      padding: 28px 32px;
    }
    .fila-dominio {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 118px;
      gap: 16px;
      align-items: start;
    }
    .ayuda {
      margin-top: -8px;
      font-size: 13px;
      color: var(--tinta-2);
    }
    .aviso p {
      margin: 6px 0 0;
    }
    .ancho {
      width: 100%;
    }
  `,
})
export class Dominios {
  private readonly api = inject(DominiosApi);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly extensiones = EXTENSIONES_DOMINIO.map((e) => ({ valor: e, etiqueta: e }));
  protected readonly form = new FormGroup({
    nombre: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, noVacio, nombreDominio],
    }),
    extension: new FormControl<string>('.com', { nonNullable: true }),
  });
  protected readonly errores = new ErroresCampo([this.form]);

  private readonly valores = toSignal(this.form.valueChanges.pipe(startWith(null)));
  protected readonly dominioCompleto = computed(() => {
    this.valores();
    const v = this.form.getRawValue();
    return `${v.nombre.trim().toLowerCase()}${v.extension}`;
  });
  protected readonly formatoValido = computed(() => {
    this.valores();
    return this.form.controls.nombre.value.trim() !== '' && this.form.controls.nombre.valid;
  });

  protected readonly enviando = signal(false);
  protected readonly errorGeneral = signal<string | null>(null);
  protected readonly resultado = signal<ResultadoSolicitud | null>(null);

  constructor() {
    this.form.controls.nombre.valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.resultado.set(null));
  }

  protected async enviar(): Promise<void> {
    this.errorGeneral.set(null);
    this.errores.limpiar();
    this.resultado.set(null);
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.enviando.set(true);
    const dominio = this.dominioCompleto();
    const solicitud = {
      nombre: this.form.controls.nombre.value.trim().toLowerCase(),
      extension: this.form.controls.extension.value as ExtensionDominio,
    };
    try {
      const v = await firstValueFrom(this.api.validarSolicitud(solicitud));
      if (!v.valido) {
        const e = erroresPorCampo(v.errores);
        this.errores.fijarTodos(e);
        this.errorGeneral.set(e[ERROR_GENERAL] ?? null);
        return;
      }
      // D-27: el envío va primero; el servicio recuerda su resultado y el registro lo usa.
      const envio = await firstValueFrom(this.api.generarYEnviarSolicitudXML(solicitud));
      const registro = await firstValueFrom(this.api.registrarSolicitudDominio(solicitud));
      if (!registro.exito) {
        this.errorGeneral.set(registro.mensaje);
        return;
      }
      if (registro.enContingencia) {
        this.resultado.set({ dominio, estado: 'RECIBIDA', mensaje: registro.mensaje });
        return;
      }
      // Vaciar el nombre limpia el resultado anterior; el nuevo se fija después.
      this.form.controls.nombre.reset('');
      this.resultado.set({
        dominio,
        estado: envio.exito ? 'ENVIADA' : 'PENDIENTE_REENVIO',
        mensaje: registro.mensaje,
        causa: envio.causa,
      });
    } catch (e) {
      this.errorGeneral.set((e as ErrorApi).mensaje);
    } finally {
      this.enviando.set(false);
    }
  }
}
