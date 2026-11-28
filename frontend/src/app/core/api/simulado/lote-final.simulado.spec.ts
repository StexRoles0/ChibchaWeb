import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { firstValueFrom, Observable } from 'rxjs';
import { ClientesApi } from '../clientes.api';
import { ConsultasApi } from '../consultas.api';
import { SoporteApi } from '../soporte.api';
import { erroresInterceptor } from '../../interceptores';
import { reiniciarSimulado } from './almacen';
import { abrirSesionCliente } from './estado';
import { fijarUsuarioSimulado } from './sesiones';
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

function preparar(usuario: 'cliente' | 'soporte' | 'admin' | 'gestion') {
  reiniciarSimulado();
  localStorage.removeItem('chibchaweb.simulado.falla');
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

describe('modo simulado · soporte (CU-SOP-01/02/03)', () => {
  beforeEach(() => preparar('cliente'));

  it('el cliente ve sus sitios y sus tickets (P-06, consultarMisTickets)', async () => {
    const sitios = await w(TestBed.inject(ClientesApi).sitios());
    expect(sitios[0].titulo).toBe('cafedeboyaca.chibchaweb.com');
    const mios = await w(TestBed.inject(SoporteApi).mios());
    expect(mios.map((t) => t.id)).toEqual([1042, 1038, 991]);
    expect(mios[0]).toMatchObject({
      titulo: 'RENDIMIENTO',
      subtitulo: 'Soporte',
      estado: 'ABIERTO',
    });
  });

  it('registra un ticket ABIERTO en el nivel 1, con sitio propio o sin sitio', async () => {
    const api = TestBed.inject(SoporteApi);
    const sitios = await w(TestBed.inject(ClientesApi).sitios());
    const { id } = await w(
      api.crear({ categoria: 'CORREO', descripcion: 'No llega', idSitio: sitios[0].id }),
    );
    await w(api.crear({ categoria: 'OTRA', descripcion: 'Sin sitio' }));
    const mios = await w(api.mios());
    expect(mios.length).toBe(5);
    expect(mios.find((t) => t.id === id)).toMatchObject({
      subtitulo: 'Soporte',
      estado: 'ABIERTO',
    });
  });

  it('422 por campo: sin categoría, sin descripción o con un sitio ajeno', async () => {
    const api = TestBed.inject(SoporteApi);
    expect((await falla(w(api.crear({ categoria: '', descripcion: 'x' })))).campo).toBe(
      'categoria',
    );
    expect((await falla(w(api.crear({ categoria: 'OTRA', descripcion: '  ' })))).campo).toBe(
      'descripcion',
    );
    const e = await falla(w(api.crear({ categoria: 'OTRA', descripcion: 'x', idSitio: 999 })));
    expect([e.estado, e.codigo, e.campo]).toEqual([422, 'REGLA_NEGOCIO', 'idSitio']);
  });

  it('el cliente no puede ver la bandeja (403)', async () => {
    expect((await falla(w(TestBed.inject(SoporteApi).bandeja(1)))).estado).toBe(403);
  });
});

describe('modo simulado · bandeja de soporte', () => {
  let api: SoporteApi;
  beforeEach(() => {
    preparar('soporte');
    api = TestBed.inject(SoporteApi);
  });

  it('RF-13: la bandeja de un nivel trae abiertos y escalados, del más antiguo al más reciente', async () => {
    expect((await w(api.bandeja(1))).map((t) => t.id)).toEqual([1035, 1041, 1042]);
    expect((await w(api.bandeja(2))).map((t) => t.id)).toEqual([1038]);
    expect((await w(api.bandeja(3))).map((t) => t.id)).toEqual([1029]);
    expect((await w(api.bandeja(1))).some((t) => t.estado === 'RESUELTO')).toBe(false);
  });

  it('un nivel que falta o no es válido es 422 VALIDACION en nivel', async () => {
    expect((await falla(w(api.bandeja(7)))).campo).toBe('nivel');
  });

  it('detalle con claves fijas y 404 si no existe', async () => {
    const d = await w(api.detalle(1038));
    expect(d.campos.map((c) => c.split(':')[0])).toEqual([
      'categoria',
      'estado',
      'nivel',
      'reportante',
      'sitio',
      'fechaCreacion',
      'descripcion',
      'movimiento',
    ]);
    expect((await falla(w(api.detalle(7)))).estado).toBe(404);
  });

  it('GET /consultas/TICKET reutiliza los mismos datos', async () => {
    const c = TestBed.inject(ConsultasApi);
    expect((await w(c.basico('TICKET', 'caché'))).length).toBe(0);
    expect((await w(c.basico('TICKET', '1041'))).map((t) => t.id)).toEqual([1041]);
    expect((await w(c.detalle('TICKET', 1042))).titulo).toBe('Ticket #1042');
  });

  it('escalar sube de nivel, deja un movimiento y exige observación (422)', async () => {
    expect((await falla(w(api.enrutar(1042, { escalar: true, observacion: ' ' })))).campo).toBe(
      'observacion',
    );
    await w(api.enrutar(1042, { escalar: true, observacion: 'Revisar caché' }));
    const d = await w(api.detalle(1042));
    expect(d.campos).toContain('estado: ESCALADO');
    expect(d.campos).toContain('nivel: Gestión');
    expect(
      d.campos.some(
        (c) =>
          c.startsWith('movimiento:') &&
          c.includes('|Paula Cárdenas|ESCALADO|Gestión|Revisar caché'),
      ),
    ).toBe(true);
  });

  it('422 REGLA_NEGOCIO al escalar en el último nivel o un ticket resuelto; resolver sí se puede', async () => {
    const ultimo = await falla(w(api.enrutar(1029, { escalar: true, observacion: 'x' })));
    expect([ultimo.estado, ultimo.codigo]).toEqual([422, 'REGLA_NEGOCIO']);
    expect(ultimo.mensaje).toContain('último nivel');
    const resuelto = await falla(w(api.enrutar(1020, { escalar: true, observacion: 'x' })));
    expect([resuelto.estado, resuelto.codigo]).toEqual([422, 'REGLA_NEGOCIO']);
    await w(api.enrutar(1029, { escalar: false, observacion: 'Listo' }));
    expect((await w(api.detalle(1029))).campos).toContain('estado: RESUELTO');
    expect((await falla(w(api.enrutar(5, { escalar: false, observacion: 'x' })))).estado).toBe(404);
  });

  it('un empleado de gestión no atiende tickets (403)', async () => {
    fijarUsuarioSimulado('gestion');
    expect((await falla(w(api.bandeja(1)))).estado).toBe(403);
  });
});
