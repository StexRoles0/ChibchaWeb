import { expect, test } from '@playwright/test';
import { registrarCliente } from './apoyo/acciones';
import { sql, unico } from './apoyo/entorno';

test.describe('CU-DOM-02 Generar y enviar solicitud XML', () => {
  test('FP: registrar (REGISTRADA) y luego enviar el XML deja la solicitud ENVIADA con fecha de envío (D-19)', async ({ page }) => {
    const u = unico();
    const d = await registrarCliente(page);
    await page.goto('/cliente/dominios');
    await page.getByLabel('Nombre del dominio').fill(`xml${u}`);
    await page.getByLabel('Extensión').selectOption('.org');
    const registro = page.waitForResponse((r) => r.url().endsWith('/api/v1/dominios/solicitudes') && r.request().method() === 'POST');
    const envio = page.waitForResponse((r) => r.url().endsWith('/api/v1/dominios/solicitudes/envio'));
    await page.getByRole('button', { name: 'Enviar solicitud' }).click();
    expect(await (await registro).json()).toMatchObject({ exito: true });
    const e = await (await envio).json();
    expect(e).toMatchObject({ exito: true });
    expect(e.xmlGenerado).toContain(`<nombre>xml${u}</nombre>`);
    await expect(page.getByText(`xml${u}.org`, { exact: false })).toBeVisible();
    expect(sql(`SELECT s.estado, s.fecha_envio >= s.fecha_solicitud FROM solicitud_dominio s JOIN usuario u ON u.id=s.id_solicitante WHERE u.correo='${d.correo}'`)).toBe('ENVIADA|t');
  });

  test('FA: registrador caído (dominio con "caida") -> la solicitud queda PENDIENTE_REENVIO con aviso; puede enviar una nueva', async ({ page }) => {
    const u = unico();
    const d = await registrarCliente(page);
    await page.goto('/cliente/dominios');
    await page.getByLabel('Nombre del dominio').fill(`caida${u}`);
    await page.getByLabel('Extensión').selectOption('.com');
    const envio = page.waitForResponse((r) => r.url().endsWith('/api/v1/dominios/solicitudes/envio'));
    await page.getByRole('button', { name: 'Enviar solicitud' }).click();
    const r = await envio;
    expect(r.status()).toBe(200);
    expect(await r.json()).toMatchObject({ exito: false });
    await expect(page.getByText('Pendiente de reenvío', { exact: true })).toBeVisible();
    await expect(page.locator('.aviso.advertencia')).toContainText(`caida${u}.com`);
    await expect(page.locator('.aviso.advertencia')).toContainText('se reenviará');
    expect(sql(`SELECT s.estado, s.fecha_envio IS NULL FROM solicitud_dominio s JOIN usuario u ON u.id=s.id_solicitante WHERE u.correo='${d.correo}'`)).toBe('PENDIENTE_REENVIO|t');

    // Una solicitud nueva sí se envía.
    await page.getByLabel('Nombre del dominio').fill(`bueno${u}`);
    await page.getByRole('button', { name: 'Enviar solicitud' }).click();
    await expect(page.getByText('Enviada al registrador')).toBeVisible();
    expect(sql(`SELECT count(*) FROM solicitud_dominio s JOIN usuario u ON u.id=s.id_solicitante WHERE u.correo='${d.correo}'`)).toBe('2');
  });
});
