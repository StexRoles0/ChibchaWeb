import { ResultadoConsultaUsuario } from '../dto';

export type UsuarioSimulado = 'cliente' | 'gestion' | 'soporte' | 'admin' | 'pendiente' | 'anonimo';

export const USUARIOS_SIMULADOS: Record<UsuarioSimulado, ResultadoConsultaUsuario | null> = {
  cliente: {
    registrado: true,
    idUsuario: 1,
    tipoUsuario: 'CLIENTE',
    operaciones: [],
    datosAutenticados: {
      identificadorExterno: 'sub-steven',
      nombre: 'Steven Navarro',
      correo: 'steven@correo.co',
    },
  },
  gestion: {
    registrado: true,
    idUsuario: 2,
    tipoUsuario: 'EMPLEADO',
    rol: 'Gestión',
    operaciones: ['GESTIONAR_EMPLEADOS', 'GESTIONAR_DISTRIBUIDORES', 'CONSULTAR_REGISTROS'],
    datosAutenticados: {
      identificadorExterno: 'sub-gestion',
      nombre: 'Luis Pérez',
      correo: 'gestion@chibchaweb.co',
    },
  },
  soporte: {
    registrado: true,
    idUsuario: 3,
    tipoUsuario: 'EMPLEADO',
    rol: 'Soporte',
    operaciones: ['ATENDER_TICKETS'],
    datosAutenticados: {
      identificadorExterno: 'sub-soporte',
      nombre: 'Ana Ruiz',
      correo: 'soporte@chibchaweb.co',
    },
  },
  admin: {
    registrado: true,
    idUsuario: 4,
    tipoUsuario: 'EMPLEADO',
    rol: 'Administrador',
    operaciones: ['MIGRAR_DATOS', 'GESTIONAR_CONTINGENCIA', 'CONSULTAR_REGISTROS'],
    datosAutenticados: {
      identificadorExterno: 'sub-admin',
      nombre: 'Marta Rojas',
      correo: 'admin@chibchaweb.co',
    },
  },
  pendiente: {
    registrado: false,
    operaciones: [],
    datosAutenticados: {
      identificadorExterno: 'sub-laura',
      nombre: 'Laura Gómez',
      correo: 'laura@correo.co',
    },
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
