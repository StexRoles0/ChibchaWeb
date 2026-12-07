import { FormControl, FormGroup, ValidatorFn, Validators } from '@angular/forms';
import { DatosPerfil } from '../../core/api/dto';
import { codigoPostal, nombreSitio, noVacio, telefono } from './validadores';

export function crearFormPersonal() {
  const texto = (...validators: ValidatorFn[]) =>
    new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, noVacio, ...validators],
    });
  return new FormGroup({
    nombre: texto(Validators.maxLength(120)),
    telefono: texto(telefono),
    lineaResidencia: texto(),
    ciudadResidencia: texto(),
    codigoPostalResidencia: texto(codigoPostal),
    sitio: texto(nombreSitio),
    plataforma: new FormControl('UNIX', { nonNullable: true, validators: [Validators.required] }),
  });
}

export type FormPersonal = ReturnType<typeof crearFormPersonal>;

/** `DatosPerfil` listo para el contrato. Nombre y correo no se editan: vienen de la identidad. */
export function leerPersonal(form: FormPersonal, correo: string): DatosPerfil {
  const v = form.getRawValue();
  return {
    nombre: v.nombre.trim(),
    correo,
    telefono: v.telefono.trim(),
    lineaResidencia: v.lineaResidencia.trim(),
    ciudadResidencia: v.ciudadResidencia.trim(),
    codigoPostalResidencia: v.codigoPostalResidencia.trim(),
    sitio: v.sitio.trim().toLowerCase(),
    plataforma: v.plataforma as DatosPerfil['plataforma'],
  };
}

export const PLATAFORMAS = [
  { valor: 'UNIX', etiqueta: 'Unix' },
  { valor: 'WINDOWS', etiqueta: 'Windows' },
];
