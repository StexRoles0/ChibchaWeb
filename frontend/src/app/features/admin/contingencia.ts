import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { Algoritmo, ALGORITMOS, ContingenciaApi } from '../../core/api/contingencia.api';
import { ErrorApi } from '../../core/errores';

/**
 * M-20 · Contingencia de base de datos (RT04). *Aplicar* cambia el algoritmo de cifrado
 * (`cambiarAlgoritmoCifrado`: los registros pendientes se vuelven a cifrar) y *Sincronizar
 * respaldo* reinserta los eventos respaldados (`sincronizarRespaldo`, RN-37). Sin tabla de
 * pendientes (P-01 → D-18).
 */
@Component({
  selector: 'app-contingencia',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ReactiveFormsModule, RouterLink],
  template: `
    <section class="pagina">
      <div>
        <p class="migas"><a routerLink="/admin">Administración</a> / Contingencia</p>
        <h1>Contingencia de base de datos</h1>
        <p class="subtitulo">
          Si una escritura falla porque la base de datos no está disponible, se respalda cifrada en
          un archivo plano.
        </p>
      </div>

      <div class="columnas">
        <form class="tarjeta" (submit)="aplicar($event)">
          <h2>Algoritmo de cifrado</h2>
          <p class="texto">
            Al cambiarlo, los registros pendientes se vuelven a cifrar con el nuevo algoritmo.
          </p>

          <fieldset class="segmentos">
            <legend class="solo-lector">Algoritmo de cifrado</legend>
            @for (a of algoritmos; track a) {
              <label class="segmento" [class.activo]="algoritmo.value === a">
                <input
                  type="radio"
                  name="algoritmo"
                  [value]="a"
                  [attr.value]="a"
                  [formControl]="algoritmo"
                />
                <span>{{ a }}</span>
              </label>
            }
          </fieldset>

          @if (avisoAlgoritmo(); as a) {
            <div class="aviso exito" role="status">{{ a }}</div>
          }
          @if (errorAlgoritmo(); as e) {
            <div class="aviso error" role="alert"><span aria-hidden="true">⚠ </span>{{ e }}</div>
          }

          <div class="pie pie-algoritmo">
            <p class="ayuda">
              El servidor no informa el algoritmo vigente; aquí se parte de AES hasta que lo
              cambies.
            </p>
            <button type="submit" class="boton" [disabled]="aplicando()">
              {{ aplicando() ? 'Aplicando…' : 'Aplicar algoritmo' }}
            </button>
          </div>
        </form>

        <div class="tarjeta">
          <h2>Respaldo pendiente</h2>
          <p class="texto">
            Los eventos que no pudieron escribirse mientras la base de datos estaba caída esperan en
            el archivo de respaldo. Sincronízalos cuando la base de datos esté disponible.
          </p>

          @if (resultadoSync(); as r) {
            <div
              class="aviso"
              [class]="r.clase"
              [attr.role]="r.clase === 'error' ? 'alert' : 'status'"
            >
              {{ r.texto }}
            </div>
          }

          <div class="pie">
            <button
              type="button"
              class="boton"
              [disabled]="sincronizando()"
              (click)="sincronizar()"
            >
              {{ sincronizando() ? 'Sincronizando…' : 'Sincronizar respaldo' }}
            </button>
          </div>
        </div>
      </div>
    </section>
  `,
  styles: `
    .columnas {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
      gap: 28px;
      align-items: start;
    }
    .tarjeta {
      display: flex;
      flex-direction: column;
      gap: 16px;
      padding: 28px 32px;
    }
    .texto,
    .ayuda {
      color: var(--tinta-2);
    }
    .ayuda {
      font-size: 13px;
    }
    fieldset {
      min-width: 0;
      margin: 0;
      padding: 0;
      border: 0;
    }
    .segmentos {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      overflow: hidden;
      border: 1px solid var(--linea);
      border-radius: 10px;
    }
    .segmento {
      position: relative;
      display: grid;
      place-items: center;
      height: 46px;
      font-weight: 500;
      cursor: pointer;
      border-left: 1px solid var(--linea);
    }
    .segmento:first-of-type {
      border-left: 0;
    }
    .segmento input {
      position: absolute;
      opacity: 0;
      inset: 0;
      cursor: pointer;
    }
    .segmento.activo {
      font-weight: 700;
      color: var(--blanco);
      background: var(--verde);
    }
    .segmento:has(input:focus-visible) {
      outline: 2px solid var(--verde-2);
      outline-offset: -3px;
    }
    .pie {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
    }
    .pie .boton {
      margin-left: auto;
      white-space: nowrap;
    }
    .pie-algoritmo {
      flex-direction: column;
      align-items: stretch;
    }
    @media (max-width: 1100px) {
      .columnas {
        grid-template-columns: minmax(0, 1fr);
      }
    }
  `,
})
export class Contingencia {
  private readonly api = inject(ContingenciaApi);

  protected readonly algoritmos = ALGORITMOS;
  protected readonly algoritmo = new FormControl<Algoritmo>('AES', { nonNullable: true });

  protected readonly aplicando = signal(false);
  protected readonly avisoAlgoritmo = signal<string | null>(null);
  protected readonly errorAlgoritmo = signal<string | null>(null);

  protected readonly sincronizando = signal(false);
  protected readonly resultadoSync = signal<{ clase: string; texto: string } | null>(null);

  /** `PUT /contingencia/algoritmo` */
  protected async aplicar(ev?: Event): Promise<void> {
    ev?.preventDefault();
    this.avisoAlgoritmo.set(null);
    this.errorAlgoritmo.set(null);
    this.aplicando.set(true);
    try {
      const r = await firstValueFrom(this.api.cambiarAlgoritmoCifrado(this.algoritmo.value));
      if (r.exito) this.avisoAlgoritmo.set(r.mensaje);
      else this.errorAlgoritmo.set(r.mensaje);
    } catch (e) {
      this.errorAlgoritmo.set((e as ErrorApi).mensaje);
    } finally {
      this.aplicando.set(false);
    }
  }

  /** `POST /contingencia/sincronizacion`: el `mensaje` dice cuántos eventos se sincronizaron. */
  protected async sincronizar(): Promise<void> {
    this.resultadoSync.set(null);
    this.sincronizando.set(true);
    try {
      const r = await firstValueFrom(this.api.sincronizarRespaldo());
      this.resultadoSync.set({ clase: r.exito ? 'exito' : 'advertencia', texto: r.mensaje });
    } catch (e) {
      this.resultadoSync.set({ clase: 'error', texto: (e as ErrorApi).mensaje });
    } finally {
      this.sincronizando.set(false);
    }
  }
}
