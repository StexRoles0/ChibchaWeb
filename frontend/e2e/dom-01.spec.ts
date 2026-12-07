import { expect, test } from '@playwright/test';
import { cabecerasApi, menu, registrarCliente } from './apoyo/acciones';
import { sql, unico } from './apoyo/entorno';

async function solicitar(page: import('@playwright/test').Page, nombre: string, extension: string) {
  await page.getByLabel('Nombre del dominio').fill(nombre);
  await page.getByLabel('Extensión').selectOption(extension);
  const registro = page.waitForResponse((r) => r.url().endsWith('/api/v1/dominios/solicitudes') && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Enviar solicitud' }).click();
  return registro;
}

test.describe('CU-DOM-01 Registrar solicitud de dominio', () => {
  test('FP: M-09 valida, registra la solicitud (REGISTRADA) y la envía; queda ENVIADA, sin tabla de historial (D-18)', async ({ page }) => {
    const u = unico();
    const d = await registrarCliente(page);
    await menu(page).getByRole('link', { name: 'Dominios' }).click();
    await expect(page.getByRole('heading', { name: 'Solicitar un dominio' })).toBeVisible();
    await expect(page.getByText('Solicitudes enviadas')).toHaveCount(0);

    await page.getByLabel('Nombre del dominio').fill(`Mi-Tienda${u}`);
    await expect(page.getByText(`Mi-Tienda${u}.com tiene un formato válido.`, { exact: false })).toBeVisible();
    const validacion = page.waitForResponse((r) => r.url().endsWith('/api/v1/dominios/solicitudes/validacion'));
    const envio = page.waitForResponse((r) => r.url().endsWith('/api/v1/dominios/solicitudes/envio'));
    const r = await solicitar(page, `Mi-Tienda${u}`, '.co');
    expect((await validacion).status()).toBe(200);
    expect(r.status()).toBe(201);
    expect(await r.json()).toMatchObject({ exito: true, enContingencia: false });
    expect((await (await envio).json()).exito).toBe(true);
    await expect(page.getByText('Enviada al registrador')).toBeVisible();

    // Persistido: el nombre se guarda en minúsculas (RN-16) y la solicitud quedó ENVIADA con fecha de envío (RN-23).
    expect(sql(`SELECT s.nombre, s.extension, s.estado, s.fecha_envio IS NOT NULL FROM solicitud_dominio s JOIN usuario u ON u.id=s.id_solicitante WHERE u.correo='${d.correo}'`)).toBe(`mi-tienda${u}|.co|ENVIADA|t`);
  });

  test('FA: formato inválido -> la interfaz no envía; el backend responde validacion con errores o exito=false; no se guarda nada', async ({ page }) => {
    const d = await registrarCliente(page);
    await page.goto('/cliente/dominios');
    const nombres = ['-guion-al-inicio', 'guion-al-final-', 'con espacio', 'a'.repeat(64)];

    // La validación del frontend es solo ayuda: avisa y no manda la petición.
    let enviado = false;
    page.on('request', (r) => { if (r.url().includes('/api/v1/dominios/solicitudes') && r.method() === 'POST') enviado = true; });
    for (const n of nombres) {
      await page.getByLabel('Nombre del dominio').fill(n);
      await page.getByRole('button', { name: 'Enviar solicitud' }).click();
      await expect(page.locator('#nombre-error')).toBeVisible();
    }
    expect(enviado).toBe(false);

    // El backend vuelve a validar (RN-16): ResultadoValidacion con errores "nombre: ..." y sin registro.
    for (const nombre of nombres) {
      const r = await page.request.post('/api/v1/dominios/solicitudes/validacion', { headers: await cabecerasApi(page), data: { nombre, extension: '.com' } });
      expect(r.status()).toBe(200);
      const v = await r.json();
      expect(v.valido).toBe(false);
      expect(v.errores.some((e: string) => e.startsWith('nombre:'))).toBe(true);
    }
    const ext = await page.request.post('/api/v1/dominios/solicitudes/validacion', { headers: await cabecerasApi(page), data: { nombre: 'valido', extension: '.xyz' } });
    expect((await ext.json()).errores.some((e: string) => e.startsWith('extension:'))).toBe(true);
    expect(sql(`SELECT count(*) FROM solicitud_dominio s JOIN usuario u ON u.id=s.id_solicitante WHERE u.correo='${d.correo}'`)).toBe('0');
  });
});
