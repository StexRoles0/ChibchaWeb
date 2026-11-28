import { ChangeDetectionStrategy, Component, inject, OnInit, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { ComisionesApi } from '../../core/api/comisiones.api';
import { ComisionBD } from '../../core/api/dto';
import { SesionStore } from '../../core/auth/sesion.store';
import { ErrorApi } from '../../core/errores';
import { TablaComisiones } from '../../shared/tabla-comisiones';

/** Portal del distribuidor · "Mis comisiones": `GET /distribuidores/me/comisiones` (RF-11). */
@Component({
  selector: 'app-mis-comisiones',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TablaComisiones],
  template: `
    <section class="pagina">
      <div>
        <h1>Mis comisiones</h1>
        <p class="subtitulo">
          {{ nombre() }} · una fila por mes, con su categoría, monto y estado de pago.
        </p>
      </div>

      @if (error(); as e) {
        <div class="aviso error" role="alert">
          <p>{{ e }}</p>
          <button type="button" class="boton secundario" (click)="cargar()">Reintentar</button>
        </div>
      } @else if (cargando()) {
        <p role="status">Cargando tus comisiones…</p>
      } @else {
        <div class="tarjeta sin-relleno">
          <app-tabla-comisiones
            [filas]="filas()"
            descripcion="Mis comisiones por mes"
            textoVacio="Aún no tienes comisiones liquidadas."
          />
        </div>
      }
    </section>
  `,
})
export class MisComisiones implements OnInit {
  private readonly api = inject(ComisionesApi);
  protected readonly nombre = inject(SesionStore).nombre;

  protected readonly filas = signal<ComisionBD[]>([]);
  protected readonly cargando = signal(true);
  protected readonly error = signal<string | null>(null);

  ngOnInit(): void {
    void this.cargar();
  }

  protected async cargar(): Promise<void> {
    this.cargando.set(true);
    this.error.set(null);
    try {
      this.filas.set(await firstValueFrom(this.api.mias()));
    } catch (e) {
      this.error.set((e as ErrorApi).mensaje ?? 'No se pudieron cargar tus comisiones.');
    } finally {
      this.cargando.set(false);
    }
  }
}
