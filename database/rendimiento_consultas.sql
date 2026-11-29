-- =====================================================================
-- ChibchaWeb DB · Bases de Datos Avanzadas
-- rendimiento_consultas.sql — planes de ejecución de las consultas
-- críticas (T04). Solo lee. Se corre después de 06_datos_volumen.sql:
--   docker compose exec db psql -U chibcha -d chibchaweb -f /database/rendimiento_consultas.sql
-- Los resultados antes y después de los índices están en docs/bd/rendimiento.md.
-- =====================================================================

\set QUIET on
\pset pager off

\echo '== C1 · Bandeja de soporte del nivel 1 (RF-13)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT t.id, t.descripcion, t.fecha_creacion
  FROM ticket t
  JOIN nivel_servicio n ON n.id = t.id_nivel_actual
 WHERE n.orden = 1
   AND t.estado IN ('ABIERTO', 'ESCALADO')
 ORDER BY t.fecha_creacion;

\echo '== C2 · Suscripciones activas por renovar (RF-08)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, fecha_corte
  FROM suscripcion
 WHERE activa
   AND fecha_corte <= DATE '2026-11-10'
 ORDER BY fecha_corte;

\echo '== C3 · Pagos del mes de un distribuidor sin comisionar (pr_calcular_comisiones, RF-09)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*), coalesce(sum(p.monto), 0)
  FROM pago p
  JOIN suscripcion s ON s.id = p.id_suscripcion
  JOIN cliente c     ON c.id = s.id_titular
 WHERE c.id_distribuidor = 1
   AND p.estado = 'EXITOSO'
   AND NOT p.comisionado
   AND p.fecha >= DATE '2026-10-01'
   AND p.fecha <  DATE '2026-11-01';

\echo '== C4 · Listado de comisiones con su base y su cheque (RF-09, RF-10)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.id, u.nombre, c.fecha_inicio, c.nombre_categoria, c.porcentaje,
       coalesce(sum(p.monto), 0) AS base, ch.numero
  FROM comision c
  JOIN usuario u     ON u.id = c.id_beneficiario
  LEFT JOIN pago p   ON p.id_comision = c.id
  LEFT JOIN cheque ch ON ch.id_comision = c.id
 GROUP BY c.id, u.nombre, ch.numero
 ORDER BY c.fecha_inicio DESC, u.nombre;

\echo '== C5 · Base de una comisión (trigger RN-18 y RF-11)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT sum(monto) FROM pago WHERE id_comision = 50;

\echo '== C6 · Búsqueda exacta por nombre sin distinguir mayúsculas (RF-06)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, nombre FROM usuario WHERE lower(nombre) = lower('Ana Gómez 10');

\echo '== C7 · Búsqueda por parte del nombre (RF-06, icontains del backend)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, nombre FROM usuario WHERE nombre ILIKE '%vargas 1%';

\echo '== C8 · Suscripciones activas de los referidos (fn_categoria_comision, RN-11)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*)
  FROM suscripcion s
  JOIN cliente c ON c.id = s.id_titular
 WHERE c.id_distribuidor = 3
   AND s.activa;

\echo '== C9 · Sitios de un cliente (GET /clientes/me/sitios)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT s.id, w.subdominio, s.fecha_corte, s.activa
  FROM suscripcion s
  JOIN sitio_web w ON w.id = s.id_sitio
 WHERE s.id_titular = 1000;

\echo '== C10 · Historial de un ticket (detalle del ticket)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM movimiento_ticket WHERE id_ticket = 1500 ORDER BY fecha;

-- ---------------------------------------------------------------------
-- Vistas y función de T05 (ver docs/bd/rendimiento.md §9)
-- ---------------------------------------------------------------------

\echo '== C11 · Comisiones de un mes desde v_comision_detalle (RF-09)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM v_comision_detalle WHERE mes = '2026-07' ORDER BY distribuidor;

\echo '== C12 · Todas las comisiones desde v_comision_detalle (igual que C4)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM v_comision_detalle ORDER BY fecha_inicio DESC, distribuidor;

\echo '== C13 · Bandeja del nivel 1 desde v_bandeja_tickets (igual que C1)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM v_bandeja_tickets WHERE orden_nivel = 1 ORDER BY fecha_creacion;

\echo '== C14 · Suscripciones por renovar desde v_suscripciones_por_vencer (igual que C2)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM v_suscripciones_por_vencer WHERE fecha_corte <= DATE '2026-11-10' ORDER BY fecha_corte;

\echo '== C15 · Ingresos de 2026 desde mv_resumen_mensual'
EXPLAIN (ANALYZE, BUFFERS)
SELECT mes, sum(ingresos) FROM mv_resumen_mensual WHERE mes >= DATE '2026-01-01' GROUP BY mes ORDER BY mes;

\echo '== C16 · Ingresos de 2026 calculados sobre pago (lo que evita la vista materializada)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT date_trunc('month', fecha)::date, sum(monto) FROM pago
 WHERE estado = 'EXITOSO' AND fecha >= DATE '2026-01-01' GROUP BY 1 ORDER BY 1;
