import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { firstValueFrom, Observable } from 'rxjs';
import { camposDeDetalle, filasDe } from '../../resultados';
import { erroresInterceptor } from '../../interceptores';
import { ConsultasApi } from '../consultas.api';
import { DistribuidoresApi } from '../distribuidores.api';
import { EmpleadosApi } from '../empleados.api';
import { reiniciarSimulado } from './almacen';
import { fijarUsuarioSimulado } from './sesiones';
import { simuladoInterceptor } from './simulado.interceptor';

const persona = () => ({
  nombre: 'Marcela Cruz',
  documento: '1098765432',
  correo: 'marcela.cruz@chibchaweb.com',
  telefono: '3101234567',
});

describe('modo simulado · consultas y gestión (CON-01/02, EMP-01..04, DIS-01..04)', () => {
  let empleados: EmpleadosApi;
  let distribuidores: DistribuidoresApi;
  let consultas: ConsultasApi;
  const w = <T>(o: Observable<T>) => firstValueFrom(o);
  const falla = async (p: Promise<unknown>) => {
    try {
      await p;
    } catch (e) {
      return e as { estado: number; codigo: string; mensaje: string };
    }
    throw new Error('debía fallar');
  };
  const listado = async (t: 'CLIENTE' | 'EMPLEADO' | 'DISTRIBUIDOR') =>
    filasDe(await w(consultas.consultarListado(t)));

  function preparar(usuario: 'gestion' | 'admin' | 'soporte') {
    reiniciarSimulado();
    localStorage.removeItem('chibchaweb.simulado.falla');
    fijarUsuarioSimulado(usuario);
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'acceso', children: [] },
          { path: 'no-autorizado', children: [] },
        ]),
        provideHttpClient(withInterceptors([erroresInterceptor, simuladoInterceptor])),
      ],
    });
    empleados = TestBed.inject(EmpleadosApi);
    distribuidores = TestBed.inject(DistribuidoresApi);
    consultas = TestBed.inject(ConsultasApi);
    TestBed.inject(HttpClient);
  }

  beforeEach(() => preparar('gestion'));

  it('consultarRoles y consultarListado(EMPLEADO) con el formato `id|nombre|documento|rol|activo`', async () => {
    expect(filasDe(await w(empleados.consultarRoles())).map((f) => f[1])).toEqual([
      'Gestión',
      'Soporte',
      'Administrador',
    ]);
    const filas = await listado('EMPLEADO');
    expect(filas[0]).toEqual(['1', 'Gabriela Gestión', 'E-1001', 'Gestión', 'true']);
    expect(filas.some((f) => f[4] === 'false')).toBe(true);
  });

  it('crear empleado: 201 con idGenerado; aparece en el listado y en el detalle con claves fijas', async () => {
    const validacion = await w(empleados.validarEmpleado({ ...persona(), idCargo: 2 }));
    expect(validacion).toEqual({ valido: true, errores: [] });
    const r = await w(empleados.crearEmpleado({ ...persona(), idCargo: 2 }));
    expect(r).toMatchObject({ exito: true, enContingencia: false });
    expect((await listado('EMPLEADO')).map((f) => f[1])).toContain('Marcela Cruz');
    const d = await w(consultas.consultarDetalle('EMPLEADO', r.idGenerado!));
    expect(d.detalleRegistro.map((l) => l.split(':')[0])).toEqual([
      'nombre',
      'documento',
      'correo',
      'telefono',
      'idCargo',
      'cargo',
      'activo',
      'fechaRegistro',
    ]);
    expect(camposDeDetalle(d.detalleRegistro)).toMatchObject({ cargo: 'Soporte', activo: 'true' });
  });

  it('modificar se refleja; eliminar es baja lógica (queda activo=false) y no se modifica un inactivo', async () => {
    const m = await w(
      empleados.modificarEmpleado(4, { ...persona(), documento: 'E-9999', idCargo: 1 }),
    );
    expect(m.exito).toBe(true);
    const d = camposDeDetalle((await w(consultas.consultarDetalle('EMPLEADO', 4))).detalleRegistro);
    expect(d).toMatchObject({ documento: 'E-9999', cargo: 'Gestión' });
    expect((await w(empleados.eliminarEmpleado(4))).exito).toBe(true);
    const fila = (await listado('EMPLEADO')).find((f) => f[0] === '4')!;
    expect(fila[4]).toBe('false');
    expect((await w(empleados.modificarEmpleado(4, { ...persona(), idCargo: 1 }))).exito).toBe(
      false,
    );
  });

  it('validarEmpleado devuelve errores "campo: mensaje": vacío, correo, teléfono y cargo inexistente', async () => {
    const r = await w(
      empleados.validarEmpleado({
        nombre: '',
        documento: '',
        correo: 'x',
        telefono: '1',
        idCargo: 99,
      }),
    );
    expect(r.valido).toBe(false);
    expect(r.errores.map((e) => e.split(':')[0])).toEqual([
      'nombre',
      'documento',
      'correo',
      'telefono',
      'idCargo',
    ]);
  });

  it('correo o documento repetidos llegan como exito=false con mensaje (no 4xx)', async () => {
    await w(empleados.crearEmpleado({ ...persona(), idCargo: 2 }));
    const mismoCorreo = await w(
      empleados.crearEmpleado({ ...persona(), documento: '5555555', idCargo: 2 }),
    );
    expect(mismoCorreo).toMatchObject({ exito: false });
    expect(mismoCorreo.mensaje).toContain('correo');
    const mismoDoc = await w(
      empleados.crearEmpleado({ ...persona(), correo: 'otra@chibchaweb.com', idCargo: 2 }),
    );
    expect(mismoDoc).toMatchObject({ exito: false });
    expect(mismoDoc.mensaje).toContain('documento');
  });

  it('404 NO_ENCONTRADO en detalle, modificación y baja', async () => {
    expect((await falla(w(consultas.consultarDetalle('EMPLEADO', 999)))).estado).toBe(404);
    expect(
      (await falla(w(empleados.modificarEmpleado(999, { ...persona(), idCargo: 1 })))).estado,
    ).toBe(404);
    expect((await falla(w(empleados.eliminarEmpleado(999)))).codigo).toBe('NO_ENCONTRADO');
  });

  it('crear distribuidor: idGenerado y el código DIS-XXXXXX (RN-13) se ve en el detalle, con categoría', async () => {
    const r = await w(distribuidores.crearDistribuidor(persona()));
    expect(r.exito).toBe(true);
    const d = camposDeDetalle(
      (await w(consultas.consultarDetalle('DISTRIBUIDOR', r.idGenerado!))).detalleRegistro,
    );
    expect(d['codigo']).toMatch(/^DIS-[A-Z0-9]{6}$/);
    expect(d['categoria']).toBe('Básica');
    expect(d['fechaProximaLiquidacion']).toMatch(/^\d{4}-\d{2}-01$/);
    expect(Object.keys(d)).toEqual([
      'nombre',
      'documento',
      'correo',
      'telefono',
      'codigo',
      'categoria',
      'referidos',
      'fechaProximaLiquidacion',
      'activo',
    ]);
    expect(r.mensaje).toContain(d['codigo']);
  });

  it('listado de distribuidores: `id|nombre|codigo|categoria|referidos|activo`; más de 100 referidos es Premium (RN-19)', async () => {
    const filas = await listado('DISTRIBUIDOR');
    const andes = filas.find((f) => f[2] === 'DIS-ANDES1')!;
    expect(andes[3]).toBe('Premium');
    expect(Number(andes[4])).toBeGreaterThan(100);
    expect(filas.find((f) => f[2] === 'DIS-CME017')![3]).toBe('Básica');
  });

  it('un distribuidor dado de baja deja de servir como código de referido (RN-11)', async () => {
    reiniciarSimulado();
    fijarUsuarioSimulado('gestion');
    const id = Number((await listado('DISTRIBUIDOR')).find((f) => f[2] === 'DIS-ANDES1')![0]);
    await w(distribuidores.eliminarDistribuidor(id));
    expect((await listado('DISTRIBUIDOR')).find((f) => f[0] === String(id))![5]).toBe('false');
  });

  it('consultas CLIENTE: listado `id|nombre|correo|activo` y detalle con claves fijas; 404 si no existe', async () => {
    const filas = await listado('CLIENTE');
    expect(filas.length).toBeGreaterThanOrEqual(4);
    expect(filas[0].length).toBe(4);
    const id = Number(filas[0][0]);
    const d = await w(consultas.consultarDetalle('CLIENTE', id));
    expect(d.detalleRegistro.map((l) => l.split(':')[0])).toEqual([
      'nombre',
      'correo',
      'telefono',
      'residencia',
      'facturacion',
      'tarjeta',
      'sitio',
      'plataforma',
      'paquete',
      'plan',
      'estadoSuscripcion',
      'fechaCorte',
      'distribuidor',
      'activo',
    ]);
    expect((await falla(w(consultas.consultarDetalle('CLIENTE', 9999)))).estado).toBe(404);
  });

  it('el administrador también consulta (CONSULTAR_REGISTROS); 403 para soporte y 401 sin sesión', async () => {
    TestBed.resetTestingModule();
    preparar('admin');
    expect((await listado('EMPLEADO')).length).toBeGreaterThan(0);
    TestBed.resetTestingModule();
    preparar('soporte');
    expect((await falla(w(consultas.consultarListado('CLIENTE')))).estado).toBe(403);
    TestBed.resetTestingModule();
    preparar('gestion');
    fijarUsuarioSimulado('anonimo');
    expect((await falla(w(consultas.consultarListado('CLIENTE')))).estado).toBe(401);
  });

  it('la base caída forzada: lecturas exito=false; escrituras 202 con enContingencia (solicitud recibida)', async () => {
    localStorage.setItem('chibchaweb.simulado.falla', 'contingencia');
    const r = await w(empleados.crearEmpleado({ ...persona(), idCargo: 2 }));
    expect(r).toMatchObject({ exito: true, enContingencia: true });
    localStorage.setItem('chibchaweb.simulado.falla', 'caida');
    // D-24: la lectura de ResultadoConsulta responde 200 con exito=false, no 503.
    expect(await w(consultas.consultarListado('EMPLEADO'))).toMatchObject({ exito: false });
  });
});
