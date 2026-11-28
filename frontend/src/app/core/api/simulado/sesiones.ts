import { ResultadoAccesoDTO } from '../dto';

export type UsuarioSimulado =
  | 'cliente'
  | 'gestion'
  | 'soporte'
  | 'admin'
  | 'facturacion'
  | 'comercial'
  | 'distribuidor'
  | 'pendiente'
  | 'anonimo';

export const USUARIOS_SIMULADOS: Record<UsuarioSimulado, ResultadoAccesoDTO | null> = {
  cliente: {
    registrado: true,
    idUsuario: 1,
    nombre: 'Steven Navarro',
    correo: 'steven@correo.co',
    tipoUsuario: 'CLIENTE',
    operaciones: [],
  },
  gestion: {
    registrado: true,
    idUsuario: 7,
    nombre: 'Julián Forero',
    correo: 'jforero@chibchaweb.co',
    tipoUsuario: 'EMPLEADO',
    rol: 'Gestión',
    operaciones: ['CALCULAR_COMISIONES', 'REGISTRAR_CHEQUES', 'CONSULTAR_REGISTROS'],
  },
  soporte: {
    registrado: true,
    idUsuario: 8,
    nombre: 'Paula Cárdenas',
    correo: 'pcardenas@chibchaweb.co',
    tipoUsuario: 'EMPLEADO',
    rol: 'Soporte',
    operaciones: ['ATENDER_TICKETS', 'ESCALAR_TICKETS'],
  },
  admin: {
    registrado: true,
    idUsuario: 6,
    nombre: 'Marta Rincón',
    correo: 'mrincon@chibchaweb.co',
    tipoUsuario: 'EMPLEADO',
    rol: 'Administrador',
    operaciones: ['GESTIONAR_EMPLEADOS', 'GESTIONAR_DISTRIBUIDORES', 'CONSULTAR_REGISTROS'],
  },
  facturacion: {
    registrado: true,
    idUsuario: 11,
    nombre: 'Rosa Facturación',
    correo: 'facturacion@chibchaweb.co',
    tipoUsuario: 'EMPLEADO',
    rol: 'Facturación',
    operaciones: ['CONSULTAR_PAGOS'],
  },
  comercial: {
    registrado: true,
    idUsuario: 12,
    nombre: 'Camilo Comercial',
    correo: 'comercial@chibchaweb.co',
    tipoUsuario: 'EMPLEADO',
    rol: 'Comercial',
    operaciones: ['CONSULTAR_CLIENTES', 'CONSULTAR_REGISTROS'],
  },
  distribuidor: {
    registrado: true,
    idUsuario: 1,
    nombre: 'Hostlatam S.A.S.',
    correo: 'contacto@hostlatam.co',
    tipoUsuario: 'DISTRIBUIDOR',
    operaciones: [],
  },
  pendiente: {
    registrado: false,
    nombre: 'Laura Gómez',
    correo: 'laura@correo.co',
    tipoUsuario: '',
    operaciones: [],
  },
  anonimo: null,
};

const CLAVE = 'chibchaweb.simulado.usuario';

export function usuarioSimuladoActual(): UsuarioSimulado {
  try {
    const v = localStorage.getItem(CLAVE) as UsuarioSimulado | null;
    return v && v in USUARIOS_SIMULADOS ? v : 'anonimo';
  } catch {
    return 'anonimo';
  }
}

export function fijarUsuarioSimulado(usuario: UsuarioSimulado): void {
  try {
    localStorage.setItem(CLAVE, usuario);
  } catch {
    // sin almacenamiento: se queda el valor por defecto
  }
}
