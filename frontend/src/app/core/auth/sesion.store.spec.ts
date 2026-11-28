import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { AccesoApi } from '../api/acceso.api';
import { USUARIOS_SIMULADOS } from '../api/simulado/sesiones';
import { SesionStore } from './sesion.store';

function crear(sesion: ReturnType<AccesoApi['sesion']>) {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([{ path: 'acceso', children: [] }]),
      { provide: AccesoApi, useValue: { sesion: () => sesion, logout: () => of(undefined) } },
    ],
  });
  return TestBed.inject(SesionStore);
}

describe('SesionStore', () => {
  it('carga la sesión y calcula la ruta de inicio por rol', async () => {
    const store = crear(of(USUARIOS_SIMULADOS.admin!));
    await store.cargar();
    expect(store.autenticada()).toBe(true);
    expect(store.rutaInicio()).toBe('/gestion');
    expect(store.tieneOperacion('GESTIONAR_EMPLEADOS')).toBe(true);
  });

  it('la ruta de inicio de cada rol y del distribuidor', async () => {
    const rutas: [keyof typeof USUARIOS_SIMULADOS, string][] = [
      ['gestion', '/gestion/comisiones'],
      ['comercial', '/gestion/clientes'],
      ['soporte', '/soporte/bandeja'],
      ['admin', '/gestion'],
      ['facturacion', '/soporte/reportar'],
      ['distribuidor', '/distribuidor'],
      ['cliente', '/cliente'],
    ];
    for (const [usuario, ruta] of rutas) {
      TestBed.resetTestingModule();
      const store = crear(of(USUARIOS_SIMULADOS[usuario]!));
      await store.cargar();
      expect(store.rutaInicio(), usuario).toBe(ruta);
    }
    TestBed.resetTestingModule();
    const dist = crear(of(USUARIOS_SIMULADOS.distribuidor!));
    await dist.cargar();
    expect(dist.esDistribuidor()).toBe(true);
    expect(dist.esCliente()).toBe(false);
    expect(dist.operaciones()).toEqual([]);
  });

  it('manda a registro cuando la identidad no está registrada', async () => {
    const store = crear(of(USUARIOS_SIMULADOS.pendiente!));
    await store.cargar();
    expect(store.identidadPendiente()).toBe(true);
    expect(store.rutaInicio()).toBe('/registro/datos');
  });

  it('deja la sesión vacía si el servidor responde 401', async () => {
    const store = crear(throwError(() => ({ estado: 401 })));
    await store.cargar();
    expect(store.sesion()).toBeNull();
    expect(store.cargada()).toBe(true);
    expect(store.rutaInicio()).toBe('/acceso');
  });

  it('cierra la sesión', async () => {
    const store = crear(of(USUARIOS_SIMULADOS.cliente!));
    await store.cargar();
    await store.cerrarSesion();
    expect(store.sesion()).toBeNull();
  });
});
