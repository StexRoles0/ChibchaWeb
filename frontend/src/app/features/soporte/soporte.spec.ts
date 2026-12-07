import { TestBed } from '@angular/core/testing';
import {
  ActivatedRoute,
  convertToParamMap,
  provideRouter,
  Router,
  UrlSegment,
} from '@angular/router';
import { of, throwError } from 'rxjs';
import { ConsultasApi } from '../../core/api/consultas.api';
import { ResultadoConsulta } from '../../core/api/dto';
import { SoporteApi } from '../../core/api/soporte.api';
import { USUARIOS_SIMULADOS } from '../../core/api/simulado/sesiones';
import { SesionStore } from '../../core/auth/sesion.store';
import { hoyIso } from '../../shared/formato';
import { Bandeja } from './bandeja';
import { ReportarNovedad } from './reportar';
import { SOPORTE_ROUTES, bandejaMatcher } from './soporte.routes';
import { aTicket, nivelSiguiente } from './ticket';

/** Deja correr las promesas del componente (cargas con firstValueFrom) y la detección de cambios. */
const asentar = async (f: { detectChanges(): void; whenStable(): Promise<unknown> }) => {
  f.detectChanges();
  await new Promise((r) => setTimeout(r));
  await f.whenStable();
};

const el = (f: { nativeElement: unknown }) => f.nativeElement as HTMLElement;
const escribir = (e: HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement, v: string) => {
  e.value = v;
  e.dispatchEvent(new Event(e instanceof HTMLSelectElement ? 'change' : 'input'));
};
const boton = (raiz: HTMLElement, texto: string) =>
  Array.from(raiz.querySelectorAll<HTMLButtonElement>('button')).find((b) =>
    b.textContent?.includes(texto),
  )!;

/** `consultarTicketsDiario`: `id|categoria|nivel|estado|fechaCreacion`. */
const LISTA: ResultadoConsulta = {
  exito: true,
  registros: [
    '1042|RENDIMIENTO|Soporte|ABIERTO|2026-11-16T09:14:00-05:00',
    '1038|BASE_DATOS|Gestión|ESCALADO|2026-11-15T16:05:00-05:00',
    '1029|OTRA|Desarrollo|ESCALADO|2026-11-12T14:00:00-05:00',
  ],
  detalleRegistro: [],
};

const detalle = (estado: string, nivel: string, extra: string[] = []): ResultadoConsulta => ({
  exito: true,
  registros: [],
  detalleRegistro: [
    'categoria: RENDIMIENTO',
    `estado: ${estado}`,
    `nivel: ${nivel}`,
    'reportante: Steven Navarro (cliente)',
    'fechaCreacion: 2026-11-16T09:14:00-05:00',
    'descripcion: El sitio tarda más de 10 segundos en cargar.',
    ...extra,
  ],
});

const ok = (mensaje: string) => of({ exito: true, mensaje, enContingencia: false });

describe('ticket.ts', () => {
  it('aTicket separa los movimientos repetidos y conserva "|" dentro de la observación', () => {
    const t = aTicket(
      5,
      detalle('ESCALADO', 'Gestión', [
        'movimiento: 2026-11-16 10:30|Ana Ruiz|ESCALADO|Gestión|Revisar a|b',
        'movimiento: 2026-11-16 11:00|Luis Pérez|ESCALADO|Desarrollo|Sigue',
      ]),
    );
    expect(t.estado).toBe('ESCALADO');
    expect(t.movimientos).toEqual([
      {
        fecha: '2026-11-16 10:30',
        responsable: 'Ana Ruiz',
        estado: 'ESCALADO',
        nivel: 'Gestión',
        observacion: 'Revisar a|b',
      },
      {
        fecha: '2026-11-16 11:00',
        responsable: 'Luis Pérez',
        estado: 'ESCALADO',
        nivel: 'Desarrollo',
        observacion: 'Sigue',
      },
    ]);
  });

  it('nivelSiguiente: Soporte → Gestión → Desarrollo → nada', () => {
    expect(nivelSiguiente('Soporte')).toBe('Gestión');
    expect(nivelSiguiente('Gestión')).toBe('Desarrollo');
    expect(nivelSiguiente('Desarrollo')).toBeNull();
    expect(nivelSiguiente('Otro')).toBeNull();
  });
});

describe('rutas de soporte (docs/ui.md)', () => {
  it('bandeja y detalle comparten un solo Route con la guarda ATENDER_TICKETS', () => {
    const r = SOPORTE_ROUTES.find((x) => x.matcher)!;
    expect(r.canActivate?.length).toBe(1);
    const seg = (...p: string[]) => p.map((x) => new UrlSegment(x, {}));
    expect(bandejaMatcher(seg('bandeja'))?.consumed.length).toBe(1);
    expect(bandejaMatcher(seg('tickets', '1042'))?.posParams?.['id'].path).toBe('1042');
    expect(bandejaMatcher(seg('tickets'))).toBeNull();
    expect(bandejaMatcher(seg('reportar'))).toBeNull();
    expect(SOPORTE_ROUTES.find((x) => x.path === 'reportar')?.canActivate?.length).toBe(1);
  });
});

describe('M-10 Reportar una novedad', () => {
  async function montar(usuario: typeof USUARIOS_SIMULADOS.cliente, soporte: Partial<SoporteApi>) {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: SoporteApi, useValue: soporte }],
    });
    TestBed.inject(SesionStore).establecer(usuario);
    const f = TestBed.createComponent(ReportarNovedad);
    await asentar(f);
    return f;
  }
  const valida = () => of({ valido: true, errores: [] });
  const enviar = async (f: Awaited<ReturnType<typeof montar>>) => {
    el(f).querySelector('form')!.dispatchEvent(new Event('submit'));
    await asentar(f);
  };

  it('pide categoría y descripción, sin sitio afectado (D-20) ni tabla Mis tickets (D-18)', async () => {
    const f = await montar(USUARIOS_SIMULADOS.cliente, {});
    expect(el(f).textContent).toContain('Reportar una novedad');
    expect(el(f).querySelector('#idSitio')).toBeNull();
    expect(el(f).textContent).not.toContain('Mis tickets');
    expect(el(f).querySelector('table')).toBeNull();
    expect(el(f).querySelector('.migas a')?.getAttribute('href')).toBe('/cliente');
  });

  it('un empleado vuelve a su inicio', async () => {
    const f = await montar(USUARIOS_SIMULADOS.gestion, {});
    expect(el(f).querySelector('.migas a')?.getAttribute('href')).toBe('/gestion');
  });

  it('exige la descripción; luego valida, registra y muestra el número del ticket', async () => {
    const validarTicket = vi.fn(valida);
    const registrarTicket = vi.fn(() =>
      of({ exito: true, mensaje: 'Registrado', idGenerado: 1043, enContingencia: false }),
    );
    const f = await montar(USUARIOS_SIMULADOS.cliente, { validarTicket, registrarTicket });
    await enviar(f);
    expect(el(f).querySelector('#descripcion-error')?.textContent).toContain('obligatorio');
    expect(registrarTicket).not.toHaveBeenCalled();
    escribir(el(f).querySelector<HTMLSelectElement>('#categoria')!, 'CORREO');
    escribir(el(f).querySelector<HTMLTextAreaElement>('#descripcion')!, ' No llegan correos ');
    await enviar(f);
    expect(validarTicket).toHaveBeenCalledWith({
      categoria: 'CORREO',
      descripcion: 'No llegan correos',
    });
    expect(registrarTicket).toHaveBeenCalledWith({
      categoria: 'CORREO',
      descripcion: 'No llegan correos',
    });
    expect(el(f).querySelector('.aviso.exito')?.textContent).toContain('#1043');
  });

  it('los errores de validarTicket salen bajo su campo y no se registra', async () => {
    const registrarTicket = vi.fn();
    const f = await montar(USUARIOS_SIMULADOS.cliente, {
      validarTicket: () => of({ valido: false, errores: ['descripcion: Describe el problema.'] }),
      registrarTicket,
    });
    escribir(el(f).querySelector<HTMLTextAreaElement>('#descripcion')!, 'Algo falla');
    await enviar(f);
    expect(el(f).querySelector('#descripcion-error')?.textContent).toContain(
      'Describe el problema',
    );
    expect(registrarTicket).not.toHaveBeenCalled();
  });

  it('exito=false muestra el mensaje; enContingencia avisa que la solicitud se recibió', async () => {
    const f = await montar(USUARIOS_SIMULADOS.cliente, {
      validarTicket: valida,
      registrarTicket: () =>
        of({ exito: false, mensaje: 'No se pudo registrar.', enContingencia: false }),
    });
    escribir(el(f).querySelector<HTMLTextAreaElement>('#descripcion')!, 'Algo falla');
    await enviar(f);
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('No se pudo registrar.');

    TestBed.resetTestingModule();
    const g = await montar(USUARIOS_SIMULADOS.cliente, {
      validarTicket: valida,
      registrarTicket: () =>
        of({
          exito: true,
          mensaje: 'Solicitud recibida; se confirmará en breve.',
          enContingencia: true,
        }),
    });
    escribir(el(g).querySelector<HTMLTextAreaElement>('#descripcion')!, 'Algo falla');
    await enviar(g);
    expect(el(g).querySelector('.aviso.contingencia')?.textContent).toContain('Solicitud recibida');
  });
});

describe('M-17 Bandeja de tickets', () => {
  async function montar(
    soporte: Partial<SoporteApi>,
    consultas: Partial<ConsultasApi> = {},
    id: string | null = null,
  ): Promise<{ f: ReturnType<typeof TestBed.createComponent<Bandeja>>; router: Router }> {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: SoporteApi, useValue: soporte },
        { provide: ConsultasApi, useValue: consultas },
        {
          provide: ActivatedRoute,
          useValue: { paramMap: of(convertToParamMap(id ? { id } : {})) },
        },
      ],
    });
    TestBed.inject(SesionStore).establecer(USUARIOS_SIMULADOS.soporte);
    const router = TestBed.inject(Router);
    vi.spyOn(router, 'navigate').mockResolvedValue(true);
    const f = TestBed.createComponent(Bandeja);
    await asentar(f);
    return { f, router };
  }
  const diarios = () => of(LISTA);

  it('pide la bandeja de hoy y la lista con tipo, nivel y estado; sin selección invita a elegir', async () => {
    const consultarTicketsDiario = vi.fn(diarios);
    const { f } = await montar({ consultarTicketsDiario });
    expect(consultarTicketsDiario).toHaveBeenCalledWith(hoyIso());
    expect(el(f).textContent).toContain('Tickets del día');
    expect(el(f).textContent).toContain('Creados hoy y abiertos de días anteriores');
    const filas = Array.from(el(f).querySelectorAll('tbody tr'));
    expect(filas.length).toBe(3);
    expect(filas[1].textContent).toMatch(/#1038.*Base de datos.*Gestión.*Escalado/);
    expect(el(f).textContent).toContain('Selecciona un ticket');
  });

  it('lista vacía, exito=false y error de carga con Reintentar', async () => {
    const { f } = await montar({
      consultarTicketsDiario: () => of({ exito: true, registros: [], detalleRegistro: [] }),
    });
    expect(el(f).textContent).toContain('No hay tickets para esta fecha.');

    const { f: h } = await montar({
      consultarTicketsDiario: () =>
        of({
          exito: false,
          mensaje: 'Los tickets no pudieron obtenerse.',
          registros: [],
          detalleRegistro: [],
        }),
    });
    expect(el(h).querySelector('.aviso.error')?.textContent).toContain('no pudieron obtenerse');

    let falla = true;
    const { f: g } = await montar({
      consultarTicketsDiario: () =>
        falla ? throwError(() => ({ mensaje: 'Sin conexión.' })) : of(LISTA),
    });
    expect(el(g).querySelector('.aviso.error')?.textContent).toContain('Sin conexión.');
    falla = false;
    boton(el(g), 'Reintentar').click();
    await asentar(g);
    expect(el(g).querySelectorAll('tbody tr').length).toBe(3);
  });

  it('cambiar la fecha vuelve a pedir la bandeja de ese día', async () => {
    const consultarTicketsDiario = vi.fn(diarios);
    const { f } = await montar({ consultarTicketsDiario });
    escribir(el(f).querySelector<HTMLInputElement>('#fecha')!, '2026-11-01');
    await asentar(f);
    expect(consultarTicketsDiario).toHaveBeenLastCalledWith('2026-11-01');
    expect(el(f).textContent).toContain('domingo 1 de noviembre de 2026');
  });

  it('elegir una fila navega a /soporte/tickets/:id', async () => {
    const { f, router } = await montar({ consultarTicketsDiario: diarios });
    (el(f).querySelectorAll('tbody tr')[1] as HTMLElement).click();
    expect(router.navigate).toHaveBeenCalledWith(['/soporte/tickets', 1038]);
  });

  it('con :id carga consultarDetalle(TICKET): datos, movimientos, observación y botón con el nivel siguiente', async () => {
    const consultarDetalle = vi.fn(() => of(detalle('ABIERTO', 'Soporte')));
    const { f } = await montar({ consultarTicketsDiario: diarios }, { consultarDetalle }, '1042');
    expect(consultarDetalle).toHaveBeenCalledWith('TICKET', 1042);
    const t = el(f).textContent!;
    expect(t).toContain('Ticket #1042');
    expect(t).toContain('Abierto · Nivel Soporte');
    expect(t).toContain('Steven Navarro (cliente)');
    expect(t).not.toContain('Sitio');
    expect(t).toContain('Aún no tiene movimientos.');
    expect(el(f).querySelector('label[for="observacion"]')?.textContent).toContain('Observación');
    expect(boton(el(f), 'Escalar a Gestión').disabled).toBe(false);
    expect(boton(el(f), 'Marcar resuelto').disabled).toBe(false);
    expect(el(f).querySelector('tr.seleccionada')?.textContent).toContain('#1042');
  });

  it('en el último nivel Escalar queda deshabilitado y se explica por qué', async () => {
    const d = detalle('ESCALADO', 'Desarrollo', [
      'movimiento: 2026-11-15 09:10|Gabriela Gestión|ESCALADO|Desarrollo|Caché saturada',
    ]);
    const { f } = await montar(
      { consultarTicketsDiario: diarios },
      { consultarDetalle: () => of(d) },
      '1029',
    );
    expect(boton(el(f), 'Escalar de nivel').disabled).toBe(true);
    expect(boton(el(f), 'Marcar resuelto').disabled).toBe(false);
    expect(el(f).textContent).toContain('último nivel de servicio');
    expect(el(f).querySelector('.movimientos')?.textContent).toContain('Caché saturada');
  });

  it('un ticket resuelto no ofrece acciones', async () => {
    const { f } = await montar(
      { consultarTicketsDiario: diarios },
      { consultarDetalle: () => of(detalle('RESUELTO', 'Soporte')) },
      '1020',
    );
    expect(el(f).textContent).toContain('ya está resuelto');
    expect(el(f).querySelector('#observacion')).toBeNull();
    expect(boton(el(f), 'Escalar')).toBeUndefined();
  });

  it('la observación es obligatoria: sin ella no se llama al servicio', async () => {
    const escalarTicket = vi.fn();
    const { f } = await montar(
      { consultarTicketsDiario: diarios, escalarTicket },
      { consultarDetalle: () => of(detalle('ABIERTO', 'Soporte')) },
      '1042',
    );
    boton(el(f), 'Escalar a Gestión').click();
    await asentar(f);
    expect(el(f).querySelector('#observacion-error')?.textContent).toContain('obligatorio');
    expect(escalarTicket).not.toHaveBeenCalled();
  });

  it('Escalar llama escalarTicket con la observación y refresca detalle y lista', async () => {
    const escalarTicket = vi.fn(() => ok('Ticket #1042 escalado a Gestión.'));
    const consultarTicketsDiario = vi.fn(diarios);
    const consultarDetalle = vi
      .fn()
      .mockReturnValueOnce(of(detalle('ABIERTO', 'Soporte')))
      .mockReturnValue(of(detalle('ESCALADO', 'Gestión')));
    const { f } = await montar(
      { consultarTicketsDiario, escalarTicket },
      { consultarDetalle },
      '1042',
    );
    escribir(el(f).querySelector<HTMLTextAreaElement>('#observacion')!, ' Revisar caché ');
    boton(el(f), 'Escalar a Gestión').click();
    await asentar(f);
    await asentar(f);
    expect(escalarTicket).toHaveBeenCalledWith(1042, 'Revisar caché');
    expect(consultarTicketsDiario).toHaveBeenCalledTimes(2);
    expect(consultarDetalle).toHaveBeenCalledTimes(2);
    expect(el(f).querySelector('.aviso.exito')?.textContent).toContain('escalado a Gestión');
    expect(el(f).textContent).toContain('Escalado · Nivel Gestión');
  });

  it('Marcar resuelto llama marcarResuelto', async () => {
    const marcarResuelto = vi.fn(() => ok('Ticket #1042 marcado como resuelto.'));
    const { f } = await montar(
      { consultarTicketsDiario: diarios, marcarResuelto },
      { consultarDetalle: () => of(detalle('ABIERTO', 'Soporte')) },
      '1042',
    );
    escribir(el(f).querySelector<HTMLTextAreaElement>('#observacion')!, 'Resuelto con reinicio');
    boton(el(f), 'Marcar resuelto').click();
    await asentar(f);
    expect(marcarResuelto).toHaveBeenCalledWith(1042, 'Resuelto con reinicio');
    expect(el(f).querySelector('.aviso.exito')?.textContent).toContain('marcado como resuelto');
  });

  it('exito=false: muestra el mensaje y vuelve a leer el ticket para ver su estado real', async () => {
    const escalarTicket = vi.fn(() =>
      of({ exito: false, mensaje: 'El ticket ya está resuelto.', enContingencia: false }),
    );
    const consultarDetalle = vi
      .fn()
      .mockReturnValueOnce(of(detalle('ABIERTO', 'Soporte')))
      .mockReturnValue(of(detalle('RESUELTO', 'Soporte')));
    const { f } = await montar(
      { consultarTicketsDiario: diarios, escalarTicket },
      { consultarDetalle },
      '1042',
    );
    escribir(el(f).querySelector<HTMLTextAreaElement>('#observacion')!, 'Escalar');
    boton(el(f), 'Escalar a Gestión').click();
    await asentar(f);
    await asentar(f);
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('ya está resuelto');
    expect(el(f).textContent).toContain('Resuelto · Nivel Soporte');
    expect(el(f).querySelector('#observacion')).toBeNull();
  });

  it('404 del detalle muestra el aviso; exito=false del detalle también', async () => {
    const { f } = await montar(
      { consultarTicketsDiario: diarios },
      {
        consultarDetalle: () =>
          throwError(() => ({
            estado: 404,
            codigo: 'NO_ENCONTRADO',
            mensaje: 'El ticket no existe.',
          })),
      },
      '9',
    );
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('El ticket no existe.');

    const { f: g } = await montar(
      { consultarTicketsDiario: diarios },
      {
        consultarDetalle: () =>
          of({
            exito: false,
            mensaje: 'No pudo obtenerse el ticket.',
            registros: [],
            detalleRegistro: [],
          }),
      },
      '9',
    );
    expect(el(g).querySelector('.aviso.error')?.textContent).toContain('No pudo obtenerse');
  });
});
