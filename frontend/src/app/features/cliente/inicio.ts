import { ChangeDetectionStrategy, Component, inject, OnInit, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { RouterLink } from '@angular/router';
import { ClientesApi } from '../../core/api/clientes.api';
import { ResumenDTO } from '../../core/api/dto';
import { SesionStore } from '../../core/auth/sesion.store';
import { EtiquetaEstado } from '../../shared/etiqueta-estado';
import { fechaCorta, primerNombre } from '../../shared/formato';
import { MontoPipe } from '../../shared/monto';
import { PerfilStore } from './perfil.store';

/** M-05 · Inicio del cliente. Todo sale de `GET /clientes/me`. */
@Component({
  selector: 'app-inicio-cliente',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, EtiquetaEstado, MontoPipe],
  template: `
    <section class="pagina">
      <div>
        <h1>Hola, {{ saludo() }}</h1>
        <p class="subtitulo">Este es el estado de tu hospedaje.</p>
      </div>

      @if (store.error(); as e) {
        <div class="aviso error" role="alert">
          <p>{{ e }}</p>
          <button type="button" class="boton secundario reintento" (click)="store.cargar()">
            Reintentar
          </button>
        </div>
      } @else if (store.perfil(); as p) {
        <div class="resumen">
          <article class="tarjeta">
            <h2 class="rotulo">Sitio web</h2>
            <p class="valor sitio">{{ p.sitio }}</p>
            <app-etiqueta-estado
              [estado]="p.activo ? 'ACTIVO' : 'INACTIVO'"
              [etiqueta]="p.activo ? 'Activo' : 'Inactivo'"
            />
          </article>
          <article class="tarjeta">
            <h2 class="rotulo">Paquete y plan</h2>
            <p class="valor">{{ p.paquete }}</p>
            <p class="detalle">Plan {{ p.plan.toLowerCase() }} · {{ p.montoPeriodo | monto }}</p>
          </article>
          <article class="tarjeta">
            <h2 class="rotulo">Próximo cobro</h2>
            <p class="valor">{{ fechaCorta(p.fechaCorte) }}</p>
            <p class="detalle">{{ p.tarjeta }}</p>
          </article>
        </div>
      } @else {
        <p role="status">Cargando tu información…</p>
      }

      @if (sitios().length > 0) {
        <section class="tarjeta" aria-labelledby="mis-sitios">
          <h2 id="mis-sitios">Mis sitios</h2>
          <ul class="sitios">
            @for (s of sitios(); track s.id) {
              <li>
                <span class="sitio">{{ s.titulo }}</span>
                <span class="detalle">{{ s.subtitulo }}</span>
                <app-etiqueta-estado [estado]="s.estado" />
              </li>
            }
          </ul>
        </section>
      }

      <nav class="atajos" aria-label="Atajos">
        <a class="tarjeta atajo" routerLink="/cliente/perfil">
          <span class="ficha" aria-hidden="true">P</span>
          <span>
            <strong>Mi perfil</strong>
            <span class="detalle">Modificar o eliminar tus datos</span>
          </span>
          <span class="flecha" aria-hidden="true">→</span>
        </a>
        <a class="tarjeta atajo" routerLink="/cliente/contratar">
          <span class="ficha" aria-hidden="true">H</span>
          <span>
            <strong>Contratar hosting</strong>
            <span class="detalle">Agregar otro sitio con el paquete y plan que prefieras</span>
          </span>
          <span class="flecha" aria-hidden="true">→</span>
        </a>
        <a class="tarjeta atajo" routerLink="/cliente/soporte">
          <span class="ficha" aria-hidden="true">S</span>
          <span>
            <strong>Soporte</strong>
            <span class="detalle">Reportar una novedad de tu sitio</span>
          </span>
          <span class="flecha" aria-hidden="true">→</span>
        </a>
      </nav>
    </section>
  `,
  styleUrl: './inicio.scss',
})
export class InicioCliente implements OnInit {
  protected readonly store = inject(PerfilStore);
  private readonly sesion = inject(SesionStore);
  private readonly clientesApi = inject(ClientesApi);
  /** `GET /clientes/me/sitios`: todas las suscripciones, también las inactivas. */
  protected readonly sitios = signal<ResumenDTO[]>([]);
  protected readonly fechaCorta = fechaCorta;

  protected saludo(): string {
    return primerNombre(this.sesion.nombre());
  }

  ngOnInit(): void {
    void this.store.cargar();
    void this.cargarSitios();
  }

  private async cargarSitios(): Promise<void> {
    try {
      this.sitios.set(await firstValueFrom(this.clientesApi.sitios()));
    } catch {
      // la lista es un complemento: el resumen ya muestra el error de /clientes/me
    }
  }
}
