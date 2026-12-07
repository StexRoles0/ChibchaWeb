import { computed, inject, Injectable, signal } from '@angular/core';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { AccesoApi } from '../../core/api/acceso.api';
import { ClientesApi } from '../../core/api/clientes.api';
import {
  CambiosPerfil,
  DatosPago,
  DatosPerfil,
  ResultadoOperacion,
  ResultadoValidacion,
} from '../../core/api/dto';
import { SesionStore } from '../../core/auth/sesion.store';
import { ErrorApi } from '../../core/errores';
import { filasDe } from '../../core/resultados';
import { aPaquete, aPlan, Paquete, Plan } from '../../shared/catalogo';
import { calcularMonto, centavosADecimal } from '../../shared/monto';

/** Dominio donde se publica el sitio del cliente (reglas-negocio.md). */
export const DOMINIO_BASE = 'chibchaweb.co';

/** `DatosPerfil.sitio` es el nombre corto; el sitio vive en `<sitio>.chibchaweb.co`. */
export const dominioDeSitio = (sitio: string): string =>
  sitio.includes('.') ? sitio : `${sitio}.${DOMINIO_BASE}`;

/**
 * Perfil del cliente en sesión para M-05 a M-08. Se provee en las rutas de `/cliente`.
 * `GET /clientes/me` devuelve `CambiosPerfil`; los nombres del paquete y del plan y el monto
 * salen del catálogo (`consultarPaquetes`, `consultarPlanes`) y de RN-16.
 */
@Injectable()
export class PerfilStore {
  private readonly api = inject(ClientesApi);
  private readonly acceso = inject(AccesoApi);
  private readonly sesion = inject(SesionStore);
  private readonly router = inject(Router);

  readonly perfil = signal<CambiosPerfil | null>(null);
  readonly paquetes = signal<Paquete[]>([]);
  readonly planes = signal<Plan[]>([]);
  readonly cargando = signal(false);
  readonly error = signal<string | null>(null);

  readonly paquete = computed(() => this.paquetes().find((p) => p.id === this.perfil()?.idPaquete));
  readonly plan = computed(() => this.planes().find((p) => p.id === this.perfil()?.idPlan));
  /** Monto del periodo (RN-16), solo si el catálogo trae el paquete y el plan del perfil. */
  readonly montoPeriodo = computed(() => {
    const paquete = this.paquete();
    const plan = this.plan();
    if (!paquete || !plan) return null;
    return centavosADecimal(
      calcularMonto(paquete.tarifaCentavos, plan.meses, plan.descuentoPuntosBasicos).totalCentavos,
    );
  });

  /** `GET /clientes/me` y el catálogo. */
  async cargar(): Promise<void> {
    this.cargando.set(true);
    this.error.set(null);
    try {
      const [perfil] = await Promise.all([
        firstValueFrom(this.api.consultarPerfil()),
        this.cargarCatalogo(),
      ]);
      this.perfil.set(perfil);
    } catch (e) {
      this.error.set((e as ErrorApi).mensaje ?? 'No se pudo cargar tu perfil.');
    } finally {
      this.cargando.set(false);
    }
  }

  private async cargarCatalogo(): Promise<void> {
    if (this.paquetes().length > 0 && this.planes().length > 0) return;
    try {
      const [paquetes, planes] = await Promise.all([
        firstValueFrom(this.acceso.paquetes()),
        firstValueFrom(this.acceso.planes()),
      ]);
      if (paquetes.exito) this.paquetes.set(filasDe(paquetes).map(aPaquete));
      if (planes.exito) this.planes.set(filasDe(planes).map(aPlan));
    } catch {
      // sin catálogo no se muestran los nombres ni se puede cambiar de plan; el resto sigue
    }
  }

  /** `POST /clientes/me/validacion-perfil` */
  validarDatosPerfil(datos: DatosPerfil): Promise<ResultadoValidacion> {
    return firstValueFrom(this.api.validarDatosPerfil(datos));
  }

  /** `POST /clientes/me/validacion-pago` */
  validarDatosPago(datos: DatosPago): Promise<ResultadoValidacion> {
    return firstValueFrom(this.api.validarDatosPago(datos));
  }

  /** `PATCH /clientes/me` con una sola parte; si `exito`, vuelve a leer el perfil. */
  async guardarCambios(cambios: CambiosPerfil): Promise<ResultadoOperacion> {
    const r = await firstValueFrom(this.api.guardarCambios(cambios));
    if (r.exito && !r.enContingencia) await this.cargar();
    return r;
  }

  /** `POST /clientes/me/verificacion-correo` (CLI-02). */
  verificarCorreo(correo: string): Promise<ResultadoValidacion> {
    return firstValueFrom(this.api.verificarCorreo(correo));
  }

  /** `DELETE /clientes/me`: si `exito` la sesión se cierra y se va a M-01. */
  async eliminarPerfil(): Promise<ResultadoOperacion> {
    const r = await firstValueFrom(this.api.eliminarPerfil());
    if (r.exito && !r.enContingencia) {
      this.sesion.establecer(null);
      this.perfil.set(null);
      await this.router.navigateByUrl('/acceso');
    }
    return r;
  }
}
