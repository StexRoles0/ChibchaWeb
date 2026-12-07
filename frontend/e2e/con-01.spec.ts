import { expect, test } from '@playwright/test';
import { ADMIN, GESTION, ingresarComo, menu, registrarCliente, cerrarSesion, SOPORTE } from './apoyo/acciones';

test.describe('CU-CON-01 Consultar listado', () => {
  test('FP: M-16 (Administrador) lista clientes con el selector de tipo y la búsqueda local', async ({ page }) => {
    const d = await registrarCliente(page);
    await cerrarSesion(page);
    await ingresarComo(page, ADMIN, /\/admin$/);
    const lista = page.waitForResponse((r) => r.url().endsWith('/api/v1/consultas/CLIENTE') && r.request().method() === 'GET');
    await menu(page).getByRole('link', { name: 'Consultas' }).click();
    expect((await lista).status()).toBe(200);
    await expect(page).toHaveURL(/\/admin\/consultas/);
    await expect(page.getByRole('button', { name: 'Clientes' })).toHaveAttribute('aria-pressed', 'true');
    const tabla = page.getByRole('table', { name: 'Listado de clientes' });
    // La búsqueda se hace en el frontend: no vuelve a llamar al backend (D-17).
    let peticiones = 0;
    page.on('request', (r) => { if (r.url().includes('/api/v1/consultas/CLIENTE') && r.method() === 'GET') peticiones++; });
    await page.getByLabel('Buscar clientes').fill(d.correo.toUpperCase());
    await expect(tabla.getByRole('row', { name: new RegExp(d.correo) })).toBeVisible();
    await expect(tabla.getByRole('row')).toHaveCount(2);
    await page.getByLabel('Buscar clientes').fill('no-existe-ningun-cliente-asi');
    await expect(page.getByText('Ningún cliente coincide con la búsqueda.')).toBeVisible();
    expect(peticiones).toBe(0);
  });

  test('FP: el selector cambia el tipo: Empleados y Distribuidores usan consultarListado(tipoEntidad)', async ({ page }) => {
    await ingresarComo(page, ADMIN, /\/admin$/);
    await page.goto('/admin/consultas');
    for (const [boton, tipo, texto] of [['Empleados', 'EMPLEADO', 'Sergio Soporte'], ['Distribuidores', 'DISTRIBUIDOR', 'Andes Digital SAS']]) {
      const r = page.waitForResponse((x) => x.url().endsWith(`/api/v1/consultas/${tipo}`));
      await page.getByRole('button', { name: boton }).click();
      expect((await r).status()).toBe(200);
      await expect(page).toHaveURL(new RegExp(`tipo=${tipo}`));
      await expect(page.getByRole('table', { name: `Listado de ${boton.toLowerCase()}` }).getByRole('row', { name: new RegExp(texto) })).toBeVisible();
    }
  });

  test('FP: Gestión consulta empleados (M-12) y distribuidores (M-15) con la misma operación, y su menú ya no tiene Clientes', async ({ page }) => {
    await ingresarComo(page, GESTION, /\/gestion$/);
    await expect(menu(page).getByRole('link', { name: 'Clientes' })).toHaveCount(0);
    for (const [tipo, texto, campo] of [['EMPLEADO', 'Sergio Soporte', 1], ['DISTRIBUIDOR', 'Andes Digital SAS', 1]] as const) {
      const r = await page.request.get(`/api/v1/consultas/${tipo}`);
      expect(r.status()).toBe(200);
      const cuerpo = await r.json(); // ResultadoConsulta: una línea por registro, id primero
      expect(cuerpo.exito).toBe(true);
      expect(cuerpo.registros.map((f: string) => f.split('|')[campo])).toContain(texto);
    }
    await page.goto('/admin/consultas');
    await expect(page).toHaveURL(/\/no-autorizado$/); // M-16 es solo del Administrador
  });

  test('FA (permisos): Gestión no consulta TICKET (403 SIN_PERMISO) y Soporte no consulta registros', async ({ page }) => {
    await ingresarComo(page, GESTION, /\/gestion$/);
    const t = await page.request.get('/api/v1/consultas/TICKET/1');
    expect(t.status()).toBe(403);
    expect((await t.json()).codigo).toBe('SIN_PERMISO');
    await cerrarSesion(page);

    await ingresarComo(page, SOPORTE, /\/soporte\/bandeja$/);
    const c = await page.request.get('/api/v1/consultas/CLIENTE');
    expect(c.status()).toBe(403);
    await page.goto('/admin/consultas');
    await expect(page).toHaveURL(/\/no-autorizado$/);
    await expect(page.getByText(/No tienes permiso/i).first()).toBeVisible();
  });

  test('FA: sin sesión la consulta responde 401 NO_AUTENTICADO', async ({ request }) => {
    const r = await request.get('/api/v1/consultas/CLIENTE');
    expect(r.status()).toBe(401);
    expect((await r.json()).codigo).toBe('NO_AUTENTICADO');
  });
});
