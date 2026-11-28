import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { ComisionesApi } from '../../core/api/comisiones.api';
import { ComisionBD } from '../../core/api/dto';
import { USUARIOS_SIMULADOS } from '../../core/api/simulado/sesiones';
import { SesionStore } from '../../core/auth/sesion.store';
import { Comisiones, mesAnterior } from './comisiones';
import { GESTION_ROUTES } from './gestion.routes';

const base = {
  idDistribuidor: 1,
  codigo: 'DIS-HOST1',
  fechaInicio: '2026-10-01',
  fechaFin: '2026-10-31',
  clientesReferidos: 12,
  categoria: 'BASICO' as const,
  porcentaje: '0.10',
  base: '35.00',
  monto: '3.50',
};
const PENDIENTE: ComisionBD = {
  ...base,
  id: 4,
  distribuidor: 'Hostlatam S.A.S.',
  mes: '2026-10',
  pagada: false,
  cheque: null,
};
const PAGADA: ComisionBD = {
  ...base,
  id: 5,
  distribuidor: 'Andes Digital SAS',
  mes: '2026-10',
  categoria: 'PREMIUM',
  porcentaje: '0.15',
  pagada: true,
  cheque: { numero: 'CH-0002', fechaEmision: '2026-11-05', monto: '3.50' },
};

const el = (f: { nativeElement: unknown }) => f.nativeElement as HTMLElement;
const escribir = (e: HTMLInputElement, v: string) => {
  e.value = v;
  e.dispatchEvent(new Event('input'));
};
const boton = (raiz: HTMLElement, texto: string) =>
  Array.from(raiz.querySelectorAll<HTMLButtonElement>('button')).find((b) =>
    b.textContent?.includes(texto),
  )!;

async function montar(api: Partial<ComisionesApi>, usuario = USUARIOS_SIMULADOS.gestion) {
  TestBed.configureTestingModule({
    providers: [provideRouter([]), { provide: ComisionesApi, useValue: api }],
  });
  TestBed.inject(SesionStore).establecer(usuario);
  const f = TestBed.createComponent(Comisiones);
  await f.whenStable();
  return f;
}

describe('Gestión · Comisiones', () => {
  it('la ruta pide CALCULAR_COMISIONES o REGISTRAR_CHEQUES', () => {
    const r = GESTION_ROUTES.find((x) => x.path === 'comisiones');
    expect(r?.canActivate?.length).toBe(1);
  });

  it('mesAnterior cruza el año', () => {
    expect(mesAnterior(new Date(2027, 0, 15))).toBe('2026-12');
    expect(mesAnterior(new Date(2026, 10, 28))).toBe('2026-10');
  });

  it('lista el mes anterior con Pagada (cheque y fecha) y Pendiente', async () => {
    const listar = vi.fn(() => of([PENDIENTE, PAGADA]));
    const f = await montar({ listar });
    expect(listar).toHaveBeenCalledWith(mesAnterior());
    const t = el(f).textContent!;
    expect(t).toContain('Hostlatam S.A.S.');
    expect(t).toContain('Pendiente');
    expect(t).toContain('Pagada');
    expect(t).toContain('CH-0002');
    expect(t).toContain('Premium');
    expect(t).toContain('15 %');
    expect(t).toContain('US$ 35.00');
    // Registrar cheque solo en las pendientes
    expect(el(f).querySelectorAll('button.boton.secundario').length).toBe(1);
  });

  it('cambiar el mes vuelve a pedir ese mes', async () => {
    const listar = vi.fn(() => of([]));
    const f = await montar({ listar });
    escribir(el(f).querySelector<HTMLInputElement>('#mes')!, '2026-09');
    await f.whenStable();
    expect(listar).toHaveBeenLastCalledWith('2026-09');
  });

  it('sin CALCULAR_COMISIONES no hay botón Calcular; sin REGISTRAR_CHEQUES no hay Registrar cheque', async () => {
    const f = await montar(
      { listar: () => of([PENDIENTE]) },
      { ...USUARIOS_SIMULADOS.gestion!, operaciones: ['CONSULTAR_REGISTROS', 'REGISTRAR_CHEQUES'] },
    );
    expect(boton(el(f), 'Calcular comisiones')).toBeUndefined();
    expect(boton(el(f), 'Registrar cheque')).toBeDefined();
    TestBed.resetTestingModule();
    const g = await montar(
      { listar: () => of([PENDIENTE]) },
      { ...USUARIOS_SIMULADOS.gestion!, operaciones: ['CALCULAR_COMISIONES'] },
    );
    expect(boton(el(g), 'Calcular comisiones')).toBeDefined();
    expect(boton(el(g), 'Registrar cheque')).toBeUndefined();
  });

  it('Calcular manda { mes }, avisa cuántas se liquidaron y recarga', async () => {
    const calcular = vi.fn(() => of({ mes: '2026-10', liquidadas: 3 }));
    const listar = vi.fn(() => of([PENDIENTE]));
    const f = await montar({ listar, calcular });
    boton(el(f), 'Calcular comisiones').click();
    await f.whenStable();
    await f.whenStable();
    expect(calcular).toHaveBeenCalledWith(mesAnterior());
    expect(el(f).querySelector('.aviso.exito')?.textContent).toContain('3 liquidadas');
    expect(listar).toHaveBeenCalledTimes(2);
  });

  it('422 REGLA_NEGOCIO al calcular muestra el mensaje de la BD tal cual', async () => {
    const mensaje = 'El mes 2026-10 ya fue liquidado';
    const f = await montar({
      listar: () => of([]),
      calcular: () => throwError(() => ({ estado: 422, codigo: 'REGLA_NEGOCIO', mensaje })),
    });
    boton(el(f), 'Calcular comisiones').click();
    await f.whenStable();
    await f.whenStable();
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain(mensaje);
  });

  it('422 VALIDACION del mes va debajo del selector', async () => {
    const f = await montar({
      listar: () => of([]),
      calcular: () =>
        throwError(() => ({
          estado: 422,
          codigo: 'VALIDACION',
          mensaje: 'Mes inválido',
          campo: 'mes',
        })),
    });
    boton(el(f), 'Calcular comisiones').click();
    await f.whenStable();
    await f.whenStable();
    expect(el(f).querySelector('#mes-error')?.textContent).toContain('Mes inválido');
  });

  it('Registrar cheque abre el diálogo, valida el número y envía numero y fechaEmision', async () => {
    const registrarCheque = vi.fn(() => of({}));
    const listar = vi.fn(() => of([PENDIENTE]));
    const f = await montar({ listar, registrarCheque });
    boton(el(f), 'Registrar cheque').click();
    await f.whenStable();
    const dialogo = el(f).querySelector('[role="dialog"]') as HTMLElement;
    expect(dialogo.textContent).toContain('Hostlatam S.A.S.');
    expect(dialogo.textContent).toContain('US$ 3.50');

    boton(dialogo, 'Registrar cheque').click();
    await f.whenStable();
    expect(registrarCheque).not.toHaveBeenCalled();
    expect(el(f).querySelector('#numero-error')?.textContent).toContain('obligatorio');

    escribir(el(f).querySelector<HTMLInputElement>('#numero')!, ' CH-0100 ');
    escribir(el(f).querySelector<HTMLInputElement>('#fechaEmision')!, '2026-11-05');
    boton(dialogo, 'Registrar cheque').click();
    await f.whenStable();
    await f.whenStable();
    expect(registrarCheque).toHaveBeenCalledWith(4, {
      numero: 'CH-0100',
      fechaEmision: '2026-11-05',
    });
    expect(el(f).querySelector('[role="dialog"]')).toBeNull();
    expect(el(f).querySelector('.aviso.exito')?.textContent).toContain('CH-0100');
    expect(listar).toHaveBeenCalledTimes(2);
  });

  it('409 DUPLICADO del número y 422 de fecha quedan bajo su campo; 409 ESTADO_INVALIDO en el diálogo', async () => {
    let error: object = {
      estado: 409,
      codigo: 'DUPLICADO',
      mensaje: 'Ya existe un cheque con ese número.',
      campo: 'numero',
    };
    const f = await montar({
      listar: () => of([PENDIENTE]),
      registrarCheque: () => throwError(() => error),
    });
    boton(el(f), 'Registrar cheque').click();
    await f.whenStable();
    const dialogo = el(f).querySelector('[role="dialog"]') as HTMLElement;
    escribir(el(f).querySelector<HTMLInputElement>('#numero')!, 'CH-1');
    boton(dialogo, 'Registrar cheque').click();
    await f.whenStable();
    await f.whenStable();
    expect(el(f).querySelector('#numero-error')?.textContent).toContain('Ya existe');

    error = {
      estado: 422,
      codigo: 'VALIDACION',
      mensaje: 'La fecha es anterior al fin del periodo.',
      campo: 'fechaEmision',
    };
    boton(dialogo, 'Registrar cheque').click();
    await f.whenStable();
    await f.whenStable();
    expect(el(f).querySelector('#fechaEmision-error')?.textContent).toContain('anterior');

    error = { estado: 409, codigo: 'ESTADO_INVALIDO', mensaje: 'La comisión ya tiene cheque.' };
    boton(dialogo, 'Registrar cheque').click();
    await f.whenStable();
    await f.whenStable();
    expect(dialogo.querySelector('.aviso.error')?.textContent).toContain('ya tiene cheque');
  });

  it('error de carga con Reintentar', async () => {
    let falla = true;
    const f = await montar({
      listar: () => (falla ? throwError(() => ({ mensaje: 'Sin conexión.' })) : of([PENDIENTE])),
    });
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('Sin conexión.');
    falla = false;
    boton(el(f), 'Reintentar').click();
    await f.whenStable();
    expect(el(f).textContent).toContain('Hostlatam S.A.S.');
  });
});
