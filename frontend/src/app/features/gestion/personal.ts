import { inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ConsultasApi, TipoConsulta } from '../../core/api/consultas.api';
import { DistribuidoresApi } from '../../core/api/distribuidores.api';
import { EmpleadosApi } from '../../core/api/empleados.api';
import { ResultadoConsulta, ResultadoOperacion } from '../../core/api/dto';
import { filasDe, mensajeConsulta } from '../../core/resultados';
import { ColumnaTabla } from '../../shared/tabla';

/** M-12/M-13/M-14 sirven a empleados y distribuidores; la ruta indica cuál (`data.tipo`). */
export type TipoPersonal = 'empleado' | 'distribuidor';

export interface ConfigPersonal {
  tipo: TipoPersonal;
  /** `tipoEntidad` de `ServicioConsultas`. */
  consulta: TipoConsulta;
  singular: string;
  plural: string;
  /** Ruta Angular del listado, también base de `nuevo`, `:id` y `:id/editar`. */
  ruta: string;
  articulo: 'el' | 'la';
  columnas: ColumnaTabla[];
}

const ACCIONES: ColumnaTabla = { clave: 'acciones', titulo: 'Acciones' };

const CONFIG: Record<TipoPersonal, ConfigPersonal> = {
  empleado: {
    tipo: 'empleado',
    consulta: 'EMPLEADO',
    singular: 'empleado',
    plural: 'Empleados',
    ruta: '/gestion/empleados',
    articulo: 'el',
    columnas: [
      { clave: 'nombre', titulo: 'Nombre' },
      { clave: 'documento', titulo: 'Documento' },
      { clave: 'rol', titulo: 'Rol' },
      { clave: 'estado', titulo: 'Estado' },
      ACCIONES,
    ],
  },
  distribuidor: {
    tipo: 'distribuidor',
    consulta: 'DISTRIBUIDOR',
    singular: 'distribuidor',
    plural: 'Distribuidores',
    ruta: '/gestion/distribuidores',
    articulo: 'el',
    columnas: [
      { clave: 'nombre', titulo: 'Nombre' },
      { clave: 'codigo', titulo: 'Código' },
      { clave: 'referidos', titulo: 'Referidos' },
      { clave: 'categoria', titulo: 'Categoría' },
      { clave: 'estado', titulo: 'Estado' },
      ACCIONES,
    ],
  },
};

/** Lee `data.tipo` de la ruta activa. */
export function configDeRuta(): ConfigPersonal {
  const tipo = inject(ActivatedRoute).snapshot.data['tipo'] as TipoPersonal | undefined;
  return CONFIG[tipo ?? 'empleado'];
}

/** Fila de un listado de empleados o distribuidores, con todo lo que muestra y busca. */
export interface FilaPersonal {
  id: number;
  nombre: string;
  activo: boolean;
  /** `ACTIVO` o `INACTIVO`, para la etiqueta de estado. */
  estado: string;
  /** Texto contra el que busca el filtro local. */
  busqueda: string;
  [clave: string]: string | number | boolean;
}

export const esActivo = (valor: string): boolean => valor.trim().toLowerCase() === 'true';

const estadoDe = (activo: boolean): string => (activo ? 'ACTIVO' : 'INACTIVO');

/** `id|nombre|correo|activo` (CLIENTE) */
export function aFilaCliente(c: string[]): FilaPersonal {
  const [id, nombre = '', correo = '', activo = ''] = c;
  const a = esActivo(activo);
  return {
    id: Number(id),
    nombre,
    correo,
    activo: a,
    estado: estadoDe(a),
    busqueda: `${nombre} ${correo}`.toLowerCase(),
  };
}

/** `id|nombre|documento|rol|activo` */
export function aFilaEmpleado(c: string[]): FilaPersonal {
  const [id, nombre = '', documento = '', rol = '', activo = ''] = c;
  const a = esActivo(activo);
  return {
    id: Number(id),
    nombre,
    documento,
    rol,
    activo: a,
    estado: estadoDe(a),
    busqueda: `${nombre} ${documento}`.toLowerCase(),
  };
}

/** `id|nombre|codigo|categoria|referidos|activo` */
export function aFilaDistribuidor(c: string[]): FilaPersonal {
  const [id, nombre = '', codigo = '', categoria = '', referidos = '', activo = ''] = c;
  const a = esActivo(activo);
  return {
    id: Number(id),
    nombre,
    codigo,
    categoria,
    referidos,
    activo: a,
    estado: estadoDe(a),
    busqueda: `${nombre} ${codigo}`.toLowerCase(),
  };
}

export const coincideBusqueda = (f: FilaPersonal, texto: string): boolean => {
  const t = texto.trim().toLowerCase();
  return !t || f.busqueda.includes(t);
};

/** Servicios que usan M-12, M-13, M-14 y M-15, elegidos por el tipo de la ruta. */
export interface ServicioPersonal {
  /** `consultarListado(tipoEntidad)`. */
  listar(): Promise<{ filas: FilaPersonal[] } | { error: string }>;
  /** `consultarDetalle(tipoEntidad, id)`. */
  detalle(id: number): Promise<ResultadoConsulta>;
  /** `eliminarEmpleado` o `eliminarDistribuidor`. */
  eliminar(id: number): Promise<ResultadoOperacion>;
}

export function servicioDeTipo(config: ConfigPersonal): ServicioPersonal {
  const consultas = inject(ConsultasApi);
  const empleados = inject(EmpleadosApi);
  const distribuidores = inject(DistribuidoresApi);
  const aFila = config.tipo === 'empleado' ? aFilaEmpleado : aFilaDistribuidor;
  return {
    async listar() {
      const r = await firstValueFrom(consultas.consultarListado(config.consulta));
      if (!r.exito) return { error: mensajeConsulta(r, 'El listado no pudo obtenerse.') };
      return { filas: filasDe(r).map(aFila) };
    },
    detalle: (id) => firstValueFrom(consultas.consultarDetalle(config.consulta, id)),
    eliminar: (id) =>
      firstValueFrom(
        config.tipo === 'empleado'
          ? empleados.eliminarEmpleado(id)
          : distribuidores.eliminarDistribuidor(id),
      ),
  };
}
