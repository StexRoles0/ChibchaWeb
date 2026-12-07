import { ChangeDetectionStrategy, Component, inject, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ConsultasApi, TipoConsulta } from '../../core/api/consultas.api';
import { SesionStore } from '../../core/auth/sesion.store';
import { filasDe } from '../../core/resultados';
import { aFilaDistribuidor, aFilaEmpleado, FilaPersonal } from './personal';

/** Conteo de activos: número, `null` mientras carga o `'error'` si la consulta falló. */
type Conteo = number | null | 'error';

/**
 * M-11 · Inicio de gestión. Los contadores se derivan de `consultarListado(EMPLEADO)` y
 * `consultarListado(DISTRIBUIDOR)` contando los activos (y la categoría de los distribuidores).
 * "Altas del mes" no se muestra: los listados no traen la fecha de registro.
 */
@Component({
  selector: 'app-inicio-gestion',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink],
  template: `
    <section class="pagina">
      <div>
        <h1>Panel de gestión</h1>
        <p class="subtitulo">Administra el personal y los distribuidores.</p>
      </div>

      <div class="rejilla" role="list" aria-label="Resumen">
        @if (puedeEmpleados) {
          <article class="tarjeta" role="listitem">
            <h2 class="rotulo">Empleados activos</h2>
            <p class="cifra" [attr.aria-busy]="empleados() === null">{{ texto(empleados()) }}</p>
          </article>
        }
        @if (puedeDistribuidores) {
          <article class="tarjeta" role="listitem">
            <h2 class="rotulo">Distribuidores activos</h2>
            <p class="cifra" [attr.aria-busy]="distribuidores() === null">
              {{ texto(distribuidores()) }}
            </p>
            @if (categorias(); as c) {
              <p class="detalle">{{ c }}</p>
            }
          </article>
        }
      </div>

      <nav class="rejilla" aria-label="Atajos">
        @if (puedeEmpleados) {
          <a class="tarjeta atajo" routerLink="/gestion/empleados">
            <span class="ficha" aria-hidden="true">E</span>
            <span>
              <strong>Empleados</strong>
              <span class="detalle">Crear, consultar, editar y dar de baja</span>
            </span>
            <span class="flecha" aria-hidden="true">→</span>
          </a>
        }
        @if (puedeDistribuidores) {
          <a class="tarjeta atajo" routerLink="/gestion/distribuidores">
            <span class="ficha" aria-hidden="true">D</span>
            <span>
              <strong>Distribuidores</strong>
              <span class="detalle">Crear, consultar, editar y dar de baja</span>
            </span>
            <span class="flecha" aria-hidden="true">→</span>
          </a>
        }
        <a class="tarjeta atajo" routerLink="/soporte/reportar">
          <span class="ficha" aria-hidden="true">N</span>
          <span>
            <strong>Reportar novedad</strong>
            <span class="detalle">Registrar un ticket de soporte</span>
          </span>
          <span class="flecha" aria-hidden="true">→</span>
        </a>
      </nav>
    </section>
  `,
  styles: `
    .rejilla {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 28px;
    }
    .rotulo {
      font-size: 14px;
      font-weight: 400;
      color: var(--tinta-2);
    }
    .cifra {
      margin-top: 8px;
      font-size: 32px;
      font-weight: 700;
    }
    .atajo {
      display: flex;
      align-items: flex-start;
      gap: 16px;
      color: inherit;
      text-decoration: none;
      &:hover {
        border-color: var(--verde-2);
      }
      strong {
        display: block;
        font-size: 17px;
      }
    }
    .detalle {
      color: var(--tinta-2);
    }
    .ficha {
      display: grid;
      flex-shrink: 0;
      place-items: center;
      width: 44px;
      height: 44px;
      font-weight: 700;
      color: var(--verde);
      background: var(--verde-claro);
      border-radius: 10px;
    }
    .flecha {
      margin-left: auto;
      color: var(--verde-2);
    }
    @media (max-width: 1100px) {
      .rejilla {
        grid-template-columns: minmax(0, 1fr);
      }
    }
  `,
})
export class InicioGestion implements OnInit {
  private readonly sesion = inject(SesionStore);
  private readonly consultas = inject(ConsultasApi);

  protected readonly puedeEmpleados = this.sesion.tieneOperacion('GESTIONAR_EMPLEADOS');
  protected readonly puedeDistribuidores = this.sesion.tieneOperacion('GESTIONAR_DISTRIBUIDORES');

  protected readonly empleados = signal<Conteo>(null);
  protected readonly distribuidores = signal<Conteo>(null);
  /** "7 Premium · 35 Básicos" */
  protected readonly categorias = signal<string | null>(null);

  async ngOnInit(): Promise<void> {
    if (this.puedeEmpleados) {
      const filas = await this.leer('EMPLEADO', aFilaEmpleado);
      this.empleados.set(filas ? filas.filter((f) => f.activo).length : 'error');
    }
    if (this.puedeDistribuidores) {
      const filas = await this.leer('DISTRIBUIDOR', aFilaDistribuidor);
      if (!filas) {
        this.distribuidores.set('error');
        return;
      }
      const activos = filas.filter((f) => f.activo);
      this.distribuidores.set(activos.length);
      const premium = activos.filter((f) => f['categoria'] === 'Premium').length;
      this.categorias.set(`${premium} Premium · ${activos.length - premium} Básicos`);
    }
  }

  private async leer(
    tipo: TipoConsulta,
    aFila: (c: string[]) => FilaPersonal,
  ): Promise<FilaPersonal[] | null> {
    try {
      const r = await firstValueFrom(this.consultas.consultarListado(tipo));
      return r.exito ? filasDe(r).map(aFila) : null;
    } catch {
      return null;
    }
  }

  protected texto(c: Conteo): string {
    if (c === null) return '…';
    return c === 'error' ? '—' : c.toLocaleString('es-CO');
  }
}
