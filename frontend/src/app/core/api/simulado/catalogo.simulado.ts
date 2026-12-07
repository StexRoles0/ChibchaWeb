import { consultaDe } from './comun';
import { ManejadorSim } from './tipos';

export interface PaqueteSim {
  id: number;
  nombre: string;
  tarifa: string;
  descripcion: string;
}
export interface PlanSim {
  id: number;
  nombre: string;
  meses: number;
  descuento: string;
}

/** Datos de `schema.sql` (tarifas de reglas-negocio.md). */
export const PAQUETES_SIM: PaqueteSim[] = [
  { id: 1, nombre: 'Chibcha-Plata', tarifa: '5.00', descripcion: 'Para sitios pequeños' },
  { id: 2, nombre: 'Chibcha-Oro', tarifa: '10.00', descripcion: 'Para negocios en crecimiento' },
  { id: 3, nombre: 'Chibcha-Platino', tarifa: '20.00', descripcion: 'Para alto tráfico' },
];

export const PLANES_SIM: PlanSim[] = [
  { id: 1, nombre: 'Mensual', meses: 1, descuento: '0.00' },
  { id: 2, nombre: 'Trimestral', meses: 3, descuento: '0.05' },
  { id: 3, nombre: 'Semestral', meses: 6, descuento: '0.10' },
  { id: 4, nombre: 'Anual', meses: 12, descuento: '0.15' },
];

export const catalogoSimulado: ManejadorSim = (p) => {
  if (p.metodo !== 'GET') return undefined;
  if (p.ruta === '/catalogo/paquetes') {
    return {
      estado: 200,
      cuerpo: consultaDe(
        PAQUETES_SIM.map((x) => `${x.id}|${x.nombre}|${x.tarifa}|${x.descripcion}`),
      ),
    };
  }
  if (p.ruta === '/catalogo/planes') {
    return {
      estado: 200,
      cuerpo: consultaDe(PLANES_SIM.map((x) => `${x.id}|${x.nombre}|${x.meses}|${x.descuento}`)),
    };
  }
  return undefined;
};
