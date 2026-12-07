import { expect, test } from '@playwright/test';
import { cabecerasApi, cerrarSesion, crearTicketApi, GESTION, ingresarComo, SOPORTE } from './apoyo/acciones';
import { sql, unico } from './apoyo/entorno';

async function ticketNuevo(page: import('@playwright/test').Page, descripcion: string): Promise<number> {
  await ingresarComo(page, GESTION, /\/gestion$/);
  const id = await crearTicketApi(page, 'BASE_DATOS', descripcion);
  await cerrarSesion(page);
  await ingresarComo(page, SOPORTE, /\/soporte\/bandeja$/);
  return id;
}

test.describe('CU-SOP-03 Enrutar por nivel de servicio', () => {
  test('FP: escalar Soporte -> Gestión -> Desarrollo (último), movimientos con observación, y luego marcar resuelto', async ({ page }) => {
    const u = unico();
    const id = await ticketNuevo(page, `Base de datos caída ${u}`);
    await page.goto(`/soporte/tickets/${id}`);
    const detalle = page.getByLabel('Detalle del ticket');
    const observacion = detalle.getByLabel('Observación');

    // Observación obligatoria (ayuda del formulario).
    await detalle.getByRole('button', { name: 'Escalar a Gestión' }).click();
    await expect(page.locator('#observacion-error')).toBeVisible();

    await observacion.fill('Escalo a gestión');
    let enrutar = page.waitForResponse((r) => r.url().endsWith(`/api/v1/tickets/${id}/escalar`));
    await detalle.getByRole('button', { name: 'Escalar a Gestión' }).click();
    let r1 = await enrutar;
    expect(r1.status()).toBe(200);
    expect(await r1.json()).toMatchObject({ exito: true });
    await expect(detalle).toContainText('ESCALADO');

    await observacion.fill('Escalo a desarrollo');
    enrutar = page.waitForResponse((r) => r.url().endsWith(`/api/v1/tickets/${id}/escalar`));
    await detalle.getByRole('button', { name: 'Escalar a Desarrollo' }).click();
    r1 = await enrutar;
    expect(r1.status()).toBe(200);
    expect(await r1.json()).toMatchObject({ exito: true });

    // Último nivel: ya no se puede escalar y la interfaz lo explica.
    await expect(detalle.getByRole('button', { name: /Escalar/ })).toBeDisabled();
    await expect(detalle.getByText(/último nivel de servicio/)).toBeVisible();

    await observacion.fill('Resuelto por desarrollo');
    enrutar = page.waitForResponse((r) => r.url().endsWith(`/api/v1/tickets/${id}/resolver`));
    await detalle.getByRole('button', { name: 'Marcar resuelto' }).click();
    r1 = await enrutar;
    expect(r1.status()).toBe(200);
    expect(await r1.json()).toMatchObject({ exito: true });
    await expect(detalle.getByText('Este ticket ya está resuelto; no admite más cambios de nivel.')).toBeVisible();

    // Persistido: se recarga el detalle (GET /consultas/TICKET/{id}) con los tres movimientos en orden.
    await page.reload();
    const movimientos = page.getByLabel('Detalle del ticket').locator('.movimientos li');
    await expect(movimientos).toHaveCount(3);
    await expect(movimientos.nth(0)).toContainText('Escalo a gestión');
    await expect(movimientos.nth(1)).toContainText('Escalo a desarrollo');
    await expect(movimientos.nth(2)).toContainText('Resuelto por desarrollo');
    expect(sql(`SELECT t.estado, n.nombre FROM ticket t JOIN nivel_servicio n ON n.id=t.id_nivel_actual WHERE t.id=${id}`)).toBe('RESUELTO|Desarrollo');
    expect(sql(`SELECT count(*) FROM movimiento_ticket WHERE id_ticket=${id}`)).toBe('3');
  });

  test('FA: escalar en el último nivel -> exito=false con mensaje (pantalla desactualizada que aún ofrece Escalar)', async ({ browser }) => {
    const u = unico();
    const contexto = await browser.newContext();
    const a = await contexto.newPage();
    const id = await ticketNuevo(a, `Ticket de carrera ${u}`);
    await a.goto(`/soporte/tickets/${id}`);
    const detalleA = a.getByLabel('Detalle del ticket');
    await detalleA.getByLabel('Observación').fill('Primer escalado');
    await detalleA.getByRole('button', { name: 'Escalar a Gestión' }).click();
    await expect(detalleA).toContainText('ESCALADO');
    // A queda mostrando "Escalar a Desarrollo" habilitado.
    const escalarA = detalleA.getByRole('button', { name: 'Escalar a Desarrollo' });
    await expect(escalarA).toBeEnabled();

    // Otra persona de Soporte (misma cuenta, otra pestaña) lo lleva al último nivel.
    const b = await contexto.newPage();
    const r = await b.request.post(`/api/v1/tickets/${id}/escalar`, { headers: await cabecerasApi(a), data: { observacion: 'Escalado desde otra pestaña' } });
    expect(r.status()).toBe(200);
    expect(await r.json()).toMatchObject({ exito: true });

    await detalleA.getByLabel('Observación').fill('Intento en el último nivel');
    const intento = a.waitForResponse((x) => x.url().endsWith(`/api/v1/tickets/${id}/escalar`));
    await escalarA.click();
    const respuesta = await intento;
    expect(respuesta.status()).toBe(200); // una regla de negocio incumplida no es un error HTTP
    expect(await respuesta.json()).toMatchObject({ exito: false });
    await expect(detalleA.getByRole('alert')).toBeVisible();
    // No se creó ningún movimiento extra: 2 (el de A y el de B).
    expect(sql(`SELECT count(*) FROM movimiento_ticket WHERE id_ticket=${id}`)).toBe('2');
    await contexto.close();
  });

  test('FA: enrutar un ticket ya RESUELTO -> exito=false; sin observación -> exito=false', async ({ page }) => {
    const u = unico();
    const id = await ticketNuevo(page, `Ticket resuelto ${u}`);
    const h = await cabecerasApi(page);
    const sinObs = await page.request.post(`/api/v1/tickets/${id}/resolver`, { headers: h, data: { observacion: '' } });
    expect(sinObs.status()).toBe(200);
    expect((await sinObs.json()).exito).toBe(false);
    const ok = await page.request.post(`/api/v1/tickets/${id}/resolver`, { headers: h, data: { observacion: 'Listo' } });
    expect((await ok.json()).exito).toBe(true);
    for (const accion of ['escalar', 'resolver']) {
      const r = await page.request.post(`/api/v1/tickets/${id}/${accion}`, { headers: h, data: { observacion: 'Otra vez' } });
      expect(r.status()).toBe(200);
      expect((await r.json()).exito).toBe(false);
    }
  });
});
