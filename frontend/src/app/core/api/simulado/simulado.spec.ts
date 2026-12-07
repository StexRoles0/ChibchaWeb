import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { erroresInterceptor } from '../../interceptores';
import { AccesoApi, RegistroEnviado } from '../acceso.api';
import { ClientesApi } from '../clientes.api';
import { CambiosPerfil, DatosPago, DatosPerfil } from '../dto';
import { reiniciarSimulado } from './almacen';
import { simuladoInterceptor } from './simulado.interceptor';

const B = '/api/v1';
const perfil = (o: Partial<DatosPerfil> = {}): DatosPerfil => ({
  nombre: 'Laura Gómez',
  correo: 'laura@correo.co',
  telefono: '3001234567',
  lineaResidencia: 'Calle 1 # 2-3',
  ciudadResidencia: 'Sogamoso',
  codigoPostalResidencia: '152210',
  sitio: 'tiendalaura',
  plataforma: 'UNIX',
  ...o,
});
const pago = (o: Partial<DatosPago> = {}): DatosPago => ({
  lineaFacturacion: 'Calle 1 # 2-3',
  ciudadFacturacion: 'Sogamoso',
  codigoPostalFacturacion: '152210',
  numeroTarjeta: '4111111111111111',
  vencimiento: '2030-08-01',
  codigoSeguridad: '123',
  franquicia: 'VISA',
  ...o,
});
const registro = (
  p: Partial<DatosPerfil> = {},
  g: Partial<DatosPago> = {},
  o: Partial<RegistroEnviado> = {},
): RegistroEnviado => ({ perfil: perfil(p), idPaquete: 2, idPlan: 3, pago: pago(g), ...o });

describe('modo simulado · acceso, registro y perfil del cliente', () => {
  let http: HttpClient;
  let acceso: AccesoApi;
  let clientes: ClientesApi;
  const get = <T>(u: string) => firstValueFrom(http.get<T>(B + u));
  const post = <T>(u: string, b: unknown = {}) => firstValueFrom(http.post<T>(B + u, b));
  const falla = async (p: Promise<unknown>) => {
    try {
      await p;
    } catch (e) {
      return e as { estado: number; codigo: string; mensaje: string };
    }
    throw new Error('debía fallar');
  };
  /** Entra por el flujo real: inicio → callback con el `state` devuelto. */
  async function entrar(correo: string) {
    const { url } = await get<{ url: string }>(`/auth/oauth/inicio?correo=${correo}`);
    const q = new URL(url, 'http://x').searchParams;
    return post<{
      registrado: boolean;
      tipoUsuario?: string;
      rol?: string;
      datosAutenticados: { nombre: string; correo: string };
    }>('/auth/oauth/callback', { codigo: q.get('code'), estado: q.get('state') });
  }

  beforeEach(() => {
    reiniciarSimulado();
    localStorage.removeItem('chibchaweb.simulado.falla');
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'acceso', children: [] },
          { path: 'no-autorizado', children: [] },
        ]),
        provideHttpClient(withInterceptors([erroresInterceptor, simuladoInterceptor])),
      ],
    });
    http = TestBed.inject(HttpClient);
    acceso = TestBed.inject(AccesoApi);
    clientes = TestBed.inject(ClientesApi);
  });

  it('sin sesión: 401; el inicio exige correo (400) y arma la URL dev:', async () => {
    expect((await falla(get('/auth/sesion'))).estado).toBe(401);
    expect((await falla(get('/auth/oauth/inicio'))).codigo).toBe('SOLICITUD_INVALIDA');
    const { url } = await get<{ url: string }>('/auth/oauth/inicio?correo=a@b.co');
    expect(url).toMatch(/^\/auth\/callback\?code=dev:a%40b\.co&state=\w+$/);
  });

  it('callback devuelve ResultadoConsultaUsuario: empleado, cliente y correo nuevo (sin registrar)', async () => {
    expect(await entrar('soporte@chibchaweb.co')).toMatchObject({ rol: 'Soporte' });
    expect(await entrar('steven@correo.co')).toMatchObject({ tipoUsuario: 'CLIENTE' });
    expect(await entrar('laura.gomez@correo.co')).toMatchObject({
      registrado: false,
      datosAutenticados: { nombre: 'Laura Gomez', correo: 'laura.gomez@correo.co' },
    });
  });

  it('el administrador trae CONSULTAR_REGISTROS; el de soporte no', async () => {
    const admin = await entrar('admin@chibchaweb.co');
    expect(admin).toMatchObject({ rol: 'Administrador' });
    const s = await get<{ operaciones: string[] }>('/auth/sesion');
    expect(s.operaciones).toEqual(
      expect.arrayContaining(['CONSULTAR_REGISTROS', 'MIGRAR_DATOS', 'GESTIONAR_CONTINGENCIA']),
    );
  });

  it('callback: estado distinto → 401; inactivo → 403 USUARIO_INACTIVO', async () => {
    await get('/auth/oauth/inicio?correo=a@b.co');
    const e = await falla(post('/auth/oauth/callback', { codigo: 'dev:a@b.co', estado: 'otro' }));
    expect(e).toMatchObject({ estado: 401, codigo: 'AUTORIZACION_FALLIDA' });
    expect(await falla(entrar('inactivo@correo.co'))).toMatchObject({
      estado: 403,
      codigo: 'USUARIO_INACTIVO',
    });
  });

  it('tres intentos fallidos (dev:falla) bloquean el acceso: 403 ACCESO_BLOQUEADO', async () => {
    const intento = async () => {
      await get('/auth/oauth/inicio?correo=falla');
      return falla(post('/auth/oauth/callback', { codigo: 'dev:falla', estado: 'x' }));
    };
    expect(await intento()).toMatchObject({ estado: 401, codigo: 'AUTORIZACION_FALLIDA' });
    expect(await intento()).toMatchObject({ estado: 401, codigo: 'AUTORIZACION_FALLIDA' });
    expect(await intento()).toMatchObject({ estado: 403, codigo: 'ACCESO_BLOQUEADO' });
    // Bloqueado: ni siquiera un acceso correcto entra.
    expect(await falla(entrar('steven@correo.co'))).toMatchObject({ codigo: 'ACCESO_BLOQUEADO' });
  });

  it('catálogo con el formato del contrato (ResultadoConsulta con `|`)', async () => {
    const paquetes = await firstValueFrom(acceso.paquetes());
    const planes = await firstValueFrom(acceso.planes());
    expect(paquetes.registros.map((r) => r.split('|')[2])).toEqual(['5.00', '10.00', '20.00']);
    expect(planes.registros.map((r) => r.split('|').slice(2).join('|'))).toEqual([
      '1|0.00',
      '3|0.05',
      '6|0.10',
      '12|0.15',
    ]);
  });

  describe('registro', () => {
    beforeEach(async () => {
      await entrar('laura@correo.co');
    });

    it('validarRegistro devuelve errores "campo: mensaje" y valida el paquete y plan si vienen', async () => {
      expect((await firstValueFrom(acceso.validarRegistro({ perfil: perfil() }))).valido).toBe(
        true,
      );
      const r = await firstValueFrom(
        acceso.validarRegistro({ perfil: perfil({ telefono: '12', sitio: 'cafedeboyaca' }) }),
      );
      expect(r.valido).toBe(false);
      expect(r.errores.some((e) => e.startsWith('telefono:'))).toBe(true);
      expect(r.errores.some((e) => e.startsWith('sitio:') && e.includes('en uso'))).toBe(true);
    });

    it('validarDatosPago: tarjeta 0002 rechazada, número que no cumple la franquicia, vencida y CVV', async () => {
      const campos = async (g: Partial<DatosPago>) =>
        (await firstValueFrom(acceso.validarDatosPago(registro({}, g)))).errores.map(
          (e) => e.split(':')[0],
        );
      expect(await campos({})).toEqual([]);
      const rechazada = await firstValueFrom(
        acceso.validarDatosPago(registro({}, { numeroTarjeta: '4111111111110002' })),
      );
      expect(rechazada.errores[0]).toContain('numeroTarjeta: La tarjeta fue rechazada');
      expect(await campos({ franquicia: 'DINERS' })).toEqual(['numeroTarjeta']);
      expect(await campos({ vencimiento: '2020-01-01' })).toEqual(['vencimiento']);
      expect(await campos({ codigoSeguridad: '12' })).toEqual(['codigoSeguridad']);
    });

    it('verificarCodigoDistribuidor: válido con nombre; inválido sin detener nada', async () => {
      expect(await firstValueFrom(acceso.verificarCodigoDistribuidor('DIS-ANDES1'))).toMatchObject({
        valido: true,
        nombreDistribuidor: 'Andes Digital SAS',
      });
      expect(await firstValueFrom(acceso.verificarCodigoDistribuidor('DIS-NOEXISTE'))).toEqual({
        valido: false,
      });
    });

    it('registrarse: 201 ResultadoOperacion, abre la sesión y deja el perfil consultable', async () => {
      const r = await firstValueFrom(acceso.registrarse(registro()));
      expect(r).toMatchObject({ exito: true, enContingencia: false });
      expect(r.idGenerado).toBeGreaterThan(0);
      const s = await get<{ registrado: boolean; datosAutenticados: { correo: string } }>(
        '/auth/sesion',
      );
      expect(s).toMatchObject({
        registrado: true,
        datosAutenticados: { correo: 'laura@correo.co' },
      });
      const p = await firstValueFrom(clientes.consultarPerfil());
      expect(p.datosPersonales?.sitio).toBe('tiendalaura');
      expect(p.datosPago?.numeroTarjeta).toBe('•••• 1111');
      expect(p.datosPago?.codigoSeguridad).toBe('');
      expect(p.idPlan).toBe(3);
    });

    it('un código de distribuidor inválido no detiene el registro', async () => {
      const r = await firstValueFrom(
        acceso.registrarse(registro({}, {}, { codigoDistribuidor: 'DIS-NOEXISTE' })),
      );
      expect(r.exito).toBe(true);
    });

    it('datos inválidos llegan como exito=false (no como 4xx)', async () => {
      const r = await firstValueFrom(
        acceso.registrarse(registro({}, { numeroTarjeta: '4111111111110002' })),
      );
      expect(r).toMatchObject({ exito: false });
      expect(r.mensaje).toBeTruthy();
    });

    it('con contingencia forzada responde 202 con enContingencia=true y no abre la sesión', async () => {
      localStorage.setItem('chibchaweb.simulado.falla', 'contingencia');
      const r = await firstValueFrom(acceso.registrarse(registro()));
      expect(r).toMatchObject({ exito: true, enContingencia: true });
      expect(await get<{ registrado: boolean }>('/auth/sesion')).toMatchObject({
        registrado: false,
      });
    });
  });

  describe('/clientes/me', () => {
    beforeEach(async () => {
      await entrar('steven@correo.co');
    });

    it('consultarPerfil devuelve CambiosPerfil con la tarjeta enmascarada', async () => {
      const p = await firstValueFrom(clientes.consultarPerfil());
      expect(Object.keys(p).sort()).toEqual([
        'datosPago',
        'datosPersonales',
        'idPaquete',
        'idPlan',
      ]);
      expect(p.datosPersonales).toMatchObject({
        correo: 'steven@correo.co',
        sitio: 'cafedeboyaca',
      });
      expect(p.datosPago).toMatchObject({ numeroTarjeta: '•••• 1111', codigoSeguridad: '' });
    });

    it('validacion-perfil y validacion-pago devuelven ResultadoValidacion', async () => {
      const ok = await firstValueFrom(
        clientes.validarDatosPerfil(perfil({ sitio: 'cafedeboyaca' })),
      );
      expect(ok.valido).toBe(true);
      const otro = await firstValueFrom(clientes.validarDatosPerfil(perfil({ sitio: 'www' })));
      expect(otro.errores[0]).toContain('sitio:');
      const mala = await firstValueFrom(
        clientes.validarDatosPago(pago({ numeroTarjeta: '4111111111110002' })),
      );
      expect(mala.errores[0]).toContain('numeroTarjeta:');
    });

    it('PATCH con una sola parte: datos personales, paquete y plan, y pago', async () => {
      await firstValueFrom(
        clientes.guardarCambios({
          datosPersonales: perfil({
            telefono: '3105550198',
            sitio: 'cafedeboyaca',
            correo: 'steven@correo.co',
          }),
        }),
      );
      const r2 = await firstValueFrom(clientes.guardarCambios({ idPaquete: 1, idPlan: 1 }));
      expect(r2.mensaje).toContain('próximo corte');
      await firstValueFrom(
        clientes.guardarCambios({
          datosPago: pago({ numeroTarjeta: '5105105105105100', franquicia: 'MASTERCARD' }),
        }),
      );
      const p = await firstValueFrom(clientes.consultarPerfil());
      expect(p.datosPersonales?.telefono).toBe('3105550198');
      expect(p.idPaquete).toBe(1);
      expect(p.datosPago).toMatchObject({ numeroTarjeta: '•••• 5100', franquicia: 'MASTERCARD' });
    });

    it('PATCH con más de una parte o con datos inválidos es exito=false', async () => {
      const dos: CambiosPerfil = { idPaquete: 1, idPlan: 1, datosPago: pago() };
      expect((await firstValueFrom(clientes.guardarCambios(dos))).exito).toBe(false);
      const mala = await firstValueFrom(
        clientes.guardarCambios({ datosPago: pago({ numeroTarjeta: '4111111111110002' }) }),
      );
      expect(mala.exito).toBe(false);
    });

    it('verificacion-correo compara con el correo registrado', async () => {
      expect((await firstValueFrom(clientes.verificarCorreo('STEVEN@correo.co'))).valido).toBe(
        true,
      );
      const r = await firstValueFrom(clientes.verificarCorreo('otro@correo.co'));
      expect(r).toMatchObject({ valido: false });
      expect(r.errores[0]).toContain('correoIngresado:');
    });

    it('DELETE: ResultadoOperacion, cierra la sesión y el correo ya no puede entrar (403)', async () => {
      const r = await firstValueFrom(clientes.eliminarPerfil());
      expect(r.exito).toBe(true);
      expect((await falla(get('/auth/sesion'))).estado).toBe(401);
      expect((await falla(entrar('steven@correo.co'))).codigo).toBe('USUARIO_INACTIVO');
    });

    it('con la base caída forzada, GET /clientes/me es 503 SERVICIO_NO_DISPONIBLE', async () => {
      localStorage.setItem('chibchaweb.simulado.falla', 'caida');
      expect(await falla(firstValueFrom(clientes.consultarPerfil()))).toMatchObject({
        estado: 503,
        codigo: 'SERVICIO_NO_DISPONIBLE',
      });
    });
  });
});
