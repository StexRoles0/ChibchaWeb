import { computed, inject, Injectable, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { AccesoApi, RegistroEnviado } from '../../core/api/acceso.api';
import { DatosPerfil, ResultadoVerificacionCodigo } from '../../core/api/dto';
import { SesionStore } from '../../core/auth/sesion.store';
import { ErrorApi } from '../../core/errores';
import { ERROR_GENERAL, erroresPorCampo, filasDe } from '../../core/resultados';
import { aPaquete, aPlan, Paquete, Plan } from '../../shared/catalogo';
import { BloquePago } from '../../shared/formularios/pago';

export type PasoRegistro = 'datos' | 'plan' | 'pago';

/** El código de seguridad no se conserva: se vuelve a pedir en M-04. */
export type PagoGuardado = Omit<BloquePago, 'codigoSeguridad'>;

const CAMPOS_PLAN = ['idPaquete', 'idPlan'];
const CAMPOS_DATOS = [
  'nombre',
  'correo',
  'telefono',
  'lineaResidencia',
  'ciudadResidencia',
  'codigoPostalResidencia',
  'sitio',
  'plataforma',
];

/** Paso del asistente donde está un campo del contrato. */
export function pasoDeCampo(campo: string | undefined): PasoRegistro {
  if (campo && CAMPOS_DATOS.includes(campo)) return 'datos';
  if (campo && CAMPOS_PLAN.includes(campo)) return 'plan';
  return 'pago';
}

/** Errores de validación por campo (`campo → mensaje`), separados por paso. */
export type ErroresPendientes = Partial<Record<PasoRegistro, Record<string, string>>>;

/**
 * Datos del asistente M-02 → M-04 hasta *Crear cuenta*. Se provee en la ruta `/registro`:
 * al salir del registro (o cancelarlo) el estado desaparece.
 */
@Injectable()
export class RegistroStore {
  private readonly api = inject(AccesoApi);
  private readonly sesion = inject(SesionStore);

  readonly paquetes = signal<Paquete[]>([]);
  readonly planes = signal<Plan[]>([]);
  readonly catalogoCargado = signal(false);
  readonly errorCatalogo = signal<string | null>(null);

  /** `DatosPerfil` ya validado (nombre y correo salen de la identidad). */
  readonly datos = signal<DatosPerfil | null>(null);
  readonly plan = signal<{ idPaquete: number; idPlan: number } | null>(null);
  readonly pago = signal<PagoGuardado | null>(null);
  /** Código de distribuidor escrito en M-04 y el resultado de verificarlo. */
  readonly codigoDistribuidor = signal('');
  readonly verificacion = signal<ResultadoVerificacionCodigo | null>(null);
  /** Código al que corresponde `verificacion`. */
  private codigoVerificado = '';

  readonly validando = signal(false);
  readonly enviando = signal(false);
  /** Errores del servidor que hay que mostrar en el paso `paso` (lo toma el componente de ese paso). */
  readonly pendientes = signal<ErroresPendientes>({});
  /** `exito=false` o error sin campo: aviso arriba del formulario de M-04. */
  readonly errorGeneral = signal<string | null>(null);
  /** `enContingencia=true`: la cuenta quedó respaldada y se confirmará en breve. */
  readonly recibida = signal<string | null>(null);

  readonly datosCompletos = computed(() => this.datos() !== null);
  readonly planCompleto = computed(() => this.datosCompletos() && this.plan() !== null);

  async cargarCatalogo(): Promise<void> {
    if (this.catalogoCargado()) return;
    try {
      const [paquetes, planes] = await Promise.all([
        firstValueFrom(this.api.paquetes()),
        firstValueFrom(this.api.planes()),
      ]);
      if (!paquetes.exito || !planes.exito) {
        this.errorCatalogo.set(
          paquetes.mensaje ?? planes.mensaje ?? 'No se pudo cargar el catálogo.',
        );
        return;
      }
      this.paquetes.set(filasDe(paquetes).map(aPaquete));
      this.planes.set(filasDe(planes).map(aPlan));
      this.catalogoCargado.set(true);
      this.errorCatalogo.set(null);
    } catch (e) {
      this.errorCatalogo.set((e as ErrorApi).mensaje ?? 'No se pudo cargar el catálogo.');
    }
  }

  /**
   * M-02 → `POST /auth/registro/validacion`. Devuelve los errores por campo; vacío si todo
   * está bien (y entonces guarda los datos).
   */
  async validarDatos(perfil: DatosPerfil): Promise<Record<string, string>> {
    this.validando.set(true);
    try {
      const plan = this.plan();
      const r = await firstValueFrom(this.api.validarRegistro({ perfil, ...(plan ?? {}) }));
      if (!r.valido) return erroresPorCampo(r.errores);
      this.datos.set(perfil);
      return {};
    } catch (e) {
      return { [ERROR_GENERAL]: (e as ErrorApi).mensaje };
    } finally {
      this.validando.set(false);
    }
  }

  guardarPlan(idPaquete: number, idPlan: number): void {
    this.plan.set({ idPaquete, idPlan });
  }

  /** Quita y entrega los errores pendientes del paso indicado. */
  tomarErrores(paso: PasoRegistro): Record<string, string> | null {
    const e = this.pendientes()[paso];
    if (!e) return null;
    this.pendientes.update(({ [paso]: _quitado, ...resto }) => {
      void _quitado;
      return resto;
    });
    return e;
  }

  /** M-04 → `POST /auth/registro/codigo-distribuidor`; un código inválido no detiene el registro. */
  async verificarCodigo(codigo: string): Promise<ResultadoVerificacionCodigo | null> {
    const limpio = codigo.trim().toUpperCase();
    this.codigoDistribuidor.set(limpio);
    if (!limpio) {
      this.verificacion.set(null);
      return null;
    }
    try {
      const r = await firstValueFrom(this.api.verificarCodigoDistribuidor(limpio));
      this.codigoVerificado = limpio;
      this.verificacion.set(r);
      return r;
    } catch {
      this.verificacion.set(null);
      return null;
    }
  }

  /** Arma `DatosRegistro` sin `cuenta` (sale de la identidad pendiente en la sesión). */
  armarRegistro(pago: BloquePago, conCodigo: boolean): RegistroEnviado | null {
    const perfil = this.datos();
    const plan = this.plan();
    if (!perfil || !plan) return null;
    const registro: RegistroEnviado = { perfil, ...plan, pago };
    const codigo = this.codigoDistribuidor();
    if (conCodigo && codigo) registro.codigoDistribuidor = codigo;
    return registro;
  }

  /**
   * *Crear cuenta*: `validacion-pago` → verificar el código (si hay) → `registrarse`. Devuelve
   * el paso al que hay que volver si el servidor rechazó un campo de otro paso, `'ok'` si salió
   * bien (la sesión queda abierta) o `'pago'` si el error se muestra en M-04.
   */
  async crear(pago: BloquePago): Promise<'ok' | PasoRegistro> {
    const base = this.armarRegistro(pago, false);
    if (!base) return 'datos';
    const { codigoSeguridad: _cvv, ...guardado } = pago;
    void _cvv;
    this.pago.set(guardado);
    this.enviando.set(true);
    this.errorGeneral.set(null);
    this.recibida.set(null);
    this.pendientes.set({});
    try {
      const validacion = await firstValueFrom(this.api.validarDatosPago(base));
      if (!validacion.valido) return this.ubicarErrores(erroresPorCampo(validacion.errores));

      // Un código inválido no detiene el registro: se envía sin distribuidor.
      let verificacion = this.verificacion();
      if (this.codigoDistribuidor() && this.codigoVerificado !== this.codigoDistribuidor()) {
        verificacion = await this.verificarCodigo(this.codigoDistribuidor());
      }
      const registro = this.armarRegistro(pago, verificacion?.valido === true)!;

      const resultado = await firstValueFrom(this.api.registrarse(registro));
      if (!resultado.exito) {
        this.errorGeneral.set(resultado.mensaje);
        return 'pago';
      }
      if (resultado.enContingencia) {
        this.recibida.set(resultado.mensaje);
        return 'pago';
      }
      // El backend abre la sesión; se lee para conocer al usuario ya registrado.
      await this.sesion.cargar();
      return 'ok';
    } catch (e) {
      this.errorGeneral.set((e as ErrorApi).mensaje);
      return 'pago';
    } finally {
      this.enviando.set(false);
    }
  }

  /** Reparte los errores por paso y devuelve el paso que hay que mostrar (el primero con errores). */
  private ubicarErrores(errores: Record<string, string>): PasoRegistro {
    const porPaso: ErroresPendientes = {};
    for (const [campo, mensaje] of Object.entries(errores)) {
      const paso = campo === ERROR_GENERAL ? 'pago' : pasoDeCampo(campo);
      (porPaso[paso] ??= {})[campo] = mensaje;
    }
    this.pendientes.set(porPaso);
    if (porPaso.pago) return 'pago';
    return porPaso.datos ? 'datos' : 'plan';
  }

  /** *Cancelar registro* → `POST /auth/logout` → M-01. */
  cancelar(): Promise<void> {
    return this.sesion.cerrarSesion();
  }
}
