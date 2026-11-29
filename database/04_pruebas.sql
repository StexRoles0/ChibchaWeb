-- =====================================================================
-- ChibchaWeb DB · Bases de Datos Avanzadas · Entrega 2
-- 04_pruebas.sql — pruebas de los componentes 2.3 y 2.4
-- Se ejecuta sentencia por sentencia, después de 01, 02 y 03.
-- La batería automática y reproducible es pruebas.sql (se corre con probar.sh).
-- Las sentencias marcadas "DEBE FALLAR" fallan a propósito.
-- =====================================================================

-- =====================================================================
-- 2.3 Pruebas de restricciones
-- =====================================================================

-- RN-04 · CHECK — DEBE FALLAR: plataforma fuera de los valores permitidos
INSERT INTO sitio_web (subdominio, plataforma)
VALUES ('mensah-tienda.chibchaweb.co', 'LINUX');

-- RNF-01 · FOREIGN KEY — DEBE FALLAR: pago de una suscripción inexistente
INSERT INTO pago (id_suscripcion, monto, estado)
VALUES (99, 10.00, 'FALLIDO');

-- RN-08 · FOREIGN KEY con ON DELETE RESTRICT — DEBE FALLAR: el cliente tiene suscripciones
-- (desde T02 lo rechaza primero el trigger de bajas lógicas RN-16)
DELETE FROM cliente WHERE id = 12;

-- RN-01 · UNIQUE — DEBE FALLAR: el correo ya pertenece a otro usuario
INSERT INTO usuario (tipo, nombre, correo)
VALUES ('CLIENTE', 'Laura Méndez', 'laura.mendez@gmail.com');

-- RN-02 · NOT NULL — DEBE FALLAR: distribuidor sin código de referido
INSERT INTO distribuidor (id, documento, codigo)
VALUES (3, '901223587-7', NULL);

-- =====================================================================
-- 2.4 RF-07 · Contratar hosting (pr_contratar_hosting)
-- =====================================================================

-- Éxito: Valentina Ortiz (cliente 16) contrata Chibcha-Oro (2) trimestral (2) en Unix
CALL pr_contratar_hosting(16, 'valeortiz-blog.chibchaweb.co', 'UNIX', 2, 2, 'MC-AUT-322015');

SELECT s.id AS suscripcion, w.subdominio, w.plataforma, ph.nombre AS paquete,
       pp.nombre AS plan, s.fecha_inicio, s.fecha_corte, p.monto, p.estado, p.referencia_franquicia
  FROM suscripcion s
  JOIN sitio_web w        ON w.id = s.id_sitio
  JOIN paquete_hosting ph ON ph.id = s.id_paquete
  JOIN plan_pago pp       ON pp.id = s.id_plan
  JOIN pago p             ON p.id_suscripcion = s.id
 WHERE s.id_titular = 16
 ORDER BY s.id, p.id;

-- Error: Diego Alarcón (cliente 14) tiene la tarjeta vencida — DEBE FALLAR
CALL pr_contratar_hosting(14, 'dalarcon-tienda.chibchaweb.co', 'UNIX', 1, 1, 'DIN-AUT-553900');

-- Error: la franquicia rechaza el cobro (referencia NULL) — DEBE FALLAR
CALL pr_contratar_hosting(18, 'mensah-tienda.chibchaweb.co', 'UNIX', 3, 4, NULL);

-- Comprobación: el rechazo no dejó sitio ni suscripción a medias
SELECT count(*) AS sitios_mensah_tienda
  FROM sitio_web WHERE subdominio = 'mensah-tienda.chibchaweb.co';

-- =====================================================================
-- 2.4 RF-09 · Calcular comisiones del mes (pr_calcular_comisiones)
-- =====================================================================

-- Éxito: liquidar octubre de 2026 (el trigger RN-11 asigna la categoría)
CALL pr_calcular_comisiones('2026-10-01');

SELECT c.id AS comision, u.nombre AS distribuidor, c.fecha_inicio, c.clientes_referidos,
       c.nombre_categoria, c.porcentaje,
       count(p.id) AS pagos, sum(p.monto) AS base_usd,
       round(sum(p.monto) * c.porcentaje, 2) AS comision_usd
  FROM comision c
  JOIN usuario u ON u.id = c.id_beneficiario
  JOIN pago p    ON p.id_comision = c.id
 WHERE c.fecha_inicio = '2026-10-01'
 GROUP BY c.id, u.nombre
 ORDER BY c.id;

-- Error: octubre ya fue liquidado — DEBE FALLAR
CALL pr_calcular_comisiones('2026-10-01');

-- Error: el mes en curso aún no termina — DEBE FALLAR
CALL pr_calcular_comisiones(date_trunc('month', current_date)::date);

-- =====================================================================
-- 2.4 RF-14 · Escalar un ticket (pr_escalar_ticket)
-- =====================================================================

-- Estado inicial del ticket 2
SELECT t.id, t.estado, n.orden AS nivel, n.nombre
  FROM ticket t JOIN nivel_servicio n ON n.id = t.id_nivel_actual
 WHERE t.id = 2;

-- Éxito: Paola Cárdenas (empleado 8, soporte) escala el ticket 2
CALL pr_escalar_ticket(2, 8, 'El SPF quedó bien pero los correos siguen sin llegar; requiere revisar el servidor de correo.');

-- El trigger RN-14 actualizó el ticket y quedó el movimiento
SELECT t.id, t.estado, n.orden AS nivel, n.nombre
  FROM ticket t JOIN nivel_servicio n ON n.id = t.id_nivel_actual
 WHERE t.id = 2;

SELECT m.id, m.id_ticket, u.nombre AS responsable, n.orden AS nivel_resultante,
       m.estado_resultante, m.observacion
  FROM movimiento_ticket m
  JOIN usuario u        ON u.id = m.id_responsable
  JOIN nivel_servicio n ON n.id = m.id_nivel_resultante
 WHERE m.id_ticket = 2
 ORDER BY m.id;

-- Error: el ticket 3 ya está en el último nivel — DEBE FALLAR
CALL pr_escalar_ticket(3, 9, 'El cliente insiste en que el error continúa.');

-- Error: Julián Forero (empleado 7) es de Gestión, no de soporte — DEBE FALLAR
CALL pr_escalar_ticket(4, 7, 'Escalar por solicitud del cliente.');

-- =====================================================================
-- 2.4 Triggers BEFORE
-- =====================================================================

-- RN-12 · DEBE FALLAR: renovación del 5 de noviembre con la tarjeta de Diego vencida el 31 de octubre
INSERT INTO pago (id_suscripcion, monto, fecha, estado, referencia_franquicia)
VALUES (3, 5.00, '2026-11-05 00:15', 'EXITOSO', 'DIN-AUT-554100');

-- RN-13 · DEBE FALLAR: devolver el ticket 1 del nivel 2 al nivel 1
INSERT INTO movimiento_ticket (id_ticket, id_responsable, id_nivel_resultante, observacion, estado_resultante)
VALUES (1, 8, 1, 'Devolver al primer nivel para cerrar más rápido.', 'ABIERTO');
