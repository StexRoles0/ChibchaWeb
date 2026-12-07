import { TestBed } from '@angular/core/testing';
import { provideRouter, Router, UrlTree } from '@angular/router';
import { of, throwError } from 'rxjs';
import { AccesoApi } from '../../core/api/acceso.api';
import { DatosPerfil } from '../../core/api/dto';
import { SesionStore } from '../../core/auth/sesion.store';
import { BloquePago } from '../../shared/formularios/pago';
import { datosCompletos, planCompleto } from './pasos.guardas';
import { pasoDeCampo, RegistroStore } from './registro.store';

const pago: BloquePago = {
  lineaFacturacion: 'Calle 1',
  ciudadFacturacion: 'Sogamoso',
  codigoPostalFacturacion: '152210',
  numeroTarjeta: '4111111111111111',
  vencimiento: '2030-08-01',
  codigoSeguridad: '123',
  franquicia: 'VISA',
};
const perfil: DatosPerfil = {
  nombre: 'Laura',
  correo: 'laura@correo.co',
  telefono: '3001234567',
  lineaResidencia: 'Calle 1',
  ciudadResidencia: 'Sogamoso',
  codigoPostalResidencia: '152210',
  sitio: 'tienda',
  plataforma: 'UNIX',
};
const valida = () => of({ valido: true, errores: [] });
const op = (o: object = {}) =>
  of({ exito: true, mensaje: 'Cuenta creada', enContingencia: false, ...o });

function crear(api: Partial<AccesoApi>, sesion?: Partial<SesionStore>) {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      RegistroStore,
      { provide: AccesoApi, useValue: api },
      ...(sesion ? [{ provide: SesionStore, useValue: sesion }] : []),
    ],
  });
  return TestBed.inject(RegistroStore);
}

async function listo(api: Partial<AccesoApi>, sesion?: Partial<SesionStore>) {
  const s = crear({ validarRegistro: valida, ...api }, sesion);
  expect(await s.validarDatos(perfil)).toEqual({});
  s.guardarPlan(2, 3);
  return s;
}

describe('RegistroStore', () => {
  it('ubica cada campo del contrato en su paso', () => {
    expect(pasoDeCampo('sitio')).toBe('datos');
    expect(pasoDeCampo('correo')).toBe('datos');
    expect(pasoDeCampo('idPlan')).toBe('plan');
    expect(pasoDeCampo('numeroTarjeta')).toBe('pago');
    expect(pasoDeCampo(undefined)).toBe('pago');
  });

  it('carga el catálogo (ResultadoConsulta) y lo convierte a números', async () => {
    const s = crear({
      paquetes: () =>
        of({ exito: true, registros: ['2|Chibcha-Oro|10.00|Para negocios'], detalleRegistro: [] }),
      planes: () => of({ exito: true, registros: ['3|Semestral|6|0.10'], detalleRegistro: [] }),
    });
    await s.cargarCatalogo();
    expect(s.paquetes()[0]).toMatchObject({ id: 2, nombre: 'Chibcha-Oro', tarifaCentavos: 1000 });
    expect(s.planes()[0]).toMatchObject({ meses: 6, descuentoPuntosBasicos: 1000 });
  });

  it('validarDatos: con errores los devuelve por campo y no avanza', async () => {
    const validarRegistro = vi.fn(() =>
      of({ valido: false, errores: ['telefono: El teléfono no es válido.', 'sitio: En uso'] }),
    );
    const s = crear({ validarRegistro });
    expect(await s.validarDatos(perfil)).toEqual({
      telefono: 'El teléfono no es válido.',
      sitio: 'En uso',
    });
    expect(s.datosCompletos()).toBe(false);
    expect(validarRegistro).toHaveBeenCalledWith({ perfil });
  });

  it('armarRegistro: sin cuenta (sale de la sesión) y con el código solo si se pide', async () => {
    const s = await listo({});
    s.codigoDistribuidor.set('DIS-1');
    const con = s.armarRegistro(pago, true)!;
    expect(con).toMatchObject({ idPaquete: 2, idPlan: 3, codigoDistribuidor: 'DIS-1' });
    expect('cuenta' in con).toBe(false);
    expect('codigoDistribuidor' in s.armarRegistro(pago, false)!).toBe(false);
  });

  it('verificarCodigo: un código inválido deja el aviso y no lanza error', async () => {
    const s = crear({ verificarCodigoDistribuidor: () => of({ valido: false }) });
    await s.verificarCodigo(' dis-xx ');
    expect(s.codigoDistribuidor()).toBe('DIS-XX');
    expect(s.verificacion()).toEqual({ valido: false });
    await s.verificarCodigo('');
    expect(s.verificacion()).toBeNull();
  });

  it('crear: éxito valida el pago, registra y vuelve a leer la sesión; no conserva el CVV', async () => {
    const registrarse = vi.fn(() => op({ idGenerado: 7 }));
    const cargar = vi.fn().mockResolvedValue(undefined);
    const s = await listo({ validarDatosPago: valida, registrarse }, { cargar } as never);
    expect(await s.crear(pago)).toBe('ok');
    expect(cargar).toHaveBeenCalledOnce();
    expect('codigoSeguridad' in s.pago()!).toBe(false);
    expect(registrarse).toHaveBeenCalledOnce();
  });

  it('crear: un código de distribuidor inválido no detiene el registro (se envía sin distribuidor)', async () => {
    const registrarse = vi.fn(() => op());
    const s = await listo(
      {
        validarDatosPago: valida,
        verificarCodigoDistribuidor: () => of({ valido: false }),
        registrarse,
      },
      { cargar: vi.fn().mockResolvedValue(undefined) } as never,
    );
    s.codigoDistribuidor.set('DIS-MALO');
    expect(await s.crear(pago)).toBe('ok');
    const enviado = (registrarse.mock.calls[0] as unknown[])[0] as object;
    expect('codigoDistribuidor' in enviado).toBe(false);
  });

  it('crear: un código válido viaja en DatosRegistro', async () => {
    const registrarse = vi.fn(() => op());
    const s = await listo(
      {
        validarDatosPago: valida,
        verificarCodigoDistribuidor: () => of({ valido: true, nombreDistribuidor: 'Andes' }),
        registrarse,
      },
      { cargar: vi.fn().mockResolvedValue(undefined) } as never,
    );
    s.codigoDistribuidor.set('DIS-OK');
    await s.crear(pago);
    expect((registrarse.mock.calls[0] as unknown[])[0]).toMatchObject({
      codigoDistribuidor: 'DIS-OK',
    });
  });

  it('crear: errores de validación de pago quedan en el paso de pago', async () => {
    const s = await listo({
      validarDatosPago: () => of({ valido: false, errores: ['numeroTarjeta: Rechazada'] }),
      registrarse: vi.fn(),
    });
    expect(await s.crear(pago)).toBe('pago');
    expect(s.tomarErrores('pago')).toEqual({ numeroTarjeta: 'Rechazada' });
    expect(s.tomarErrores('pago')).toBeNull();
    expect(s.enviando()).toBe(false);
  });

  it('crear: un error de un campo de otro paso devuelve ese paso', async () => {
    const s = await listo({
      validarDatosPago: () => of({ valido: false, errores: ['sitio: En uso'] }),
    });
    expect(await s.crear(pago)).toBe('datos');
    expect(s.tomarErrores('datos')).toEqual({ sitio: 'En uso' });
  });

  it('crear: exito=false muestra el mensaje y no abre la sesión', async () => {
    const cargar = vi.fn();
    const s = await listo(
      {
        validarDatosPago: valida,
        registrarse: () => op({ exito: false, mensaje: 'Ese correo ya tiene cuenta.' }),
      },
      { cargar } as never,
    );
    expect(await s.crear(pago)).toBe('pago');
    expect(s.errorGeneral()).toBe('Ese correo ya tiene cuenta.');
    expect(cargar).not.toHaveBeenCalled();
  });

  it('crear: enContingencia avisa que la solicitud se recibió', async () => {
    const s = await listo({
      validarDatosPago: valida,
      registrarse: () => op({ enContingencia: true, mensaje: 'Solicitud recibida' }),
    });
    expect(await s.crear(pago)).toBe('pago');
    expect(s.recibida()).toBe('Solicitud recibida');
  });

  it('crear: un error HTTP va al aviso general', async () => {
    const s = await listo({
      validarDatosPago: () =>
        throwError(() => ({ estado: 400, codigo: 'SOLICITUD_INVALIDA', mensaje: 'Mal formado' })),
    });
    await s.crear(pago);
    expect(s.errorGeneral()).toBe('Mal formado');
  });

  it('guardas de pasos: M-03 y M-04 exigen los pasos previos', async () => {
    const s = crear({ validarRegistro: valida });
    const ir = (g: typeof datosCompletos) => {
      const r = TestBed.runInInjectionContext(() => g({} as never, {} as never));
      return r instanceof UrlTree ? TestBed.inject(Router).serializeUrl(r) : r;
    };
    expect(ir(datosCompletos)).toBe('/registro/datos');
    expect(ir(planCompleto)).toBe('/registro/datos');
    await s.validarDatos(perfil);
    expect(ir(datosCompletos)).toBe(true);
    expect(ir(planCompleto)).toBe('/registro/plan');
    s.guardarPlan(1, 1);
    expect(ir(planCompleto)).toBe(true);
  });
});
