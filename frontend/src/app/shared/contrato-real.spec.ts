import { TestBed } from '@angular/core/testing';
import { ContingenciaStore } from '../core/contingencia.store';
import { CATEGORIAS_TICKET, etiquetaCategoria } from './categoria-ticket';
import {
  ERROR_GENERAL,
  erroresPorCampo,
  filasDe,
  camposDeDetalle,
  valoresDe,
} from '../core/resultados';
import { etiquetaEvento } from './evento-respaldo';

describe('formas del backend real', () => {
  it('traduce el literal de la categoría de ticket a su etiqueta', () => {
    expect(CATEGORIAS_TICKET.map((c) => c.valor)).toEqual([
      'RENDIMIENTO',
      'CORREO',
      'BASE_DATOS',
      'DOMINIO',
      'OTRA',
    ]);
    expect(etiquetaCategoria('BASE_DATOS')).toBe('Base de datos');
    expect(etiquetaCategoria('RENDIMIENTO')).toBe('Rendimiento');
    expect(etiquetaCategoria('NUEVA_CATEGORIA')).toBe('Nueva categoria');
  });

  it('traduce los tipos técnicos de los eventos respaldados', () => {
    expect(etiquetaEvento('Suscripcion.registrar_pago')).toBe('Suscripción · registro de pago');
    expect(etiquetaEvento('Comision.registrar_cheque')).toBe('Comisión · registro de cheque');
    expect(etiquetaEvento('SolicitudDominio.insertar')).toBe('Solicitud de dominio · creación');
    expect(etiquetaEvento('Usuario.actualizar')).toBe('Usuario · modificación');
    expect(etiquetaEvento('(formato inválido)')).toBe('(formato inválido)');
  });

  it('ResultadoValidacion.errores ("campo: mensaje") se reparte por campo', () => {
    expect(
      erroresPorCampo([
        'numeroTarjeta: La tarjeta fue rechazada.',
        'codigoPostalFacturacion: El código: 4 a 10 caracteres.',
        'Algo salió mal',
      ]),
    ).toEqual({
      numeroTarjeta: 'La tarjeta fue rechazada.',
      codigoPostalFacturacion: 'El código: 4 a 10 caracteres.',
      [ERROR_GENERAL]: 'Algo salió mal',
    });
  });

  it('ResultadoConsulta: registros con `|` y detalle con `clave: valor`', () => {
    const r = {
      exito: true,
      registros: ['1|Ana|ana@correo.co|true'],
      detalleRegistro: [
        'nombre: Ana',
        'fechaCreacion: 2026-11-16T10:30:00-05:00',
        'movimiento: 2026-11-16 10:30|Ana Ruiz|ESCALADO|Gestión|obs',
        'movimiento: 2026-11-17 09:00|Luis|RESUELTO|Gestión|ok',
      ],
    };
    expect(filasDe(r)).toEqual([['1', 'Ana', 'ana@correo.co', 'true']]);
    expect(camposDeDetalle(r.detalleRegistro)['fechaCreacion']).toBe('2026-11-16T10:30:00-05:00');
    expect(valoresDe(r.detalleRegistro, 'movimiento')).toHaveLength(2);
  });

  it('el banner: 202 avisa que la solicitud se recibió y 503 que el servicio no está disponible', () => {
    const c = TestBed.inject(ContingenciaStore);
    expect(c.activa()).toBe(false);
    c.recibida();
    expect(c.texto()).toBe('Solicitud recibida; se confirmará en breve.');
    c.noDisponible();
    expect(c.texto()).toBe('Servicio no disponible, intenta más tarde.');
    c.descartar();
    expect(c.activa()).toBe(false);
  });
});
