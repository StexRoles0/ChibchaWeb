import { ComisionBD } from '../dto';
import { guardar, leer } from './almacen';
import { estadoInvalido, exigirAutenticado, exigirOperacion, noEncontrado } from './comun';
import { ErrorSim, ManejadorSim, validacion } from './tipos';

/** Distribuidores sembrados; el 1 es el de la sesión simulada de distribuidor (Hostlatam S.A.S.). */
export const DISTRIBUIDORES_COMISION_SIM = [
  { id: 1, nombre: 'Hostlatam S.A.S.', codigo: 'DIS-HOST1', correo: 'contacto@hostlatam.co' },
  { id: 2, nombre: 'Andes Digital SAS', codigo: 'DIS-ANDES1', correo: 'info@andesdigital.co' },
  { id: 3, nombre: 'Nube Caribe Ltda.', codigo: 'DIS-CARIB1', correo: 'ventas@nubecaribe.co' },
];

const dos = (n: number): string => String(n).padStart(2, '0');

const ultimoDia = (mes: string): string => {
  const [a, m] = mes.split('-').map(Number);
  return `${mes}-${dos(new Date(a, m, 0).getDate())}`;
};

function crear(
  id: number,
  idDistribuidor: number,
  mes: string,
  referidos: number,
  base: string,
  cheque: ComisionBD['cheque'] = null,
): ComisionBD {
  const d = DISTRIBUIDORES_COMISION_SIM.find((x) => x.id === idDistribuidor)!;
  // RN-11: PREMIUM (15 %) con más de 100 suscripciones activas referidas; si no, BASICO (10 %).
  const premium = referidos > 100;
  const porcentaje = premium ? '0.15' : '0.10';
  const monto = (Math.round(Number(base) * Number(porcentaje) * 100) / 100).toFixed(2);
  return {
    id,
    idDistribuidor,
    distribuidor: d.nombre,
    codigo: d.codigo,
    mes,
    fechaInicio: `${mes}-01`,
    fechaFin: ultimoDia(mes),
    clientesReferidos: referidos,
    categoria: premium ? 'PREMIUM' : 'BASICO',
    porcentaje,
    base,
    monto,
    pagada: cheque !== null,
    cheque: cheque ? { ...cheque, monto } : null,
  };
}

function semilla(): ComisionBD[] {
  return [
    crear(1, 1, '2026-09', 12, '120.00', {
      numero: 'CH-0001',
      fechaEmision: '2026-10-05',
      monto: '',
    }),
    crear(2, 2, '2026-09', 140, '640.00', {
      numero: 'CH-0002',
      fechaEmision: '2026-10-05',
      monto: '',
    }),
    crear(3, 3, '2026-09', 4, '35.00'),
    crear(4, 1, '2026-10', 15, '150.00'),
    crear(5, 2, '2026-10', 150, '700.00'),
    crear(6, 3, '2026-10', 5, '45.00'),
  ];
}

const comisiones = (): ComisionBD[] => {
  const g = leer<ComisionBD[] | null>('comisiones', null);
  if (g) return g;
  const inicial = semilla();
  guardar('comisiones', inicial);
  return inicial;
};

/** Mes descendente y luego nombre del distribuidor. */
const ordenar = (l: ComisionBD[]): ComisionBD[] =>
  [...l].sort((a, b) => b.mes.localeCompare(a.mes) || a.distribuidor.localeCompare(b.distribuidor));

const MES = /^\d{4}-(0[1-9]|1[0-2])$/;
const reglaNegocio = (mensaje: string): ErrorSim =>
  new ErrorSim(422, { codigo: 'REGLA_NEGOCIO', mensaje });

function calcular(cuerpo: unknown): { mes: string; liquidadas: number } {
  const mes = String((cuerpo as { mes?: unknown } | null)?.mes ?? '');
  if (!MES.test(mes)) throw validacion('mes', 'El mes debe tener el formato AAAA-MM.');
  const h = new Date();
  if (mes >= `${h.getFullYear()}-${dos(h.getMonth() + 1)}`) {
    throw reglaNegocio(`El mes ${mes} aún no ha terminado; no se pueden calcular sus comisiones`);
  }
  const lista = comisiones();
  if (lista.some((c) => c.mes === mes)) {
    throw reglaNegocio(`El mes ${mes} ya está liquidado`);
  }
  let id = Math.max(0, ...lista.map((c) => c.id));
  const nuevas = DISTRIBUIDORES_COMISION_SIM.map((d, i) =>
    crear(++id, d.id, mes, [20, 130, 6][i], ['100.00', '500.00', '30.00'][i]),
  );
  guardar('comisiones', [...lista, ...nuevas]);
  return { mes, liquidadas: nuevas.length };
}

function registrarCheque(id: number, cuerpo: unknown): void {
  const lista = comisiones();
  const c = lista.find((x) => x.id === id);
  if (!c) throw noEncontrado('La comisión');
  const d = (cuerpo ?? {}) as { numero?: unknown; fechaEmision?: unknown };
  const numero = typeof d.numero === 'string' ? d.numero.trim() : '';
  if (!numero || numero.length > 30) {
    throw validacion('numero', 'El número de cheque es obligatorio y admite hasta 30 caracteres.');
  }
  const fecha = typeof d.fechaEmision === 'string' ? d.fechaEmision : '';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha) || fecha < c.fechaFin) {
    throw validacion(
      'fechaEmision',
      'La fecha de emisión no puede ser anterior al fin del periodo.',
    );
  }
  if (c.pagada) throw estadoInvalido('La comisión ya tiene un cheque registrado.');
  if (lista.some((x) => x.cheque?.numero === numero)) {
    throw new ErrorSim(409, {
      codigo: 'DUPLICADO',
      campo: 'numero',
      mensaje: 'Ya existe un cheque con ese número.',
    });
  }
  guardar(
    'comisiones',
    lista.map((x) =>
      x.id === id
        ? { ...x, pagada: true, cheque: { numero, fechaEmision: fecha, monto: x.monto } }
        : x,
    ),
  );
}

export const comisionesSimulado: ManejadorSim = (p) => {
  const clave = `${p.metodo} ${p.ruta}`;

  if (clave === 'GET /comisiones') {
    const s = exigirAutenticado();
    if (!s.operaciones.includes('CALCULAR_COMISIONES')) exigirOperacion('REGISTRAR_CHEQUES');
    const mes = p.query.get('mes');
    return { estado: 200, cuerpo: ordenar(comisiones().filter((c) => !mes || c.mes === mes)) };
  }
  if (clave === 'POST /comisiones/calculo') {
    exigirOperacion('CALCULAR_COMISIONES');
    return { estado: 201, cuerpo: calcular(p.cuerpo) };
  }
  const m = /^\/comisiones\/(\d+)\/cheque$/.exec(p.ruta);
  if (m && p.metodo === 'POST') {
    exigirOperacion('REGISTRAR_CHEQUES');
    registrarCheque(Number(m[1]), p.cuerpo);
    return { estado: 201, cuerpo: null };
  }
  if (clave === 'GET /distribuidores/me/comisiones') {
    const s = exigirAutenticado();
    if (s.tipoUsuario !== 'DISTRIBUIDOR') {
      throw new ErrorSim(403, { codigo: 'SIN_PERMISO', mensaje: 'No tienes permiso.' });
    }
    const d = DISTRIBUIDORES_COMISION_SIM.find((x) => x.correo === s.correo);
    return {
      estado: 200,
      cuerpo: ordenar(comisiones().filter((c) => c.idDistribuidor === d?.id)),
    };
  }
  return undefined;
};
