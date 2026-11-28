import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { of, throwError } from 'rxjs';
import { AccesoApi } from '../../core/api/acceso.api';
import { ClientesApi } from '../../core/api/clientes.api';
import { PAQUETES_SIM, PLANES_SIM } from '../../core/api/simulado/catalogo.simulado';
import { Contratar } from './contratar';

const el = (f: { nativeElement: unknown }) => f.nativeElement as HTMLElement;
const escribir = (e: HTMLInputElement | HTMLSelectElement, v: string) => {
  e.value = v;
  e.dispatchEvent(new Event(e instanceof HTMLSelectElement ? 'change' : 'input'));
};

const asentar = async (f: { detectChanges(): void; whenStable(): Promise<unknown> }) => {
  f.detectChanges();
  await new Promise((r) => setTimeout(r));
  await f.whenStable();
};

async function montar(clientes: Partial<ClientesApi>) {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: ClientesApi, useValue: clientes },
      {
        provide: AccesoApi,
        useValue: { paquetes: () => of(PAQUETES_SIM), planes: () => of(PLANES_SIM) },
      },
    ],
  });
  const router = TestBed.inject(Router);
  const navegar = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
  const f = TestBed.createComponent(Contratar);
  await asentar(f);
  return { f, navegar };
}

const elegir = async (f: { whenStable(): Promise<unknown>; nativeElement: unknown }) => {
  const radios = el(f).querySelectorAll<HTMLInputElement>('input[type="radio"]');
  // Chibcha-Oro (2.º paquete) y plan Trimestral (2.º plan)
  radios[1].click();
  radios[3 + 1].click();
  await f.whenStable();
};

describe('Contratar hosting', () => {
  it('muestra el monto del primer periodo con los catálogos: tarifa × meses × (1 − descuento)', async () => {
    const { f } = await montar({});
    await elegir(f);
    // Oro 10.00 × 3 meses = 30.00; descuento 5 % → 28.50
    expect(el(f).querySelector('.resumen')?.textContent).toContain('US$ 28.50');
  });

  it('sin sitio o sin paquete y plan no llama al servicio', async () => {
    const contratar = vi.fn(() => of({ subdominio: 'x.chibchaweb.co' }));
    const { f } = await montar({ contratar });
    el(f).querySelector('form')!.dispatchEvent(new Event('submit'));
    await f.whenStable();
    expect(contratar).not.toHaveBeenCalled();
    expect(el(f).querySelector('#sitio-error')).not.toBeNull();
    expect(el(f).textContent).toContain('Elige un paquete y un plan de pago.');
  });

  it('envía { sitio, plataforma, idPaquete, idPlan } y vuelve al inicio', async () => {
    const contratar = vi.fn(() => of({ subdominio: 'tienda.chibchaweb.co' }));
    const { f, navegar } = await montar({ contratar });
    escribir(el(f).querySelector<HTMLInputElement>('#sitio')!, ' Tienda ');
    escribir(el(f).querySelector<HTMLSelectElement>('#plataforma')!, 'WINDOWS');
    await elegir(f);
    el(f).querySelector('form')!.dispatchEvent(new Event('submit'));
    await f.whenStable();
    await f.whenStable();
    expect(contratar).toHaveBeenCalledWith({
      sitio: 'tienda',
      plataforma: 'WINDOWS',
      idPaquete: 2,
      idPlan: 2,
    });
    expect(navegar).toHaveBeenCalledWith('/cliente');
  });

  it('422 REGLA_NEGOCIO muestra el mensaje de la BD tal cual', async () => {
    const mensaje = 'La tarjeta del cliente está vencida';
    const { f, navegar } = await montar({
      contratar: () => throwError(() => ({ estado: 422, codigo: 'REGLA_NEGOCIO', mensaje })),
    });
    escribir(el(f).querySelector<HTMLInputElement>('#sitio')!, 'tienda');
    await elegir(f);
    el(f).querySelector('form')!.dispatchEvent(new Event('submit'));
    await f.whenStable();
    await f.whenStable();
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain(mensaje);
    expect(navegar).not.toHaveBeenCalled();
  });

  it('422 VALIDACION del sitio va debajo del campo', async () => {
    const { f } = await montar({
      contratar: () =>
        throwError(() => ({
          estado: 422,
          codigo: 'VALIDACION',
          campo: 'sitio',
          mensaje: 'El nombre del sitio no es válido.',
        })),
    });
    escribir(el(f).querySelector<HTMLInputElement>('#sitio')!, 'tienda');
    await elegir(f);
    el(f).querySelector('form')!.dispatchEvent(new Event('submit'));
    await f.whenStable();
    await f.whenStable();
    expect(el(f).querySelector('#sitio-error')?.textContent).toContain('no es válido');
  });
});
