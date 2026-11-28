import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { ComisionBD } from '../core/api/dto';
import { EtiquetaEstado } from './etiqueta-estado';
import { fechaCorta, mesLegible, porcentajeDecimal } from './formato';
import { MontoPipe } from './monto';
import { CeldaTabla, ColumnaTabla, Tabla } from './tabla';

/**
 * Tabla de `ComisionBD` para Gestión (con distribuidor y acción "Registrar cheque") y para el
 * portal del distribuidor (solo lectura). Estado: Pagada (n.º y fecha del cheque) o Pendiente.
 */
@Component({
  selector: 'app-tabla-comisiones',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [Tabla, CeldaTabla, EtiquetaEstado, MontoPipe],
  template: `
    <app-tabla
      [columnas]="columnas()"
      [filas]="filas()"
      [descripcion]="descripcion()"
      [textoVacio]="textoVacio()"
    >
      <ng-template appCelda let-fila let-columna="columna">
        @switch (columna.clave) {
          @case ('mes') {
            {{ mes(fila) }}
          }
          @case ('categoria') {
            {{ fila.categoria === 'PREMIUM' ? 'Premium' : 'Básico' }}
          }
          @case ('porcentaje') {
            {{ pct(fila.porcentaje) }}
          }
          @case ('base') {
            {{ fila.base | monto }}
          }
          @case ('monto') {
            <strong>{{ fila.monto | monto }}</strong>
          }
          @case ('estado') {
            @if (fila.pagada && fila.cheque; as c) {
              <app-etiqueta-estado estado="EXITOSO" etiqueta="Pagada" />
              <span class="cheque">Cheque {{ c.numero }} · {{ fecha(c.fechaEmision) }}</span>
            } @else {
              <app-etiqueta-estado estado="ESCALADO" etiqueta="Pendiente" />
            }
          }
          @case ('acciones') {
            @if (!fila.pagada) {
              <button
                type="button"
                class="boton secundario"
                [attr.aria-label]="'Registrar cheque de ' + fila.distribuidor + ', ' + mes(fila)"
                (click)="registrar.emit(fila)"
              >
                Registrar cheque
              </button>
            }
          }
          @default {
            {{ fila[columna.clave] }}
          }
        }
      </ng-template>
    </app-tabla>
  `,
  styles: `
    .cheque {
      display: block;
      margin-top: 4px;
      font-size: 13px;
      color: var(--tinta-2);
    }
  `,
})
export class TablaComisiones {
  readonly filas = input.required<ComisionBD[]>();
  readonly conDistribuidor = input(false);
  readonly conAccion = input(false);
  readonly descripcion = input('Comisiones');
  readonly textoVacio = input('No hay comisiones para mostrar.');
  readonly registrar = output<ComisionBD>();

  protected readonly columnas = computed<ColumnaTabla[]>(() => [
    ...(this.conDistribuidor() ? [{ clave: 'distribuidor', titulo: 'Distribuidor' }] : []),
    { clave: 'mes', titulo: 'Mes' },
    { clave: 'categoria', titulo: 'Categoría' },
    { clave: 'porcentaje', titulo: 'Porcentaje' },
    { clave: 'base', titulo: 'Base' },
    { clave: 'monto', titulo: 'Monto' },
    { clave: 'estado', titulo: 'Estado' },
    ...(this.conAccion() ? [{ clave: 'acciones', titulo: 'Acciones', ocultarTitulo: true }] : []),
  ]);

  protected readonly pct = porcentajeDecimal;
  protected readonly fecha = fechaCorta;
  protected mes(c: ComisionBD): string {
    return mesLegible(c.mes);
  }
}
