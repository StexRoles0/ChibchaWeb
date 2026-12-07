import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { of, throwError } from 'rxjs';
import { ConsultasApi } from '../../core/api/consultas.api';
import { DistribuidoresApi } from '../../core/api/distribuidores.api';
import { ResultadoConsulta, ResultadoOperacion } from '../../core/api/dto';
import { EmpleadosApi } from '../../core/api/empleados.api';
import { USUARIOS_SIMULADOS } from '../../core/api/simulado/sesiones';
import { SesionStore } from '../../core/auth/sesion.store';
import { DetallePersonal } from './detalle';
import { FormularioPersonal } from './formulario';
import { InicioGestion } from './inicio';
import { ListadoPersonal } from './listado';
import { GESTION_ROUTES } from './gestion.routes';

/** Deja correr las promesas del componente (cargas con firstValueFrom) y la detección de cambios. */
const asentar = async (f: { detectChanges(): void; whenStable(): Promise<unknown> }) => {
  f.detectChanges();
  await new Promise((r) => setTimeout(r));
  await f.whenStable();
};

const lista = (...registros: string[]): ResultadoConsulta => ({
  exito: true,
  registros,
  detalleRegistro: [],
});
const detalle = (...lineas: string[]): ResultadoConsulta => ({
  exito: true,
  registros: [],
  detalleRegistro: lineas,
});

/** `consultarListado(EMPLEADO)`: `id|nombre|documento|rol|activo` */
const EMPLEADOS = lista('1|Ana Gómez|1001|Soporte|true', '2|Sara Díaz|1003|Soporte|false');
/** `consultarListado(DISTRIBUIDOR)`: `id|nombre|codigo|categoria|referidos|activo` */
const DISTRIBUIDORES = lista(
  '10|Andes Digital SAS|DIS-ANDES1|Premium|128|true',
  '11|Carlos Mesa|DIS-CME017|Básica|64|true',
  '13|Lucía Torres|DIS-LTO008|Básica|0|false',
);
const ROLES = lista('1|Gestión', '2|Soporte');
const DET_EMP = detalle(
  'nombre: Jorge Suárez Ramírez',
  'documento: 1000000007',
  'correo: jorge@chibchaweb.com',
  'telefono: 311 222 3344',
  'idCargo: 2',
  'cargo: Soporte',
  'activo: true',
  'fechaRegistro: 2026-03-02',
);
const DET_DIS = detalle(
  'nombre: Andes Digital SAS',
  'documento: 900123456',
  'correo: contacto@andesdigital.co',
  'telefono: 6015556677',
  'codigo: DIS-ANDES1',
  'categoria: Premium',
  'referidos: 128',
  'fechaProximaLiquidacion: 2026-12-01',
  'activo: true',
);

const valida = () => of({ valido: true, errores: [] });
const op = (o: Partial<ResultadoOperacion> = {}) =>
  of({ exito: true, mensaje: 'Hecho.', enContingencia: false, ...o });

const el = (f: { nativeElement: unknown }) => f.nativeElement as HTMLElement;
const esperar = (ms = 0) => new Promise((r) => setTimeout(r, ms));
const escribir = (input: HTMLInputElement | HTMLSelectElement, valor: string) => {
  input.value = valor;
  input.dispatchEvent(new Event(input instanceof HTMLSelectElement ? 'change' : 'input'));
};
const boton = (raiz: HTMLElement, texto: string) =>
  Array.from(raiz.querySelectorAll<HTMLButtonElement>('button')).find((b) =>
    b.textContent?.includes(texto),
  )!;

function montar(
  datos: { tipo?: string } | null,
  apis: {
    emp?: Partial<EmpleadosApi>;
    dis?: Partial<DistribuidoresApi>;
    con?: Partial<ConsultasApi>;
  } = {},
  params: Record<string, string> = {},
  usuario = USUARIOS_SIMULADOS.gestion,
) {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: EmpleadosApi, useValue: apis.emp ?? {} },
      { provide: DistribuidoresApi, useValue: apis.dis ?? {} },
      { provide: ConsultasApi, useValue: apis.con ?? {} },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { data: datos ?? {}, paramMap: convertToParamMap(params) } },
      },
    ],
  });
  TestBed.inject(SesionStore).establecer(usuario);
}

describe('rutas de gestión (docs/ui.md)', () => {
  const ruta = (p: string) => GESTION_ROUTES.find((r) => r.path === p)!;

  it('todas las rutas M-11 a M-15 tienen guarda; M-16 ya no está en gestión', () => {
    for (const r of GESTION_ROUTES) expect(r.canActivate?.length).toBe(1);
    expect(GESTION_ROUTES.find((r) => r.path === 'clientes')).toBeUndefined();
    expect(ruta('empleados/nuevo').path).toBe('empleados/nuevo');
    const paths = GESTION_ROUTES.map((r) => r.path);
    expect(paths.indexOf('empleados/nuevo')).toBeLessThan(paths.indexOf('empleados/:id'));
    expect(paths.indexOf('distribuidores/nuevo')).toBeLessThan(paths.indexOf('distribuidores/:id'));
  });
});

describe('M-11 Inicio de gestión', () => {
  it('cuenta empleados y distribuidores activos, con las categorías, y enlaza las secciones', async () => {
    montar(null, {
      con: {
        consultarListado: ((t: string) =>
          t === 'EMPLEADO' ? of(EMPLEADOS) : of(DISTRIBUIDORES)) as never,
      },
    });
    const f = TestBed.createComponent(InicioGestion);
    await asentar(f);
    const t = el(f).textContent!;
    expect(t).toContain('Panel de gestión');
    const cifras = Array.from(el(f).querySelectorAll('.cifra')).map((c) => c.textContent!.trim());
    expect(cifras).toEqual(['1', '2']);
    expect(t).toContain('1 Premium · 1 Básicos');
    expect(el(f).querySelector('a[href="/gestion/empleados"]')).not.toBeNull();
    expect(el(f).querySelector('a[href="/gestion/distribuidores"]')).not.toBeNull();
    expect(el(f).querySelector('a[href="/soporte/reportar"]')).not.toBeNull();
    expect(el(f).querySelector('a[href="/gestion/clientes"]')).toBeNull();
  });

  it('si un listado falla (exito=false), esa tarjeta muestra un guion y la otra sigue', async () => {
    montar(null, {
      con: {
        consultarListado: ((t: string) =>
          t === 'EMPLEADO'
            ? of({ exito: false, mensaje: 'x', registros: [], detalleRegistro: [] })
            : of(DISTRIBUIDORES)) as never,
      },
    });
    const f = TestBed.createComponent(InicioGestion);
    await asentar(f);
    expect(Array.from(el(f).querySelectorAll('.cifra')).map((c) => c.textContent!.trim())).toEqual([
      '—',
      '2',
    ]);
  });

  it('no consulta ni muestra lo que la sesión no puede usar', async () => {
    const consultarListado = vi.fn(() => of(EMPLEADOS));
    montar(
      null,
      { con: { consultarListado } },
      {},
      { ...USUARIOS_SIMULADOS.gestion!, operaciones: ['GESTIONAR_EMPLEADOS'] },
    );
    const f = TestBed.createComponent(InicioGestion);
    await asentar(f);
    expect(consultarListado).toHaveBeenCalledTimes(1);
    expect(el(f).querySelectorAll('.cifra').length).toBe(1);
  });
});

describe('M-12 Empleados / M-15 Distribuidores', () => {
  it('M-12 lista con estado en texto, acciones Ver · Editar · Eliminar y conteo', async () => {
    montar({ tipo: 'empleado' }, { con: { consultarListado: () => of(EMPLEADOS) } });
    const f = TestBed.createComponent(ListadoPersonal);
    await asentar(f);
    const t = el(f).textContent!;
    expect(t).toContain('Ana Gómez');
    expect(t).toContain('Mostrando 2 registros');
    expect(el(f).querySelector('a[href="/gestion/empleados/nuevo"]')?.textContent).toContain(
      'Crear empleado',
    );
    expect(el(f).querySelector('a[href="/gestion/empleados/1/editar"]')).not.toBeNull();
    expect(Array.from(el(f).querySelectorAll('.etiqueta')).map((e) => e.textContent)).toEqual([
      'Activo',
      'Inactivo',
    ]);
    // un registro ya dado de baja no se puede eliminar de nuevo
    expect(
      Array.from(el(f).querySelectorAll<HTMLButtonElement>('.peligro')).map((b) => b.disabled),
    ).toEqual([false, true]);
  });

  it('M-15 pide DISTRIBUIDOR y muestra la columna Categoría (Básica / Premium)', async () => {
    const consultarListado = vi.fn(() => of(DISTRIBUIDORES));
    montar({ tipo: 'distribuidor' }, { con: { consultarListado } });
    const f = TestBed.createComponent(ListadoPersonal);
    await asentar(f);
    expect(consultarListado).toHaveBeenCalledWith('DISTRIBUIDOR');
    expect(el(f).querySelector('h1')?.textContent).toBe('Distribuidores');
    expect(el(f).querySelector('a[href="/gestion/distribuidores/nuevo"]')).not.toBeNull();
    const cabeceras = Array.from(el(f).querySelectorAll('th')).map((h) => h.textContent!.trim());
    expect(cabeceras).toContain('Categoría');
    expect(cabeceras).toContain('Referidos');
    const filas = Array.from(el(f).querySelectorAll('tbody tr')).map((r) =>
      r.textContent!.replace(/\s+/g, ' '),
    );
    expect(filas[0]).toContain('DIS-ANDES1 128 Premium');
    expect(filas[1]).toContain('DIS-CME017 64 Básica');
    expect(el(f).textContent).toContain('Mostrando 3 registros');
  });

  it('la búsqueda es local: no vuelve a pedir el listado y filtra por nombre', async () => {
    const consultarListado = vi.fn(() => of(EMPLEADOS));
    montar({ tipo: 'empleado' }, { con: { consultarListado } });
    const f = TestBed.createComponent(ListadoPersonal);
    await asentar(f);
    escribir(el(f).querySelector<HTMLInputElement>('#buscar')!, 'sara');
    await asentar(f);
    expect(consultarListado).toHaveBeenCalledTimes(1);
    expect(el(f).textContent).toContain('Mostrando 1 registro');
    expect(el(f).textContent).toContain('Sara Díaz');
    expect(el(f).textContent).not.toContain('Ana Gómez');
    escribir(el(f).querySelector<HTMLInputElement>('#buscar')!, 'zzz');
    await asentar(f);
    expect(el(f).textContent).toContain('Ningún empleado coincide con la búsqueda.');
  });

  it('lista vacía muestra su estado', async () => {
    montar({ tipo: 'empleado' }, { con: { consultarListado: () => of(lista()) } });
    const f = TestBed.createComponent(ListadoPersonal);
    await asentar(f);
    expect(el(f).textContent).toContain('Aún no hay empleados registrados.');
  });

  it('exito=false y error de carga: aviso con Reintentar', async () => {
    let falla = true;
    const consultarListado = vi.fn(() =>
      falla
        ? of({
            exito: false,
            mensaje: 'El listado no pudo obtenerse.',
            registros: [],
            detalleRegistro: [],
          })
        : of(EMPLEADOS),
    );
    montar({ tipo: 'empleado' }, { con: { consultarListado } });
    const f = TestBed.createComponent(ListadoPersonal);
    await asentar(f);
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('no pudo obtenerse');
    falla = false;
    boton(el(f), 'Reintentar').click();
    await asentar(f);
    expect(el(f).textContent).toContain('Ana Gómez');
    expect(el(f).querySelector('.aviso.error')).toBeNull();
  });

  it('eliminar: pide confirmación, llama eliminarEmpleado, avisa y recarga; cancelar no elimina', async () => {
    const eliminarEmpleado = vi.fn(() => op());
    const consultarListado = vi.fn(() => of(EMPLEADOS));
    montar({ tipo: 'empleado' }, { con: { consultarListado }, emp: { eliminarEmpleado } });
    const f = TestBed.createComponent(ListadoPersonal);
    await asentar(f);
    el(f).querySelector<HTMLButtonElement>('.peligro')!.click();
    await asentar(f);
    const dialogo = el(f).querySelector<HTMLElement>('[role="dialog"]')!;
    expect(dialogo.textContent).toContain('Ana Gómez');
    expect(dialogo.textContent).toContain('La baja es lógica');
    boton(dialogo, 'Cancelar').click();
    await asentar(f);
    expect(eliminarEmpleado).not.toHaveBeenCalled();
    expect(el(f).querySelector('[role="dialog"]')).toBeNull();

    el(f).querySelector<HTMLButtonElement>('.peligro')!.click();
    await asentar(f);
    boton(el(f).querySelector<HTMLElement>('[role="dialog"]')!, 'Dar de baja').click();
    await asentar(f);
    expect(eliminarEmpleado).toHaveBeenCalledWith(1);
    expect(consultarListado).toHaveBeenCalledTimes(2);
    expect(el(f).querySelector('.aviso.exito')?.textContent).toContain(
      'Se dio de baja a Ana Gómez',
    );
    expect(el(f).querySelector('[role="dialog"]')).toBeNull();
  });

  it('eliminar distribuidor usa eliminarDistribuidor', async () => {
    const eliminarDistribuidor = vi.fn(() => op());
    montar(
      { tipo: 'distribuidor' },
      { con: { consultarListado: () => of(DISTRIBUIDORES) }, dis: { eliminarDistribuidor } },
    );
    const f = TestBed.createComponent(ListadoPersonal);
    await asentar(f);
    el(f).querySelector<HTMLButtonElement>('.peligro')!.click();
    await asentar(f);
    boton(el(f).querySelector<HTMLElement>('[role="dialog"]')!, 'Dar de baja').click();
    await asentar(f);
    expect(eliminarDistribuidor).toHaveBeenCalledWith(10);
  });

  it('eliminar con exito=false: el mensaje queda dentro del diálogo', async () => {
    montar(
      { tipo: 'empleado' },
      {
        con: { consultarListado: () => of(EMPLEADOS) },
        emp: { eliminarEmpleado: () => op({ exito: false, mensaje: 'Ya está inactivo.' }) },
      },
    );
    const f = TestBed.createComponent(ListadoPersonal);
    await asentar(f);
    el(f).querySelector<HTMLButtonElement>('.peligro')!.click();
    await asentar(f);
    boton(el(f).querySelector<HTMLElement>('[role="dialog"]')!, 'Dar de baja').click();
    await asentar(f);
    expect(el(f).querySelector('[role="dialog"] .aviso.error')?.textContent).toContain(
      'Ya está inactivo.',
    );
  });
});

describe('M-13 Formulario de empleado / distribuidor', () => {
  const llenar = (f: { nativeElement: unknown }, extra: Record<string, string> = {}) => {
    const v: Record<string, string> = {
      nombre: 'Marcela Cruz',
      documento: '1098765432',
      correo: 'marcela@chibchaweb.com',
      telefono: '3101234567',
      idCargo: '2',
      ...extra,
    };
    for (const [k, valor] of Object.entries(v)) {
      const c = el(f).querySelector<HTMLInputElement | HTMLSelectElement>(`#${k}`);
      if (c) escribir(c, valor);
    }
  };

  it('vacío: no envía, marca los campos y muestra "Faltan campos obligatorios"', async () => {
    const validarEmpleado = vi.fn();
    montar({ tipo: 'empleado' }, { emp: { consultarRoles: () => of(ROLES), validarEmpleado } });
    const f = TestBed.createComponent(FormularioPersonal);
    await asentar(f);
    expect(el(f).querySelector('h1')?.textContent).toContain('Crear empleado');
    expect(el(f).querySelectorAll('#idCargo option').length).toBe(3);
    boton(el(f), 'Guardar').click();
    await asentar(f);
    expect(validarEmpleado).not.toHaveBeenCalled();
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('Faltan campos');
    expect(el(f).querySelectorAll('.campo .error').length).toBeGreaterThanOrEqual(4);
  });

  it('valida (validarEmpleado), crea con DatosEmpleado y va al detalle con el mensaje', async () => {
    const validarEmpleado = vi.fn(valida);
    const crearEmpleado = vi.fn(() => op({ idGenerado: 9, mensaje: 'Empleado creado.' }));
    montar(
      { tipo: 'empleado' },
      { emp: { consultarRoles: () => of(ROLES), validarEmpleado, crearEmpleado } },
    );
    const nav = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const f = TestBed.createComponent(FormularioPersonal);
    await asentar(f);
    llenar(f);
    boton(el(f), 'Guardar').click();
    await asentar(f);
    const datos = {
      nombre: 'Marcela Cruz',
      documento: '1098765432',
      correo: 'marcela@chibchaweb.com',
      telefono: '3101234567',
      idCargo: 2,
    };
    expect(validarEmpleado).toHaveBeenCalledWith(datos);
    expect(crearEmpleado).toHaveBeenCalledWith(datos);
    expect(nav).toHaveBeenCalledWith(['/gestion/empleados', 9], {
      state: { aviso: 'Empleado creado.' },
    });
  });

  it('los errores de validación salen bajo su campo, se limpian al editar y no se crea', async () => {
    const crearEmpleado = vi.fn();
    montar(
      { tipo: 'empleado' },
      {
        emp: {
          consultarRoles: () => of(ROLES),
          validarEmpleado: () =>
            of({
              valido: false,
              errores: ['documento: El documento no es válido.', 'correo: Correo inválido'],
            }),
          crearEmpleado,
        },
      },
    );
    const f = TestBed.createComponent(FormularioPersonal);
    await asentar(f);
    llenar(f);
    boton(el(f), 'Guardar').click();
    await asentar(f);
    expect(el(f).querySelector('#documento')!.closest('.campo')!.textContent).toContain(
      'El documento no es válido.',
    );
    const correo = el(f).querySelector('#correo')!.closest('.campo')!;
    expect(correo.querySelector('.error')?.textContent).toContain('Correo inválido');
    escribir(el(f).querySelector<HTMLInputElement>('#correo')!, 'otro@chibchaweb.com');
    await asentar(f);
    expect(correo.querySelector('.error')).toBeNull();
    expect(crearEmpleado).not.toHaveBeenCalled();
  });

  it('correo o documento repetido llega como exito=false y su mensaje va sobre los botones', async () => {
    montar(
      { tipo: 'empleado' },
      {
        emp: {
          consultarRoles: () => of(ROLES),
          validarEmpleado: valida,
          crearEmpleado: () =>
            op({ exito: false, mensaje: 'Ya existe un usuario con ese correo.' }),
        },
      },
    );
    const nav = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const f = TestBed.createComponent(FormularioPersonal);
    await asentar(f);
    llenar(f);
    boton(el(f), 'Guardar').click();
    await asentar(f);
    expect(el(f).querySelector('.aviso.error')?.textContent).toContain('ese correo');
    expect(nav).not.toHaveBeenCalled();
  });

  it('enContingencia: vuelve al listado con el aviso de solicitud recibida', async () => {
    montar(
      { tipo: 'empleado' },
      {
        emp: {
          consultarRoles: () => of(ROLES),
          validarEmpleado: valida,
          crearEmpleado: () =>
            op({ enContingencia: true, mensaje: 'Solicitud recibida; se confirmará en breve.' }),
        },
      },
    );
    const nav = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const f = TestBed.createComponent(FormularioPersonal);
    await asentar(f);
    llenar(f);
    boton(el(f), 'Guardar').click();
    await asentar(f);
    expect(nav).toHaveBeenCalledWith(['/gestion/empleados'], {
      state: { aviso: 'Solicitud recibida; se confirmará en breve.' },
    });
  });

  it('editar: carga el detalle (idCargo) y modifica con modificarEmpleado', async () => {
    const modificarEmpleado = vi.fn(() => op());
    montar(
      { tipo: 'empleado' },
      {
        emp: { consultarRoles: () => of(ROLES), validarEmpleado: valida, modificarEmpleado },
        con: { consultarDetalle: () => of(DET_EMP) },
      },
      { id: '7' },
    );
    const nav = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const f = TestBed.createComponent(FormularioPersonal);
    await asentar(f);
    await esperar();
    await asentar(f);
    expect(el(f).querySelector('h1')?.textContent).toContain('Editar empleado');
    expect(el(f).querySelector<HTMLInputElement>('#documento')!.value).toBe('1000000007');
    expect(el(f).querySelector<HTMLSelectElement>('#idCargo')!.value).toBe('2');
    boton(el(f), 'Guardar').click();
    await asentar(f);
    expect(modificarEmpleado).toHaveBeenCalledWith(7, expect.objectContaining({ idCargo: 2 }));
    expect(nav).toHaveBeenCalledWith(['/gestion/empleados', 7], expect.anything());
  });

  it('editar un id inexistente muestra el estado 404 con enlace al listado', async () => {
    montar(
      { tipo: 'empleado' },
      {
        emp: { consultarRoles: () => of(ROLES) },
        con: {
          consultarDetalle: () =>
            throwError(() => ({ estado: 404, codigo: 'NO_ENCONTRADO', mensaje: 'x' })),
        },
      },
      { id: '99' },
    );
    const f = TestBed.createComponent(FormularioPersonal);
    await asentar(f);
    await esperar();
    await asentar(f);
    expect(el(f).textContent).toContain('No encontramos el empleado que buscas');
    expect(el(f).querySelector('form')).toBeNull();
    expect(el(f).querySelector('a[href="/gestion/empleados"]')).not.toBeNull();
  });

  it('modo distribuidor: sin cargo, validarDistribuidor + crearDistribuidor y navega al detalle', async () => {
    const validarDistribuidor = vi.fn(valida);
    const crearDistribuidor = vi.fn(() =>
      op({ idGenerado: 4, mensaje: 'Distribuidor creado. Código asignado: DIS-ABC123.' }),
    );
    montar({ tipo: 'distribuidor' }, { dis: { validarDistribuidor, crearDistribuidor } });
    const nav = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const f = TestBed.createComponent(FormularioPersonal);
    await asentar(f);
    expect(el(f).querySelector('#idCargo')).toBeNull();
    expect(el(f).querySelector('h1')?.textContent).toContain('Crear distribuidor');
    llenar(f);
    boton(el(f), 'Guardar').click();
    await asentar(f);
    const datos = {
      nombre: 'Marcela Cruz',
      documento: '1098765432',
      correo: 'marcela@chibchaweb.com',
      telefono: '3101234567',
    };
    expect(validarDistribuidor).toHaveBeenCalledWith(datos);
    expect(crearDistribuidor).toHaveBeenCalledWith(datos);
    expect(nav).toHaveBeenCalledWith(['/gestion/distribuidores', 4], {
      state: { aviso: 'Distribuidor creado. Código asignado: DIS-ABC123.' },
    });
  });
});

describe('M-14 Detalle', () => {
  it('empleado: datos, cargo y estado, solo con campos del contrato', async () => {
    montar({ tipo: 'empleado' }, { con: { consultarDetalle: () => of(DET_EMP) } }, { id: '7' });
    const f = TestBed.createComponent(DetallePersonal);
    await asentar(f);
    const t = el(f).textContent!;
    expect(t).toContain('Jorge Suárez Ramírez');
    expect(t).toContain('Empleado · activo desde 2026');
    expect(t).toContain('1000000007');
    expect(t).toContain('Soporte');
    expect(t).toContain('2 mar 2026');
    expect(el(f).querySelector('.etiqueta')?.textContent).toBe('Activo');
    expect(el(f).querySelector('a[href$="/editar"]')).not.toBeNull();
  });

  it('distribuidor: código, categoría, referidos y próxima liquidación', async () => {
    const consultarDetalle = vi.fn(() => of(DET_DIS));
    montar({ tipo: 'distribuidor' }, { con: { consultarDetalle } }, { id: '10' });
    const f = TestBed.createComponent(DetallePersonal);
    await asentar(f);
    expect(consultarDetalle).toHaveBeenCalledWith('DISTRIBUIDOR', 10);
    expect(el(f).querySelector('.codigo')?.textContent).toBe('DIS-ANDES1');
    expect(el(f).textContent).toContain('Premium');
    expect(el(f).textContent).toContain('128');
    expect(el(f).textContent).toContain('1 dic 2026');
  });

  it('404 → no encontrado', async () => {
    montar(
      { tipo: 'empleado' },
      { con: { consultarDetalle: () => throwError(() => ({ estado: 404, mensaje: 'x' })) } },
      { id: '1' },
    );
    const f = TestBed.createComponent(DetallePersonal);
    await asentar(f);
    expect(el(f).textContent).toContain('No encontramos el empleado que buscas');
  });

  it('Eliminar confirma, da de baja y recarga el detalle inactivo', async () => {
    let activo = 'true';
    const eliminarEmpleado = vi.fn(() => {
      activo = 'false';
      return op({ mensaje: 'Se dio de baja al empleado.' });
    });
    const consultarDetalle = vi.fn(() =>
      of(
        detalle(
          ...DET_EMP.detalleRegistro.filter((c) => !c.startsWith('activo')),
          `activo: ${activo}`,
        ),
      ),
    );
    montar(
      { tipo: 'empleado' },
      { con: { consultarDetalle }, emp: { eliminarEmpleado } },
      { id: '7' },
    );
    const f = TestBed.createComponent(DetallePersonal);
    await asentar(f);
    boton(el(f), 'Eliminar').click();
    await asentar(f);
    boton(el(f).querySelector<HTMLElement>('[role="dialog"]')!, 'Dar de baja').click();
    await asentar(f);
    expect(eliminarEmpleado).toHaveBeenCalledWith(7);
    expect(el(f).textContent).toContain('Empleado · dado de baja');
    expect(el(f).querySelector('.etiqueta')?.textContent).toBe('Inactivo');
    expect(boton(el(f), 'Eliminar').disabled).toBe(true);
  });
});
