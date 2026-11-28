import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { ComisionesApi } from '../../core/api/comisiones.api';
import { ComisionBD } from '../../core/api/dto';
import { USUARIOS_SIMULADOS } from '../../core/api/simulado/sesiones';
import { SesionStore } from '../../core/auth/sesion.store';
import { DISTRIBUIDOR_ROUTES } from './distribuidor.routes';
import { MisComisiones } from './mis-comisiones';

const base: ComisionBD = {
  id: 1,
  idDistribuidor: 1,
  distribuidor: 'Hostlatam S.A.S.',
  codigo: 'DIS-HOST1',
  mes: '2026-10',
  fechaInicio: '2026-10-01',
  fechaFin: '2026-10-31',
  clientesReferidos: 12,
  categoria: 'BASICO',
  porcentaje: '0.10',
  base: '35.00',
  monto: '3.50',
  pagada: false,
  cheque: null,
};
const PAGADA: ComisionBD = {
  ...base,
  id: 2,
  mes: '2026-09',
  pagada: true,
  cheque: { numero: 'CH-0001', fechaEmision: '2026-10-05', monto: '3.50' },
};

const el = (f: { nativeElement: unknown }) => f.nativeElement as HTMLElement;

async function montar(api: Partial<ComisionesApi>) {
  TestBed.configureTestingModule({
    providers: [provideRouter([]), { provide: ComisionesApi, useValue: api }],
  });
  TestBed.inject(SesionStore).establecer(USUARIOS_SIMULADOS.distribuidor);
  const f = TestBed.createComponent(MisComisiones);
  await f.whenStable();
  return f;
}

describe('Portal del distribuidor · Mis comisiones', () => {
  it('la ruta raíz exige ser distribuidor', () => {
    expect(DISTRIBUIDOR_ROUTES[0].canActivate?.length).toBe(1);
  });

  it('una fila por mes con categoría, porcentaje, base, monto y estado de pago', async () => {
    const f = await montar({ mias: () => of([base, PAGADA]) });
    expect(el(f).querySelector('h1')?.textContent).toContain('Mis comisiones');
    const filas = Array.from(el(f).querySelectorAll('tbody tr'));
    expect(filas.length).toBe(2);
    expect(filas[0].textContent).toMatch(
      /octubre 2026.*Básico.*10 %.*US\$ 35\.00.*US\$ 3\.50.*Pendiente/,
    );
    expect(filas[1].textContent).toMatch(/septiembre 2026.*Pagada.*Cheque CH-0001.*5 oct 2026/);
    // portal de solo lectura: ni distribuidor ni acciones
    expect(el(f).querySelector('button')).toBeNull();
    expect(el(f).querySelector('th')?.textContent).toContain('Mes');
  });

  it('estado vacío y error con Reintentar', async () => {
    const f = await montar({ mias: () => of([]) });
    expect(el(f).textContent).toContain('Aún no tienes comisiones liquidadas.');
    TestBed.resetTestingModule();
    let falla = true;
    const g = await montar({
      mias: () => (falla ? throwError(() => ({ mensaje: 'Sin conexión.' })) : of([base])),
    });
    expect(el(g).querySelector('.aviso.error')?.textContent).toContain('Sin conexión.');
    falla = false;
    (el(g).querySelector('button.boton') as HTMLButtonElement).click();
    await g.whenStable();
    expect(el(g).textContent).toContain('octubre 2026');
  });
});
