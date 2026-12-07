import { expect, test } from '@playwright/test';
import { cerrarSesion, eliminarCuentaPorUi, registrarCliente, VISA_COBRO_FALLIDO } from './apoyo/acciones';
import { cargarPagosCongelado, hoyBogota, manage, sql, sumarMeses } from './apoyo/entorno';

// CU-FAC-01 (actor Tiempo, sin pantalla): se ejecuta el comando y se verifica el efecto por la interfaz y la BD.
test.describe('CU-FAC-01 Cargar pago', () => {
  test('FP + FA: cobra las suscripciones vencidas; la tarjeta ...0341 queda FALLIDO sin mover el corte y no frena el lote', async ({ page, context }) => {
    const hoy = hoyBogota();
    const bueno = await registrarCliente(page, { plan: 'Trimestral' });
    await cerrarSesion(page);
    await context.clearCookies();
    const malo = await registrarCliente(page, { plan: 'Trimestral', tarjeta: VISA_COBRO_FALLIDO });
    await cerrarSesion(page);

    // RN-04: ambas nacen con fechaCorte = hoy (vencidas, RN-02).
    for (const c of [bueno, malo]) {
      expect(sql(`SELECT s.fecha_corte FROM suscripcion s JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${c.correo}'`)).toBe(hoy);
    }

    const salida = manage('cargar_pagos', '--fecha', hoy);
    expect(salida).toMatch(/cargar_pagos \d{4}-\d{2}-\d{2}: \d+ cobros procesados/);
    expect(Number(/: (\d+) cobros/.exec(salida)![1])).toBeGreaterThanOrEqual(2);

    // Cobro exitoso: pago EXITOSO con referencia REF-xxxxxxxx por 10 x 3 x 0.95 = 28.50 y corte + 3 meses.
    expect(sql(`SELECT p.estado, p.monto, p.referencia_franquicia ~ '^REF-' FROM pago p JOIN suscripcion s ON s.id=p.id_suscripcion JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${bueno.correo}'`)).toBe('EXITOSO|28.50|t');
    const nuevoCorte = sumarMeses(hoy, 3);
    expect(sql(`SELECT s.fecha_corte FROM suscripcion s JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${bueno.correo}'`)).toBe(nuevoCorte);
    // La fecha de corte ya no viaja en CambiosPerfil (M-05 no muestra "Próximo cobro"): se comprueba solo en la BD.

    // Cobro fallido (RN-03): pago FALLIDO sin referencia, el corte no se mueve.
    expect(sql(`SELECT p.estado, p.referencia_franquicia IS NULL FROM pago p JOIN suscripcion s ON s.id=p.id_suscripcion JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${malo.correo}'`)).toBe('FALLIDO|t');
    expect(sql(`SELECT s.fecha_corte FROM suscripcion s JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${malo.correo}'`)).toBe(hoy);
  });

  test('FA: volver a correr el comando el mismo día no cobra otra vez a quien ya pagó', async ({ page }) => {
    const hoy = hoyBogota();
    const c = await registrarCliente(page);
    await cerrarSesion(page);
    manage('cargar_pagos', '--fecha', hoy);
    const antes = sql(`SELECT count(*) FROM pago p JOIN suscripcion s ON s.id=p.id_suscripcion JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${c.correo}'`);
    expect(antes).toBe('1');
    manage('cargar_pagos', '--fecha', hoy);
    expect(sql(`SELECT count(*) FROM pago p JOIN suscripcion s ON s.id=p.id_suscripcion JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${c.correo}'`)).toBe('1');
  });

  test('FA: una suscripción de un cliente dado de baja (cancelada) no se cobra', async ({ page }) => {
    const hoy = hoyBogota();
    const c = await registrarCliente(page);
    await eliminarCuentaPorUi(page, c.correo);
    manage('cargar_pagos', '--fecha', hoy);
    expect(sql(`SELECT count(*) FROM pago p JOIN suscripcion s ON s.id=p.id_suscripcion JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${c.correo}'`)).toBe('0');
  });

  test('FA: política de cobro: EN_MORA con 3 reintentos cada 3 días y SUSPENDIDA al cuarto fallo', async ({ page }) => {
    const hoy = hoyBogota();
    const malo = await registrarCliente(page, { tarjeta: VISA_COBRO_FALLIDO });
    await cerrarSesion(page);
    const fila = () => sql(`SELECT s.estado, s.intentos_fallidos, s.fecha_proximo_intento FROM suscripcion s JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${malo.correo}'`);
    const fallidos = () => sql(`SELECT count(*) FROM pago p JOIN suscripcion s ON s.id=p.id_suscripcion JOIN usuario u ON u.id=s.id_titular WHERE u.correo='${malo.correo}' AND p.estado='FALLIDO'`);
    const dias = (n: number) => { const d = new Date(`${hoy}T00:00:00Z`); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };

    for (let i = 1; i <= 3; i++) {
      cargarPagosCongelado(dias(3 * (i - 1)));
      expect(fila()).toBe(`EN_MORA|${i}|${dias(3 * i)}`);
    }
    // Antes de la fecha del próximo intento no se vuelve a cobrar.
    cargarPagosCongelado(dias(8));
    expect(fallidos()).toBe('3');
    cargarPagosCongelado(dias(9));
    expect(fila()).toBe('SUSPENDIDA|4|');
    expect(fallidos()).toBe('4');
    // Suspendida ya no se cobra.
    cargarPagosCongelado(dias(30));
    expect(fallidos()).toBe('4');
  });
});
