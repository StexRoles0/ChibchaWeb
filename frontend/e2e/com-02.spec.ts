import { expect, test } from '@playwright/test';
import { cerrarSesion, crearDistribuidorApi, GESTION, ingresarComo, registrarCliente } from './apoyo/acciones';
import { hoyBogota, manage, sql, sumarMeses, unico } from './apoyo/entorno';

// CU-COM-02 (actor Tiempo, sin pantalla): el cheque nace de la liquidación diaria.
test.describe('CU-COM-02 Generar cheque', () => {
  test('FP: genera CHQ-<año>-<id 6 dígitos> con beneficiario y monto; no repite cheques (RN-21)', async ({ page, context }) => {
    const u = unico();
    await ingresarComo(page, GESTION, /\/gestion$/);
    const { id, codigo } = await crearDistribuidorApi(page, `chq${u}@correo.co`, `${u}09`, `Distribuidora Cheques ${u}`);
    await cerrarSesion(page);
    await context.clearCookies();
    await registrarCliente(page, { codigoDistribuidor: codigo }); // Oro semestral = 54.00
    await cerrarSesion(page);
    manage('cargar_pagos', '--fecha', hoyBogota());
    // liquidar_comisiones liquida, genera la comisión y luego su cheque (CU-COM-01 + CU-COM-02).
    manage('liquidar_comisiones', '--fecha', sumarMeses(hoyBogota(), 1));
    const idComision = sql(`SELECT id FROM comision WHERE id_beneficiario=${id}`);
    const anio = hoyBogota().slice(0, 4);
    // 54.00 x 10 % = 5.40; beneficiario: nombre del distribuidor (RN-28).
    const fila = sql(`SELECT numero, monto, beneficiario FROM cheque WHERE id_comision=${idComision}`);
    const [numero, monto, beneficiario] = fila.split('|');
    expect(numero).toBe(`CHQ-${anio}-${idComision.padStart(6, '0')}`);
    expect(monto).toBe('5.40');
    expect(beneficiario).toContain(`Distribuidora Cheques ${u}`);

    // Segunda ejecución: no se emite otro cheque para la misma comisión (RN-28).
    manage('liquidar_comisiones', '--fecha', sumarMeses(hoyBogota(), 1));
    expect(sql(`SELECT count(*) FROM cheque WHERE id_comision=${idComision}`)).toBe('1');
  });
});
