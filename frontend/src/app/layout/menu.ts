export interface ItemMenu {
  etiqueta: string;
  ruta: string;
  /** Si se indica, el ítem solo aparece cuando la sesión tiene esa operación. */
  operacion?: string;
  /** Si se indica, el ítem aparece cuando la sesión tiene al menos una de estas operaciones. */
  algunaOperacion?: string[];
  exacto?: boolean;
}

const REPORTAR: ItemMenu = { etiqueta: 'Reportar novedad', ruta: '/soporte/reportar' };

/** Menú lateral por rol (docs/ui.md §Navegación, adaptado en docs/bd/adaptacion-bd.md §4). */
export function menuPara(tipoUsuario: string): ItemMenu[] {
  if (tipoUsuario === 'CLIENTE') {
    return [
      { etiqueta: 'Inicio', ruta: '/cliente', exacto: true },
      { etiqueta: 'Mi perfil', ruta: '/cliente/perfil' },
      { etiqueta: 'Contratar hosting', ruta: '/cliente/contratar' },
      { etiqueta: 'Soporte', ruta: '/cliente/soporte' },
    ];
  }
  if (tipoUsuario === 'DISTRIBUIDOR') {
    return [{ etiqueta: 'Mis comisiones', ruta: '/distribuidor' }];
  }
  if (tipoUsuario === 'EMPLEADO') {
    // Una sola lista para todos los roles: cada ítem se filtra por las operaciones de la sesión.
    return [
      { etiqueta: 'Inicio', ruta: '/gestion', exacto: true, operacion: 'GESTIONAR_EMPLEADOS' },
      { etiqueta: 'Empleados', ruta: '/gestion/empleados', operacion: 'GESTIONAR_EMPLEADOS' },
      {
        etiqueta: 'Distribuidores',
        ruta: '/gestion/distribuidores',
        operacion: 'GESTIONAR_DISTRIBUIDORES',
      },
      {
        etiqueta: 'Comisiones',
        ruta: '/gestion/comisiones',
        algunaOperacion: ['CALCULAR_COMISIONES', 'REGISTRAR_CHEQUES'],
      },
      { etiqueta: 'Clientes', ruta: '/gestion/clientes', operacion: 'CONSULTAR_REGISTROS' },
      { etiqueta: 'Bandeja de tickets', ruta: '/soporte/bandeja', operacion: 'ATENDER_TICKETS' },
      REPORTAR,
    ];
  }
  return [];
}

export function etiquetaRol(tipoUsuario: string, rol: string | undefined): string {
  if (tipoUsuario === 'CLIENTE') return 'Cliente';
  if (tipoUsuario === 'DISTRIBUIDOR') return 'Distribuidor';
  if (rol === 'Gestión') return 'Empleado de gestión';
  if (rol === 'Soporte') return 'Empleado de soporte';
  return rol ?? '';
}

export function iniciales(nombre: string): string {
  return nombre
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join('');
}
