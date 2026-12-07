import { expect, test } from '@playwright/test';
import {
  datosRegistro, ingresar, llenarPaso1, llenarPaso2, llenarPaso3, principal, registrarCliente, VISA_RECHAZADA_VALIDADOR,
} from './apoyo/acciones';
import { hoyBogota, sql } from './apoyo/entorno';

test.describe('CU-AUTH-03 Registrarse', () => {
  test('FP: M-02 -> M-03 (monto en vivo) -> M-04 -> Crear cuenta -> M-05, con distribuidor y datos persistidos', async ({ page }) => {
    const d = datosRegistro({ codigoDistribuidor: 'DIS-ANDES1' });
    await ingresar(page, d.correo);
    await expect(page).toHaveURL(/\/registro\/datos$/);
    await llenarPaso1(page, d); // llama POST /auth/registro/validacion

    // M-03: la vista previa usa RN-01 (Oro 10 x 6 meses, -10 % = 54.00).
    await expect(page).toHaveURL(/\/registro\/plan$/);
    await page.getByRole('radio', { name: /Chibcha-Oro/ }).check({ force: true });
    await page.getByRole('radio', { name: /Semestral/ }).check({ force: true });
    const resumen = page.getByRole('region', { name: 'Resumen del monto' });
    await expect(resumen).toContainText('Total por periodo');
    await expect(resumen).toContainText('54.00');
    await page.getByRole('button', { name: 'Continuar' }).click();

    // M-04: la franquicia se detecta al escribir el número.
    await expect(page).toHaveURL(/\/registro\/pago$/);
    await page.getByLabel('Número de tarjeta').fill(d.tarjeta);
    await expect(page.getByLabel('Franquicia')).toHaveValue('VISA');
    await page.getByLabel('Vencimiento').fill('12/30');
    await page.getByLabel('Código de seguridad').fill('123');
    await expect(page.getByLabel('Código de seguridad')).toHaveAttribute('type', 'password');
    // El código de distribuidor se verifica al salir del campo y muestra el nombre del distribuidor.
    const verificacion = page.waitForResponse((r) => r.url().endsWith('/api/v1/auth/registro/codigo-distribuidor'));
    await page.getByLabel(/Código de distribuidor/).fill(d.codigoDistribuidor!);
    await page.getByLabel(/Código de distribuidor/).blur();
    expect((await verificacion).status()).toBe(200);
    await expect(page.getByText(/Distribuidor: /)).toBeVisible();
    const registro = page.waitForResponse((r) => r.url().endsWith('/api/v1/auth/registro'));
    await page.getByRole('button', { name: 'Crear cuenta' }).click();
    const r = await registro;
    expect(r.status()).toBe(201);
    expect(await r.json()).toMatchObject({ exito: true, enContingencia: false });
    await expect(page).toHaveURL(/\/cliente$/);

    // Persistido y visible por otro endpoint (GET /clientes/me) en M-06.
    await page.goto('/cliente/perfil');
    const perfil = principal(page);
    await expect(perfil).toContainText(d.correo);
    await expect(perfil).toContainText('Chibcha-Oro');
    await expect(perfil).toContainText('Semestral');
    await expect(perfil).toContainText('4242');
    await expect(perfil).not.toContainText(d.tarjeta);
    // RN-04: suscripción con fechaInicio = fechaCorte = hoy.
    expect(
      sql(`SELECT s.fecha_inicio, s.fecha_corte FROM suscripcion s JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${d.correo}'`),
    ).toBe(`${hoyBogota()}|${hoyBogota()}`);
    // El distribuidor quedó asociado (RN-11): se ve en el detalle del cliente que consulta el administrador (M-16).
    expect(sql(`SELECT count(*) FROM cliente c JOIN usuario u ON u.id=c.id JOIN distribuidor d ON d.id=c.id_distribuidor WHERE u.correo='${d.correo}' AND d.codigo='DIS-ANDES1'`)).toBe('1');
  });

  test('FA: tarjeta ...0002 rechazada por el validador -> error bajo el campo (validacion-pago) y no se crea nada; con otra tarjeta se completa', async ({ page }) => {
    const d = datosRegistro({ tarjeta: VISA_RECHAZADA_VALIDADOR });
    await ingresar(page, d.correo);
    await llenarPaso1(page, d);
    await llenarPaso2(page, d);
    await expect(page).toHaveURL(/\/registro\/pago$/);
    await page.getByLabel('Número de tarjeta').fill(d.tarjeta);
    await page.getByLabel('Vencimiento').fill('12/30');
    await page.getByLabel('Código de seguridad').fill('123');
    const validacion = page.waitForResponse((r) => r.url().endsWith('/api/v1/auth/registro/validacion-pago'));
    await page.getByRole('button', { name: 'Crear cuenta' }).click();
    const r = await validacion;
    expect(r.status()).toBe(200); // las reglas de negocio no son errores HTTP
    const cuerpo = await r.json();
    expect(cuerpo.valido).toBe(false);
    expect(cuerpo.errores.some((e: string) => e.startsWith('numeroTarjeta:'))).toBe(true);
    await expect(page).toHaveURL(/\/registro\/pago$/);
    await expect(page.locator('#numeroTarjeta-error')).toBeVisible();
    expect(sql(`SELECT count(*) FROM usuario WHERE correo='${d.correo}'`)).toBe('0');

    // Corregir la tarjeta y reintentar: el registro se completa con los datos de los pasos anteriores.
    await page.getByLabel('Número de tarjeta').fill('4242424242424242');
    await page.getByLabel('Código de seguridad').fill('123');
    await page.getByRole('button', { name: 'Crear cuenta' }).click();
    await expect(page).toHaveURL(/\/cliente$/);
    expect(sql(`SELECT count(*) FROM usuario WHERE correo='${d.correo}'`)).toBe('1');
  });

  test('FA: código de distribuidor inexistente -> aviso "el registro seguirá sin distribuidor" y la cuenta se crea igual', async ({ page }) => {
    const d = datosRegistro({ codigoDistribuidor: 'DIS-NOEXIS' });
    await ingresar(page, d.correo);
    await llenarPaso1(page, d);
    await llenarPaso2(page, d);
    await llenarPaso3(page, d); // verifica el código al salir del campo y pulsa Crear cuenta
    await expect(page).toHaveURL(/\/cliente$/);
    expect(sql(`SELECT count(*) FROM usuario WHERE correo='${d.correo}'`)).toBe('1');
    expect(sql(`SELECT count(*) FROM cliente c JOIN usuario u ON u.id=c.id WHERE u.correo='${d.correo}' AND c.id_distribuidor IS NOT NULL`)).toBe('0');
  });

  test('FA: M-04 muestra "Código no válido, el registro seguirá sin distribuidor" al salir del campo', async ({ page }) => {
    const d = datosRegistro();
    await ingresar(page, d.correo);
    await llenarPaso1(page, d);
    await llenarPaso2(page, d);
    await expect(page).toHaveURL(/\/registro\/pago$/);
    await page.getByLabel(/Código de distribuidor/).fill('DIS-NOEXIS');
    await page.getByLabel(/Código de distribuidor/).blur();
    await expect(page.getByText('Código no válido, el registro seguirá sin distribuidor.')).toBeVisible();
  });

  test('FA: Cancelar (Volver en el paso 1) borra la identidad pendiente y vuelve a M-01', async ({ page }) => {
    const d = datosRegistro();
    await ingresar(page, d.correo);
    await expect(page).toHaveURL(/\/registro\/datos$/);
    await page.getByRole('button', { name: 'Volver' }).click();
    await expect(page).toHaveURL(/\/acceso$/);
    await page.goto('/registro/datos');
    await expect(page).toHaveURL(/\/acceso$/); // la guarda identidadPendiente ya no deja pasar
    expect((await page.request.get('/api/v1/auth/sesion')).status()).toBe(401);
    expect(sql(`SELECT count(*) FROM usuario WHERE correo='${d.correo}'`)).toBe('0');
  });
});
