import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { AccesoApi } from '../../core/api/acceso.api';
import { ClientesApi } from '../../core/api/clientes.api';
import { CambiosPerfil } from '../../core/api/dto';
import { USUARIOS_SIMULADOS } from '../../core/api/simulado/sesiones';
import { SesionStore } from '../../core/auth/sesion.store';
import { fechaCorta } from '../../shared/formato';
import { EditarPerfil } from './editar';
import { InicioCliente } from './inicio';
import { dominioDeSitio, PerfilStore } from './perfil.store';
import { Perfil } from './perfil';

/** Deja correr las promesas del componente (cargas con firstValueFrom) y la detección de cambios. */
const asentar = async (f: { detectChanges(): void; whenStable(): Promise<unknown> }) => {
  f.detectChanges();
  await new Promise((r) => setTimeout(r));
  await f.whenStable();
};

const PERFIL: CambiosPerfil = {
  datosPersonales: {
    nombre: 'Steven Navarro Parrales',
    correo: 'steven@correo.co',
    telefono: '300 412 5587',
    lineaResidencia: 'Calle 24 # 7-31',
    ciudadResidencia: 'Sogamoso',
    codigoPostalResidencia: '152210',
    sitio: 'cafedeboyaca',
    plataforma: 'UNIX',
  },
  idPaquete: 3,
  idPlan: 4,
  datosPago: {
    lineaFacturacion: 'Calle 24 # 7-31',
    ciudadFacturacion: 'Sogamoso',
    codigoPostalFacturacion: '152210',
    numeroTarjeta: '•••• 1111',
    vencimiento: '2028-08-01',
    codigoSeguridad: '',
    franquicia: 'VISA',
  },
};
const CAT = {
  paquetes: () =>
    of({ exito: true, registros: ['3|Chibcha-Platino|20.00|Alto tráfico'], detalleRegistro: [] }),
  planes: () => of({ exito: true, registros: ['4|Anual|12|0.15'], detalleRegistro: [] }),
};
const valida = () => of({ valido: true, errores: [] });
const op = (o: object = {}) =>
  of({ exito: true, mensaje: 'Cambios guardados.', enContingencia: false, ...o });

function montar(clientes: Partial<ClientesApi>, extra: Record<string, unknown>[] = []) {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      PerfilStore,
      { provide: ClientesApi, useValue: { consultarPerfil: () => of(PERFIL), ...clientes } },
      { provide: AccesoApi, useValue: { ...CAT, sesion: () => of(USUARIOS_SIMULADOS.cliente!) } },
      ...(extra as never[]),
    ],
  });
  TestBed.inject(SesionStore).establecer(USUARIOS_SIMULADOS.cliente);
}

describe('formato del perfil', () => {
  it('fecha corta y subdominio del sitio', () => {
    expect(fechaCorta('2027-09-14')).toBe('14 sep 2027');
    expect(dominioDeSitio('cafedeboyaca')).toBe('cafedeboyaca.chibchaweb.co');
    expect(dominioDeSitio('mio.chibchaweb.co')).toBe('mio.chibchaweb.co');
  });
});

describe('M-05 Inicio del cliente', () => {
  it('sale de consultarPerfil y del catálogo: sitio, paquete y plan con monto, medio de pago', async () => {
    montar({});
    const f = TestBed.createComponent(InicioCliente);
    await asentar(f);
    const t = (f.nativeElement as HTMLElement).textContent!.replace(/\s+/g, ' ');
    expect(t).toContain('Hola, Steven');
    expect(t).toContain('cafedeboyaca.chibchaweb.co');
    expect(t).toContain('Activo');
    expect(t).toContain('Chibcha-Platino');
    expect(t).toContain('Plan anual · US$ 204.00');
    expect(t).toContain('•••• 1111');
  });

  it('si falla muestra el error con Reintentar', async () => {
    montar({ consultarPerfil: () => throwError(() => ({ estado: 500, mensaje: 'Falló' })) });
    const f = TestBed.createComponent(InicioCliente);
    await asentar(f);
    const el = f.nativeElement as HTMLElement;
    expect(el.querySelector('.aviso.error')?.textContent).toContain('Falló');
    expect(el.textContent).toContain('Reintentar');
  });
});

describe('M-06 Perfil y M-08 Eliminar', () => {
  it('M-06 muestra datos personales, hospedaje y las dos acciones', async () => {
    montar({});
    const f = TestBed.createComponent(Perfil);
    await asentar(f);
    const el = f.nativeElement as HTMLElement;
    const t = el.textContent!;
    expect(t).toContain('Calle 24 # 7-31, Sogamoso');
    expect(t).toContain('Unix');
    expect(t).toContain('Anual (−15 %)');
    expect(t).toContain('VISA •••• 1111 · vence 08/28');
    expect(el.querySelector('a[href="/cliente/perfil/editar"]')).not.toBeNull();
    expect(el.querySelector('a[href="/cliente/perfil/eliminar"]')).not.toBeNull();
    expect(el.querySelector('[role="dialog"]')).toBeNull();
  });

  async function abrirEliminar(clientes: Partial<ClientesApi>) {
    montar(clientes);
    const router = TestBed.inject(Router);
    vi.spyOn(router, 'url', 'get').mockReturnValue('/cliente/perfil/eliminar');
    const nav = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    const f = TestBed.createComponent(Perfil);
    await asentar(f);
    const el = f.nativeElement as HTMLElement;
    const boton = (texto: string) =>
      Array.from(el.querySelectorAll<HTMLButtonElement>('[role="dialog"] button')).find((b) =>
        b.textContent?.includes(texto),
      )!;
    const escribir = async (valor: string) => {
      const input = el.querySelector<HTMLInputElement>('#correo-confirmacion')!;
      input.value = valor;
      input.dispatchEvent(new Event('input'));
      await asentar(f);
    };
    return { f, el, nav, boton, escribir };
  }

  it('M-08: verifica el correo antes de eliminar; solo entonces se habilita Eliminar mi cuenta', async () => {
    const verificarCorreo = vi.fn((c: string) =>
      of(
        c.toLowerCase() === 'steven@correo.co'
          ? { valido: true, errores: [] }
          : {
              valido: false,
              errores: ['correoIngresado: El correo no coincide con el registrado.'],
            },
      ),
    );
    const eliminarPerfil = vi.fn(() => op({ mensaje: 'Perfil eliminado.' }));
    const { f, el, nav, boton, escribir } = await abrirEliminar({
      verificarCorreo,
      eliminarPerfil,
    });
    expect(el.textContent).toContain('tu suscripción se cancelará');
    expect(boton('Eliminar mi cuenta').disabled).toBe(true);

    await escribir('otro@correo.co');
    boton('Verificar').click();
    await asentar(f);
    expect(boton('Eliminar mi cuenta').disabled).toBe(true);
    expect(el.querySelector('[role="dialog"] .error')?.textContent).toContain('no coincide');
    expect(eliminarPerfil).not.toHaveBeenCalled();

    await escribir('Steven@Correo.co');
    boton('Verificar').click();
    await asentar(f);
    expect(el.querySelector('[role="dialog"]')?.textContent).toContain('Correo verificado');
    expect(boton('Eliminar mi cuenta').disabled).toBe(false);

    boton('Eliminar mi cuenta').click();
    await asentar(f);
    expect(eliminarPerfil).toHaveBeenCalledOnce();
    expect(TestBed.inject(SesionStore).sesion()).toBeNull();
    expect(nav).toHaveBeenCalledWith('/acceso');
  });

  it('M-08: cambiar el correo después de verificar invalida la verificación', async () => {
    const { f, boton, escribir } = await abrirEliminar({ verificarCorreo: valida });
    await escribir('steven@correo.co');
    boton('Verificar').click();
    await asentar(f);
    expect(boton('Eliminar mi cuenta').disabled).toBe(false);
    await escribir('steven@correo.com');
    expect(boton('Eliminar mi cuenta').disabled).toBe(true);
  });

  it('M-08: exito=false muestra el mensaje en el diálogo y la sesión sigue', async () => {
    const { f, el, boton, escribir } = await abrirEliminar({
      verificarCorreo: valida,
      eliminarPerfil: () => op({ exito: false, mensaje: 'Ya está inactivo' }),
    });
    await escribir('steven@correo.co');
    boton('Verificar').click();
    await asentar(f);
    boton('Eliminar mi cuenta').click();
    await asentar(f);
    expect(el.querySelector('[role="dialog"] .aviso.error')?.textContent).toContain(
      'Ya está inactivo',
    );
    expect(TestBed.inject(SesionStore).esCliente()).toBe(true);
  });
});

describe('M-07 Modificar perfil', () => {
  function editar(pestana: string | null, clientes: Partial<ClientesApi>) {
    const params = new BehaviorSubject(convertToParamMap(pestana ? { pestana } : {}));
    montar(clientes, [
      {
        provide: ActivatedRoute,
        useValue: { queryParamMap: params, snapshot: { queryParamMap: params.value } },
      },
    ]);
    const f = TestBed.createComponent(EditarPerfil);
    return { f, el: f.nativeElement as HTMLElement };
  }
  const guardar = (el: HTMLElement) =>
    Array.from(el.querySelectorAll<HTMLButtonElement>('button')).find((b) =>
      b.textContent?.includes('Guardar'),
    )!;
  const escribir = (el: HTMLElement, id: string, valor: string) => {
    const i = el.querySelector<HTMLInputElement>(`#${id}`)!;
    i.value = valor;
    i.dispatchEvent(new Event('input'));
  };

  it('datos personales: valida con validarDatosPerfil y manda CambiosPerfil solo con datosPersonales', async () => {
    const validarDatosPerfil = vi.fn(valida);
    const guardarCambios = vi.fn(() => op());
    const { f, el } = editar(null, { validarDatosPerfil, guardarCambios });
    await asentar(f);
    expect(el.querySelectorAll('[role="tab"]')).toHaveLength(3);
    expect(el.querySelector('#pestana-PERSONAL')?.getAttribute('aria-selected')).toBe('true');
    expect(el.querySelector<HTMLInputElement>('#correo')!.readOnly).toBe(true);
    expect(el.querySelector<HTMLInputElement>('#nombre')!.readOnly).toBe(true);
    expect(el.querySelector<HTMLInputElement>('#sitio')!.value).toBe('cafedeboyaca');

    escribir(el, 'telefono', '310 555 0198');
    await asentar(f);
    guardar(el).click();
    await asentar(f);
    expect(validarDatosPerfil).toHaveBeenCalledOnce();
    expect(guardarCambios).toHaveBeenCalledOnce();
    const [cambios] = guardarCambios.mock.calls[0] as unknown as [CambiosPerfil];
    expect(Object.keys(cambios)).toEqual(['datosPersonales']);
    expect(cambios.datosPersonales).toMatchObject({
      telefono: '310 555 0198',
      correo: 'steven@correo.co',
      sitio: 'cafedeboyaca',
    });
    expect(el.querySelector('.aviso.exito')?.textContent).toContain('Cambios guardados');
  });

  it('datos personales: los errores de la validación salen bajo su campo y no se guarda', async () => {
    const guardarCambios = vi.fn();
    const { f, el } = editar(null, {
      validarDatosPerfil: () =>
        of({
          valido: false,
          errores: ['telefono: Teléfono inválido', 'sitio: Ese sitio ya está en uso'],
        }),
      guardarCambios,
    });
    await asentar(f);
    guardar(el).click();
    await asentar(f);
    expect(el.querySelector('#telefono-error')?.textContent).toContain('Teléfono inválido');
    expect(el.querySelector('#sitio-error')?.textContent).toContain('ya está en uso');
    expect(guardarCambios).not.toHaveBeenCalled();
  });

  it('paquete y plan: manda solo idPaquete e idPlan y avisa que aplica al próximo corte', async () => {
    const guardarCambios = vi.fn(() =>
      op({ mensaje: 'Listo: el nuevo paquete y plan se aplican desde tu próximo corte.' }),
    );
    const validarDatosPerfil = vi.fn();
    const { f, el } = editar('PAQUETE_PLAN', { guardarCambios, validarDatosPerfil });
    await asentar(f);
    guardar(el).click();
    await asentar(f);
    expect(guardarCambios).toHaveBeenCalledWith({ idPaquete: 3, idPlan: 4 });
    expect(validarDatosPerfil).not.toHaveBeenCalled();
    expect(el.querySelector('.aviso.exito')?.textContent).toContain('próximo corte');
  });

  it('pago: no envía con el formulario inválido; con datos válidos valida y manda solo datosPago', async () => {
    const validarDatosPago = vi.fn(valida);
    const guardarCambios = vi.fn(() => op());
    const { f, el } = editar('PAGO', { validarDatosPago, guardarCambios });
    await asentar(f);
    guardar(el).click();
    await asentar(f);
    expect(guardarCambios).not.toHaveBeenCalled();
    expect(el.querySelector('#numeroTarjeta-error')?.textContent).toContain('obligatorio');

    escribir(el, 'numeroTarjeta', '4111111111111111');
    escribir(el, 'vencimiento', '0830');
    escribir(el, 'codigoSeguridad', '123');
    await asentar(f);
    guardar(el).click();
    await asentar(f);
    expect(validarDatosPago).toHaveBeenCalledOnce();
    expect(guardarCambios).toHaveBeenCalledWith({
      datosPago: {
        lineaFacturacion: 'Calle 24 # 7-31',
        ciudadFacturacion: 'Sogamoso',
        codigoPostalFacturacion: '152210',
        numeroTarjeta: '4111111111111111',
        vencimiento: '2030-08-01',
        codigoSeguridad: '123',
        franquicia: 'VISA',
      },
    });
  });

  it('pago: tarjeta rechazada en la validación queda bajo el número', async () => {
    const guardarCambios = vi.fn();
    const { f, el } = editar('PAGO', {
      validarDatosPago: () =>
        of({
          valido: false,
          errores: ['numeroTarjeta: La tarjeta fue rechazada por el verificador.'],
        }),
      guardarCambios,
    });
    await asentar(f);
    escribir(el, 'numeroTarjeta', '4111111111110002');
    escribir(el, 'vencimiento', '0830');
    escribir(el, 'codigoSeguridad', '123');
    await asentar(f);
    guardar(el).click();
    await asentar(f);
    expect(el.querySelector('#numeroTarjeta-error')?.textContent).toContain('rechazada');
    expect(guardarCambios).not.toHaveBeenCalled();
  });

  it('exito=false de guardarCambios muestra el mensaje arriba del formulario', async () => {
    const { f, el } = editar('PAQUETE_PLAN', {
      guardarCambios: () => op({ exito: false, mensaje: 'No se pudo cambiar el plan.' }),
    });
    await asentar(f);
    guardar(el).click();
    await asentar(f);
    expect(el.querySelector('.aviso.error')?.textContent).toContain('No se pudo cambiar el plan.');
  });
});
