import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { DominiosApi } from '../../core/api/dominios.api';
import { Dominios } from './dominios';

/** Deja correr las promesas del componente (cargas con firstValueFrom) y la detección de cambios. */
const asentar = async (f: { detectChanges(): void; whenStable(): Promise<unknown> }) => {
  f.detectChanges();
  await new Promise((r) => setTimeout(r));
  await f.whenStable();
};

const el = (f: { nativeElement: unknown }) => f.nativeElement as HTMLElement;
const escribir = (e: HTMLInputElement | HTMLSelectElement, v: string) => {
  e.value = v;
  e.dispatchEvent(new Event(e instanceof HTMLSelectElement ? 'change' : 'input'));
};

const valida = () => of({ valido: true, errores: [] });
const registrada = (o: object = {}) =>
  of({ exito: true, mensaje: 'Registrada.', idGenerado: 5, enContingencia: false, ...o });
const envio = (exito: boolean, causa?: string) =>
  of({
    solicitud: { idCliente: 1, nombre: 'cafe', extension: '.co' as const },
    exito,
    causa,
    xmlGenerado: '<x/>',
  });

async function montar(api: Partial<DominiosApi>) {
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({
    providers: [provideRouter([]), { provide: DominiosApi, useValue: api }],
  });
  const f = TestBed.createComponent(Dominios);
  await asentar(f);
  return f;
}

const enviar = async (f: Awaited<ReturnType<typeof montar>>) => {
  el(f).querySelector('form')!.dispatchEvent(new Event('submit'));
  await asentar(f);
};

describe('M-09 Dominios', () => {
  it('muestra título y formulario, sin tabla de solicitudes enviadas (D-18)', async () => {
    const f = await montar({});
    const t = el(f).textContent!;
    expect(t).toContain('Solicitar un dominio');
    expect(t).toContain('Nueva solicitud');
    expect(t).not.toContain('Solicitudes enviadas');
    expect(el(f).querySelector('table')).toBeNull();
    expect(el(f).querySelector('label[for="nombre"]')).not.toBeNull();
    expect(
      Array.from(el(f).querySelectorAll('select#extension option')).map((o) => o.textContent),
    ).toEqual(['.com', '.co', '.net', '.org']);
  });

  it('valida el formato mientras se escribe (RN-16)', async () => {
    const f = await montar({});
    const nombre = el(f).querySelector<HTMLInputElement>('#nombre')!;
    escribir(nombre, 'cafe-de-boyaca');
    await asentar(f);
    expect(el(f).textContent).toContain('cafe-de-boyaca.com tiene un formato válido');
    escribir(nombre, '-cafe');
    await asentar(f);
    expect(el(f).textContent).not.toContain('tiene un formato válido');
  });

  it('flujo: validar → registrar → enviar; con envío exitoso queda enviada al registrador', async () => {
    const orden: string[] = [];
    const f = await montar({
      validarSolicitud: () => {
        orden.push('validar');
        return valida();
      },
      registrarSolicitudDominio: () => {
        orden.push('registrar');
        return registrada();
      },
      generarYEnviarSolicitudXML: () => {
        orden.push('enviar');
        return envio(true);
      },
    });
    escribir(el(f).querySelector<HTMLInputElement>('#nombre')!, 'cafe');
    escribir(el(f).querySelector<HTMLSelectElement>('#extension')!, '.co');
    await enviar(f);
    expect(orden).toEqual(['validar', 'registrar', 'enviar']);
    expect(el(f).querySelector('.aviso.exito')?.textContent).toContain('cafe.co');
    expect(el(f).querySelector('.aviso.exito')?.textContent).toContain('Enviada al registrador');
    expect(el(f).querySelector<HTMLInputElement>('#nombre')!.value).toBe('');
  });

  it('si el registrador falla muestra "Pendiente de reenvío" y que se reenviará', async () => {
    const f = await montar({
      validarSolicitud: valida,
      registrarSolicitudDominio: () => registrada(),
      generarYEnviarSolicitudXML: () => envio(false, 'El registrador no respondió'),
    });
    escribir(el(f).querySelector<HTMLInputElement>('#nombre')!, 'cafe');
    await enviar(f);
    const aviso = el(f).querySelector('.aviso.advertencia')!;
    expect(aviso.textContent).toContain('Pendiente de reenvío');
    expect(aviso.textContent).toContain('se reenviará');
    expect(aviso.textContent).toContain('El registrador no respondió');
  });

  it('errores de validarSolicitud salen bajo el campo y no se registra nada', async () => {
    const registrar = vi.fn();
    const f = await montar({
      validarSolicitud: () => of({ valido: false, errores: ['nombre: Ese dominio no es válido'] }),
      registrarSolicitudDominio: registrar,
    });
    escribir(el(f).querySelector<HTMLInputElement>('#nombre')!, 'cafe');
    await enviar(f);
    expect(el(f).querySelector('#nombre-error')?.textContent).toContain('no es válido');
    expect(registrar).not.toHaveBeenCalled();
  });

  it('exito=false del registro muestra el mensaje y no envía el XML', async () => {
    const enviarXml = vi.fn();
    const f = await montar({
      validarSolicitud: valida,
      registrarSolicitudDominio: () =>
        registrada({ exito: false, mensaje: 'Ya solicitaste ese dominio.' }),
      generarYEnviarSolicitudXML: enviarXml,
    });
    escribir(el(f).querySelector<HTMLInputElement>('#nombre')!, 'cafe');
    await enviar(f);
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('Ya solicitaste');
    expect(enviarXml).not.toHaveBeenCalled();
  });

  it('enContingencia: avisa que la solicitud se recibió y no envía el XML', async () => {
    const enviarXml = vi.fn();
    const f = await montar({
      validarSolicitud: valida,
      registrarSolicitudDominio: () =>
        registrada({
          enContingencia: true,
          mensaje: 'Solicitud recibida; se confirmará en breve.',
        }),
      generarYEnviarSolicitudXML: enviarXml,
    });
    escribir(el(f).querySelector<HTMLInputElement>('#nombre')!, 'cafe');
    await enviar(f);
    expect(el(f).querySelector('.aviso.contingencia')?.textContent).toContain('Solicitud recibida');
    expect(enviarXml).not.toHaveBeenCalled();
  });

  it('un error HTTP se muestra arriba del formulario', async () => {
    const f = await montar({
      validarSolicitud: () =>
        throwError(() => ({ estado: 503, codigo: 'X', mensaje: 'No disponible' })),
    });
    escribir(el(f).querySelector<HTMLInputElement>('#nombre')!, 'cafe');
    await enviar(f);
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('No disponible');
  });
});
