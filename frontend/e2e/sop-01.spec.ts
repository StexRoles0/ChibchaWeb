import { expect, test } from '@playwright/test';
import { GESTION, ingresarComo, menu, registrarCliente } from './apoyo/acciones';
import { sql, unico } from './apoyo/entorno';

test.describe('CU-SOP-01 Registrar ticket', () => {
  test('FP (cliente): M-10 valida y registra el ticket ABIERTO en el nivel 1 y muestra su número (sin sitio ni tabla Mis tickets)', async ({ page }) => {
    const u = unico();
    const d = await registrarCliente(page);
    await menu(page).getByRole('link', { name: 'Soporte' }).click();
    await expect(page).toHaveURL(/\/cliente\/soporte$/);
    await expect(page.getByLabel(/Sitio afectado/)).toHaveCount(0); // D-20
    await expect(page.getByText('Mis tickets')).toHaveCount(0); // D-18

    await page.getByLabel('Tipo de novedad').selectOption('RENDIMIENTO');
    await page.getByLabel('Describe el problema').fill(`El sitio tarda en cargar ${u}`);
    const validacion = page.waitForResponse((r) => r.url().endsWith('/api/v1/tickets/validacion'));
    const envio = page.waitForResponse((r) => r.url().endsWith('/api/v1/tickets') && r.request().method() === 'POST');
    await page.getByRole('button', { name: 'Enviar ticket' }).click();
    expect((await validacion).status()).toBe(200);
    const r = await envio;
    expect(r.status()).toBe(201);
    const { idGenerado } = await r.json();
    await expect(page.getByRole('status').filter({ hasText: `Ticket #${idGenerado} registrado` })).toBeVisible();

    // Persistido: ABIERTO en el nivel 1 y sin sitio afectado (D-20).
    expect(sql(`SELECT t.estado, n.orden, t.categoria, t.id_sitio_afectado IS NULL FROM ticket t JOIN nivel_servicio n ON n.id=t.id_nivel_actual JOIN usuario u ON u.id=t.id_reportante WHERE u.correo='${d.correo}'`)).toBe('ABIERTO|1|RENDIMIENTO|t');
  });

  test('FP (empleado): cualquier empleado reporta una novedad desde /soporte/reportar', async ({ page }) => {
    const u = unico();
    await ingresarComo(page, GESTION, /\/gestion$/);
    await menu(page).getByRole('link', { name: 'Reportar novedad' }).click();
    await expect(page).toHaveURL(/\/soporte\/reportar$/);
    await page.getByLabel('Tipo de novedad').selectOption('CORREO');
    await page.getByLabel('Describe el problema').fill(`Novedad de gestión ${u}`);
    await page.getByRole('button', { name: 'Enviar ticket' }).click();
    await expect(page.getByRole('status').filter({ hasText: /Ticket #\d+ registrado/ })).toBeVisible();
    expect(sql(`SELECT t.estado, n.orden FROM ticket t JOIN nivel_servicio n ON n.id=t.id_nivel_actual WHERE t.descripcion='Novedad de gestión ${u}'`)).toBe('ABIERTO|1');
  });

  test('FA: descripción vacía no se envía; el backend la rechaza en validarTicket con "descripcion: ..."', async ({ page }) => {
    await registrarCliente(page);
    await page.goto('/cliente/soporte');
    await page.getByRole('button', { name: 'Enviar ticket' }).click();
    await expect(page.locator('#descripcion-error')).toBeVisible();

    const r = await page.request.post('/api/v1/tickets/validacion', {
      headers: { 'X-CSRFToken': (await page.context().cookies()).find((c) => c.name === 'csrftoken')?.value ?? '', 'Content-Type': 'application/json' },
      data: { categoria: 'OTRA', descripcion: '' },
    });
    expect(r.status()).toBe(200);
    const v = await r.json();
    expect(v.valido).toBe(false);
    expect(v.errores.some((e: string) => e.startsWith('descripcion:'))).toBe(true);
  });
});
