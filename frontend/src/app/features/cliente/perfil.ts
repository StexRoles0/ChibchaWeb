import { ChangeDetectionStrategy, Component, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { NavigationEnd, Router, RouterLink } from '@angular/router';
import { filter, map } from 'rxjs';
import { ErrorApi } from '../../core/errores';
import { ERROR_GENERAL, erroresPorCampo } from '../../core/resultados';
import { porcentaje } from '../../shared/catalogo';
import { DialogoConfirmacion } from '../../shared/dialogo-confirmacion';
import { vencimientoCorto } from '../../shared/formato';
import { PerfilStore } from './perfil.store';

const PLATAFORMAS: Record<string, string> = { UNIX: 'Unix', WINDOWS: 'Windows' };

/**
 * M-06 · Mi perfil (CU-CLI-01) y, sobre la misma pantalla, M-08 · Eliminar perfil (CU-CLI-02):
 * la ruta `/cliente/perfil/eliminar` abre el diálogo de confirmación.
 */
@Component({
  selector: 'app-perfil',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, ReactiveFormsModule, DialogoConfirmacion],
  templateUrl: './perfil.html',
  styleUrl: './perfil.scss',
})
export class Perfil implements OnInit {
  protected readonly store = inject(PerfilStore);
  private readonly router = inject(Router);

  protected readonly eliminando = toSignal(
    this.router.events.pipe(
      filter((e) => e instanceof NavigationEnd),
      map(() => this.router.url.split('?')[0].endsWith('/eliminar')),
    ),
    { initialValue: this.router.url.split('?')[0].endsWith('/eliminar') },
  );

  protected readonly correoConfirmacion = new FormControl('', { nonNullable: true });
  protected readonly verificado = signal(false);
  protected readonly verificando = signal(false);
  protected readonly errorCorreo = signal<string | null>(null);
  protected readonly ocupado = signal(false);
  protected readonly errorEliminar = signal<string | null>(null);

  constructor() {
    // Cambiar el correo escrito invalida la verificación anterior.
    this.correoConfirmacion.valueChanges.pipe(takeUntilDestroyed()).subscribe(() => {
      this.verificado.set(false);
      this.errorCorreo.set(null);
    });
  }

  protected readonly plataforma = (v: string) => PLATAFORMAS[v] ?? v;
  protected readonly vencimiento = vencimientoCorto;

  ngOnInit(): void {
    void this.store.cargar();
  }

  protected textoPlan(): string {
    const plan = this.store.plan();
    if (!plan) return '—';
    return plan.descuentoPuntosBasicos
      ? `${plan.nombre} (−${porcentaje(plan.descuentoPuntosBasicos)} %)`
      : plan.nombre;
  }

  protected cancelarEliminar(): void {
    this.correoConfirmacion.reset('');
    this.errorEliminar.set(null);
    void this.router.navigateByUrl('/cliente/perfil');
  }

  /** CLI-02: `POST /clientes/me/verificacion-correo` antes de eliminar. */
  protected async verificar(): Promise<void> {
    this.verificando.set(true);
    this.errorCorreo.set(null);
    try {
      const r = await this.store.verificarCorreo(this.correoConfirmacion.value.trim());
      if (r.valido) this.verificado.set(true);
      else {
        const e = erroresPorCampo(r.errores);
        this.errorCorreo.set(
          e['correoIngresado'] ?? e[ERROR_GENERAL] ?? 'El correo no coincide con el registrado.',
        );
      }
    } catch (e) {
      this.errorCorreo.set((e as ErrorApi).mensaje);
    } finally {
      this.verificando.set(false);
    }
  }

  /** `DELETE /clientes/me`; con `exito=false` se muestra el `mensaje` y no se cierra la sesión. */
  protected async eliminar(): Promise<void> {
    if (!this.verificado()) return;
    this.ocupado.set(true);
    this.errorEliminar.set(null);
    try {
      const r = await this.store.eliminarPerfil();
      if (!r.exito) this.errorEliminar.set(r.mensaje);
    } catch (e) {
      this.errorEliminar.set((e as ErrorApi).mensaje);
    } finally {
      this.ocupado.set(false);
    }
  }
}
