import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  OnInit,
  signal,
} from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { AccesoApi } from '../../core/api/acceso.api';
import { ClientesApi } from '../../core/api/clientes.api';
import { ErrorApi } from '../../core/errores';
import { Campo } from '../../shared/campo';
import { aPaquete, aPlan, Paquete, Plan } from '../../shared/catalogo';
import { campoDelError, ErroresCampo } from '../../shared/errores-formulario';
import { PLATAFORMAS } from '../../shared/formularios/personal';
import { nombreSitio, noVacio } from '../../shared/formularios/validadores';
import { SelectorPaquetePlan } from '../../shared/selector-paquete-plan';

/**
 * Contratar hosting (RF-07): `POST /clientes/me/suscripciones` con sitio, plataforma, paquete y plan.
 * La vista previa del primer periodo sale de los catálogos (`tarifa × meses × (1 − descuento)`);
 * el backend vuelve a calcular y cobra. Los 422 REGLA_NEGOCIO muestran el mensaje de la BD.
 */
@Component({
  selector: 'app-contratar',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, ReactiveFormsModule, Campo, SelectorPaquetePlan],
  template: `
    <section class="pagina">
      <div>
        <p class="migas"><a routerLink="/cliente">Inicio</a> / Contratar hosting</p>
        <h1>Contratar hosting</h1>
        <p class="subtitulo">
          Agrega otro sitio a tu cuenta. El primer periodo se cobra a tu tarjeta registrada.
        </p>
      </div>

      <form class="tarjeta" [formGroup]="form" (ngSubmit)="contratar()" novalidate>
        @if (errorGeneral(); as m) {
          <p class="aviso error" role="alert">{{ m }}</p>
        }
        @if (errorCatalogo()) {
          <p class="aviso error" role="alert">
            No se pudo cargar el catálogo de paquetes y planes.
          </p>
        }

        <div class="rejilla">
          <app-campo
            nombre="sitio"
            etiqueta="Sitio web"
            [control]="form.controls.sitio"
            [ayuda]="
              'Tu subdominio será ' +
              (form.controls.sitio.value.trim().toLowerCase() || 'minegocio') +
              '.chibchaweb.co'
            "
            [errorServidor]="errores.de('sitio')"
          />
          <app-campo
            nombre="plataforma"
            etiqueta="Plataforma"
            tipo="select"
            [opciones]="plataformas"
            [control]="form.controls.plataforma"
            [errorServidor]="errores.de('plataforma')"
          />
        </div>

        <app-selector-paquete-plan
          [paquetes]="paquetes()"
          [planes]="planes()"
          [(idPaquete)]="idPaquete"
          [(idPlan)]="idPlan"
        />
        @if (errorSeleccion(); as m) {
          <p class="error" role="alert">{{ m }}</p>
        }

        <div class="acciones">
          <a class="boton secundario" routerLink="/cliente">Cancelar</a>
          <button type="submit" class="boton" [disabled]="enviando()">
            {{ enviando() ? 'Contratando…' : 'Contratar hosting' }}
          </button>
        </div>
      </form>
    </section>
  `,
  styles: `
    form {
      display: flex;
      flex-direction: column;
      gap: 24px;
    }
    .rejilla {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 24px 28px;
    }
    .acciones {
      display: flex;
      justify-content: flex-end;
      gap: 14px;
    }
    @media (max-width: 768px) {
      .rejilla {
        grid-template-columns: minmax(0, 1fr);
      }
    }
  `,
})
export class Contratar implements OnInit {
  private readonly api = inject(ClientesApi);
  private readonly acceso = inject(AccesoApi);
  private readonly router = inject(Router);

  protected readonly plataformas = PLATAFORMAS;
  protected readonly form = new FormGroup({
    sitio: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, noVacio, nombreSitio],
    }),
    plataforma: new FormControl('UNIX', { nonNullable: true, validators: [Validators.required] }),
  });
  protected readonly errores = new ErroresCampo([this.form]);
  protected readonly idPaquete = signal<number | null>(null);
  protected readonly idPlan = signal<number | null>(null);
  protected readonly paquetes = signal<Paquete[]>([]);
  protected readonly planes = signal<Plan[]>([]);
  protected readonly errorCatalogo = signal(false);

  protected readonly enviando = signal(false);
  protected readonly errorGeneral = signal<string | null>(null);
  private readonly intento = signal(false);
  protected readonly errorSeleccion = computed(() =>
    this.intento() && (this.idPaquete() === null || this.idPlan() === null)
      ? 'Elige un paquete y un plan de pago.'
      : null,
  );

  async ngOnInit(): Promise<void> {
    try {
      const [paquetes, planes] = await Promise.all([
        firstValueFrom(this.acceso.paquetes()),
        firstValueFrom(this.acceso.planes()),
      ]);
      this.paquetes.set(paquetes.map(aPaquete));
      this.planes.set(planes.map(aPlan));
    } catch {
      this.errorCatalogo.set(true);
    }
  }

  protected async contratar(): Promise<void> {
    this.errorGeneral.set(null);
    this.errores.limpiar();
    this.intento.set(true);
    this.form.markAllAsTouched();
    const idPaquete = this.idPaquete();
    const idPlan = this.idPlan();
    if (this.form.invalid || idPaquete === null || idPlan === null) return;

    const v = this.form.getRawValue();
    this.enviando.set(true);
    try {
      await firstValueFrom(
        this.api.contratar({
          sitio: v.sitio.trim().toLowerCase(),
          plataforma: v.plataforma as 'WINDOWS' | 'UNIX',
          idPaquete,
          idPlan,
        }),
      );
      await this.router.navigateByUrl('/cliente');
    } catch (e) {
      const err = e as ErrorApi;
      const campo = campoDelError(err);
      if (campo && campo in this.form.controls) this.errores.fijar(campo, err.mensaje);
      else if (err.codigo !== 'CONTINGENCIA') this.errorGeneral.set(err.mensaje);
    } finally {
      this.enviando.set(false);
    }
  }
}
