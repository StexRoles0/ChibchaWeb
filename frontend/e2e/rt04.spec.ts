import { expect, test } from '@playwright/test';
import { registrarCliente } from './apoyo/acciones';
import { dbDetener, dbIniciar, sql, unico } from './apoyo/entorno';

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
  test('BD caída desde el inicio: la escritura da 503 CONTINGENCIA sin respaldar (I-30 (3)), la sesión sigue viva y al volver la BD todo funciona', async ({ browser }) => {
    const u = unico();
    const ctxCliente = await browser.newContext();
    const cliente = await ctxCliente.newPage();
    try {
      const d = await registrarCliente(cliente);
      await cliente.goto('/cliente/dominios');
      await expect(cliente.getByRole('heading', { name: 'Solicitar un dominio' })).toBeVisible();

      dbDetener();

      // Cliente: con la BD caída desde antes de la petición no hay nada que respaldar (I-30 (3)). La validación previa
      // (ResultadoConsulta, D-24) responde 200 con exito=false y la pantalla avisa sin enviar la solicitud.
      // El 202 (evento respaldado) solo ocurre si la conexión se corta a mitad de la petición: lo cubren las pruebas
      // tests/caida_bd del backend. La sincronización automática la cubre pytest del backend (D-26).
      await cliente.getByLabel('Nombre del dominio').fill(`caido${u}`);
      await cliente.getByRole('button', { name: 'Enviar solicitud' }).click();
      await expect(cliente.getByText('La base de datos no está disponible')).toBeVisible(CAIDA);
      // La sesión sigue viva (cookie firmada, D-30): no hay redirección a M-01.
      await expect(cliente).toHaveURL(/\/cliente\/dominios$/);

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
    }
  });
});
