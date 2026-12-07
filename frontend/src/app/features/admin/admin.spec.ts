import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { ConsultasApi } from '../../core/api/consultas.api';
import { ContingenciaApi } from '../../core/api/contingencia.api';
import { LogSimulacion, ResultadoConsulta } from '../../core/api/dto';
import { MigracionApi } from '../../core/api/migracion.api';
import { USUARIOS_SIMULADOS } from '../../core/api/simulado/sesiones';
import { SesionStore } from '../../core/auth/sesion.store';
import { ADMIN_ROUTES } from './admin.routes';
import { Consultas } from './consultas';
import { Contingencia } from './contingencia';
import { InicioAdmin } from './inicio';
import { Migracion } from './migracion';
import { aEntrada, MigracionStore } from './migracion.store';

/** Deja correr las promesas del componente (cargas con firstValueFrom) y la detección de cambios. */
const asentar = async (f: { detectChanges(): void; whenStable(): Promise<unknown> }) => {
  f.detectChanges();
  await new Promise((r) => setTimeout(r));
  await f.whenStable();
};

const el = (f: { nativeElement: unknown }) => f.nativeElement as HTMLElement;
const boton = (raiz: HTMLElement, texto: string) =>
  Array.from(raiz.querySelectorAll<HTMLButtonElement>('button')).find((b) =>
    b.textContent?.includes(texto),
  )!;
const enDialogo = (raiz: HTMLElement, texto: string) =>
  Array.from(raiz.querySelectorAll<HTMLButtonElement>('[role="dialog"] button')).find((b) =>
    b.textContent?.includes(texto),
  )!;
const op = (o: object = {}) => of({ exito: true, mensaje: 'Hecho.', enContingencia: false, ...o });

const LOG: LogSimulacion = {
  registrosValidos: 3,
  registrosInvalidos: 2,
  entradas: [
    'INFO|CLIENTE|CL-0001|Registro válido',
    'ADVERTENCIA|CLIENTE|CL-0002|Sin teléfono',
    'ERROR|CLIENTE|CL-0003|Dirección: la línea es obligatoria',
    'INFO|HOSTING|HO-0001|Existe en el catálogo',
    'ERROR|PAGO|PG-0001|El monto no es válido',
  ],
};
const SIM = { idProceso: 4, exito: true, registrosLeidos: 5 };

describe('rutas de administración (docs/ui.md)', () => {
  it('M-16 pide CONSULTAR_REGISTROS y rol Administrador; M-18/M-19 MIGRAR_DATOS; M-20 GESTIONAR_CONTINGENCIA', () => {
    const hijos = ADMIN_ROUTES[0].children!;
    expect(hijos.map((r) => r.path)).toEqual(['', 'consultas', 'migracion', 'contingencia']);
    expect(hijos.find((r) => r.path === 'consultas')!.canActivate?.length).toBe(2);
    for (const r of hijos.filter((x) => x.path !== 'consultas')) {
      expect(r.canActivate?.length).toBe(1);
    }
    for (const r of hijos) {
      expect(r.loadComponent).toBeDefined();
      expect(r.data).toBeUndefined();
    }
  });
});

describe('M-18 Inicio del administrador', () => {
  function montar(usuario = USUARIOS_SIMULADOS.admin) {
    TestBed.configureTestingModule({ providers: [provideRouter([])] });
    TestBed.inject(SesionStore).establecer(usuario);
    return TestBed.createComponent(InicioAdmin);
  }

  it('enlaza consultas, migración y contingencia, sin inventar estados del sistema', async () => {
    const f = montar();
    await asentar(f);
    expect(el(f).textContent).toContain('Administración');
    expect(el(f).querySelector('a[href="/admin/consultas"]')).not.toBeNull();
    expect(el(f).querySelector('a[href="/admin/migracion"]')).not.toBeNull();
    expect(el(f).querySelector('a[href="/admin/contingencia"]')).not.toBeNull();
    expect(el(f).textContent).not.toContain('Eventos en respaldo');
    expect(el(f).textContent).not.toContain('Última migración');
  });

  it('solo muestra los atajos que la sesión puede usar', async () => {
    const f = montar({ ...USUARIOS_SIMULADOS.admin!, operaciones: ['MIGRAR_DATOS'] });
    await asentar(f);
    expect(el(f).querySelector('a[href="/admin/contingencia"]')).toBeNull();
    expect(el(f).querySelector('a[href="/admin/consultas"]')).toBeNull();
    expect(el(f).querySelector('a[href="/admin/migracion"]')).not.toBeNull();
  });
});

describe('M-16 Consultas', () => {
  const CLIENTES: ResultadoConsulta = {
    exito: true,
    registros: [
      '1|Steven Navarro|steven@correo.co|true',
      '12|Hostal Iza|reservas@hostaliza.co|true',
      '13|Diego Camargo|dcamargo@correo.com|false',
    ],
    detalleRegistro: [],
  };
  const EMPLEADOS: ResultadoConsulta = {
    exito: true,
    registros: ['1|Gabriela Gestión|E-1001|Gestión|true'],
    detalleRegistro: [],
  };
  const DET_CLI: ResultadoConsulta = {
    exito: true,
    registros: [],
    detalleRegistro: [
      'nombre: Steven Navarro',
      'correo: steven@correo.co',
      'telefono: 300 412 5587',
      'residencia: Calle 24 # 7-31, Sogamoso',
      'facturacion: Calle 24 # 7-31, Sogamoso',
      'tarjeta: VISA •••• 1111',
      'sitio: cafedeboyaca.chibchaweb.co',
      'plataforma: UNIX',
      'paquete: Chibcha-Platino',
      'plan: Anual',
      'estadoSuscripcion: ACTIVA',
      'fechaCorte: 2027-09-14',
      'distribuidor: ',
      'activo: true',
    ],
  };

  function montar(con: Partial<ConsultasApi>, tipo?: string) {
    const params = new BehaviorSubject(convertToParamMap(tipo ? { tipo } : {}));
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: ConsultasApi, useValue: con },
        {
          provide: ActivatedRoute,
          useValue: { queryParamMap: params, snapshot: { queryParamMap: params.value } },
        },
      ],
    });
    TestBed.inject(SesionStore).establecer(USUARIOS_SIMULADOS.admin);
    const nav = vi.spyOn(TestBed.inject(Router), 'navigate').mockImplementation(async (_c, ex) => {
      params.next(convertToParamMap(ex?.queryParams ?? {}));
      return true;
    });
    return { f: TestBed.createComponent(Consultas), nav };
  }

  it('el selector ofrece Clientes, Empleados y Distribuidores y pide el listado del tipo', async () => {
    const consultarListado = vi.fn(() => of(CLIENTES));
    const { f } = montar({ consultarListado });
    await asentar(f);
    expect(
      Array.from(el(f).querySelectorAll('.selector button')).map((b) => b.textContent!.trim()),
    ).toEqual(['Clientes', 'Empleados', 'Distribuidores']);
    expect(consultarListado).toHaveBeenCalledWith('CLIENTE');
    expect(el(f).textContent).toContain('Mostrando 3 registros');
    expect(el(f).querySelector('.selector button.activo')?.textContent).toContain('Clientes');
    expect(Array.from(el(f).querySelectorAll('.etiqueta')).map((e) => e.textContent)).toEqual([
      'Activo',
      'Activo',
      'Inactivo',
    ]);
  });

  it('cambiar el tipo pide el otro listado (?tipo=EMPLEADO) y cambia las columnas', async () => {
    const consultarListado = vi.fn((t: string) =>
      t === 'EMPLEADO' ? of(EMPLEADOS) : of(CLIENTES),
    );
    const { f, nav } = montar({ consultarListado: consultarListado as never });
    await asentar(f);
    boton(el(f), 'Empleados').click();
    await asentar(f);
    await asentar(f);
    expect(nav).toHaveBeenCalled();
    expect(consultarListado).toHaveBeenLastCalledWith('EMPLEADO');
    expect(el(f).textContent).toContain('Gabriela Gestión');
    expect(Array.from(el(f).querySelectorAll('th')).map((h) => h.textContent!.trim())).toContain(
      'Documento',
    );
  });

  it('la búsqueda es local sobre el listado', async () => {
    const consultarListado = vi.fn(() => of(CLIENTES));
    const { f } = montar({ consultarListado });
    await asentar(f);
    const buscar = el(f).querySelector<HTMLInputElement>('#buscar')!;
    buscar.value = 'iza';
    buscar.dispatchEvent(new Event('input'));
    await asentar(f);
    expect(consultarListado).toHaveBeenCalledTimes(1);
    expect(el(f).textContent).toContain('Mostrando 1 registro');
    expect(el(f).textContent).toContain('Hostal Iza');
    buscar.value = 'zzz';
    buscar.dispatchEvent(new Event('input'));
    await asentar(f);
    expect(el(f).textContent).toContain('Ningún cliente coincide con la búsqueda.');
  });

  it('"Ver detalle" abre el panel con consultarDetalle(tipo, id) y se cierra', async () => {
    const consultarDetalle = vi.fn(() => of(DET_CLI));
    const { f } = montar({ consultarListado: () => of(CLIENTES), consultarDetalle });
    await asentar(f);
    expect(el(f).querySelector('aside')).toBeNull();
    boton(el(f), 'Ver detalle').click();
    await asentar(f);
    expect(consultarDetalle).toHaveBeenCalledWith('CLIENTE', 1);
    const panel = el(f).querySelector('aside')!;
    expect(panel.textContent).toContain('cafedeboyaca.chibchaweb.co');
    expect(panel.textContent).toContain('Unix');
    expect(panel.textContent).toContain('14 sep 2027');
    expect(panel.textContent).toContain('VISA •••• 1111');
    boton(panel as HTMLElement, 'Cerrar').click();
    await asentar(f);
    expect(el(f).querySelector('aside')).toBeNull();
  });

  it('exito=false del listado y 404 del detalle se muestran', async () => {
    const { f } = montar({
      consultarListado: () =>
        of({
          exito: false,
          mensaje: 'El listado no pudo obtenerse.',
          registros: [],
          detalleRegistro: [],
        }),
    });
    await asentar(f);
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('no pudo obtenerse');

    TestBed.resetTestingModule();
    const { f: g } = montar({
      consultarListado: () => of(CLIENTES),
      consultarDetalle: () =>
        throwError(() => ({ estado: 404, codigo: 'NO_ENCONTRADO', mensaje: 'x' })),
    });
    await asentar(g);
    boton(el(g), 'Ver detalle').click();
    await asentar(g);
    expect(el(g).querySelector('aside .aviso.error')?.textContent).toContain('ya no existe');
  });
});

describe('MigracionStore', () => {
  it('aEntrada separa nivel, tipo, id y mensaje (que puede traer "|")', () => {
    expect(aEntrada('error|pago|PG-1|a|b')).toEqual({
      nivel: 'ERROR',
      tipo: 'PAGO',
      idLegado: 'PG-1',
      mensaje: 'a|b',
    });
  });

  it('simula, genera el log y resume por tipo: válidos (no ERROR) sobre leídos', async () => {
    TestBed.configureTestingModule({
      providers: [
        MigracionStore,
        {
          provide: MigracionApi,
          useValue: { simularMigracion: () => of(SIM), generarLogSimulacion: () => of(LOG) },
        },
      ],
    });
    const s = TestBed.inject(MigracionStore);
    await s.simular();
    expect(s.proceso()).toMatchObject({ id: 4, estado: 'SIMULADA', validos: 3, invalidos: 2 });
    expect(s.resumen().map((r) => [r.titulo, r.validos, r.leidos])).toEqual([
      ['Clientes', 2, 3],
      ['Registros de hosting', 1, 1],
      ['Historial de pagos', 0, 1],
    ]);
    expect(s.puedeEjecutar()).toBe(true);
  });
});

describe('M-19 Migración', () => {
  function montar(api: Partial<MigracionApi>) {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), MigracionStore, { provide: MigracionApi, useValue: api }],
    });
    TestBed.inject(SesionStore).establecer(USUARIOS_SIMULADOS.admin);
    return TestBed.createComponent(Migracion);
  }
  const base = { simularMigracion: () => of(SIM), generarLogSimulacion: () => of(LOG) };

  it('al inicio solo ofrece simular y no hay forma de ejecutar', async () => {
    const f = montar({});
    await asentar(f);
    expect(el(f).textContent).toContain('Migración de datos legados');
    expect(el(f).textContent).toContain('Aún no hay una simulación');
    expect(boton(el(f), 'Ejecutar simulación')).toBeDefined();
    expect(boton(el(f), 'Ejecutar migración real')).toBeUndefined();
  });

  it('tras simular muestra pasos, tarjetas, log con nivel y habilita Ejecutar y Cancelar', async () => {
    const f = montar(base);
    await asentar(f);
    boton(el(f), 'Ejecutar simulación').click();
    await asentar(f);
    expect(el(f).textContent).toContain('1 · Simulación completada');
    expect(el(f).textContent).toContain('2 / 3');
    expect(el(f).textContent).toContain('válidos / leídos');
    const filas = Array.from(el(f).querySelectorAll('.log tbody tr'));
    expect(filas.map((r) => r.className)).toEqual([
      'info',
      'advertencia',
      'error',
      'info',
      'error',
    ]);
    expect(boton(el(f), 'Ejecutar migración real').disabled).toBe(false);
    expect(boton(el(f), 'Cancelar migración').disabled).toBe(false);
    expect(boton(el(f), 'Ejecutar simulación de nuevo')).toBeDefined();
  });

  async function simulada(api: Partial<MigracionApi>) {
    const f = montar({ ...base, ...api });
    await asentar(f);
    boton(el(f), 'Ejecutar simulación').click();
    await asentar(f);
    return f;
  }

  it('si la simulación no pudo leer el sistema legado, lo avisa y no habilita nada', async () => {
    const f = montar({
      simularMigracion: () => of({ idProceso: 0, exito: false, registrosLeidos: 0 }),
    });
    await asentar(f);
    boton(el(f), 'Ejecutar simulación').click();
    await asentar(f);
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('sistema legado');
    expect(boton(el(f), 'Ejecutar migración real')).toBeUndefined();
  });

  it('ejecutar pide confirmación; EJECUTADA muestra el reporte final y deshabilita los botones', async () => {
    const ejecutarMigracion = vi.fn(() =>
      of({ exito: true, estado: 'EJECUTADA' as const, registrosMigrados: 3 }),
    );
    const generarReporteFinal = vi.fn(() =>
      of({
        idProceso: 4,
        clientesMigrados: 2,
        suscripcionesMigradas: 1,
        pagosMigrados: 0,
        fechaFin: '2026-12-07T10:00:00-05:00',
      }),
    );
    const f = await simulada({ ejecutarMigracion, generarReporteFinal });
    boton(el(f), 'Ejecutar migración real').click();
    await asentar(f);
    expect(ejecutarMigracion).not.toHaveBeenCalled();
    expect(el(f).querySelector('[role="dialog"]')).not.toBeNull();
    enDialogo(el(f), 'Ejecutar migración').click();
    await asentar(f);
    await asentar(f);
    expect(ejecutarMigracion).toHaveBeenCalledWith(4);
    expect(generarReporteFinal).toHaveBeenCalledWith(4);
    expect(el(f).querySelector('[role="dialog"]')).toBeNull();
    const aviso = el(f).querySelector('.aviso.exito')!.textContent!;
    expect(aviso).toContain('Migración ejecutada');
    expect(aviso).toContain('Clientes migrados: 2');
    expect(el(f).textContent).toContain('3 · Ejecución real completada');
    expect(boton(el(f), 'Ejecutar migración real').disabled).toBe(true);
  });

  it('REVERTIDA muestra la causa y el log de errores, y permite simular de nuevo', async () => {
    const f = await simulada({
      ejecutarMigracion: () =>
        of({
          exito: false,
          estado: 'REVERTIDA' as const,
          registrosMigrados: 0,
          causa: 'Un correo ya existe.',
        }),
      generarLogSimulacion: vi
        .fn()
        .mockReturnValueOnce(of(LOG))
        .mockReturnValue(
          of({ ...LOG, entradas: [...LOG.entradas, 'ERROR|MIGRACION|-|Un correo ya existe.'] }),
        ),
    });
    boton(el(f), 'Ejecutar migración real').click();
    await asentar(f);
    enDialogo(el(f), 'Ejecutar migración').click();
    await asentar(f);
    await asentar(f);
    const aviso = el(f).querySelector('.aviso.error')!.textContent!;
    expect(aviso).toContain('revertida');
    expect(aviso).toContain('Un correo ya existe.');
    expect(el(f).textContent).toContain('3 · Ejecución revertida');
    expect(el(f).querySelectorAll('.log tbody tr').length).toBe(6);
    expect(boton(el(f), 'Ejecutar simulación de nuevo').disabled).toBe(false);
  });

  it('cancelar con confirmación deja CANCELADA y conserva el log', async () => {
    const cancelarMigracion = vi.fn(() =>
      op({ mensaje: 'Migración cancelada; el log se conserva.' }),
    );
    const f = await simulada({ cancelarMigracion });
    boton(el(f), 'Cancelar migración').click();
    await asentar(f);
    // El diálogo trae su propio botón "Cancelar migración" (peligro).
    enDialogo(el(f), 'Cancelar migración').click();
    await asentar(f);
    await asentar(f);
    expect(cancelarMigracion).toHaveBeenCalledWith(4);
    expect(el(f).querySelector('.aviso.advertencia')?.textContent).toContain('cancelada');
    expect(boton(el(f), 'Ejecutar migración real').disabled).toBe(true);
    expect(el(f).querySelectorAll('.log tbody tr').length).toBe(5);
  });

  it('un error al ejecutar muestra el mensaje y no cambia el proceso', async () => {
    const f = await simulada({
      ejecutarMigracion: () =>
        of({
          exito: false,
          estado: 'CANCELADA' as const,
          registrosMigrados: 0,
          causa: 'No se puede ejecutar.',
        }),
    });
    boton(el(f), 'Ejecutar migración real').click();
    await asentar(f);
    enDialogo(el(f), 'Ejecutar migración').click();
    await asentar(f);
    await asentar(f);
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('No se puede ejecutar.');
    expect(boton(el(f), 'Ejecutar migración real').disabled).toBe(false);
  });

  it('un error HTTP al simular se ve como aviso', async () => {
    const f = montar({
      simularMigracion: () => throwError(() => ({ estado: 403, mensaje: 'No tienes permiso.' })),
    });
    await asentar(f);
    boton(el(f), 'Ejecutar simulación').click();
    await asentar(f);
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('No tienes permiso.');
  });
});

describe('M-20 Contingencia', () => {
  async function montar(api: Partial<ContingenciaApi>) {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: ContingenciaApi, useValue: api }],
    });
    const f = TestBed.createComponent(Contingencia);
    await asentar(f);
    return f;
  }

  it('muestra los cuatro algoritmos (AES elegido), el aviso de re-cifrado y no lista pendientes', async () => {
    const f = await montar({});
    expect(el(f).textContent).toContain('Contingencia de base de datos');
    expect(el(f).textContent).toContain('se vuelven a cifrar con el nuevo algoritmo');
    const radios = Array.from(el(f).querySelectorAll<HTMLInputElement>('input[type="radio"]'));
    expect(radios.map((r) => r.value)).toEqual(['AES', 'ChaCha20', 'Camellia', 'Twofish']);
    expect(radios.find((r) => r.checked)?.value).toBe('AES');
    expect(el(f).querySelector('table')).toBeNull();
    expect(boton(el(f), 'Sincronizar respaldo')).toBeDefined();
  });

  it('Aplicar manda el algoritmo elegido y muestra el mensaje', async () => {
    const cambiarAlgoritmoCifrado = vi.fn(() =>
      op({ mensaje: 'Algoritmo aplicado: Twofish. Los pendientes se volvieron a cifrar.' }),
    );
    const f = await montar({ cambiarAlgoritmoCifrado });
    el(f).querySelector<HTMLInputElement>('input[value="Twofish"]')!.click();
    await asentar(f);
    boton(el(f), 'Aplicar algoritmo').click();
    await asentar(f);
    expect(cambiarAlgoritmoCifrado).toHaveBeenCalledWith('Twofish');
    expect(el(f).querySelector('.aviso.exito')?.textContent).toContain('Twofish');
  });

  it('exito=false al aplicar el algoritmo se muestra como error', async () => {
    const f = await montar({
      cambiarAlgoritmoCifrado: () =>
        op({ exito: false, mensaje: 'El algoritmo no está admitido.' }),
    });
    boton(el(f), 'Aplicar algoritmo').click();
    await asentar(f);
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('no está admitido');
  });

  it('Sincronizar muestra el mensaje con cuántos eventos reinsertó', async () => {
    const sincronizarRespaldo = vi.fn(() => op({ mensaje: 'Se sincronizaron 2 eventos.' }));
    const f = await montar({ sincronizarRespaldo });
    boton(el(f), 'Sincronizar respaldo').click();
    await asentar(f);
    expect(sincronizarRespaldo).toHaveBeenCalled();
    expect(el(f).querySelector('.aviso.exito')?.textContent).toContain(
      'Se sincronizaron 2 eventos',
    );
  });

  it('exito=false al sincronizar (la base sigue caída) se muestra como advertencia', async () => {
    const f = await montar({
      sincronizarRespaldo: () =>
        op({ exito: false, mensaje: 'La base de datos sigue sin responder.' }),
    });
    boton(el(f), 'Sincronizar respaldo').click();
    await asentar(f);
    expect(el(f).querySelector('.aviso.advertencia')?.textContent).toContain('sigue sin responder');
  });

  it('un error HTTP al sincronizar se ve como error', async () => {
    const f = await montar({
      sincronizarRespaldo: () =>
        throwError(() => ({ estado: 503, mensaje: 'Servicio no disponible.' })),
    });
    boton(el(f), 'Sincronizar respaldo').click();
    await asentar(f);
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('Servicio no disponible.');
  });
});
