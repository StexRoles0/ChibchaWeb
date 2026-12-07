import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  OnInit,
  signal,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { CambiosPerfil } from '../../core/api/dto';
import { ErrorApi } from '../../core/errores';
import { ERROR_GENERAL, erroresPorCampo } from '../../core/resultados';
import { ErroresCampo } from '../../shared/errores-formulario';
import { CamposPago } from '../../shared/formularios/campos-pago';
import { CamposPersonales } from '../../shared/formularios/campos-personales';
import { crearFormPago, leerPago } from '../../shared/formularios/pago';
import { crearFormPersonal, leerPersonal } from '../../shared/formularios/personal';
import { SelectorPaquetePlan } from '../../shared/selector-paquete-plan';
import { PerfilStore } from './perfil.store';

/** Pestañas de M-07: cada una edita una sola parte de `CambiosPerfil` (RN-14). */
export type PestanaPerfil = 'PERSONAL' | 'PAQUETE_PLAN' | 'PAGO';

interface Pestana {
  clave: PestanaPerfil;
  etiqueta: string;
}

export const PESTANAS: Pestana[] = [
  { clave: 'PERSONAL', etiqueta: 'Información personal y sitio' },
  { clave: 'PAQUETE_PLAN', etiqueta: 'Paquete y plan' },
  { clave: 'PAGO', etiqueta: 'Dirección y tarjeta' },
];

/**
 * M-07 · Modificar perfil (CU-CLI-03). Tres pestañas (`?pestana=`); *Guardar* valida la parte
 * activa (`validacion-perfil` o `validacion-pago`) y manda `CambiosPerfil` solo con esa parte.
 */
@Component({
  selector: 'app-editar-perfil',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, ReactiveFormsModule, CamposPersonales, CamposPago, SelectorPaquetePlan],
  templateUrl: './editar.html',
  styleUrl: './editar.scss',
})
export class EditarPerfil implements OnInit {
  protected readonly store = inject(PerfilStore);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  protected readonly pestanas = PESTANAS;
  private readonly params = toSignal(this.route.queryParamMap, {
    initialValue: this.route.snapshot.queryParamMap,
  });
  protected readonly activa = computed<PestanaPerfil>(() => {
    const p = this.params().get('pestana');
    return PESTANAS.find((t) => t.clave === p)?.clave ?? 'PERSONAL';
  });

  protected readonly formPersonal = crearFormPersonal();
  protected readonly formPago = crearFormPago();
  protected readonly erroresPersonal = new ErroresCampo([this.formPersonal]);
  protected readonly erroresPago = new ErroresCampo([this.formPago]);
  protected readonly idPaquete = signal<number | null>(null);
  protected readonly idPlan = signal<number | null>(null);
  protected readonly paquetes = this.store.paquetes;
  protected readonly planes = this.store.planes;

  protected readonly guardando = signal(false);
  protected readonly exito = signal<string | null>(null);
  protected readonly errorGeneral = signal<string | null>(null);
  protected readonly listo = signal(false);

  async ngOnInit(): Promise<void> {
    await this.store.cargar();
    const p = this.store.perfil();
    if (!p) return;
    const d = p.datosPersonales;
    if (d) {
      this.formPersonal.patchValue({
        nombre: d.nombre,
        telefono: d.telefono,
        lineaResidencia: d.lineaResidencia,
        ciudadResidencia: d.ciudadResidencia,
        codigoPostalResidencia: d.codigoPostalResidencia,
        sitio: d.sitio,
        plataforma: d.plataforma,
      });
    }
    this.idPaquete.set(p.idPaquete ?? null);
    this.idPlan.set(p.idPlan ?? null);
    const pago = p.datosPago;
    if (pago) {
      // El número llega enmascarado y el código de seguridad vacío: se vuelven a escribir.
      this.formPago.patchValue({
        lineaFacturacion: pago.lineaFacturacion,
        ciudadFacturacion: pago.ciudadFacturacion,
        codigoPostalFacturacion: pago.codigoPostalFacturacion,
        franquicia: pago.franquicia || 'VISA',
        vencimiento: pago.vencimiento
          ? `${pago.vencimiento.slice(5, 7)}/${pago.vencimiento.slice(2, 4)}`
          : '',
      });
    }
    this.listo.set(true);
  }

  protected correo(): string {
    return this.store.perfil()?.datosPersonales?.correo ?? '';
  }

  protected cambiarPestana(clave: PestanaPerfil): void {
    this.exito.set(null);
    this.errorGeneral.set(null);
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { pestana: clave },
      replaceUrl: true,
    });
  }

  /** Flechas izquierda/derecha, Inicio y Fin entre pestañas. */
  protected teclado(ev: KeyboardEvent, indice: number): void {
    const n = PESTANAS.length;
    const destino =
      ev.key === 'ArrowRight'
        ? (indice + 1) % n
        : ev.key === 'ArrowLeft'
          ? (indice - 1 + n) % n
          : ev.key === 'Home'
            ? 0
            : ev.key === 'End'
              ? n - 1
              : -1;
    if (destino < 0) return;
    ev.preventDefault();
    this.cambiarPestana(PESTANAS[destino].clave);
    document.getElementById(`pestana-${PESTANAS[destino].clave}`)?.focus();
  }

  protected cancelar(): void {
    void this.router.navigateByUrl('/cliente/perfil');
  }

  /** Valida la parte de la pestaña activa y la guarda con `PATCH /clientes/me`. */
  protected async guardar(): Promise<void> {
    this.exito.set(null);
    this.errorGeneral.set(null);
    const pestana = this.activa();
    this.guardando.set(true);
    try {
      const cambios = await this.prepararCambios(pestana);
      if (!cambios) return;
      const r = await this.store.guardarCambios(cambios);
      if (!r.exito) {
        this.errorGeneral.set(r.mensaje);
        return;
      }
      if (pestana === 'PAGO' && !r.enContingencia) {
        this.formPago.patchValue({ numeroTarjeta: '', codigoSeguridad: '' });
        this.formPago.controls.numeroTarjeta.markAsUntouched();
        this.formPago.controls.codigoSeguridad.markAsUntouched();
      }
      this.exito.set(r.mensaje);
    } catch (e) {
      this.errorGeneral.set((e as ErrorApi).mensaje);
    } finally {
      this.guardando.set(false);
    }
  }

  /**
   * Arma `CambiosPerfil` con una sola parte. Los datos personales y los de pago pasan antes por
   * su validación; si falla, los errores quedan bajo su campo y se devuelve `null`.
   */
  private async prepararCambios(pestana: PestanaPerfil): Promise<CambiosPerfil | null> {
    if (pestana === 'PERSONAL') {
      this.formPersonal.markAllAsTouched();
      if (this.formPersonal.invalid) return null;
      const datos = leerPersonal(this.formPersonal, this.correo());
      const v = await this.store.validarDatosPerfil(datos);
      if (!v.valido) {
        this.mostrarErrores(this.erroresPersonal, erroresPorCampo(v.errores));
        return null;
      }
      return { datosPersonales: datos };
    }
    if (pestana === 'PAGO') {
      this.formPago.markAllAsTouched();
      if (this.formPago.invalid) return null;
      const datos = leerPago(this.formPago);
      const v = await this.store.validarDatosPago(datos);
      if (!v.valido) {
        this.mostrarErrores(this.erroresPago, erroresPorCampo(v.errores));
        return null;
      }
      return { datosPago: datos };
    }
    const idPaquete = this.idPaquete();
    const idPlan = this.idPlan();
    if (idPaquete === null || idPlan === null) {
      this.errorGeneral.set('Elige un paquete y un plan de pago.');
      return null;
    }
    return { idPaquete, idPlan };
  }

  private mostrarErrores(destino: ErroresCampo, errores: Record<string, string>): void {
    destino.fijarTodos(errores);
    this.errorGeneral.set(errores[ERROR_GENERAL] ?? null);
  }
}
