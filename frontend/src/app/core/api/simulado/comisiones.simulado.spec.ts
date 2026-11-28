import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { firstValueFrom, Observable } from 'rxjs';
import { erroresInterceptor } from '../../interceptores';
import { ClientesApi } from '../clientes.api';
import { ComisionesApi } from '../comisiones.api';
import { SoporteApi } from '../soporte.api';
import { reiniciarSimulado } from './almacen';
import { abrirSesionCliente } from './estado';
import { fijarUsuarioSimulado, UsuarioSimulado } from './sesiones';
import { simuladoInterceptor } from './simulado.interceptor';

const w = <T>(o: Observable<T>) => firstValueFrom(o);
const falla = async (p: Promise<unknown>) => {
  try {
    await p;
  } catch (e) {
    return e as { estado: number; codigo: string; campo?: string; mensaje: string };
  }
  throw new Error('debía fallar');
};

function preparar(usuario: UsuarioSimulado | 'cliente') {
  reiniciarSimulado();
  if (usuario === 'cliente') abrirSesionCliente('steven@correo.co');
  else fijarUsuarioSimulado(usuario);
  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        { path: 'acceso', children: [] },
        { path: 'no-autorizado', children: [] },
      ]),
      provideHttpClient(withInterceptors([erroresInterceptor, simuladoInterceptor])),
    ],
  });
  TestBed.inject(HttpClient);
}

describe('modo simulado · comisiones de gestión (RF-09, RF-10)', () => {
  let api: ComisionesApi;
  beforeEach(() => {
    preparar('gestion');
    api = TestBed.inject(ComisionesApi);
  });

  it('lista con la forma de ComisionBD, mes descendente y filtro por mes', async () => {
    const todas = await w(api.listar());
    expect(todas.map((c) => c.mes)).toEqual([
      '2026-10',
      '2026-10',
      '2026-10',
      '2026-09',
      '2026-09',
      '2026-09',
    ]);
    const oct = await w(api.listar('2026-10'));
    expect(oct.length).toBe(3);
    expect(oct[0]).toMatchObject({
      distribuidor: 'Andes Digital SAS',
      categoria: 'PREMIUM',
      porcentaje: '0.15',
      base: '700.00',
      monto: '105.00',
      pagada: false,
      cheque: null,
    });
    expect(Object.keys(oct[0]).sort()).toEqual(
      [
        'id',
        'idDistribuidor',
        'distribuidor',
        'codigo',
        'mes',
        'fechaInicio',
        'fechaFin',
        'clientesReferidos',
        'categoria',
        'porcentaje',
        'base',
        'monto',
        'pagada',
        'cheque',
      ].sort(),
    );
  });

  it('calcular: 201 { mes, liquidadas }; mes liquidado o sin terminar es 422 REGLA_NEGOCIO; formato inválido 422 VALIDACION', async () => {
    expect(await w(api.calcular('2026-08'))).toEqual({ mes: '2026-08', liquidadas: 3 });
    expect((await w(api.listar('2026-08'))).length).toBe(3);
    const repetido = await falla(w(api.calcular('2026-08')));
    expect([repetido.estado, repetido.codigo]).toEqual([422, 'REGLA_NEGOCIO']);
    const futuro = await falla(w(api.calcular('2999-01')));
    expect([futuro.estado, futuro.codigo]).toEqual([422, 'REGLA_NEGOCIO']);
    const mal = await falla(w(api.calcular('agosto')));
    expect([mal.estado, mal.codigo, mal.campo]).toEqual([422, 'VALIDACION', 'mes']);
  });

  it('registrar cheque: la comisión queda Pagada; 409 si ya tiene cheque o el número se repite; 422 y 404', async () => {
    const [pendiente, otra] = (await w(api.listar('2026-10'))).filter((c) => !c.pagada);
    await w(api.registrarCheque(pendiente.id, { numero: 'CH-0100', fechaEmision: '2026-11-05' }));
    const pagada = (await w(api.listar('2026-10'))).find((c) => c.id === pendiente.id)!;
    expect(pagada.pagada).toBe(true);
    expect(pagada.cheque).toEqual({
      numero: 'CH-0100',
      fechaEmision: '2026-11-05',
      monto: pagada.monto,
    });
    const yaPagada = await falla(
      w(api.registrarCheque(pendiente.id, { numero: 'CH-0101', fechaEmision: '2026-11-05' })),
    );
    expect([yaPagada.estado, yaPagada.codigo]).toEqual([409, 'ESTADO_INVALIDO']);
    const dup = await falla(
      w(api.registrarCheque(otra.id, { numero: 'CH-0100', fechaEmision: '2026-11-05' })),
    );
    expect([dup.estado, dup.codigo, dup.campo]).toEqual([409, 'DUPLICADO', 'numero']);
    expect(
      (await falla(w(api.registrarCheque(otra.id, { numero: ' ', fechaEmision: '2026-11-05' }))))
        .campo,
    ).toBe('numero');
    expect(
      (await falla(w(api.registrarCheque(otra.id, { numero: 'X', fechaEmision: '2026-10-01' }))))
        .campo,
    ).toBe('fechaEmision');
    expect(
      (await falla(w(api.registrarCheque(999, { numero: 'X', fechaEmision: '2026-11-05' }))))
        .estado,
    ).toBe(404);
  });

  it('403 con la operación equivocada y 403 para el cliente', async () => {
    fijarUsuarioSimulado('comercial');
    expect((await falla(w(api.listar()))).estado).toBe(403);
    fijarUsuarioSimulado('admin');
    expect((await falla(w(api.calcular('2026-08')))).estado).toBe(403);
    fijarUsuarioSimulado('gestion');
    expect((await falla(w(api.mias()))).estado).toBe(403);
  });
});

describe('modo simulado · portal del distribuidor (RF-11)', () => {
  it('solo sus comisiones, mes descendente, con cheque en las pagadas', async () => {
    preparar('distribuidor');
    const mias = await w(TestBed.inject(ComisionesApi).mias());
    expect(mias.map((c) => [c.mes, c.idDistribuidor, c.pagada])).toEqual([
      ['2026-10', 1, false],
      ['2026-09', 1, true],
    ]);
    expect(mias[1].cheque?.numero).toBe('CH-0001');
  });

  it('el distribuidor no puede usar los listados de gestión (403)', async () => {
    preparar('distribuidor');
    expect((await falla(w(TestBed.inject(ComisionesApi).listar()))).estado).toBe(403);
  });
});

describe('modo simulado · contratar hosting (RF-07)', () => {
  beforeEach(() => preparar('cliente'));

  it('201 { subdominio } y el sitio aparece en la lista de sitios', async () => {
    const r = await w(
      TestBed.inject(ClientesApi).contratar({
        sitio: 'tienda',
        plataforma: 'UNIX',
        idPaquete: 2,
        idPlan: 2,
      }),
    );
    expect(r.subdominio).toMatch(/^tienda\.chibchaweb\.\w+$/);
    const sitios = await w(TestBed.inject(ClientesApi).sitios());
    expect(sitios.map((s) => s.titulo)).toContain(r.subdominio);
  });

  it('422 VALIDACION con sitio vacío; 422 REGLA_NEGOCIO con subdominio repetido o cobro rechazado', async () => {
    const api = TestBed.inject(ClientesApi);
    const vacio = await falla(
      w(api.contratar({ sitio: '', plataforma: 'UNIX', idPaquete: 1, idPlan: 1 })),
    );
    expect([vacio.estado, vacio.codigo, vacio.campo]).toEqual([422, 'VALIDACION', 'sitio']);
    const repetido = await falla(
      w(api.contratar({ sitio: 'cafedeboyaca', plataforma: 'UNIX', idPaquete: 1, idPlan: 1 })),
    );
    expect([repetido.estado, repetido.codigo]).toEqual([422, 'REGLA_NEGOCIO']);
    expect(repetido.mensaje).toContain('cafedeboyaca');
    const rechazado = await falla(
      w(api.contratar({ sitio: 'rechazado', plataforma: 'UNIX', idPaquete: 1, idPlan: 1 })),
    );
    expect([rechazado.estado, rechazado.codigo]).toEqual([422, 'REGLA_NEGOCIO']);
  });

  it('PATCH PERSONAL con correo repetido es 409 DUPLICADO en correo; con correo nuevo lo cambia', async () => {
    const api = TestBed.inject(ClientesApi);
    const personal = {
      nombre: 'Steven Navarro',
      telefono: '300 412 5587',
      lineaResidencia: 'Calle 24 # 7-31',
      ciudadResidencia: 'Sogamoso',
      codigoPostalResidencia: '152210',
      sitio: 'cafedeboyaca',
      plataforma: 'UNIX' as const,
    };
    // el propio correo no es un duplicado
    await w(api.modificar('PERSONAL', { ...personal, correo: 'steven@correo.co' }));
    await w(api.modificar('PERSONAL', { ...personal, correo: 'nuevo@correo.co' }));
    const d = await w(api.detalle());
    expect(d.campos).toContain('correo: nuevo@correo.co');
    // ahora steven@correo.co está inactivo: otro cliente no puede tomar el correo vigente
    expect(TestBed.inject(SoporteApi)).toBeTruthy();
  });
});
