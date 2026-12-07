import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { firstValueFrom, Observable } from 'rxjs';
import { erroresInterceptor } from '../../interceptores';
import { camposDeDetalle, filasDe, valoresDe } from '../../resultados';
import { ConsultasApi } from '../consultas.api';
import { ContingenciaApi } from '../contingencia.api';
import { DominiosApi } from '../dominios.api';
import { MigracionApi } from '../migracion.api';
import { SoporteApi } from '../soporte.api';
import { reiniciarSimulado } from './almacen';
import { abrirSesionCliente } from './estado';
import { fijarUsuarioSimulado } from './sesiones';
import { simuladoInterceptor } from './simulado.interceptor';

const w = <T>(o: Observable<T>) => firstValueFrom(o);
const falla = async (p: Promise<unknown>) => {
  try {
    await p;
  } catch (e) {
    return e as { estado: number; codigo: string; mensaje: string };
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

describe('modo simulado · dominios (CU-DOM-01/02, D-19: registrar y luego enviar)', () => {
  let api: DominiosApi;
  beforeEach(() => {
    preparar('cliente');
    api = TestBed.inject(DominiosApi);
  });

  it('validarSolicitud: RN-16 formato inválido, 64 caracteres y extensión no admitida', async () => {
    const e = async (nombre: string, extension = '.com') =>
      (await w(api.validarSolicitud({ nombre, extension: extension as '.com' }))).errores.map(
        (x) => x.split(':')[0],
      );
    expect(await e('cafe-de-boyaca')).toEqual([]);
    expect(await e('-cafe')).toEqual(['nombre']);
    expect(await e('a'.repeat(64))).toEqual(['nombre']);
    expect(await e('')).toEqual(['nombre']);
    expect(await e('cafe', '.xyz')).toEqual(['extension']);
  });

  it('registrar deja la solicitud REGISTRADA (201) y luego el envío dice si llegó al registrador', async () => {
    const r = await w(api.registrarSolicitudDominio({ nombre: 'cafenuevo', extension: '.co' }));
    expect(r).toMatchObject({ exito: true, enContingencia: false });
    expect(r.idGenerado).toBeGreaterThan(0);
    const envio = await w(
      api.generarYEnviarSolicitudXML({ nombre: 'cafenuevo', extension: '.co' }),
    );
    expect(envio.exito).toBe(true);
    expect(envio.xmlGenerado).toContain('<nombre>cafenuevo</nombre>');
    expect(envio.solicitud).toMatchObject({ nombre: 'cafenuevo', extension: '.co' });
  });

  it('un dominio que contiene "rechazo" lo rechaza el registrador: exito=false con causa (PENDIENTE_REENVIO)', async () => {
    await w(api.registrarSolicitudDominio({ nombre: 'rechazo1', extension: '.com' }));
    const envio = await w(
      api.generarYEnviarSolicitudXML({ nombre: 'rechazo1', extension: '.com' }),
    );
    expect(envio.exito).toBe(false);
    expect(envio.causa).toBeTruthy();
  });

  it('registrar con datos inválidos es exito=false (no un 4xx)', async () => {
    const r = await w(api.registrarSolicitudDominio({ nombre: '-mal', extension: '.com' }));
    expect(r.exito).toBe(false);
  });

  it('con contingencia forzada responde 202 con enContingencia=true', async () => {
    localStorage.setItem('chibchaweb.simulado.falla', 'contingencia');
    const r = await w(api.registrarSolicitudDominio({ nombre: 'cafe', extension: '.com' }));
    expect(r).toMatchObject({ exito: true, enContingencia: true });
  });

  it('un empleado no puede usar los dominios (403)', async () => {
    TestBed.resetTestingModule();
    preparar('gestion');
    api = TestBed.inject(DominiosApi);
    expect(
      (await falla(w(api.validarSolicitud({ nombre: 'cafe', extension: '.com' })))).estado,
    ).toBe(403);
  });
});

describe('modo simulado · soporte (CU-SOP-01)', () => {
  let api: SoporteApi;
  beforeEach(() => {
    preparar('cliente');
    api = TestBed.inject(SoporteApi);
  });

  it('registrarTicket crea un ticket ABIERTO en el nivel 1 y devuelve el número en idGenerado', async () => {
    const r = await w(
      api.registrarTicket({ categoria: 'CORREO', descripcion: 'No llegan correos' }),
    );
    expect(r).toMatchObject({ exito: true, enContingencia: false });
    const num = r.idGenerado!;
    fijarUsuarioSimulado('soporte');
    const d = camposDeDetalle(
      (await w(TestBed.inject(ConsultasApi).consultarDetalle('TICKET', num))).detalleRegistro,
    );
    expect(d).toMatchObject({ categoria: 'CORREO', estado: 'ABIERTO', nivel: 'Soporte' });
    expect(d['reportante']).toContain('Steven');
    expect('sitio' in d).toBe(false);
  });

  it('validarTicket: errores "campo: mensaje" sin categoría o sin descripción', async () => {
    const v = await w(api.validarTicket({ categoria: 'CORREO', descripcion: '  ' }));
    expect(v.errores.map((e) => e.split(':')[0])).toEqual(['descripcion']);
    const ok = await w(api.validarTicket({ categoria: 'OTRA', descripcion: 'x' }));
    expect(ok.valido).toBe(true);
    const r = await w(api.registrarTicket({ categoria: 'CORREO', descripcion: '' }));
    expect(r.exito).toBe(false);
  });

  it('el cliente no puede ver la bandeja (403)', async () => {
    expect((await falla(w(api.consultarTicketsDiario('2026-11-01')))).estado).toBe(403);
  });
});

describe('modo simulado · bandeja de soporte (CU-SOP-02/03)', () => {
  let api: SoporteApi;
  let consultas: ConsultasApi;
  const hoy = () => {
    const h = new Date();
    return `${h.getFullYear()}-${String(h.getMonth() + 1).padStart(2, '0')}-${String(h.getDate()).padStart(2, '0')}`;
  };
  const ids = async (fecha = hoy()) =>
    filasDe(await w(api.consultarTicketsDiario(fecha))).map((f) => Number(f[0]));
  beforeEach(() => {
    preparar('soporte');
    api = TestBed.inject(SoporteApi);
    consultas = TestBed.inject(ConsultasApi);
  });

  it('RN-31: creados hoy más todos los abiertos o escalados, formato `id|categoria|nivel|estado|fechaCreacion`', async () => {
    const r = await w(api.consultarTicketsDiario(hoy()));
    expect(r.exito).toBe(true);
    const filas = filasDe(r);
    expect(filas[0].length).toBe(5);
    expect(filas.map((f) => f[0])).toEqual(['1042', '1041', '1038', '1035', '1029']);
    expect(filas[0].slice(1, 4)).toEqual(['RENDIMIENTO', 'Soporte', 'ABIERTO']);
  });

  it('una fecha con resueltos creados ese día los incluye; una fecha mal escrita es exito=false', async () => {
    const d = new Date();
    d.setDate(d.getDate() - 6);
    const dia = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    expect(await ids(dia)).toContain(1020);
    expect(await ids()).not.toContain(1020);
    const mala = await w(api.consultarTicketsDiario('2026-13-99'));
    expect(mala.exito).toBe(false);
    expect(mala.mensaje).toBeTruthy();
  });

  it('detalle con claves fijas (sin sitio), movimientos repetidos y 404 si no existe', async () => {
    const d = await w(consultas.consultarDetalle('TICKET', 1029));
    expect(d.detalleRegistro.map((l) => l.split(':')[0]).filter((k) => k !== 'movimiento')).toEqual(
      ['categoria', 'estado', 'nivel', 'reportante', 'fechaCreacion', 'descripcion'],
    );
    expect(valoresDe(d.detalleRegistro, 'movimiento').length).toBe(2);
    expect((await falla(w(consultas.consultarDetalle('TICKET', 9999)))).estado).toBe(404);
  });

  it('escalarTicket sube de nivel y deja un movimiento; exige observación (exito=false)', async () => {
    const sin = await w(api.escalarTicket(1042, '  '));
    expect(sin.exito).toBe(false);
    const r = await w(api.escalarTicket(1042, 'Revisar caché'));
    expect(r).toMatchObject({ exito: true });
    expect(r.mensaje).toContain('Gestión');
    const det = await w(consultas.consultarDetalle('TICKET', 1042));
    const c = camposDeDetalle(det.detalleRegistro);
    expect(c).toMatchObject({ estado: 'ESCALADO', nivel: 'Gestión' });
    expect(valoresDe(det.detalleRegistro, 'movimiento')[0]).toMatch(
      /\|ESCALADO\|Gestión\|Revisar caché$/,
    );
  });

  it('último nivel o ticket resuelto: escalar es exito=false con mensaje; resolver sí se puede', async () => {
    const ultimo = await w(api.escalarTicket(1029, 'Otra vez'));
    expect(ultimo).toMatchObject({ exito: false });
    expect(ultimo.mensaje).toContain('último nivel');
    expect((await w(api.marcarResuelto(1029, 'Resuelto'))).exito).toBe(true);
    const yaResuelto = await w(api.escalarTicket(1029, 'x'));
    expect(yaResuelto).toMatchObject({ exito: false });
    expect(yaResuelto.mensaje).toContain('resuelto');
  });

  it('un empleado de gestión no atiende tickets (403)', async () => {
    TestBed.resetTestingModule();
    preparar('gestion');
    api = TestBed.inject(SoporteApi);
    expect((await falla(w(api.marcarResuelto(1042, 'x')))).estado).toBe(403);
  });
});

describe('modo simulado · migración (CU-MIG-01, dos fases)', () => {
  let api: MigracionApi;
  beforeEach(() => {
    preparar('admin');
    api = TestBed.inject(MigracionApi);
  });

  it('simula (201) y el log trae válidos, inválidos y líneas "NIVEL|tipo|idLegado|mensaje"', async () => {
    const s = await w(api.simularMigracion());
    expect(s).toMatchObject({ exito: true });
    expect(s.registrosLeidos).toBeGreaterThan(0);
    const log = await w(api.generarLogSimulacion(s.idProceso));
    expect(log.registrosInvalidos).toBe(log.entradas.filter((e) => e.startsWith('ERROR|')).length);
    expect(log.registrosValidos + log.registrosInvalidos).toBe(s.registrosLeidos);
    expect(log.entradas.some((e) => e.startsWith('ADVERTENCIA|'))).toBe(true);
    expect(log.entradas[0].split('|').length).toBeGreaterThanOrEqual(4);
  });

  it('ejecutar una simulación da EJECUTADA y el reporte final; ejecutar otra vez no se puede (RN-33)', async () => {
    const s = await w(api.simularMigracion());
    const r = await w(api.ejecutarMigracion(s.idProceso));
    expect(r).toMatchObject({ exito: true, estado: 'EJECUTADA' });
    const rep = await w(api.generarReporteFinal(s.idProceso));
    expect(rep).toMatchObject({ idProceso: s.idProceso });
    expect(rep.clientesMigrados + rep.suscripcionesMigradas + rep.pagosMigrados).toBe(
      r.registrosMigrados,
    );
    expect(rep.fechaFin).toBeTruthy();
    expect((await w(api.ejecutarMigracion(s.idProceso))).exito).toBe(false);
  });

  it('si una escritura falla, el proceso queda REVERTIDA con causa y no hay reporte (RN-34)', async () => {
    localStorage.setItem('chibchaweb.simulado.falla', 'migracion');
    const s = await w(api.simularMigracion());
    const r = await w(api.ejecutarMigracion(s.idProceso));
    expect(r).toMatchObject({ exito: false, estado: 'REVERTIDA', registrosMigrados: 0 });
    expect(r.causa).toBeTruthy();
    expect((await w(api.generarLogSimulacion(s.idProceso))).entradas.at(-1)).toMatch(/^ERROR\|/);
    expect((await falla(w(api.generarReporteFinal(s.idProceso)))).estado).toBe(404);
  });

  it('cancelar deja CANCELADA y ya no se ejecuta; un proceso inexistente es 404', async () => {
    const s = await w(api.simularMigracion());
    expect((await w(api.cancelarMigracion(s.idProceso))).exito).toBe(true);
    expect((await w(api.ejecutarMigracion(s.idProceso))).exito).toBe(false);
    expect((await w(api.cancelarMigracion(s.idProceso))).exito).toBe(false);
    expect((await falla(w(api.generarLogSimulacion(999)))).estado).toBe(404);
  });

  it('sin la operación MIGRAR_DATOS es 403', async () => {
    TestBed.resetTestingModule();
    preparar('gestion');
    api = TestBed.inject(MigracionApi);
    expect((await falla(w(api.simularMigracion()))).estado).toBe(403);
  });
});

describe('modo simulado · contingencia (RT04)', () => {
  let api: ContingenciaApi;
  beforeEach(() => {
    preparar('admin');
    api = TestBed.inject(ContingenciaApi);
  });

  it('acepta los cuatro algoritmos; otro es exito=false', async () => {
    for (const n of ['AES', 'ChaCha20', 'Camellia', 'Twofish'] as const) {
      const r = await w(api.cambiarAlgoritmoCifrado(n));
      expect(r.exito).toBe(true);
      expect(r.mensaje).toContain(n);
    }
    const otro = await w(api.cambiarAlgoritmoCifrado('DES' as never));
    expect(otro.exito).toBe(false);
  });

  it('sincronizar dice cuántos eventos reinsertó y vacía el respaldo; con la base caída no lo vacía (RN-37)', async () => {
    const r = await w(api.sincronizarRespaldo());
    expect(r).toMatchObject({ exito: true });
    expect(r.mensaje).toContain('3 eventos');
    expect((await w(api.sincronizarRespaldo())).mensaje).toContain('No había eventos');

    localStorage.setItem('chibchaweb.simulado.falla', 'contingencia');
    const caida = await w(api.sincronizarRespaldo());
    expect(caida.exito).toBe(false);
  });

  it('solo con GESTIONAR_CONTINGENCIA (403 para gestión)', async () => {
    TestBed.resetTestingModule();
    preparar('gestion');
    api = TestBed.inject(ContingenciaApi);
    expect((await falla(w(api.sincronizarRespaldo()))).estado).toBe(403);
  });
});
