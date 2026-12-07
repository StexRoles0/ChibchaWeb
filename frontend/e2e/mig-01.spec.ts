import { expect, Page, test } from '@playwright/test';
import { ADMIN, cabecerasApi, ingresarComo, menu } from './apoyo/acciones';
import { sql } from './apoyo/entorno';

// Una sola migración real por BD: la segunda da REVERTIDA por duplicados (D-06). Las pruebas dependen del orden.
test.describe.configure({ mode: 'serial' });

const yaMigrado = () => sql(`SELECT count(*) FROM usuario WHERE correo='marta.rojas@ejemplo.co'`) !== '0';

async function irAMigracion(page: Page) {
  await ingresarComo(page, ADMIN, /\/admin$/);
  await menu(page).getByRole('link', { name: 'Migración' }).click();
  await expect(page.getByRole('heading', { name: 'Migración de datos legados' })).toBeVisible();
}

async function simular(page: Page, nombre: string) {
  const sim = page.waitForResponse((r) => r.url().endsWith('/api/v1/migraciones/simulacion') && r.request().method() === 'POST');
  const logRespuesta = page.waitForResponse((r) => /\/api\/v1\/migraciones\/\d+\/log$/.test(r.url()));
  await page.getByRole('button', { name: nombre }).click();
  const r = await sim;
  expect(r.status()).toBe(201);
  const simulacion = (await r.json()) as { idProceso: number; exito: boolean; registrosLeidos: number };
  const log = (await (await logRespuesta).json()) as { registrosValidos: number; registrosInvalidos: number; entradas: string[] };
  return { ...simulacion, validos: log.registrosValidos, invalidos: log.registrosInvalidos, entradas: log.entradas };
}

test.describe('CU-MIG-01 Migrar registros legados', () => {
  test('FP: simulación (log INFO/ERROR, sin escribir datos) -> migración real EJECUTADA -> reporte final', async ({ page }) => {
    test.skip(yaMigrado(), 'El entorno ya tiene la migración real: recrea la BD e2e (npm run e2e).');
    await irAMigracion(page);
    await expect(page.getByRole('button', { name: 'Ejecutar migración real' })).toHaveCount(0); // sin simulación no hay botón

    const resultado = await simular(page, 'Ejecutar simulación');
    expect(resultado.exito).toBe(true);
    expect(resultado.validos).toBeGreaterThan(0);
    expect(resultado.invalidos).toBeGreaterThan(0);
    // La simulación no escribe datos de negocio (RN-33).
    expect(sql(`SELECT count(*) FROM usuario WHERE correo='marta.rojas@ejemplo.co'`)).toBe('0');

    const log = page.getByRole('region', { name: 'Log de la simulación' });
    await expect(log.getByRole('row', { name: /INFO.*CLIENTE.*L-001/ })).toBeVisible();
    await expect(log.getByRole('row', { name: /ERROR.*CLIENTE.*L-006/ })).toBeVisible();
    await expect(page.getByText(`${resultado.validos} registros válidos · ${resultado.invalidos} inválidos`)).toBeVisible();
    await expect(log.locator('tr.info, tr.error').first()).toBeVisible();

    await page.getByRole('button', { name: 'Ejecutar migración real' }).click();
    const dialogo = page.getByRole('dialog', { name: 'Ejecutar la migración real' });
    await expect(dialogo).toContainText(`${resultado.validos} válidos`);
    const ejec = page.waitForResponse((r) => r.url().endsWith(`/api/v1/migraciones/${resultado.idProceso}/ejecucion`));
    const reporte = page.waitForResponse((r) => r.url().endsWith(`/api/v1/migraciones/${resultado.idProceso}/reporte`));
    await dialogo.getByRole('button', { name: 'Ejecutar migración' }).click();
    const r = await ejec;
    expect(r.status()).toBe(200);
    expect(await r.json()).toMatchObject({ exito: true, estado: 'EJECUTADA' });
    const rep = await (await reporte).json();
    expect(rep).toMatchObject({ idProceso: resultado.idProceso });
    expect(rep.clientesMigrados).toBeGreaterThan(0);
    await expect(page.getByRole('status').filter({ hasText: 'Migración ejecutada' })).toContainText('Clientes migrados');
    await expect(page.getByRole('button', { name: 'Ejecutar migración real' })).toBeDisabled();

    // Persistido: los clientes válidos existen (sin cuenta de acceso, RN-28) y los inválidos no.
    expect(sql(`SELECT count(*) FROM usuario WHERE correo='marta.rojas@ejemplo.co' AND tipo='CLIENTE'`)).toBe('1');
    expect(sql(`SELECT count(*) FROM usuario WHERE correo='correo-sin-arroba'`)).toBe('0');
    expect(sql(`SELECT count(*) FROM cuenta_acceso c JOIN usuario u ON u.id=c.id_titular WHERE u.correo='marta.rojas@ejemplo.co'`)).toBe('0');
    expect(sql(`SELECT estado FROM proceso_migracion WHERE id=${resultado.idProceso}`)).toBe('EJECUTADA');
    // Y por la interfaz del Administrador: el cliente migrado se encuentra en M-16 (Consultas).
    await page.goto('/admin/consultas?tipo=CLIENTE');
    await page.getByLabel('Buscar clientes').fill('marta.rojas@ejemplo.co');
    await expect(page.getByRole('row', { name: /marta\.rojas@ejemplo\.co/ })).toBeVisible();
  });

  test('FA: una segunda migración real da REVERTIDA por duplicados, muestra la causa y no cambia nada', async ({ page }) => {
    const antes = sql(`SELECT count(*) FROM usuario`);
    await irAMigracion(page);
    const resultado = await simular(page, 'Ejecutar simulación');
    await page.getByRole('button', { name: 'Ejecutar migración real' }).click();
    const ejec = page.waitForResponse((r) => r.url().endsWith(`/api/v1/migraciones/${resultado.idProceso}/ejecucion`));
    await page.getByRole('dialog').getByRole('button', { name: 'Ejecutar migración' }).click();
    expect(await (await ejec).json()).toMatchObject({ exito: false, estado: 'REVERTIDA' });
    await expect(page.getByRole('alert').filter({ hasText: 'La migración quedó revertida' })).toBeVisible();
    expect(sql(`SELECT count(*) FROM usuario`)).toBe(antes);
    expect(sql(`SELECT estado FROM proceso_migracion WHERE id=${resultado.idProceso}`)).toBe('REVERTIDA');
  });

  test('FA: Cancelar la migración -> CANCELADA, se conserva el log y no se escribe nada', async ({ page }) => {
    const antes = sql(`SELECT count(*) FROM usuario`);
    await irAMigracion(page);
    const resultado = await simular(page, 'Ejecutar simulación');
    await page.getByRole('button', { name: 'Cancelar migración' }).click();
    const cancel = page.waitForResponse((r) => r.url().endsWith(`/api/v1/migraciones/${resultado.idProceso}/cancelacion`));
    await page.getByRole('dialog', { name: 'Cancelar la migración' }).getByRole('button', { name: 'Cancelar migración' }).click();
    expect(await (await cancel).json()).toMatchObject({ exito: true });
    await expect(page.getByRole('status').filter({ hasText: /cancelad/i })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Ejecutar migración real' })).toBeDisabled();
    await expect(page.getByRole('region', { name: 'Log de la simulación' })).toBeVisible(); // el log se conserva
    expect(sql(`SELECT count(*) FROM usuario`)).toBe(antes);
    expect(sql(`SELECT estado FROM proceso_migracion WHERE id=${resultado.idProceso}`)).toBe('CANCELADA');
  });

  test('FA: ejecutar o cancelar sobre un proceso ya cancelado -> exito=false; un proceso inexistente -> 404', async ({ page }) => {
    await ingresarComo(page, ADMIN, /\/admin$/);
    const h = await cabecerasApi(page);
    const sim = await page.request.post('/api/v1/migraciones/simulacion', { headers: h });
    const { idProceso } = await sim.json();
    const cancel = await page.request.post(`/api/v1/migraciones/${idProceso}/cancelacion`, { headers: h });
    expect(cancel.status()).toBe(200);
    expect(await cancel.json()).toMatchObject({ exito: true });
    const ejecutar = await page.request.post(`/api/v1/migraciones/${idProceso}/ejecucion`, { headers: h });
    expect((await ejecutar.json()).exito).toBe(false);
    const otraVez = await page.request.post(`/api/v1/migraciones/${idProceso}/cancelacion`, { headers: h });
    expect((await otraVez.json()).exito).toBe(false);
    const inexistente = await page.request.post('/api/v1/migraciones/99999999/ejecucion', { headers: h });
    expect(inexistente.status()).toBe(404);
  });
});
