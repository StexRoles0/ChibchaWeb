import { decimalACentavos, descuentoAPuntosBasicos } from './monto';

export interface Paquete {
  id: number;
  nombre: string;
  tarifaCentavos: number;
  /** "10.00", tal como llega */
  tarifa: string;
}

export interface Plan {
  id: number;
  nombre: string;
  meses: number;
  descuentoPuntosBasicos: number;
}

/** `GET /catalogo/paquetes`: líneas `id|nombre|tarifaMensual|descripcion`. */
export function aPaquete(campos: string[]): Paquete {
  const [id, nombre, tarifa] = campos;
  return {
    id: Number(id),
    nombre,
    tarifa,
    tarifaCentavos: decimalACentavos(tarifa),
  };
}

/** `GET /catalogo/planes`: líneas `id|nombre|meses|descuento`. */
export function aPlan(campos: string[]): Plan {
  const [id, nombre, meses, descuento] = campos;
  return {
    id: Number(id),
    nombre,
    meses: Number(meses),
    descuentoPuntosBasicos: descuentoAPuntosBasicos(descuento ?? '0'),
  };
}

/** 1500 → "15" (porcentaje para mostrar); 750 → "7.5" */
export function porcentaje(puntosBasicos: number): string {
  return String(puntosBasicos / 100);
}
