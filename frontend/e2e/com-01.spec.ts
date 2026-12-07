import { expect, test } from '@playwright/test';
import { cerrarSesion, crearDistribuidorApi, GESTION, ingresarComo, registrarCliente, VISA_COBRO_FALLIDO } from './apoyo/acciones';
import { hoyBogota, manage, sql, sumarMeses, unico } from './apoyo/entorno';

/** Fecha de corte de la liquidación: un mes después del alta (RN-13/RN-25), pues el distribuidor nace con esa fecha. */
const corteLiquidacion = () => sumarMeses(hoyBogota(), 1);

// CU-COM-01 (actor Tiempo, sin pantalla): `liquidar_comisiones --fecha`. Se usa un distribuidor propio para aislar sus cifras de las demás pruebas.
test.describe('CU-COM-01 Calcular comisión', () => {
  test('FP: liquida y crea una comisión Básica (10 %) con solo los pagos EXITOSO de sus referidos; correr de nuevo no duplica', async ({ page, context }) => {
    const u = unico();
    await ingresarComo(page, GESTION, /\/gestion$/);
    const { id, codigo } = await crearDistribuidorApi(page, `com${u}@correo.co`, `${u}07`, `Distribuidora Comisiones ${u}`);
    await cerrarSesion(page);
    await context.clearCookies();

    // Dos referidos: uno paga 54.00 (Oro semestral) y otro tiene la tarjeta ...0341 (cobro fallido).
    const a = await registrarCliente(page, { codigoDistribuidor: codigo });
    await cerrarSesion(page);
    await context.clearCookies();
    const b = await registrarCliente(page, { codigoDistribuidor: codigo, tarjeta: VISA_COBRO_FALLIDO });
    await cerrarSesion(page);
    manage('cargar_pagos', '--fecha', hoyBogota());
    expect(sql(`SELECT p.estado FROM pago p JOIN suscripcion s ON s.id=p.id_suscripcion JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${a.correo}'`)).toBe('EXITOSO');
    expect(sql(`SELECT p.estado FROM pago p JOIN suscripcion s ON s.id=p.id_suscripcion JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${b.correo}'`)).toBe('FALLIDO');

    const corte = corteLiquidacion();
    const salida = manage('liquidar_comisiones', '--fecha', corte);
    expect(salida).toMatch(new RegExp(`liquidar_comisiones ${corte}: \\d+ distribuidores liquidados`));
    // RN-19/20: categoría Básica (2 referidos <= 100), 10 %, y solo el pago EXITOSO queda comisionado.
    expect(sql(`SELECT count(*), max(nombre_categoria), max(porcentaje), max(clientes_referidos) FROM comision WHERE id_beneficiario=${id}`)).toMatch(/^1\|Básic[ao]\|0\.10\|2$/);
    expect(sql(`SELECT p.estado, p.comisionado, p.id_comision IS NOT NULL FROM pago p JOIN suscripcion s ON s.id=p.id_suscripcion JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${a.correo}'`)).toBe('EXITOSO|t|t');
    expect(sql(`SELECT p.estado, p.comisionado FROM pago p JOIN suscripcion s ON s.id=p.id_suscripcion JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${b.correo}'`)).toBe('FALLIDO|f');

    // Idempotencia: el mismo periodo otra vez no duplica (ya se liquidó y la próxima liquidación avanzó).
    manage('liquidar_comisiones', '--fecha', corte);
    expect(sql(`SELECT count(*) FROM comision WHERE id_beneficiario=${id}`)).toBe('1');

    // Visible por la interfaz de Gestión: el distribuidor tiene 2 referidos.
    await ingresarComo(page, GESTION, /\/gestion$/);
    await page.goto(`/gestion/distribuidores/${id}`);
    await expect(page.getByRole('heading', { name: 'Código y comisión' })).toBeVisible();
    await expect(page.locator('dt', { hasText: 'Referidos' }).locator('xpath=following-sibling::dd[1]')).toHaveText('2');
  });

  test('FA: un distribuidor sin pagos no recibe comisión', async ({ page }) => {
    const u = unico();
    await ingresarComo(page, GESTION, /\/gestion$/);
    const { id } = await crearDistribuidorApi(page, `sinpagos${u}@correo.co`, `${u}08`, `Distribuidora Sin Pagos ${u}`);
    manage('liquidar_comisiones', '--fecha', corteLiquidacion());
    expect(sql(`SELECT count(*) FROM comision WHERE id_beneficiario=${id}`)).toBe('0');
    // Sin pagos solo avanza la próxima liquidación un mes (RN-26).
    expect(sql(`SELECT fecha_proxima_liquidacion FROM distribuidor WHERE id=${id}`)).toBe(sumarMeses(corteLiquidacion(), 1));
  });
});
