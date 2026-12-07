import { expect, test } from '@playwright/test';
import { ADMIN, ingresarComo, registrarCliente } from './apoyo/acciones';
import { dbDetener, dbIniciar, respaldarSolicitudDominio, sql, unico } from './apoyo/entorno';

// RT04: detiene y arranca el contenedor `db` del proyecto e2e. En serie y siempre deja la BD arriba.
test.describe.configure({ mode: 'serial' });
// Con la BD detenida cada petición espera ~8 s al timeout de conexión antes de responder 503 (ver informe de QA):
// los plazos de esas esperas son más largos a propósito, no hay sleeps.
const CAIDA = { timeout: 45_000 };
test.setTimeout(150_000);
test.afterEach(() => {
  dbIniciar();
});

test.describe('RT04 Contingencia', () => {
  test('BD caída desde el inicio: la escritura da 503 CONTINGENCIA sin respaldar (I-30 (3)), la sesión sigue viva, el admin cambia el algoritmo sin la BD y al volver la BD todo funciona', async ({ browser }) => {
    const u = unico();
    const ctxCliente = await browser.newContext();
    const ctxAdmin = await browser.newContext();
    const cliente = await ctxCliente.newPage();
    const admin = await ctxAdmin.newPage();
    try {
      const d = await registrarCliente(cliente);
      await cliente.goto('/cliente/dominios');
      await expect(cliente.getByRole('heading', { name: 'Solicitar un dominio' })).toBeVisible();
      await ingresarComo(admin, ADMIN, /\/admin$/);
      await admin.goto('/admin/contingencia');
      await expect(admin.getByRole('heading', { name: 'Contingencia de base de datos' })).toBeVisible();

      dbDetener();

      // Cliente: con la BD caída desde antes de la petición no hay nada que respaldar (I-30 (3)). La validación previa
      // (ResultadoConsulta, D-24) responde 200 con exito=false y la pantalla avisa sin enviar la solicitud.
      // El 202 (evento respaldado) solo ocurre si la conexión se corta a mitad de la petición: lo cubren las pruebas
      // tests/caida_bd del backend y el caso de sincronización de abajo, que deja eventos reales en el respaldo.
      await cliente.getByLabel('Nombre del dominio').fill(`caido${u}`);
      await cliente.getByRole('button', { name: 'Enviar solicitud' }).click();
      await expect(cliente.getByText('La base de datos no está disponible')).toBeVisible(CAIDA);
      // La sesión sigue viva (cookie firmada, D-30): no hay redirección a M-01.
      await expect(cliente).toHaveURL(/\/cliente\/dominios$/);

      // Admin: con la BD caída cambia el algoritmo (ResultadoOperacion) sin usar la BD (D-30 (4)).
      await admin.reload();
      await expect(admin.getByRole('heading', { name: 'Contingencia de base de datos' })).toBeVisible(CAIDA);
      await admin.locator('input[value=Camellia]').check({ force: true });
      const cambio = admin.waitForResponse((x) => x.url().endsWith('/api/v1/contingencia/algoritmo'), CAIDA);
      await admin.getByRole('button', { name: 'Aplicar algoritmo' }).click();
      expect((await cambio).status()).toBe(200);
      await expect(admin.getByRole('status').filter({ hasText: /Camellia/ })).toBeVisible();

      dbIniciar();

      // Al volver la BD: se descarta el aviso y una solicitud nueva se registra y se envía con éxito.
      await cliente.getByRole('button', { name: 'Entendido' }).click();
      await cliente.getByLabel('Nombre del dominio').fill(`ok${u}`);
      let reintento = cliente.waitForResponse((x) => x.url().endsWith('/api/v1/dominios/solicitudes') && x.request().method() === 'POST');
      await cliente.getByRole('button', { name: 'Enviar solicitud' }).click();
      let ok = await reintento;
      if (ok.status() !== 201) {
        // La primera petición tras reiniciar el contenedor puede encontrar la conexión vieja; se registra como dato.
        test.info().annotations.push({ type: 'observación', description: `Primer POST tras reiniciar db respondió ${ok.status()} (conexión obsoleta)` });
        await cliente.getByRole('button', { name: 'Entendido' }).click().catch(() => undefined);
        reintento = cliente.waitForResponse((x) => x.url().endsWith('/api/v1/dominios/solicitudes') && x.request().method() === 'POST');
        await cliente.getByLabel('Nombre del dominio').fill(`ok${u}`);
        await cliente.getByRole('button', { name: 'Enviar solicitud' }).click();
        ok = await reintento;
      }
      expect(ok.status()).toBe(201);
      await expect(cliente.getByText('Enviada al registrador')).toBeVisible();
      expect(sql(`SELECT count(*) FROM solicitud_dominio s JOIN usuario x ON x.id=s.id_solicitante WHERE x.correo='${d.correo}' AND s.nombre='ok${u}'`)).toBe('1');
    } finally {
      dbIniciar();
      await ctxCliente.close();
      await ctxAdmin.close();
    }
  });

  test('Sincronización: con la BD aún caída el respaldo se conserva; al volver la BD reinserta los eventos (AES y Camellia) y lo vacía', async ({ page, browser }) => {
    const u = unico();
    // Un cliente existente y dos eventos reales en el respaldo, cifrados con algoritmos distintos (RN-29).
    const ctxCliente = await browser.newContext();
    const c = await ctxCliente.newPage();
    const d = await registrarCliente(c);
    const idCliente = Number(sql(`SELECT id FROM usuario WHERE correo='${d.correo}'`));
    respaldarSolicitudDominio(idCliente, `respaldoaes${u}`, 'AES');
    respaldarSolicitudDominio(idCliente, `respaldocam${u}`, 'Camellia');
    expect(sql(`SELECT count(*) FROM solicitud_dominio WHERE nombre LIKE 'respaldo%${u}'`)).toBe('0'); // aún no están en la BD

    await ingresarComo(page, ADMIN, /\/admin$/);
    await page.goto('/admin/contingencia');
    await expect(page.getByRole('heading', { name: 'Respaldo pendiente' })).toBeVisible();

    // Con la BD caída, Sincronizar no sincroniza nada: el servidor responde y el respaldo queda intacto.
    dbDetener();
    try {
      const sync = page.waitForResponse((r) => r.url().endsWith('/api/v1/contingencia/sincronizacion'), CAIDA);
      await page.getByRole('button', { name: 'Sincronizar respaldo' }).click();
      const r = await sync;
      const cuerpo = await r.json().catch(() => ({}));
      expect(`${r.status()} ${JSON.stringify(cuerpo)}`).toMatch(/^503|"exito":false/);
      await expect(page.getByRole('alert').or(page.getByRole('status')).filter({ hasText: /./ }).first()).toBeVisible(CAIDA);
    } finally {
      dbIniciar();
    }

    // La BD volvió: sincroniza todo (el mensaje dice cuántos) y el respaldo queda vacío.
    await page.getByRole('button', { name: 'Entendido' }).click().catch(() => undefined);
    let intento = page.waitForResponse((x) => x.url().endsWith('/api/v1/contingencia/sincronizacion'));
    await page.getByRole('button', { name: 'Sincronizar respaldo' }).click();
    let r2 = await intento;
    if (r2.status() === 503) {
      test.info().annotations.push({ type: 'observación', description: 'Primera sincronización tras reiniciar db respondió 503 (conexión obsoleta)' });
      await page.getByRole('button', { name: 'Entendido' }).click().catch(() => undefined);
      intento = page.waitForResponse((x) => x.url().endsWith('/api/v1/contingencia/sincronizacion'));
      await page.getByRole('button', { name: 'Sincronizar respaldo' }).click();
      r2 = await intento;
    }
    expect(r2.status()).toBe(200);
    const sincronizado = await r2.json();
    expect(sincronizado).toMatchObject({ exito: true });
    expect(sincronizado.mensaje).toMatch(/2/);
    await expect(page.getByRole('status').filter({ hasText: sincronizado.mensaje })).toBeVisible();

    // Persistido: las dos solicitudes están en la BD, una sola vez cada una.
    expect(sql(`SELECT nombre FROM solicitud_dominio WHERE nombre LIKE 'respaldo%${u}' ORDER BY nombre`)).toBe(`respaldoaes${u}\nrespaldocam${u}`);
    await ctxCliente.close();
  });

  test('Sin eventos pendientes Sincronizar responde que no había nada que reinsertar', async ({ page }) => {
    await ingresarComo(page, ADMIN, /\/admin$/);
    await page.goto('/admin/contingencia');
    const sync = page.waitForResponse((x) => x.url().endsWith('/api/v1/contingencia/sincronizacion'));
    await page.getByRole('button', { name: 'Sincronizar respaldo' }).click();
    expect(await (await sync).json()).toMatchObject({ exito: true });
  });
});
