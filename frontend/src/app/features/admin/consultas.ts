import {
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  inject,
  OnInit,
  signal,
  viewChild,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ConsultasApi, TIPOS_CONSULTA, TipoConsulta } from '../../core/api/consultas.api';
import { ErrorApi } from '../../core/errores';
import { camposDeDetalle, filasDe, mensajeConsulta } from '../../core/resultados';
import { EtiquetaEstado } from '../../shared/etiqueta-estado';
import { fechaCorta } from '../../shared/formato';
import { CeldaTabla, ColumnaTabla, Tabla } from '../../shared/tabla';
import {
  aFilaCliente,
  aFilaDistribuidor,
  aFilaEmpleado,
  coincideBusqueda,
  esActivo,
  FilaPersonal,
} from '../gestion/personal';

interface ConfigTipo {
  etiqueta: string;
  singular: string;
  placeholder: string;
  aFila: (c: string[]) => FilaPersonal;
  columnas: ColumnaTabla[];
}

const VER: ColumnaTabla = { clave: 'acciones', titulo: 'Acciones', ocultarTitulo: true };

const TIPOS: Record<TipoConsulta, ConfigTipo> = {
  CLIENTE: {
    etiqueta: 'Clientes',
    singular: 'cliente',
    placeholder: 'Buscar por nombre o correo',
    aFila: aFilaCliente,
    columnas: [
      { clave: 'nombre', titulo: 'Nombre' },
      { clave: 'correo', titulo: 'Correo' },
      { clave: 'estado', titulo: 'Estado' },
      VER,
    ],
  },
  EMPLEADO: {
    etiqueta: 'Empleados',
    singular: 'empleado',
    placeholder: 'Buscar por nombre o documento',
    aFila: aFilaEmpleado,
    columnas: [
      { clave: 'nombre', titulo: 'Nombre' },
      { clave: 'documento', titulo: 'Documento' },
      { clave: 'rol', titulo: 'Rol' },
      { clave: 'estado', titulo: 'Estado' },
      VER,
    ],
  },
  DISTRIBUIDOR: {
    etiqueta: 'Distribuidores',
    singular: 'distribuidor',
    placeholder: 'Buscar por nombre o código',
    aFila: aFilaDistribuidor,
    columnas: [
      { clave: 'nombre', titulo: 'Nombre' },
      { clave: 'codigo', titulo: 'Código' },
      { clave: 'categoria', titulo: 'Categoría' },
      { clave: 'referidos', titulo: 'Referidos' },
      { clave: 'estado', titulo: 'Estado' },
      VER,
    ],
  },
};

/** Etiquetas del panel de detalle por clave de `detalleRegistro` (api.md). Lo que no está aquí no se muestra. */
const ETIQUETAS: Record<string, string> = {
  nombre: 'Nombre',
  documento: 'Documento',
  correo: 'Correo',
  telefono: 'Teléfono',
  residencia: 'Residencia',
  facturacion: 'Facturación',
  tarjeta: 'Medio de pago',
  sitio: 'Sitio',
  plataforma: 'Plataforma',
  paquete: 'Paquete',
  plan: 'Plan',
  estadoSuscripcion: 'Suscripción',
  fechaCorte: 'Próximo corte',
  distribuidor: 'Distribuidor',
  cargo: 'Cargo',
  fechaRegistro: 'Fecha de registro',
  codigo: 'Código',
  categoria: 'Categoría',
  referidos: 'Referidos',
  fechaProximaLiquidacion: 'Próxima liquidación',
};

const PLATAFORMAS: Record<string, string> = { UNIX: 'Unix', WINDOWS: 'Windows' };

interface CampoDetalle {
  clave: string;
  etiqueta: string;
  valor: string;
}

/**
 * M-16 · Consultas del administrador (CU-CON-01 y CU-CON-02). El selector de tipo (Clientes /
 * Empleados / Distribuidores) llama `consultarListado(tipoEntidad)`; la búsqueda se hace aquí
 * (D-17) y *Ver detalle* abre un panel con `consultarDetalle(tipoEntidad, id)`. Solo lectura.
 */
@Component({
  selector: 'app-consultas',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, ReactiveFormsModule, Tabla, CeldaTabla, EtiquetaEstado],
  template: `
    <section class="pagina">
      <div class="encabezado-pagina">
        <div>
          <p class="migas"><a routerLink="/admin">Administración</a> / Consultas</p>
          <h1>Consultas</h1>
        </div>
        <div class="selector" role="group" aria-label="Tipo de registro">
          @for (t of tipos; track t.valor) {
            <button
              type="button"
              [class.activo]="tipo() === t.valor"
              [attr.aria-pressed]="tipo() === t.valor"
              (click)="elegirTipo(t.valor)"
            >
              {{ t.etiqueta }}
            </button>
          }
        </div>
      </div>

      <div class="distribucion">
        <div class="tarjeta sin-relleno">
          <div class="barra-herramientas">
            <div class="campo buscador">
              <label for="buscar" class="solo-lector"
                >Buscar {{ config().etiqueta.toLowerCase() }}</label
              >
              <input
                id="buscar"
                type="search"
                autocomplete="off"
                [placeholder]="config().placeholder"
                [formControl]="buscar"
              />
            </div>
            <p class="conteo" role="status" aria-live="polite">
              @if (!error() && !cargando()) {
                Mostrando {{ filas().length }} {{ filas().length === 1 ? 'registro' : 'registros' }}
              }
            </p>
          </div>

          @if (error(); as e) {
            <div class="aviso error margen" role="alert">
              <p>{{ e }}</p>
              <button type="button" class="boton secundario" (click)="cargar()">Reintentar</button>
            </div>
          } @else if (cargando()) {
            <p class="cargando" role="status">Cargando {{ config().etiqueta.toLowerCase() }}…</p>
          } @else {
            <app-tabla
              [columnas]="config().columnas"
              [filas]="filas()"
              [descripcion]="'Listado de ' + config().etiqueta.toLowerCase()"
              [textoVacio]="
                texto().trim()
                  ? 'Ningún ' + config().singular + ' coincide con la búsqueda.'
                  : 'Aún no hay ' + config().etiqueta.toLowerCase() + ' registrados.'
              "
            >
              <ng-template appCelda let-fila let-columna="columna">
                @switch (columna.clave) {
                  @case ('estado') {
                    <app-etiqueta-estado [estado]="fila.estado" />
                  }
                  @case ('acciones') {
                    <button
                      type="button"
                      class="enlace-accion sin-salto"
                      [attr.aria-pressed]="seleccionado()?.id === fila.id"
                      (click)="ver(fila)"
                    >
                      Ver detalle<span class="solo-lector"> de {{ fila.nombre }}</span>
                    </button>
                  }
                  @default {
                    {{ fila[columna.clave] }}
                  }
                }
              </ng-template>
            </app-tabla>
          }
        </div>

        @if (seleccionado(); as s) {
          <aside #panel class="tarjeta panel" aria-labelledby="panel-titulo" tabindex="-1">
            <div class="panel-cabecera">
              <h2 id="panel-titulo">{{ s.nombre }}</h2>
              <button type="button" class="enlace-accion" (click)="cerrar()">
                Cerrar<span class="solo-lector"> el detalle</span>
              </button>
            </div>

            @if (noEncontrado()) {
              <p class="aviso error" role="alert">
                Ese {{ config().singular }} ya no existe en el sistema.
              </p>
            } @else if (errorDetalle(); as e) {
              <div class="aviso error" role="alert">
                <p>{{ e }}</p>
                <button type="button" class="boton secundario reintento" (click)="ver(s)">
                  Reintentar
                </button>
              </div>
            } @else if (detalle(); as d) {
              <p class="estado">
                <app-etiqueta-estado [estado]="d.activo ? 'ACTIVO' : 'INACTIVO'" />
              </p>
              <dl class="lista-datos">
                @for (c of d.campos; track c.clave) {
                  <dt>{{ c.etiqueta }}</dt>
                  <dd>
                    @if (c.clave === 'estadoSuscripcion') {
                      <app-etiqueta-estado [estado]="c.valor" />
                    } @else {
                      {{ c.valor || '—' }}
                    }
                  </dd>
                }
              </dl>
            } @else {
              <p role="status">Cargando detalle…</p>
            }
          </aside>
        }
      </div>
    </section>
  `,
  styles: `
    .selector {
      display: flex;
      overflow: hidden;
      border: 1px solid var(--linea);
      border-radius: 10px;
      background: var(--blanco);
    }
    .selector button {
      height: 44px;
      padding: 0 28px;
      font: inherit;
      font-weight: 500;
      color: var(--tinta);
      cursor: pointer;
      background: transparent;
      border: 0;
      border-left: 1px solid var(--linea);
    }
    .selector button:first-child {
      border-left: 0;
    }
    .selector button.activo {
      font-weight: 700;
      color: var(--blanco);
      background: var(--verde);
    }
    .distribucion {
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 28px;
      align-items: start;
    }
    .sin-salto {
      white-space: nowrap;
    }
    .panel:focus {
      outline: none;
    }
    .margen {
      margin: 0 24px 24px;
    }
    .cargando {
      padding: 24px;
      color: var(--tinta-2);
    }
    .panel {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .panel-cabecera {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
    }
    .estado {
      margin: 0;
    }
    .reintento {
      margin-top: 8px;
    }
  `,
})
export class Consultas implements OnInit {
  private readonly api = inject(ConsultasApi);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly panel = viewChild<ElementRef<HTMLElement>>('panel');

  protected readonly tipos = TIPOS_CONSULTA.map((valor) => ({
    valor,
    etiqueta: TIPOS[valor].etiqueta,
  }));

  private readonly params = toSignal(this.route.queryParamMap, {
    initialValue: this.route.snapshot.queryParamMap,
  });
  protected readonly tipo = computed<TipoConsulta>(() => {
    const t = this.params().get('tipo');
    return TIPOS_CONSULTA.find((x) => x === t) ?? 'CLIENTE';
  });
  protected readonly config = computed(() => TIPOS[this.tipo()]);

  protected readonly buscar = new FormControl('', { nonNullable: true });
  protected readonly texto = toSignal(this.buscar.valueChanges, { initialValue: '' });

  private readonly todas = signal<FilaPersonal[]>([]);
  /** Búsqueda local sobre el listado (D-17). */
  protected readonly filas = computed(() =>
    this.todas().filter((f) => coincideBusqueda(f, this.texto())),
  );
  protected readonly cargando = signal(true);
  protected readonly error = signal<string | null>(null);

  protected readonly seleccionado = signal<FilaPersonal | null>(null);
  protected readonly detalle = signal<{ activo: boolean; campos: CampoDetalle[] } | null>(null);
  protected readonly errorDetalle = signal<string | null>(null);
  protected readonly noEncontrado = signal(false);

  /** Cada cambio de tipo (o recarga) vuelve a pedir el listado. */
  private tipoCargado: TipoConsulta | null = null;

  ngOnInit(): void {
    void this.cargar();
    // El tipo viene de la URL (`?tipo=`): al cambiarlo se pide el otro listado.
    this.route.queryParamMap.subscribe(() => {
      if (this.tipoCargado !== null && this.tipoCargado !== this.tipo()) void this.cargar();
    });
  }

  protected elegirTipo(tipo: TipoConsulta): void {
    if (tipo === this.tipo()) return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { tipo },
      replaceUrl: true,
    });
  }

  /** `GET /consultas/{tipoEntidad}` */
  protected async cargar(): Promise<void> {
    const tipo = this.tipo();
    this.tipoCargado = tipo;
    this.cargando.set(true);
    this.error.set(null);
    this.todas.set([]);
    this.cerrar();
    this.buscar.setValue('');
    try {
      const r = await firstValueFrom(this.api.consultarListado(tipo));
      if (this.tipo() !== tipo) return;
      if (r.exito) this.todas.set(filasDe(r).map(TIPOS[tipo].aFila));
      else this.error.set(mensajeConsulta(r, 'El listado no pudo obtenerse.'));
    } catch (e) {
      if (this.tipo() === tipo) {
        this.error.set((e as ErrorApi).mensaje ?? 'No se pudo cargar el listado.');
      }
    } finally {
      if (this.tipo() === tipo) this.cargando.set(false);
    }
  }

  /** `GET /consultas/{tipoEntidad}/{id}` */
  protected async ver(fila: FilaPersonal): Promise<void> {
    const tipo = this.tipo();
    this.seleccionado.set(fila);
    this.detalle.set(null);
    this.errorDetalle.set(null);
    this.noEncontrado.set(false);
    // El panel aparece debajo del listado: se enfoca para que se lea y quede a la vista.
    setTimeout(() => this.panel()?.nativeElement.focus());
    try {
      const r = await firstValueFrom(this.api.consultarDetalle(tipo, fila.id));
      if (this.seleccionado()?.id !== fila.id || this.tipo() !== tipo) return;
      if (!r.exito) {
        this.errorDetalle.set(mensajeConsulta(r, 'El detalle no pudo obtenerse.'));
        return;
      }
      const c = camposDeDetalle(r.detalleRegistro);
      this.detalle.set({
        activo: esActivo(c['activo'] ?? ''),
        campos: r.detalleRegistro
          .map((l) => l.slice(0, l.indexOf(':')).trim())
          .filter((k, i, todos) => k in ETIQUETAS && todos.indexOf(k) === i)
          .map((clave) => ({
            clave,
            etiqueta: ETIQUETAS[clave],
            valor: valorLegible(clave, c[clave]),
          })),
      });
    } catch (e) {
      const err = e as ErrorApi;
      if (err.estado === 404) this.noEncontrado.set(true);
      else this.errorDetalle.set(err.mensaje);
    }
  }

  protected cerrar(): void {
    this.seleccionado.set(null);
    this.detalle.set(null);
  }
}

function valorLegible(clave: string, valor: string): string {
  if (clave === 'plataforma') return PLATAFORMAS[valor] ?? valor;
  if (clave.startsWith('fecha') && /^\d{4}-\d{2}-\d{2}/.test(valor)) return fechaCorta(valor);
  return valor;
}
