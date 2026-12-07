import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { SesionStore } from '../../core/auth/sesion.store';

/**
 * M-18 · Inicio del administrador: atajos a Consultas, Migración y Contingencia. El estado de
 * la base de datos y los eventos en respaldo no tienen operación de servicio (D-18), así que no
 * se muestran.
 */
@Component({
  selector: 'app-inicio-admin',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink],
  template: `
    <section class="pagina">
      <div>
        <h1>Administración</h1>
        <p class="subtitulo">Operaciones técnicas del sistema.</p>
      </div>

      <nav class="rejilla" aria-label="Atajos">
        @if (puedeConsultar) {
          <a class="tarjeta atajo" routerLink="/admin/consultas">
            <span class="ficha" aria-hidden="true">Q</span>
            <span>
              <strong>Consultas</strong>
              <span class="detalle">Clientes, empleados y distribuidores, con su detalle</span>
            </span>
            <span class="flecha" aria-hidden="true">→</span>
          </a>
        }
        @if (puedeMigrar) {
          <a class="tarjeta atajo" routerLink="/admin/migracion">
            <span class="ficha" aria-hidden="true">M</span>
            <span>
              <strong>Migración de datos legados</strong>
              <span class="detalle">Simular, revisar el log y ejecutar la migración real</span>
            </span>
            <span class="flecha" aria-hidden="true">→</span>
          </a>
        }
        @if (puedeContingencia) {
          <a class="tarjeta atajo" routerLink="/admin/contingencia">
            <span class="ficha" aria-hidden="true">C</span>
            <span>
              <strong>Contingencia</strong>
              <span class="detalle">Algoritmo de cifrado y sincronización del respaldo</span>
            </span>
            <span class="flecha" aria-hidden="true">→</span>
          </a>
        }
      </nav>
    </section>
  `,
  styles: `
    .rejilla {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 28px;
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
    .detalle,
    .rotulo {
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
    .dato {
      margin-top: 14px;
    }
    .cifra {
      margin: 4px 0;
      font-size: 32px;
      font-weight: 700;
    }
    @media (max-width: 1100px) {
      .rejilla {
        grid-template-columns: minmax(0, 1fr);
      }
    }
  `,
})
export class InicioAdmin {
  private readonly sesion = inject(SesionStore);

  protected readonly puedeConsultar = this.sesion.tieneOperacion('CONSULTAR_REGISTROS');
  protected readonly puedeMigrar = this.sesion.tieneOperacion('MIGRAR_DATOS');
  protected readonly puedeContingencia = this.sesion.tieneOperacion('GESTIONAR_CONTINGENCIA');
}
